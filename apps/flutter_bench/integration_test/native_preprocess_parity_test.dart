// On-device parity test for the native pre-processing path (harness-contract §7.2).
// Needs a connected Android device:  flutter test integration_test/native_preprocess_parity_test.dart
// (run in --profile or --release for timings; parity itself is mode-independent).
//
// Checks, for every vision model × precision and all 50 inputs:
//   (a) max |dart − native| tensor difference ≤ tolerance (TBD in protocol; printed for the EXP log)
//   (b) identical output_digest from the same interpreter for both paths.
import 'dart:math' as math;
import 'dart:typed_data';

import 'package:flutter/services.dart';
import 'package:flutter_bench/src/adaptive/config_space.dart';
import 'package:flutter_bench/src/adaptive/vision_preprocess.dart';
import 'package:flutter_bench/src/config/benchmark_config.dart';
import 'package:flutter_bench/src/tasks/benchmark_task.dart';
import 'package:flutter_bench/src/tasks/classification_task.dart';
import 'package:flutter_bench/src/tasks/detection_task.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:integration_test/integration_test.dart';
import 'package:tflite_flutter/tflite_flutter.dart';

// Provisional tolerances until fixed in protocol-adaptive.yaml (pre-registration): reported, then frozen.
const double fp32Tolerance = 4 / 255; // a few 8-bit levels: JPEG IDCT and bilinear filters differ slightly
const int int8Tolerance = 4;

void main() {
  IntegrationTestWidgetsFlutterBinding.ensureInitialized();

  for (final model in ['mobilenetv3_large', 'efficientdet_lite0']) {
    for (final precision in ['fp32', 'int8']) {
      testWidgets('$model $precision: Dart vs native pre-processing parity', (tester) async {
        final spec = BenchmarkRegistry.getModelSpec(model);
        final size = model == 'mobilenetv3_large' ? 224 : 320;
        final int8Input = model == 'mobilenetv3_large' && precision == 'int8';
        final dartPre = VisionPreprocessor(size: size, int8Input: int8Input);
        final nativePre = VisionPreprocessor(size: size, int8Input: int8Input);
        final BenchmarkTask task = model == 'mobilenetv3_large'
            ? ClassificationTask(isInt8: precision == 'int8')
            : DetectionTask(isInt8: precision == 'int8');
        await task.init();
        final interpreter = await Interpreter.fromAsset(precision == 'int8' ? spec.int8File : spec.fp32File);

        double maxDiff = 0;
        var digestMismatches = 0;
        for (var i = 0; i < 50; i++) {
          final bd = await rootBundle.load('assets/inputs/vision/input_${i.toString().padLeft(2, '0')}.jpg');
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
        print('[PARITY] $model $precision max|diff|=$maxDiff digest_mismatches=$digestMismatches/50');
        expect(maxDiff, lessThanOrEqualTo(int8Input ? int8Tolerance.toDouble() : fp32Tolerance));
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
  }
  return m;
}
