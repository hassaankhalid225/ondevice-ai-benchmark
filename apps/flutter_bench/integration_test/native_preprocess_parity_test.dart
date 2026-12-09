// On-device parity test for the native pre-processing path (harness-contract §7.2).
// Needs a connected Android device:  flutter test integration_test/native_preprocess_parity_test.dart
// (run in --profile or --release for timings; parity itself is mode-independent).
//
// Checks, for every vision model × precision (and its input encoding) and all 50 inputs:
//   (a) max |dart − native| tensor difference ≤ tolerance (TBD in protocol; printed for the EXP log)
//   (b) identical output_digest from the same interpreter for both paths.
import 'dart:math' as math;
import 'dart:typed_data';

import 'package:flutter/services.dart';
import 'package:flutter_bench/src/adaptive/config_space.dart';
import 'package:flutter_bench/src/adaptive/phase2_models.dart';
import 'package:flutter_bench/src/adaptive/phase2_tasks.dart';
import 'package:flutter_bench/src/adaptive/vision_preprocess.dart';
import 'package:flutter_bench/src/tasks/benchmark_task.dart';
import 'package:flutter_bench/src/tasks/classification_task.dart';
import 'package:flutter_bench/src/tasks/detection_task.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:integration_test/integration_test.dart';
import 'package:tflite_flutter/tflite_flutter.dart';

// Provisional tolerances until fixed in protocol-adaptive.yaml (pre-registration): reported, then frozen.
// Expressed in 8-bit pixel levels; JPEG IDCT and bilinear filters differ slightly between the two paths.
const int levelTolerance = 4;

/// Tolerance in the units of the input tensor for [e].
double toleranceFor(InputEncoding e) => e == InputEncoding.unitF32 ? levelTolerance / 255 : levelTolerance.toDouble();

void main() {
  IntegrationTestWidgetsFlutterBinding.ensureInitialized();

  // Every vision model the adaptive app can run: the Phase 2 official models when their assets are
  // synced (`make phase2-assets`), else the Phase 1 stubs.
  for (final id in ['mobilenetv3_large_imagenet', 'efficientdet_lite0_coco', 'mobilenetv3_large', 'efficientdet_lite0']) {
    testWidgets('$id: Dart vs native pre-processing parity', (tester) async {
      final catalog = await ModelCatalog.load();
      final ModelHandle model;
      try {
        model = catalog.resolve(id);
      } on ArgumentError {
        markTestSkipped('$id: not in assets/adaptive/models.json and not a Phase 1 model');
        return;
      }
      for (final precision in model.precisions) {
        final variant = model.variant(precision);
        final dartPre = VisionPreprocessor(size: model.inputSize, encoding: variant.encoding);
        final nativePre = VisionPreprocessor(size: model.inputSize, encoding: variant.encoding);
        final BenchmarkTask task = switch ((model.phase2, model.task)) {
          (true, 'classification') =>
            ImageNetClassifierTask(taskId: model.id, quantizedOutput: variant.encoding == InputEncoding.rawU8),
          (true, _) => OfficialDetectorTask(taskId: model.id),
          (_, 'classification') => ClassificationTask(isInt8: precision == 'int8'),
          _ => DetectionTask(isInt8: precision == 'int8'),
        };
        await task.init();
        final interpreter = await Interpreter.fromAsset(variant.asset);

        double maxDiff = 0;
        var digestMismatches = 0;
        for (var i = 0; i < 50; i++) {
          final bd = await rootBundle.load(model.inputAsset(i));
          final jpeg = bd.buffer.asUint8List(bd.offsetInBytes, bd.lengthInBytes);

          final d = await dartPre.run(jpeg, PreprocessPath.dart);
          final dartTensor = dartPre.snapshot();
          final dDigest = task.postprocess(task.runInference(interpreter, d.input));

          final n = await nativePre.run(jpeg, PreprocessPath.native);
          final nativeTensor = nativePre.snapshot();
          final nDigest = task.postprocess(task.runInference(interpreter, n.input));

          maxDiff = math.max(maxDiff, _maxAbsDiff(dartTensor, nativeTensor));
          if (dDigest != nDigest) digestMismatches++;
        }
        interpreter.close();
        // ignore: avoid_print
        print('[PARITY] $id $precision ${variant.encoding.wire} max|diff|=$maxDiff digest_mismatches=$digestMismatches/50');
        expect(maxDiff, lessThanOrEqualTo(toleranceFor(variant.encoding)));
        expect(digestMismatches, 0);
      }
    });
  }
}

double _maxAbsDiff(TypedData a, TypedData b) {
  var m = 0.0;
  if (a is Float32List && b is Float32List) {
    for (var i = 0; i < a.length; i++) {
      m = math.max(m, (a[i] - b[i]).abs());
    }
  } else if ((a is Int8List && b is Int8List) || (a is Uint8List && b is Uint8List)) {
    final x = a as List<int>, y = b as List<int>;
    for (var i = 0; i < x.length; i++) {
      m = math.max(m, (x[i] - y[i]).abs().toDouble());
    }
  } else {
    throw ArgumentError('tensor type mismatch: ${a.runtimeType} vs ${b.runtimeType}');
  }
  return m;
}
