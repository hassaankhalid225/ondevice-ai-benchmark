/// Pre-processing paths for vision models in adaptive mode (harness-contract §7.2).
///
/// The Dart path is the Phase 1 algorithm (`ClassificationTask` / `DetectionTask.preprocess`)
/// minus the asset load: in Phase 2 the encoded bytes are preloaded so t0 = bytes in memory on
/// both paths. Buffers are allocated once and reused.
library;

import 'dart:typed_data';

import 'package:image/image.dart' as img_lib;

import 'config_space.dart';
import 'phase2_models.dart';
import 'platform_bridge.dart';

class PreprocessOutput {
  /// Bytes view of the input tensor, ready for `interpreter.run`.
  final Uint8List input;
  final double decodeMs;
  const PreprocessOutput(this.input, this.decodeMs);
}

class VisionPreprocessor {
  final int size;

  /// Tensor encoding of the model variant ([InputEncoding]; models.json / Phase 1 registry).
  final InputEncoding encoding;

  late final Float32List _f32 = Float32List(size * size * 3);
  late final Int8List _i8 = Int8List(size * size * 3);
  late final Uint8List _u8 = Uint8List(size * size * 3);
  final Stopwatch _sw = Stopwatch();

  VisionPreprocessor({required this.size, required this.encoding});

  Uint8List get _bytes => switch (encoding) {
        InputEncoding.centeredI8 => _i8.buffer.asUint8List(),
        InputEncoding.rawU8 => _u8,
        _ => _f32.buffer.asUint8List(),
      };

  Future<PreprocessOutput> run(Uint8List jpeg, PreprocessPath path) =>
      path == PreprocessPath.dart ? Future.value(_dart(jpeg)) : _native(jpeg);

  PreprocessOutput _dart(Uint8List jpeg) {
    _sw
      ..reset()
      ..start();
    final decoded = img_lib.decodeImage(jpeg)!;
    final decodeMs = _sw.elapsedMicroseconds / 1000.0;
    final resized = img_lib.copyResize(decoded, width: size, height: size, interpolation: img_lib.Interpolation.linear);
    var idx = 0;
    for (var y = 0; y < size; y++) {
      for (var x = 0; x < size; x++) {
        final p = resized.getPixel(x, y);
        final r = p.r.toInt(), g = p.g.toInt(), b = p.b.toInt();
        switch (encoding) {
          case InputEncoding.unitF32:
            _f32[idx] = r / 255.0;
            _f32[idx + 1] = g / 255.0;
            _f32[idx + 2] = b / 255.0;
          case InputEncoding.centeredI8:
            _i8[idx] = r - 128;
            _i8[idx + 1] = g - 128;
            _i8[idx + 2] = b - 128;
          case InputEncoding.rawF32:
            _f32[idx] = r.toDouble();
            _f32[idx + 1] = g.toDouble();
            _f32[idx + 2] = b.toDouble();
          case InputEncoding.rawU8:
            _u8[idx] = r;
            _u8[idx + 1] = g;
            _u8[idx + 2] = b;
        }
        idx += 3;
      }
    }
    _sw.stop();
    return PreprocessOutput(_bytes, decodeMs);
  }

  Future<PreprocessOutput> _native(Uint8List jpeg) async {
    final res = await PlatformBridge.preprocessImage(jpeg, size, encoding);
    switch (encoding) {
      case InputEncoding.centeredI8:
        _i8.setAll(0, res.tensor as Int8List);
      case InputEncoding.rawU8:
        _u8.setAll(0, res.tensor as Uint8List);
      default:
        _f32.setAll(0, res.tensor as Float32List);
    }
    return PreprocessOutput(_bytes, res.decodeMs);
  }

  /// Copy of the current tensor (for the parity test only; never inside a timed region).
  TypedData snapshot() => switch (encoding) {
        InputEncoding.centeredI8 => Int8List.fromList(_i8),
        InputEncoding.rawU8 => Uint8List.fromList(_u8),
        _ => Float32List.fromList(_f32),
      };
}
