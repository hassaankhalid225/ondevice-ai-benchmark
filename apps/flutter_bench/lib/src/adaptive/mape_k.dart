/// MAPE-K core (ADR-0012, ADR-0013): Monitor → Analyze → Plan for one inference.
/// Execute is done by the runner (it owns the interpreter). Pure Dart, unit-testable.
library;

import 'dart:math' as math;

import 'config_space.dart';
import 'page_hinkley.dart';
import 'selector.dart';

/// Stage names as used in `drift_detected_at.stage` (schema 1.2).
const List<String> detectorStages = ['preprocess', 'ffi_marshal', 'kernel', 'postprocess', 'end_to_end'];

class StageSample {
  final double preprocessMs;
  final double inferenceMs;
  final double inferenceNativeMs;
  final double postprocessMs;
  final double endToEndMs;

  const StageSample({
    required this.preprocessMs,
    required this.inferenceMs,
    required this.inferenceNativeMs,
    required this.postprocessMs,
    required this.endToEndMs,
  });

  /// Tensor copying + wrapper code (ADR-0006). Can be slightly negative (timer differences).
  double get ffiMarshalMs => inferenceMs - inferenceNativeMs;

  double stage(String name) => switch (name) {
        'preprocess' => preprocessMs,
        'ffi_marshal' => ffiMarshalMs,
        'kernel' => inferenceNativeMs,
        'postprocess' => postprocessMs,
        'end_to_end' => endToEndMs,
        _ => throw ArgumentError(name),
      };
}

class DriftEvent {
  final int iteration;
  final String stage;
  final double statistic;
  final double threshold;

  /// `thermal`, `background_load` or `unknown` (reported, never used to suppress alarms).
  final String attribution;

  const DriftEvent(this.iteration, this.stage, this.statistic, this.threshold, this.attribution);
}

class StepOutcome {
  final Decision? decision;
  final DriftEvent? drift;
  const StepOutcome({this.decision, this.drift});
}

class DetectorParams {
  final double delta;
  final double lambda;
  final int minSamples;
  final int graceIterations;

  /// Background CPU rise (percentage points) that counts as "load changed" for attribution.
  final double bgCpuRisePct;

  const DetectorParams({
    required this.delta,
    required this.lambda,
    required this.graceIterations,
    this.minSamples = 30,
    this.bgCpuRisePct = 25,
  });
}

const Map<String, int> _thermalRank = {
  'none': 0, 'light': 1, 'moderate': 2, 'severe': 3, 'critical': 4, 'emergency': 5, 'shutdown': 6,
};

class MapeKLoop {
  final Selector selector;
  final DetectorParams detectorParams;

  /// false for `default` / `best_static` / `oracle`: monitor and analyze still run
  /// (so overhead differs only by the planner) but no plan is made.
  final bool planning;

  final Map<String, PageHinkley> _detectors = {};
  int _grace = 0;
  int? _thermalAtReset;
  double? _bgCpuAtReset;
  int? _lastThermal;
  double? _lastBgCpu;

  MapeKLoop({required this.selector, required this.detectorParams, this.planning = true}) {
    for (final s in detectorStages) {
      _detectors[s] = PageHinkley(
        delta: detectorParams.delta,
        lambda: detectorParams.lambda,
        minSamples: detectorParams.minSamples,
      );
    }
    _grace = detectorParams.graceIterations;
  }

  AdaptiveConfig get current => selector.current;

  /// One loop step after inference [iteration] of the current configuration.
  StepOutcome step(int iteration, StageSample s, {double? pssMb, String? thermalStatus, double? bgCpuPct}) {
    // Monitor
    if (thermalStatus != null) _lastThermal = _thermalRank[thermalStatus];
    if (bgCpuPct != null) _lastBgCpu = bgCpuPct;
    _thermalAtReset ??= _lastThermal;
    _bgCpuAtReset ??= _lastBgCpu;

    // Analyze
    DriftEvent? drift;
    if (_grace > 0) {
      _grace--;
    } else {
      for (final stage in detectorStages) {
        final v = s.stage(stage);
        final alarm = _detectors[stage]!.add(math.log(math.max(v, 1e-3)));
        if (alarm != null) {
          drift = DriftEvent(iteration, stage, alarm.statistic, detectorParams.lambda, _attribute());
          break;
        }
      }
    }
    if (drift != null) {
      _resetDetectors();
      if (planning) selector.onDrift();
    }

    // Plan
    selector.observe(s.endToEndMs, pssMb: pssMb);
    final decision = planning ? selector.decide() : null;
    if (decision != null) _resetDetectors();
    return StepOutcome(decision: decision, drift: drift);
  }

  /// Start-up analysis: compare the runtime fingerprint with the knowledge base (ADR-0013).
  /// The library hash, when both sides have one, is the stronger check: two builds can share a version string.
  static bool fingerprintMismatch({
    required String? expectedLitertVersion,
    required String? observedLitertVersion,
    String? expectedLibSha256,
    String? observedLibSha256,
  }) =>
      (expectedLitertVersion != null && observedLitertVersion != null && expectedLitertVersion != observedLitertVersion) ||
      (expectedLibSha256 != null && observedLibSha256 != null && expectedLibSha256 != observedLibSha256);

  /// Called after an executed switch (also for externally forced ones).
  void onSwitchExecuted() => _resetDetectors();

  String _attribute() {
    final t0 = _thermalAtReset, t1 = _lastThermal;
    if (t0 != null && t1 != null && t1 > t0) return 'thermal';
    final b0 = _bgCpuAtReset, b1 = _lastBgCpu;
    if (b0 != null && b1 != null && b1 - b0 >= detectorParams.bgCpuRisePct) return 'background_load';
    return 'unknown';
  }

  void _resetDetectors() {
    for (final d in _detectors.values) {
      d.reset();
    }
    _grace = detectorParams.graceIterations;
    _thermalAtReset = _lastThermal;
    _bgCpuAtReset = _lastBgCpu;
  }
}
