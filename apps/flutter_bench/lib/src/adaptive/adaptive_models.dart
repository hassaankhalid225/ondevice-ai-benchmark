/// Models the adaptive app can run (ADR-0016, ADR-0019).
///
/// * Phase 2 (official pretrained, `models/manifest-phase2.yaml`): `mobilenetv3_large_imagenet` (fp32; int8 deferred,
///   ADR-0022) and
///   `efficientdet_lite0_coco` (int8 only), with the 50 COCO evaluation images in `assets/inputs-phase2/vision/`.
///   Their files and expected SHA-256 come from the generated `protocol.json` (`model_files`, written by
///   `benchkit export-protocol` from the manifest), so filling a hash needs no code change.
/// * Phase 1 stand-ins (`models/manifest.yaml`, frozen): `mobilenetv3_large`, `efficientdet_lite0`,
///   `mobilebert_qa`, kept for dev tests of the app only. Phase 2 data never uses them (ADR-0016).
library;

import '../config/benchmark_config.dart';
import 'vision_preprocess.dart';

/// Input quantisation (scale, zero point) for which the raw byte is the right uint8 input
/// ([InputEncoding.uint8]); checked when an interpreter is built.
class ExpectedQuant {
  final double scale;
  final int zeroPoint;

  /// Allowed relative scale difference (a calibrated scale can differ slightly from 1.0).
  final double relTolerance;
  const ExpectedQuant(this.scale, this.zeroPoint, {this.relTolerance = 0.01});

  bool matches(double s, int z) => z == zeroPoint && (s - scale).abs() <= relTolerance * scale;

  @override
  String toString() => '(scale $scale, zero point $zeroPoint)';
}

class AdaptiveModelSpec {
  final String id;

  /// `classification`, `detection` or `qa`.
  final String task;
  final int phase;

  /// Vision input edge length (0 for QA).
  final int inputSize;

  /// precision → asset path. Only precisions that exist for the model.
  final Map<String, String> files;

  /// precision → expected SHA-256 (null = not registered yet: dev runs only).
  final Map<String, String?> sha256;

  /// precision → input encoding (vision only).
  final Map<String, InputEncoding> encodings;

  /// precision → expected input quantisation for uint8 inputs.
  final Map<String, ExpectedQuant> uint8Quant;

  /// Asset folder holding input_00.jpg .. input_49.jpg (vision only).
  final String inputsDir;

  const AdaptiveModelSpec({
    required this.id,
    required this.task,
    required this.phase,
    required this.inputSize,
    required this.files,
    required this.sha256,
    this.encodings = const {},
    this.uint8Quant = const {},
    this.inputsDir = '',
  });

  bool get vision => task != 'qa';
  List<String> get precisions => files.keys.toList();

  /// Precision of the `default` controller: fp32, or int8 for a model that exists only in int8 (protocol
  /// `controllers.default`).
  String get defaultPrecision => files.containsKey('fp32') ? 'fp32' : files.keys.first;

  String fileFor(String precision) {
    final f = files[precision];
    if (f == null) {
      throw ArgumentError('$id has no $precision variant (available: ${precisions.join(', ')})');
    }
    return f;
  }

  String inputAsset(int index) => '$inputsDir/input_${index.toString().padLeft(2, '0')}.jpg';
}

class AdaptiveModels {
  static const String phase2ModelDir = 'assets/models-phase2';
  static const String phase2InputsDir = 'assets/inputs-phase2/vision';

  static const List<String> phase2Ids = ['mobilenetv3_large_imagenet', 'efficientdet_lite0_coco'];

  /// [modelFiles] = `protocol.json` `model_files`: {model_id: {precision: {file, sha256}}}.
  static AdaptiveModelSpec lookup(String id, {Map<String, dynamic> modelFiles = const {}}) {
    switch (id) {
      case 'mobilenetv3_large_imagenet':
        return AdaptiveModelSpec(
          id: id,
          task: 'classification',
          phase: 2,
          inputSize: 224,
          // int8 is deferred (ADR-0022): `benchkit export-protocol` leaves it out of model_files, so the bundled
          // protocol offers fp32 only. Without model_files (unit tests) both precisions are listed.
          files: _files(id, modelFiles, _offered(id, modelFiles, const ['fp32', 'int8'])),
          sha256: _hashes(id, modelFiles, _offered(id, modelFiles, const ['fp32', 'int8'])),
          encodings: const {'fp32': InputEncoding.float255, 'int8': InputEncoding.uint8},
          // int8 = full-integer PTQ calibrated on 0..255 inputs: scale 1, zero point 0 (export_phase2_models.py)
          uint8Quant: const {'int8': ExpectedQuant(1.0, 0)},
          inputsDir: phase2InputsDir,
        );
      case 'efficientdet_lite0_coco':
        return AdaptiveModelSpec(
          id: id,
          task: 'detection',
          phase: 2,
          inputSize: 320,
          files: _files(id, modelFiles, const ['int8']),
          sha256: _hashes(id, modelFiles, const ['int8']),
          encodings: const {'int8': InputEncoding.uint8},
          // models/manifest-phase2.yaml: uint8 input, scale 0.0078125, zero point 127 (raw pixels, Task Library convention)
          uint8Quant: const {'int8': ExpectedQuant(0.0078125, 127, relTolerance: 1e-6)},
          inputsDir: phase2InputsDir,
        );
    }
    // Phase 1 stand-ins (dev tests of the app only).
    final m = BenchmarkRegistry.getModelSpec(id);
    final size = switch (m.task) { 'classification' => 224, 'detection' => 320, _ => 0 };
    return AdaptiveModelSpec(
      id: id,
      task: m.task,
      phase: 1,
      inputSize: size,
      files: {'fp32': m.fp32File, 'int8': m.int8File},
      sha256: {'fp32': m.fp32Sha256, 'int8': m.int8Sha256},
      encodings: {
        'fp32': InputEncoding.float01,
        // Phase 1: only the MobileNetV3 stand-in has an int8 input tensor; the detector takes float at both precisions.
        'int8': m.task == 'classification' ? InputEncoding.int8Centered : InputEncoding.float01,
      },
      inputsDir: 'assets/inputs/vision',
    );
  }

  /// The precisions of [known] that `model_files` lists for [id]; all of [known] if it has no entry for [id].
  static List<String> _offered(String id, Map<String, dynamic> modelFiles, List<String> known) {
    final m = modelFiles[id] as Map?;
    if (m == null) return known;
    return [for (final p in known) if (m.containsKey(p)) p];
  }

  static Map<String, String> _files(String id, Map<String, dynamic> modelFiles, List<String> precisions) => {
        for (final p in precisions)
          p: ((modelFiles[id] as Map?)?[p] as Map?)?['file'] as String? ?? '$phase2ModelDir/${id}_$p.tflite',
      };

  static Map<String, String?> _hashes(String id, Map<String, dynamic> modelFiles, List<String> precisions) => {
        for (final p in precisions) p: ((modelFiles[id] as Map?)?[p] as Map?)?['sha256'] as String?,
      };
}
