/// Analyze step of the interaction-aware loop for P2-RQ2 (ADR-0018 item 5, ADR-0020):
/// fingerprint → per-stage uncertainty envelope → set-valued attribution to uncertainty sources.
///
/// * **Envelope** (a "model error bound" in the sense of Cámara et al., TAAS 2026, §2.2 / Table 3): after every
///   reset (start, executed switch) the first window of W samples sets a per-stage reference; each later window
///   whose median leaves `reference ± width` (log ratio) is a violation. One violation is reported per episode:
///   the envelope re-arms after a window back inside. When the reference is set, the end-to-end reference is
///   also checked against the knowledge-base expectation for the configuration (`kb_check`).
/// * **Attribution**: each source is attributed from an observable surrogate (TAAS §2.5), not from latency:
///   U1 dependency drift from the runtime fingerprint; U3 thermal from thermal status (API ≥ 29) or battery
///   temperature (API < 29); U3 load from other-process CPU where `/proc/stat` is readable, else from the change
///   of the app's own CPU/wall ratio at an unchanged thread count. With no surrogate evidence the deviation is
///   attributed to U4 (knowledge-model error) when the envelope is violated, else to U5 (monitoring noise).
///   The result is a set, so a combination (e.g. U1 + U3_load) is one answer.
/// Pure Dart, unit-tested with synthetic traces only.
library;

import 'dart:math' as math;

import 'adaptive_params.dart' show thermalStatusOrder;

/// Stages checked by the envelope (protocol `drift_detection.stages`).
const List<String> envelopeStages = ['preprocess', 'ffi_marshal', 'kernel', 'postprocess', 'end_to_end'];

/// Labels of protocol `analyze.attribution_labels` / schema 1.3 `uncertainty_attribution`.
const List<String> attributionLabels = ['U1', 'U3_thermal', 'U3_load', 'U4', 'U5'];

class AnalyzeParams {
  /// W: samples per envelope window (protocol `analyze.envelope.window_iterations`).
  final int windowIterations;

  /// Envelope half-width as |log(window median / reference)| (protocol `analyze.envelope.width_log_ratio`).
  final double widthLogRatio;

  /// Added to every stage time before the log, so near-zero stages (FFI marshal) do not explode (timer resolution).
  final double noiseFloorMs;

  /// Thermal surrogate: battery temperature change (°C, either direction) since the reference.
  final double tempChangeC;

  /// Thermal surrogate, absolute: the heat target (`factors.heat`): status at or above it (API ≥ 29) or battery
  /// temperature at or above it (API < 29).
  final String heatTargetStatus;
  final double? heatTargetBatteryC;

  /// Load surrogate: other-process CPU change (percentage points, either direction) since the reference.
  final double bgCpuChangePct;

  /// Load surrogate where other-process CPU is unreadable: relative change (%) of the app's own CPU/wall ratio
  /// since the reference, evaluated only at an unchanged observed thread count.
  final double cpuWallChangePct;

  const AnalyzeParams({
    required this.windowIterations,
    required this.widthLogRatio,
    required this.tempChangeC,
    required this.bgCpuChangePct,
    required this.cpuWallChangePct,
    this.noiseFloorMs = 0.1,
    this.heatTargetStatus = 'moderate',
    this.heatTargetBatteryC,
  });
}

class EnvelopeViolation {
  final int iteration;
  final String stage;
  final double residualLogRatio;
  final double widthLogRatio;

  /// True when the reference itself disagreed with the knowledge base (checked once per reference).
  final bool kbCheck;

  const EnvelopeViolation(this.iteration, this.stage, this.residualLogRatio, this.widthLogRatio, {this.kbCheck = false});

  /// Schema 1.3 `envelope_violation` (the kb flag is not a schema field; it is visible as the attribution U4).
  Map<String, dynamic> toJson() => {'stage': stage, 'residual_log_ratio': residualLogRatio, 'width_log_ratio': widthLogRatio};
}

/// Per-stage envelope on windowed medians of log stage time.
class StageEnvelope {
  final AnalyzeParams params;
  final Map<String, List<double>> _buf = {for (final s in envelopeStages) s: <double>[]};
  Map<String, double>? _ref;
  bool _inViolation = false;

  StageEnvelope(this.params);

  Map<String, double>? get reference => _ref;
  bool get violated => _inViolation;

  void reset() {
    for (final b in _buf.values) {
      b.clear();
    }
    _ref = null;
    _inViolation = false;
  }

  /// Adds one sample (`stage → ms`). Returns a violation at most once per episode, or the kb check at the
  /// moment the reference is set; [refJustSet] is called when a new reference has been set.
  EnvelopeViolation? add(int iteration, Map<String, double> stageMs, {double? kbExpectedMs, void Function()? refJustSet}) {
    for (final s in envelopeStages) {
      _buf[s]!.add(math.log(math.max(stageMs[s] ?? 0, 0) + params.noiseFloorMs));
    }
    if (_buf[envelopeStages.first]!.length < params.windowIterations) return null;
    final med = {for (final s in envelopeStages) s: _median(_buf[s]!)};
    for (final b in _buf.values) {
      b.clear();
    }
    final w = params.widthLogRatio;
    if (_ref == null) {
      _ref = med;
      refJustSet?.call();
      if (kbExpectedMs != null && kbExpectedMs > 0) {
        final r = med['end_to_end']! - math.log(kbExpectedMs + params.noiseFloorMs);
        if (r.abs() > w) {
          _inViolation = true;
          return EnvelopeViolation(iteration, 'end_to_end', r, w, kbCheck: true);
        }
      }
      return null;
    }
    String? worst;
    var worstR = 0.0;
    for (final s in envelopeStages) {
      final r = med[s]! - _ref![s]!;
      if (r.abs() > w && (worst == null || r.abs() > worstR.abs())) {
        worst = s;
        worstR = r;
      }
    }
    if (worst == null) {
      _inViolation = false;
      return null;
    }
    if (_inViolation) return null; // same episode
    _inViolation = true;
    return EnvelopeViolation(iteration, worst, worstR, w);
  }

  static double _median(List<double> xs) {
    final s = [...xs]..sort();
    final m = s.length ~/ 2;
    return s.length.isOdd ? s[m] : (s[m - 1] + s[m]) / 2;
  }
}

/// Latest surrogate observations (null = not observable on this device or not sampled yet).
class Surrogates {
  final String? thermalStatus;
  final double? batteryTempC;
  final double? bgCpuPct;
  final double? cpuWallRatio;
  final int? threadsObserved;
  const Surrogates({this.thermalStatus, this.batteryTempC, this.bgCpuPct, this.cpuWallRatio, this.threadsObserved});
}

/// Set-valued attribution from surrogate evidence (pure).
class Attributor {
  final AnalyzeParams params;

  /// U1 evidence that holds for the whole run (start-up fingerprint mismatch).
  bool fingerprintMismatch = false;

  /// U1 evidence of the current build: observed threads differ from the configured ones, or, for the plugin
  /// default, from what an earlier build of the same configuration showed.
  bool threadsMismatch = false;

  Surrogates? _ref;
  Surrogates _now = const Surrogates();

  Attributor(this.params);

  void observe(Surrogates s) {
    _now = Surrogates(
      thermalStatus: s.thermalStatus ?? _now.thermalStatus,
      batteryTempC: s.batteryTempC ?? _now.batteryTempC,
      bgCpuPct: s.bgCpuPct ?? _now.bgCpuPct,
      cpuWallRatio: s.cpuWallRatio ?? _now.cpuWallRatio,
      threadsObserved: s.threadsObserved ?? _now.threadsObserved,
    );
    _ref ??= _now;
  }

  /// The current observations become the reference for the relative (change) rules.
  void setReference() => _ref = _now;

  bool get thermalEvidence {
    final s = _now, r = _ref;
    final rank = thermalStatusOrder.indexOf(s.thermalStatus ?? 'none');
    if (rank >= thermalStatusOrder.indexOf(params.heatTargetStatus) && rank > 0) return true;
    if (r != null && (r.thermalStatus ?? 'none') != (s.thermalStatus ?? 'none') && rank >= 0) return true;
    final t = s.batteryTempC;
    if (t != null && params.heatTargetBatteryC != null && t >= params.heatTargetBatteryC!) return true;
    final t0 = r?.batteryTempC;
    return t != null && t0 != null && (t - t0).abs() >= params.tempChangeC;
  }

  bool get loadEvidence {
    final s = _now, r = _ref;
    if (r == null) return false;
    if (s.bgCpuPct != null && r.bgCpuPct != null) return (s.bgCpuPct! - r.bgCpuPct!).abs() >= params.bgCpuChangePct;
    final c = s.cpuWallRatio, c0 = r.cpuWallRatio;
    if (c == null || c0 == null || c0 <= 0) return false;
    if (s.threadsObserved != r.threadsObserved) return false; // a thread change moves the ratio by itself (U1)
    return ((c - c0) / c0).abs() * 100 >= params.cpuWallChangePct;
  }

  bool get u1Evidence => fingerprintMismatch || threadsMismatch;

  /// Sources (labels in [attributionLabels] order) for a deviation; [envelopeViolated] picks U4 over U5.
  List<String> attribute({required bool envelopeViolated}) {
    final out = <String>[
      if (u1Evidence) 'U1',
      if (thermalEvidence) 'U3_thermal',
      if (loadEvidence) 'U3_load',
    ];
    if (out.isEmpty) out.add(envelopeViolated ? 'U4' : 'U5');
    return out;
  }

  /// Schema 1.2 `drift_detected_at.attribution` (single label, kept for 1.2 analyses).
  static String legacyLabel(List<String> set) => set.contains('U3_thermal')
      ? 'thermal'
      : set.contains('U3_load')
          ? 'background_load'
          : 'unknown';
}
