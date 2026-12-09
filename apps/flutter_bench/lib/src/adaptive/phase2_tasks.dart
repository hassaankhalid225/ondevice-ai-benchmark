/// Inference + post-processing for the official Phase 2 models (ADR-0016, ADR-0019). Pre-processing is done by
/// [VisionPreprocessor] (Dart or native path), so [preprocess] is not used. Output buffers are allocated once.
library;

import 'dart:typed_data';

import 'package:tflite_flutter/tflite_flutter.dart';

import '../tasks/benchmark_task.dart';

/// MobileNetV3-Large ImageNet: one output [1, 1000] (float32 softmax, or uint8 for the int8 variant).
/// Digest `cls:<argmax>` (ImageNet class index 0..999, no background class).
class ImageNetClassifierTask implements BenchmarkTask {
  @override
  final String taskId;
  final bool quantizedOutput;
  static const numClasses = 1000;
  late final List<List<num>> _out = [List<num>.filled(numClasses, quantizedOutput ? 0 : 0.0)];

  ImageNetClassifierTask({required this.taskId, required this.quantizedOutput});

  @override
  Future<void> init() async {}

  @override
  Future<dynamic> preprocess(int inputIndex) => throw UnsupportedError('vision input comes from VisionPreprocessor');

  @override
  dynamic runInference(Interpreter interpreter, dynamic input) {
    interpreter.run(input, _out);
    return _out;
  }

  @override
  String postprocess(dynamic out) {
    final row = (out as List)[0] as List;
    var best = 0;
    var bestV = (row[0] as num).toDouble();
    for (var i = 1; i < row.length; i++) {
      final v = (row[i] as num).toDouble();
      if (v > bestV) {
        bestV = v;
        best = i;
      }
    }
    return 'cls:$best';
  }
}

/// Official EfficientDet-Lite0 (NMS in the graph). Outputs by index (models/manifest-phase2.yaml):
/// 0 boxes [1,25,4], 1 classes [1,25], 2 scores [1,25], 3 count [1]. Digest `det:<n>:<classes>` with the
/// detections scoring >= 0.5, classes in output order (informative now that the weights are trained).
class OfficialDetectorTask implements BenchmarkTask {
  @override
  final String taskId;
  static const maxDet = 25;
  static const threshold = 0.5;

  final _boxes = [List.generate(maxDet, (_) => List<double>.filled(4, 0.0))];
  final _classes = [List<double>.filled(maxDet, 0.0)];
  final _scores = [List<double>.filled(maxDet, 0.0)];
  final _count = [0.0];
  late final Map<int, Object> _outputs = {0: _boxes, 1: _classes, 2: _scores, 3: _count};

  OfficialDetectorTask({required this.taskId});

  @override
  Future<void> init() async {}

  @override
  Future<dynamic> preprocess(int inputIndex) => throw UnsupportedError('vision input comes from VisionPreprocessor');

  @override
  dynamic runInference(Interpreter interpreter, dynamic input) {
    interpreter.runForMultipleInputs([input as Uint8List], _outputs);
    return _outputs;
  }

  @override
  String postprocess(dynamic out) {
    final n = _count[0].round().clamp(0, maxDet);
    final cls = <int>[];
    for (var i = 0; i < n; i++) {
      if (_scores[0][i] >= threshold) cls.add(_classes[0][i].round());
    }
    return 'det:${cls.length}:${cls.join(',')}';
  }
}
