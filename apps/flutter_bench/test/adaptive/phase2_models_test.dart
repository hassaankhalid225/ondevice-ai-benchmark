// Phase 2 model catalog and input encodings (ADR-0019). Pure Dart: no device, no model files.
import 'dart:typed_data';

import 'package:flutter_bench/src/adaptive/config_space.dart';
import 'package:flutter_bench/src/adaptive/phase2_models.dart';
import 'package:flutter_bench/src/adaptive/vision_preprocess.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:image/image.dart' as img;

const _catalog = '''
{"source": "test", "models": [
 {"id": "mobilenetv3_large_imagenet", "task": "classification", "input_size": 224, "variants": {
   "fp32": {"asset": "assets/phase2/models/m_fp32.tflite", "sha256": null, "input_encoding": "raw_f32", "input_quantization": null},
   "int8": {"asset": "assets/phase2/models/m_int8.tflite", "sha256": "ab", "input_encoding": "raw_u8", "input_quantization": null}}},
 {"id": "efficientdet_lite0_coco", "task": "detection", "input_size": 320, "variants": {
   "int8": {"asset": "assets/phase2/models/d_int8.tflite", "sha256": "cd", "input_encoding": "raw_u8",
            "input_quantization": {"scale": 0.0078125, "zero_point": 127}}}}
]}''';

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();

  group('ModelCatalog', () {
    final cat = ModelCatalog.fromJsonString(_catalog);

    test('Phase 2 entries parse with encodings and quantization', () {
      final det = cat.resolve('efficientdet_lite0_coco');
      expect(det.phase2, isTrue);
      expect(det.precisions, ['int8']);
      expect(det.inputSize, 320);
      final v = det.variant('int8');
      expect(v.encoding, InputEncoding.rawU8);
      expect(v.inputScale, 0.0078125);
      expect(v.inputZeroPoint, 127);
      expect(det.inputAsset(7), 'assets/phase2/inputs/input_07.jpg');
      expect(cat.resolve('mobilenetv3_large_imagenet').variant('fp32').sha256, isNull);
    });

    test('Phase 1 ids fall back to the stub registry with Phase 1 encodings', () {
      final m = cat.resolve('mobilenetv3_large');
      expect(m.phase2, isFalse);
      expect(m.variant('fp32').encoding, InputEncoding.unitF32);
      expect(m.variant('int8').encoding, InputEncoding.centeredI8);
      expect(m.inputAsset(0), 'assets/inputs/vision/input_00.jpg');
    });

    test('unknown ids and encodings fail loudly', () {
      expect(() => cat.resolve('no_such_model'), throwsArgumentError);
      expect(() => InputEncoding.parse('int4'), throwsArgumentError);
    });
  });

  group('config space', () {
    test('a detector with only int8 gets int8 arms and an int8 plugin default', () {
      final arms = enumerateConfigSpace(vision: true, delegates: const ['cpu', 'gpu'], precisions: const ['int8']);
      expect(arms.every((c) => c.precision == 'int8'), isTrue);
      expect(AdaptiveConfig.pluginDefaultFor(const ['int8']).precision, 'int8');
      expect(AdaptiveConfig.pluginDefaultFor(const ['fp32', 'int8']).id, AdaptiveConfig.pluginDefault.id);
    });
  });

  group('Dart pre-processing encodings', () {
    // A 4x4 solid image resized to 4x4: every pixel keeps its value, so each encoding is exact.
    final src = img.Image(width: 4, height: 4);
    img.fill(src, color: img.ColorRgb8(200, 100, 0));
    final jpeg = Uint8List.fromList(img.encodePng(src));

    Future<TypedData> run(InputEncoding e) async {
      final p = VisionPreprocessor(size: 4, encoding: e);
      await p.run(jpeg, PreprocessPath.dart);
      return p.snapshot();
    }

    test('raw_f32 keeps 0..255, unit_f32 divides by 255', () async {
      final raw = await run(InputEncoding.rawF32) as Float32List;
      final unit = await run(InputEncoding.unitF32) as Float32List;
      expect(raw.sublist(0, 3), [200, 100, 0]);
      expect(unit[0], closeTo(200 / 255, 1e-6));
    });

    test('raw_u8 keeps bytes, centered_i8 subtracts 128', () async {
      final u8 = await run(InputEncoding.rawU8) as Uint8List;
      final i8 = await run(InputEncoding.centeredI8) as Int8List;
      expect(u8.sublist(0, 3), [200, 100, 0]);
      expect(i8.sublist(0, 3), [72, -28, -128]);
    });
  });
}
