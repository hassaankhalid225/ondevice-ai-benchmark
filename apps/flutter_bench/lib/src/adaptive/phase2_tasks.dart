/// Inference and output digest for the Phase 2 official models (ADR-0016, ADR-0019; models/manifest-phase2.yaml).
/// Pre-processing is done by [VisionPreprocessor]; [preprocess] is never called in adaptive mode.
library;

import 'package:tflite_flutter/tflite_flutter.dart';

import '../tasks/benchmark_task.dart';

/// MobileNetV3-Large with the ImageNet weights: one output [1, 1000] (softmax, no background class);
/// float32 for fp32, uint8 for the full-integer int8 variant. Digest `cls:<top-1 index>` as in Phase 1.
class ImageNetClassifierTask implements BenchmarkTask {
  static const int numClasses = 1000;
  final bool uint8Output;
  late final List<List<num>> _out;

  ImageNetClassifierTask({required this.uint8Output});

  @override
  String get taskId => 'mobilenetv3_large_imagenet';

  @override
  Future<void> init() async {
    _out = [uint8Output ? List<num>.filled(numClasses, 0) : List<num>.filled(numClasses, 0.0)];
  }

  @override
  Future<dynamic> preprocess(int inputIndex) => throw UnsupportedError('adaptive mode uses VisionPreprocessor');

  @override
  dynamic runInference(Interpreter interpreter, dynamic preprocessedInput) {
    interpreter.run(preprocessedInput, _out);
    return _out;
  }

  @override
  String postprocess(dynamic inferenceOutput) => 'cls:${argmax((inferenceOutput as List)[0] as List)}';

  static int argmax(List values) {
    var best = 0;
    var bestVal = double.negativeInfinity;
    for (var i = 0; i < values.length; i++) {
      final v = (values[i] as num).toDouble();
      if (v > bestVal) {
        bestVal = v;
        best = i;
      }
    }
    return best;
  }
}

/// EfficientDet-Lite0 (COCO, int8, NMS in the graph). Outputs are read by index (tensor names are
/// `StatefulPartitionedCall:N`): 0 boxes [1,25,4], 1 class ids [1,25], 2 scores [1,25], 3 count [1];
/// all float32. Checked on the official file (SHA-256 2e04c53b…) with LiteRT on 2026-12-10.
/// Digest `det:<detections with score >= 0.5>:<class id of the top-scoring detection>`.
class CocoDetectorTask implements BenchmarkTask {
  static const int maxDetections = 25;
  static const double scoreThreshold = 0.5;

  final List<List<List<double>>> _boxes = [List.generate(maxDetections, (_) => List<double>.filled(4, 0.0))];
  final List<List<double>> _classes = [List<double>.filled(maxDetections, 0.0)];
  final List<List<double>> _scores = [List<double>.filled(maxDetections, 0.0)];
  final List<double> _count = [0.0];
  late final Map<int, Object> _outputs = {0: _boxes, 1: _classes, 2: _scores, 3: _count};

  @override
  String get taskId => 'efficientdet_lite0_coco';

  @override
  Future<void> init() async {}

  @override
  Future<dynamic> preprocess(int inputIndex) => throw UnsupportedError('adaptive mode uses VisionPreprocessor');

  @override
  dynamic runInference(Interpreter interpreter, dynamic preprocessedInput) {
    interpreter.runForMultipleInputs([preprocessedInput], _outputs);
    return this;
  }

  @override
  String postprocess(dynamic inferenceOutput) =>
      digest(_scores[0], _classes[0], _count[0].round().clamp(0, maxDetections));

  static String digest(List<double> scores, List<double> classes, int count) {
    var n = 0;
    var top = -1;
    var topScore = double.negativeInfinity;
    for (var i = 0; i < count; i++) {
      final s = scores[i];
      if (s >= scoreThreshold) n++;
      if (s > topScore) {
        topScore = s;
        top = classes[i].round();
      }
    }
    return 'det:$n:$top';
  }
}
