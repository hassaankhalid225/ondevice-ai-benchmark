/// Pre-processing paths for vision models in adaptive mode (harness-contract §7.2).
///
/// The Dart path is the Phase 1 algorithm (`ClassificationTask` / `DetectionTask.preprocess`)
/// minus the asset load: in Phase 2 the encoded bytes are preloaded so t0 = bytes in memory on
/// both paths. Buffers are allocated once and reused.
library;

import 'dart:typed_data';

import 'package:image/image.dart' as img_lib;

import 'config_space.dart';
import 'platform_bridge.dart';

class PreprocessOutput {
  /// Bytes view of the input tensor, ready for `interpreter.run`.
  final Uint8List input;
  final double decodeMs;
  const PreprocessOutput(this.input, this.decodeMs);
}

class VisionPreprocessor {
  final int size;

  /// True only for MobileNetV3 int8 (int8 input tensor); EfficientDet takes float input at both precisions.
  final bool int8Input;

  late final Float32List _f32 = Float32List(size * size * 3);
  late final Int8List _i8 = Int8List(size * size * 3);
  final Stopwatch _sw = Stopwatch();

  VisionPreprocessor({required this.size, required this.int8Input});

  Uint8List get _bytes => int8Input ? _i8.buffer.asUint8List() : _f32.buffer.asUint8List();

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
        if (int8Input) {
          _i8[idx] = r - 128;
          _i8[idx + 1] = g - 128;
          _i8[idx + 2] = b - 128;
        } else {
          _f32[idx] = r / 255.0;
          _f32[idx + 1] = g / 255.0;
          _f32[idx + 2] = b / 255.0;
        }
        idx += 3;
      }
    }
    _sw.stop();
    return PreprocessOutput(_bytes, decodeMs);
  }

  Future<PreprocessOutput> _native(Uint8List jpeg) async {
    final res = await PlatformBridge.preprocessImage(jpeg, size, int8Input);
    if (int8Input) {
      _i8.setAll(0, res.tensor as Int8List);
    } else {
      _f32.setAll(0, res.tensor as Float32List);
    }
    return PreprocessOutput(_bytes, res.decodeMs);
  }

  /// Copy of the current tensor (for the parity test only; never inside a timed region).
  TypedData snapshot() => int8Input ? Int8List.fromList(_i8) : Float32List.fromList(_f32);
}
