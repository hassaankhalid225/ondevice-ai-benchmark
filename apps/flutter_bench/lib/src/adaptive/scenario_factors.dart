/// Uncertainty factors of a run (P2-RQ1 factorial design, ADR-0018 item 3; protocol-adaptive.yaml 2.0.0
/// `factors` and `cells`).
///
/// A cell is the set of active factors, named by the factor names in the fixed order drift, heat, load
/// joined with "+" ("steady" = none). The 1.0.0 scenario names are still accepted and mapped to a
/// single factor, so 1.0.0-dev launches keep working.
library;

class ScenarioFactors {
  /// U1 dependency drift (thread default changed behind the app).
  final bool drift;

  /// U3 thermal stress (device pre-heated before the run).
  final bool heat;

  /// U3 background CPU load (stressor in the `:stress` process).
  final bool load;

  const ScenarioFactors({this.drift = false, this.heat = false, this.load = false});

  static const order = ['drift', 'heat', 'load'];
  static final _cell = RegExp(r'^(steady|drift(\+heat)?(\+load)?|heat(\+load)?|load)$');

  /// Parses a cell name (`steady`, `drift`, `heat+load`, ...) or a 1.0.0 scenario name.
  /// Throws [ArgumentError] for anything else (including factors out of order, e.g. `load+drift`).
  factory ScenarioFactors.parse(String scenario) {
    switch (scenario) {
      case 'steady':
      case 'calibration':
        return const ScenarioFactors();
      case 'drift_injected':
        return const ScenarioFactors(drift: true);
      case 'thermal':
        return const ScenarioFactors(heat: true);
      case 'background_load':
        return const ScenarioFactors(load: true);
    }
    if (!_cell.hasMatch(scenario)) {
      throw ArgumentError.value(scenario, 'scenario', 'not a factor cell (protocol-adaptive.yaml cells)');
    }
    final parts = scenario.split('+').toSet();
    return ScenarioFactors(drift: parts.contains('drift'), heat: parts.contains('heat'), load: parts.contains('load'));
  }

  /// True when [scenario] is a 2.0.0 cell name (not a 1.0.0 scenario name).
  static bool isCellName(String scenario) => _cell.hasMatch(scenario);

  bool get none => !drift && !heat && !load;

  int get count => (drift ? 1 : 0) + (heat ? 1 : 0) + (load ? 1 : 0);

  /// Canonical cell name: `steady` or the active factors in [order] joined with "+".
  String get cellName {
    final on = [if (drift) 'drift', if (heat) 'heat', if (load) 'load'];
    return on.isEmpty ? 'steady' : on.join('+');
  }

  /// `scenario_factors` field of a schema 1.3 record.
  Map<String, bool> toJson() => {'drift': drift, 'heat': heat, 'load': load};

  @override
  bool operator ==(Object other) =>
      other is ScenarioFactors && other.drift == drift && other.heat == heat && other.load == load;

  @override
  int get hashCode => Object.hash(drift, heat, load);

  @override
  String toString() => cellName;
}

/// Thread count after a `thread_default` drift injection: the protocol's `threads_after` if set,
/// otherwise the 1.0.0 rule (1 → 4, anything else → 1). `configured == -1` means plugin default (1).
int driftThreadsAfter(int configured, {int? threadsAfter}) {
  final c = configured == -1 ? 1 : configured;
  if (threadsAfter != null && threadsAfter != c) return threadsAfter;
  return c == 1 ? 4 : 1;
}

/// Stressor thread count (ADR-0022). [spec] is the protocol value: a fixed number, `half_present_cores`
/// (load: max(1, cores ~/ 2)) or `all_present_cores` (heat preheat: every core). [presentCores] is the count from
/// `/sys/devices/system/cpu/present`, which does not change when cores are hot-unplugged.
int resolveStressThreads(Object? spec, {required int presentCores, required int fallback}) {
  if (spec is num) return spec.toInt();
  final cores = presentCores < 1 ? 1 : presentCores;
  return switch (spec) {
    null => fallback,
    'half_present_cores' => cores ~/ 2 < 1 ? 1 : cores ~/ 2,
    'all_present_cores' => cores,
    _ => throw ArgumentError('unknown stress thread rule: $spec'),
  };
}
