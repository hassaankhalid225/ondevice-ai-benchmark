/// Pre-processing paths for vision models in adaptive mode (harness-contract §7.2).
///
/// The Dart path is the Phase 1 algorithm (`ClassificationTask` / `DetectionTask.preprocess`)
/// minus the asset load: in Phase 2 the encoded bytes are preloaded so t0 = bytes in memory on
/// both paths. Decode and bilinear resize are the same for every model; only the last step, how an
/// RGB pixel becomes a tensor element, depends on the model's input tensor ([InputEncoding]).
/// Buffers are allocated once and reused.
library;

import 'dart:typed_data';

import 'package:image/image.dart' as img_lib;

import 'config_space.dart';
import 'platform_bridge.dart';

/// How an 8-bit RGB value v becomes one element of the model's input tensor.
/// The native path (AdaptiveChannels.kt `preprocessImage`) implements the same four rules.
enum InputEncoding {
  /// Phase 1 stand-in models, float32 input: v / 255.
  float01('float01'),

  /// Phase 1 MobileNetV3 int8 stand-in, int8 input: v - 128.
  int8Centered('int8c'),

  /// Phase 2 MobileNetV3-Large fp32 (Keras `include_preprocessing`): float32 v in 0..255; the graph rescales.
  float255('float255'),

  /// Phase 2 uint8 inputs (EfficientDet-Lite0, MobileNetV3-Large int8): the raw byte v. The tensor's
  /// quantisation maps it to the model's real input range (checked when the interpreter is built).
  uint8('uint8');

  final String wire;
  const InputEncoding(this.wire);
}

class PreprocessOutput {
  /// Bytes view of the input tensor, ready for `interpreter.run`.
  final Uint8List input;
  final double decodeMs;
  const PreprocessOutput(this.input, this.decodeMs);
}

class VisionPreprocessor {
  final int size;
  final InputEncoding encoding;

  late final Float32List _f32 = Float32List(size * size * 3);
  late final Int8List _i8 = Int8List(size * size * 3);
  late final Uint8List _u8 = Uint8List(size * size * 3);
  final Stopwatch _sw = Stopwatch();

  VisionPreprocessor({required this.size, required this.encoding});

  Uint8List get _bytes => switch (encoding) {
        InputEncoding.float01 || InputEncoding.float255 => _f32.buffer.asUint8List(),
        InputEncoding.int8Centered => _i8.buffer.asUint8List(),
        InputEncoding.uint8 => _u8,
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
    fillFromPixels(resized);
    _sw.stop();
    return PreprocessOutput(_bytes, decodeMs);
  }

  /// Writes [image] (already [size] × [size]) into the tensor buffer. Public for unit tests only.
  void fillFromPixels(img_lib.Image image) {
    var idx = 0;
    for (var y = 0; y < size; y++) {
      for (var x = 0; x < size; x++) {
        final p = image.getPixel(x, y);
        final r = p.r.toInt(), g = p.g.toInt(), b = p.b.toInt();
        switch (encoding) {
          case InputEncoding.float01:
            _f32[idx] = r / 255.0;
            _f32[idx + 1] = g / 255.0;
            _f32[idx + 2] = b / 255.0;
          case InputEncoding.float255:
            _f32[idx] = r.toDouble();
            _f32[idx + 1] = g.toDouble();
            _f32[idx + 2] = b.toDouble();
          case InputEncoding.int8Centered:
            _i8[idx] = r - 128;
            _i8[idx + 1] = g - 128;
            _i8[idx + 2] = b - 128;
          case InputEncoding.uint8:
            _u8[idx] = r;
            _u8[idx + 1] = g;
            _u8[idx + 2] = b;
        }
        idx += 3;
      }
    }
  }

  Future<PreprocessOutput> _native(Uint8List jpeg) async {
    final res = await PlatformBridge.preprocessImage(jpeg, size, encoding);
    switch (encoding) {
      case InputEncoding.float01:
      case InputEncoding.float255:
        _f32.setAll(0, res.tensor as Float32List);
      case InputEncoding.int8Centered:
        _i8.setAll(0, res.tensor as Int8List);
      case InputEncoding.uint8:
        _u8.setAll(0, res.tensor as Uint8List);
    }
    return PreprocessOutput(_bytes, res.decodeMs);
  }

  /// Copy of the current tensor (for the parity test only; never inside a timed region).
  TypedData snapshot() => switch (encoding) {
        InputEncoding.float01 || InputEncoding.float255 => Float32List.fromList(_f32),
        InputEncoding.int8Centered => Int8List.fromList(_i8),
        InputEncoding.uint8 => Uint8List.fromList(_u8),
      };
}
