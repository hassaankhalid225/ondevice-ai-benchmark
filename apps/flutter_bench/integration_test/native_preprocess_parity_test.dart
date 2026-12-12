// On-device parity test for the native pre-processing path (harness-contract §7.2).
// Needs a connected Android device:  flutter test integration_test/native_preprocess_parity_test.dart
// (run in --profile or --release for timings; parity itself is mode-independent).
//
// Checks, for every vision model × precision and all 50 inputs:
//   (a) max |dart − native| tensor difference ≤ tolerance (TBD in protocol; printed for the EXP log)
//   (b) identical output_digest from the same interpreter for both paths.
// Phase 2 official models (ADR-0019) need their files and COCO images staged first
// (models/scripts/stage_phase2_assets.py); Phase 1 stand-ins are kept as a regression check.
import 'dart:math' as math;
import 'dart:typed_data';

import 'package:flutter/services.dart';
import 'package:flutter_bench/src/adaptive/adaptive_models.dart';
import 'package:flutter_bench/src/adaptive/adaptive_params.dart';
import 'package:flutter_bench/src/adaptive/config_space.dart';
import 'package:flutter_bench/src/adaptive/phase2_tasks.dart';
import 'package:flutter_bench/src/adaptive/vision_preprocess.dart';
import 'package:flutter_bench/src/tasks/benchmark_task.dart';
import 'package:flutter_bench/src/tasks/classification_task.dart';
import 'package:flutter_bench/src/tasks/detection_task.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:integration_test/integration_test.dart';
import 'package:tflite_flutter/tflite_flutter.dart';

// Provisional tolerance until fixed in protocol-adaptive.yaml (pre-registration): reported, then frozen.
// Since ADR-0021 both paths run the same resize (DartLinearResize.kt is an exact port of copyResize linear), so
// the only remaining difference is the JPEG decoder (BitmapFactory/libjpeg-turbo vs the `image` package).
// Desk check (ADR-0021): libjpeg-turbo via Pillow vs the `image` package on the 50 inputs, max 3 levels.
const double levelTolerance = 4;

double toleranceFor(InputEncoding e) => e == InputEncoding.float01 ? levelTolerance / 255 : levelTolerance;

void main() {
  IntegrationTestWidgetsFlutterBinding.ensureInitialized();

  // Precisions as the bundled protocol offers them (a deferred variant, ADR-0022, is not bundled or tested).
  // The list of tests is fixed before the protocol asset is read, so a precision missing from it is skipped inside.
  late final Map<String, dynamic> modelFiles;
  setUpAll(() async {
    modelFiles = (await AdaptiveParams.load(dev: true)).modelFiles;
  });

  for (final model in [...AdaptiveModels.phase2Ids, 'mobilenetv3_large', 'efficientdet_lite0']) {
    for (final precision in const ['fp32', 'int8']) {
      testWidgets('$model $precision: Dart vs native pre-processing parity', (tester) async {
        final spec = AdaptiveModels.lookup(model, modelFiles: modelFiles);
        if (!spec.precisions.contains(precision)) {
          // ignore: avoid_print
          print('[PARITY] $model $precision skipped: not offered by the bundled protocol');
          return;
        }
        final encoding = spec.encodings[precision]!;
        final dartPre = VisionPreprocessor(size: spec.inputSize, encoding: encoding);
        final nativePre = VisionPreprocessor(size: spec.inputSize, encoding: encoding);
        final BenchmarkTask task = switch ((spec.phase, spec.task)) {
          (2, 'classification') => ImageNetClassifierTask(uint8Output: precision == 'int8'),
          (2, _) => CocoDetectorTask(),
          (_, 'classification') => ClassificationTask(isInt8: precision == 'int8'),
          _ => DetectionTask(isInt8: precision == 'int8'),
        };
        await task.init();
        final interpreter = await Interpreter.fromAsset(spec.fileFor(precision));

        double maxDiff = 0;
        var digestMismatches = 0;
        final digests = <String>{};
        for (var i = 0; i < 50; i++) {
          final bd = await rootBundle.load(spec.inputAsset(i));
          final jpeg = bd.buffer.asUint8List(bd.offsetInBytes, bd.lengthInBytes);

          final d = await dartPre.run(jpeg, PreprocessPath.dart);
          final dartTensor = dartPre.snapshot();
          final dDigest = task.postprocess(task.runInference(interpreter, d.input));

          final n = await nativePre.run(jpeg, PreprocessPath.native);
          final nativeTensor = nativePre.snapshot();
          final nDigest = task.postprocess(task.runInference(interpreter, n.input));

          maxDiff = math.max(maxDiff, _maxAbsDiff(dartTensor, nativeTensor));
          if (dDigest != nDigest) digestMismatches++;
          digests.add(dDigest);
        }
        interpreter.close();
        // ignore: avoid_print
        print('[PARITY] $model $precision max|diff|=$maxDiff digest_mismatches=$digestMismatches/50 '
            'distinct_digests=${digests.length}');
        expect(maxDiff, lessThanOrEqualTo(toleranceFor(encoding)));
        expect(digestMismatches, 0);
      });
    }
  }
}

double _maxAbsDiff(TypedData a, TypedData b) {
  var m = 0.0;
  if (a is Float32List && b is Float32List) {
    for (var i = 0; i < a.length; i++) {
      m = math.max(m, (a[i] - b[i]).abs());
    }
  } else if (a is Int8List && b is Int8List) {
    for (var i = 0; i < a.length; i++) {
      m = math.max(m, (a[i] - b[i]).abs().toDouble());
    }
  } else if (a is Uint8List && b is Uint8List) {
    for (var i = 0; i < a.length; i++) {
      m = math.max(m, (a[i] - b[i]).abs().toDouble());
    }
  }
  return m;
}
