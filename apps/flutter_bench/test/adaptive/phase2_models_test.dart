// Phase 2 official-model integration (ADR-0019): registry, input encodings, output digests.
// Synthetic pixel values only (no model files needed).
import 'dart:typed_data';

import 'package:flutter_bench/src/adaptive/adaptive_models.dart';
import 'package:flutter_bench/src/adaptive/adaptive_params.dart';
import 'package:flutter_bench/src/adaptive/config_space.dart';
import 'package:flutter_bench/src/adaptive/phase2_tasks.dart';
import 'package:flutter_bench/src/adaptive/vision_preprocess.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:image/image.dart' as img_lib;

img_lib.Image _image(int size) {
  final im = img_lib.Image(width: size, height: size);
  for (var y = 0; y < size; y++) {
    for (var x = 0; x < size; x++) {
      im.setPixelRgb(x, y, 0, 128, 255); // r=0, g=128, b=255
    }
  }
  return im;
}

void main() {
  group('registry', () {
    test('Phase 2 ids, precisions, encodings and default precision', () {
      final cls = AdaptiveModels.lookup('mobilenetv3_large_imagenet');
      expect(cls.phase, 2);
      expect(cls.inputSize, 224);
      expect(cls.precisions, ['fp32', 'int8']);
      expect(cls.encodings, {'fp32': InputEncoding.float255, 'int8': InputEncoding.uint8});
      expect(cls.defaultPrecision, 'fp32');
      expect(cls.inputAsset(7), 'assets/inputs-phase2/vision/input_07.jpg');

      final det = AdaptiveModels.lookup('efficientdet_lite0_coco');
      expect(det.precisions, ['int8']);
      expect(det.defaultPrecision, 'int8'); // protocol controllers.default: int8 for an int8-only model
      expect(det.fileFor('int8'), 'assets/models-phase2/efficientdet_lite0_coco_int8.tflite');
      expect(() => det.fileFor('fp32'), throwsArgumentError);
      expect(det.sha256['int8'], isNull); // no model_files given
    });

    test('files and hashes come from protocol.json model_files', () {
      final spec = AdaptiveModels.lookup('efficientdet_lite0_coco', modelFiles: {
        'efficientdet_lite0_coco': {
          'int8': {'file': 'assets/models-phase2/x.tflite', 'sha256': 'abc'},
        },
      });
      expect(spec.fileFor('int8'), 'assets/models-phase2/x.tflite');
      expect(spec.sha256['int8'], 'abc');
    });

    test('a variant missing from model_files (deferred, ADR-0022) is not offered', () {
      final cls = AdaptiveModels.lookup('mobilenetv3_large_imagenet', modelFiles: {
        'mobilenetv3_large_imagenet': {
          'fp32': {'file': 'assets/models-phase2/mobilenetv3_large_imagenet_fp32.tflite', 'sha256': null},
        },
      });
      expect(cls.precisions, ['fp32']);
      expect(cls.sha256.keys, ['fp32']);
      expect(() => cls.fileFor('int8'), throwsArgumentError);
    });

    test('Phase 1 stand-ins keep their Phase 1 inputs and encodings', () {
      final s = AdaptiveModels.lookup('mobilenetv3_large');
      expect(s.phase, 1);
      expect(s.encodings['int8'], InputEncoding.int8Centered);
      expect(s.inputAsset(0), 'assets/inputs/vision/input_00.jpg');
      expect(AdaptiveModels.lookup('efficientdet_lite0').encodings['int8'], InputEncoding.float01);
      expect(() => AdaptiveModels.lookup('nope'), throwsArgumentError);
    });

    test('uint8 input quantisation check', () {
      final det = AdaptiveModels.lookup('efficientdet_lite0_coco').uint8Quant['int8']!;
      expect(det.matches(0.0078125, 127), isTrue);
      expect(det.matches(0.0078125, 128), isFalse);
      final cls = AdaptiveModels.lookup('mobilenetv3_large_imagenet').uint8Quant['int8']!;
      expect(cls.matches(1.0, 0), isTrue);
      expect(cls.matches(0.996, 0), isTrue); // calibrated max 254 instead of 255
      expect(cls.matches(0.5, 0), isFalse);
      expect(cls.matches(1.0, 128), isFalse);
    });

    test('plugin default follows the model precision; model_files is in the factorial guard scope', () {
      expect(AdaptiveConfig.pluginDefaultFor('int8').id, 'cpudef_int8_dart');
      expect(AdaptiveConfig.pluginDefaultFor('fp32').id, AdaptiveConfig.pluginDefault.id);
      final tbd = unresolvedFor({
        'model_files': {
          'efficientdet_lite0_coco': {
            'int8': {'file': 'f', 'sha256': null},
          },
        },
        'planner': {'algorithm': null},
      }, 'factorial');
      expect(tbd, ['model_files.efficientdet_lite0_coco.int8.sha256']);
    });
  });

  group('input encodings (Dart path)', () {
    TypedData fill(InputEncoding e) {
      final p = VisionPreprocessor(size: 2, encoding: e)..fillFromPixels(_image(2));
      return p.snapshot();
    }

    test('float255: raw values as float (MobileNetV3 fp32 rescales inside the graph)', () {
      final t = fill(InputEncoding.float255) as Float32List;
      expect(t.sublist(0, 3), [0.0, 128.0, 255.0]);
    });

    test('uint8: raw bytes', () {
      final t = fill(InputEncoding.uint8) as Uint8List;
      expect(t.sublist(0, 3), [0, 128, 255]);
      expect(t.length, 12);
    });

    test('Phase 1 encodings unchanged', () {
      expect((fill(InputEncoding.float01) as Float32List)[2], closeTo(1.0, 1e-7));
      expect((fill(InputEncoding.int8Centered) as Int8List).sublist(0, 3), [-128, 0, 127]);
    });

    test('wire names match AdaptiveChannels.kt', () {
      expect(InputEncoding.values.map((e) => e.wire), ['float01', 'int8c', 'float255', 'uint8']);
    });
  });

  group('digests', () {
    test('classifier: top-1 index over 1000 classes', () {
      final scores = List<num>.filled(1000, 0.0)..[917] = 0.8;
      expect(ImageNetClassifierTask(uint8Output: false).postprocess([scores]), 'cls:917');
    });

    test('detector: detections >= 0.5 and the class of the top score, within the reported count', () {
      final scores = [0.97, 0.43, 0.6, 0.9] + List<double>.filled(21, 0.0);
      final classes = [0.0, 31.0, 2.0, 5.0] + List<double>.filled(21, 0.0);
      expect(CocoDetectorTask.digest(scores, classes, 25), 'det:3:0');
      expect(CocoDetectorTask.digest(scores, classes, 2), 'det:1:0');
      expect(CocoDetectorTask.digest(scores, classes, 0), 'det:0:-1');
    });
  });
}
