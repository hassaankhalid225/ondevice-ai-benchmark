/// MAPE-K core (ADR-0012, ADR-0013): Monitor → Analyze → Plan for one inference.
/// Execute is done by the runner (it owns the interpreter). Pure Dart, unit-testable.
library;

import 'dart:math' as math;

import 'analyze.dart';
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

  /// Schema 1.2 label `thermal`, `background_load` or `unknown`; null when the controller has no attribution
  /// (single_source). Reported, never used to suppress alarms.
  final String? attribution;

  /// Schema 1.3 `uncertainty_attribution`: the set of sources (ADR-0020); null without attribution.
  final List<String>? sources;

  const DriftEvent(this.iteration, this.stage, this.statistic, this.threshold, this.attribution, [this.sources]);
}

class StepOutcome {
  final Decision? decision;
  final DriftEvent? drift;

  /// Envelope violation at this step and its attributed sources (interaction-aware analysis only).
  final EnvelopeViolation? envelope;
  final List<String>? envelopeSources;
  const StepOutcome({this.decision, this.drift, this.envelope, this.envelopeSources});
}

class DetectorParams {
  final double delta;
  final double lambda;
  final int minSamples;
  final int graceIterations;

  /// Background CPU change (percentage points) that counts as "load changed" for attribution when no
  /// [AnalyzeParams] are given (1.x default).
  final double bgCpuRisePct;

  const DetectorParams({
    required this.delta,
    required this.lambda,
    required this.graceIterations,
    this.minSamples = 30,
    this.bgCpuRisePct = 25,
  });
}

class MapeKLoop {
  final Selector selector;
  final DetectorParams detectorParams;

  /// false for `default` / `best_static` / `oracle`: monitor and analyze still run
  /// (so overhead differs only by the planner) but no plan is made.
  final bool planning;

  /// false for `single_source` (ADR-0018 item 6): it reacts to latency only, with no fingerprint check,
  /// no envelope and no attribution.
  final bool attribution;

  final Map<String, PageHinkley> _detectors = {};
  int _grace = 0;
  final StageEnvelope? _envelope;
  final Attributor? _attributor;

  /// Observed threads of the first build per configuration id (U1 surrogate for the plugin default).
  final Map<String, int> _threadsSeen = {};
  bool _threadCountExact = false;

  MapeKLoop({
    required this.selector,
    required this.detectorParams,
    this.planning = true,
    this.attribution = true,
    AnalyzeParams? analyzeParams,
  })  : _envelope = attribution ? StageEnvelope(analyzeParams ?? _defaultAnalyze(detectorParams)) : null,
        _attributor = attribution ? Attributor(analyzeParams ?? _defaultAnalyze(detectorParams)) : null {
    for (final s in detectorStages) {
      _detectors[s] = PageHinkley(
        delta: detectorParams.delta,
        lambda: detectorParams.lambda,
        minSamples: detectorParams.minSamples,
      );
    }
    _grace = detectorParams.graceIterations;
  }

  static AnalyzeParams _defaultAnalyze(DetectorParams d) => AnalyzeParams(
        windowIterations: 20,
        widthLogRatio: 0.2,
        tempChangeC: 2,
        bgCpuChangePct: d.bgCpuRisePct,
        cpuWallChangePct: 25,
      );

  AdaptiveConfig get current => selector.current;

  /// Start-up fingerprint mismatch (U1 for the whole run; ADR-0013). Ignored without attribution.
  void markFingerprintMismatch() => _attributor?.fingerprintMismatch = true;

  /// Sources the analyze step would give right now for an envelope violation (start-up events, tests).
  List<String>? sourcesNow({bool envelopeViolated = true}) => _attributor?.attribute(envelopeViolated: envelopeViolated);

  /// One loop step after inference [iteration] of the current configuration.
  StepOutcome step(
    int iteration,
    StageSample s, {
    double? pssMb,
    String? thermalStatus,
    double? bgCpuPct,
    double? batteryTempC,
    double? cpuWallRatio,
    int? threadsObserved,
    double? kbExpectedMs,
  }) {
    // Monitor
    final att = _attributor;
    if (att != null) {
      att.observe(Surrogates(
        thermalStatus: thermalStatus,
        batteryTempC: batteryTempC,
        bgCpuPct: bgCpuPct,
        cpuWallRatio: cpuWallRatio,
        threadsObserved: threadsObserved,
      ));
      if (threadsObserved != null) {
        final c = selector.current;
        if (c.delegate == 'cpu') {
          // U1 surrogate: the thread count changed for the same configuration, or it differs from the configured
          // count on a device where the count has matched a configured value before (the method is exact there).
          final seen = _threadsSeen.putIfAbsent(c.id, () => threadsObserved);
          if (c.threads > 0 && threadsObserved == c.threads && seen == c.threads) _threadCountExact = true;
          att.threadsMismatch =
              threadsObserved != seen || (_threadCountExact && c.threads > 0 && threadsObserved != c.threads);
        } else {
          att.threadsMismatch = false;
        }
      }
    }

    // Analyze: (1) fingerprint evidence is in the attributor; (2) Page-Hinkley per stage; (3) envelope
    DriftEvent? drift;
    if (_grace > 0) {
      _grace--;
    } else {
      for (final stage in detectorStages) {
        final v = s.stage(stage);
        final alarm = _detectors[stage]!.add(math.log(math.max(v, 1e-3)));
        if (alarm != null) {
          final set = att?.attribute(envelopeViolated: _envelope?.violated ?? false);
          drift = DriftEvent(iteration, stage, alarm.statistic, detectorParams.lambda,
              set == null ? null : Attributor.legacyLabel(set), set);
          break;
        }
      }
    }
    EnvelopeViolation? env;
    List<String>? envSources;
    final e = _envelope;
    if (e != null) {
      env = e.add(iteration, {for (final st in detectorStages) st: s.stage(st)},
          kbExpectedMs: kbExpectedMs, refJustSet: att?.setReference);
      if (env != null) envSources = att!.attribute(envelopeViolated: true);
    }
    if (drift != null || env != null) {
      _resetDetectors();
      if (planning) selector.onDrift();
    }

    // Plan
    selector.observe(s.endToEndMs, pssMb: pssMb);
    final decision = planning ? selector.decide() : null;
    if (decision != null) _resetDetectors();
    return StepOutcome(decision: decision, drift: drift, envelope: env, envelopeSources: envSources);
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

  /// Called after an executed switch (also for externally forced ones): new configuration, new envelope reference.
  void onSwitchExecuted() {
    _resetDetectors();
    _envelope?.reset();
  }

  void _resetDetectors() {
    for (final d in _detectors.values) {
      d.reset();
    }
    _grace = detectorParams.graceIterations;
  }
}
