/// Plan step of the MAPE-K loop (ADR-0012): prior-seeded, switch-cost-aware bandit selector.
///
/// Estimates are kept in log-latency space (latency is right-skewed and changes are
/// multiplicative). Each arm starts with the knowledge-base prior as `priorWeight`
/// pseudo-observations; all weights are discounted by `discount` per observation, so the prior
/// and old observations fade (non-stationary environment). Exploration is limited by a single
/// budget that counts both inferences spent off the incumbent and switch cost (converted to
/// inference-equivalents), so expensive switches (GPU init) consume budget honestly.
library;

import 'dart:math' as math;

import 'config_space.dart';

enum SwitchReason {
  initial,
  explore,
  exploit,
  drift,
  fingerprintMismatch,
  memoryCap,
  thermal,
  accuracyGuard,
  oracleSchedule,
}

/// Schema 1.2 `adaptation_event.reason` spelling.
String reasonToSchema(SwitchReason r) => switch (r) {
      SwitchReason.fingerprintMismatch => 'fingerprint_mismatch',
      SwitchReason.memoryCap => 'memory_cap',
      SwitchReason.accuracyGuard => 'accuracy_guard',
      SwitchReason.oracleSchedule => 'oracle_schedule',
      _ => r.name,
    };

enum SelectorAlgorithm { discountedUcb, epsilonGreedy }

class SelectorParams {
  final SelectorAlgorithm algorithm;

  /// Max share of inference-equivalents spent exploring (0..1).
  final double explorationBudget;

  /// Discount factor per observation, in (0, 1].
  final double discount;

  /// H: an exploit switch must save more than its cost over this many inferences.
  final int switchHorizon;

  /// D: minimum inferences after a switch before another is planned (hysteresis).
  final int minDwell;

  /// h: minimum relative improvement for an exploit switch (hysteresis), e.g. 0.05.
  final double minImprovement;

  /// UCB exploration constant (log-latency units).
  final double ucbC;

  /// ε for ε-greedy.
  final double epsilon;

  /// Pseudo-observations given to the knowledge-base prior.
  final double priorWeight;

  /// Switch cost assumed for a rebuild when nothing better is known (ms).
  final double defaultRebuildCostMs;

  const SelectorParams({
    required this.algorithm,
    required this.explorationBudget,
    required this.discount,
    required this.switchHorizon,
    required this.minDwell,
    required this.minImprovement,
    this.ucbC = 0.3,
    this.epsilon = 0.05,
    this.priorWeight = 3,
    this.defaultRebuildCostMs = 300,
  }) : assert(discount > 0 && discount <= 1),
       assert(explorationBudget >= 0 && explorationBudget <= 1);
}

class Decision {
  final AdaptiveConfig from;
  final AdaptiveConfig to;
  final SwitchReason reason;
  final double expectedSwitchCostMs;

  const Decision(this.from, this.to, this.reason, this.expectedSwitchCostMs);

  @override
  String toString() => 'Decision($from -> $to, ${reason.name})';
}

class _Arm {
  final AdaptiveConfig config;
  double sum = 0; // weighted sum of log latency
  double w = 0; // weight (prior pseudo-count + discounted observations)
  String? infeasibleReason;
  double? priorLogMs; // log of the knowledge-base prior, if any
  int n = 0; // own observations (undiscounted)
  double ownSum = 0; // sum of own log latencies

  _Arm(this.config);

  double? get mean => w > 1e-9 ? sum / w : null;
  bool get feasible => infeasibleReason == null;
}

class Selector {
  final SelectorParams params;
  final math.Random _rng;
  final double? memoryCapMib;
  final Map<String, _Arm> _arms = {};
  final Map<String, double> _switchCostMs = {};

  AdaptiveConfig _current;
  int _iterations = 0;
  int _sinceSwitch = 0;
  double _exploreSpent = 0; // inference-equivalents
  SwitchReason _lastReason = SwitchReason.initial;

  Selector({
    required List<AdaptiveConfig> arms,
    required AdaptiveConfig initial,
    required this.params,
    Map<String, double> priorMs = const {},
    Map<String, double> switchCostPriorMs = const {},
    this.memoryCapMib,
    math.Random? rng,
  })  : _rng = rng ?? math.Random(0),
        _current = initial {
    for (final c in arms) {
      final arm = _Arm(c);
      final p = priorMs[c.id];
      if (p != null && p > 0) {
        arm.priorLogMs = math.log(p);
        arm.sum = params.priorWeight * arm.priorLogMs!;
        arm.w = params.priorWeight;
      }
      _arms[c.id] = arm;
    }
    _arms.putIfAbsent(initial.id, () => _Arm(initial));
    _switchCostMs.addAll(switchCostPriorMs);
    // The first plan also waits min_dwell observations, so the prior level correction has data
    // (dev test 2026-12-02: a plan after one observation left GPU after a single inference).
    // Forced moves (infeasible current config) are not delayed.
    _sinceSwitch = 0;
  }

  AdaptiveConfig get current => _current;
  int get iterations => _iterations;
  double get explorationSpent => _exploreSpent;
  SwitchReason get lastReason => _lastReason;
  Iterable<AdaptiveConfig> get feasibleArms => _arms.values.where((a) => a.feasible).map((a) => a.config);

  /// Expected end-to-end latency (ms) of [c] under the current estimates, or null if unknown.
  double? expectedMs(AdaptiveConfig c) {
    final m = _arms[c.id]?.mean;
    return m == null ? null : math.exp(m);
  }

  void markInfeasible(AdaptiveConfig c, String reason) {
    (_arms[c.id] ??= _Arm(c)).infeasibleReason = reason;
  }

  /// Records the measured cost of a switch to [to] (interpreter rebuild, delegate init).
  void recordSwitchCost(AdaptiveConfig to, double ms) => _switchCostMs[to.id] = ms;

  double switchCostMs(AdaptiveConfig from, AdaptiveConfig to) {
    if (from == to || !to.needsRebuildFrom(from)) return 0;
    return _switchCostMs[to.id] ?? params.defaultRebuildCostMs;
  }

  /// Monitor feeds one completed inference of the current configuration.
  void observe(double endToEndMs, {double? pssMb}) {
    if (endToEndMs <= 0 || endToEndMs.isNaN) return;
    _iterations++;
    _sinceSwitch++;
    for (final a in _arms.values) {
      a.sum *= params.discount;
      a.w *= params.discount;
    }
    final arm = _arms[_current.id]!;
    arm.sum += math.log(endToEndMs);
    arm.w += 1;
    arm.n += 1;
    arm.ownSum += math.log(endToEndMs);
    if (arm.n == params.minDwell && arm.priorLogMs != null) _correctPriorLevel();
    if (_lastReason == SwitchReason.explore) _exploreSpent += 1;
    final cap = memoryCapMib;
    if (cap != null && pssMb != null && pssMb > cap) {
      arm.infeasibleReason = 'memory_cap';
    }
  }

  /// Log-ratio (measured / prior) averaged over arms with at least `minDwell` own observations;
  /// 0 until one such arm exists. Exposed for tests and logs.
  double get priorLevelShift => _priorShift;
  double _priorShift = 0;

  /// Prior level correction (dev test 2026-12-02, ADR-0017): Phase 1 priors were measured without the
  /// adaptive loop's overhead, so every measured arm came out slower than its prior and each untried arm
  /// looked better, which made the loop walk through all arms. Shift the priors of untried arms by the
  /// mean measured/prior log-ratio of the tried arms. Relative order of the priors is kept.
  void _correctPriorLevel() {
    final tried = _arms.values.where((a) => a.priorLogMs != null && a.n >= params.minDwell).toList();
    if (tried.isEmpty) return;
    final shift = tried.fold<double>(0, (s, a) => s + (a.ownSum / a.n - a.priorLogMs!)) / tried.length;
    final delta = shift - _priorShift;
    _priorShift = shift;
    for (final a in _arms.values) {
      if (a.n == 0 && a.priorLogMs != null) a.sum += a.w * delta; // moves the mean by delta, keeps the weight
    }
  }

  /// Analyze reported drift: forget most of what we believed and allow an immediate re-plan.
  void onDrift({double keep = 0.1}) {
    for (final a in _arms.values) {
      a.sum *= keep;
      a.w *= keep;
    }
    _sinceSwitch = params.minDwell;
    _lastReason = SwitchReason.drift;
  }

  /// Plan: returns a switch decision or null (stay). Call after [observe].
  Decision? decide() {
    final cur = _arms[_current.id]!;
    final feasible = _arms.values.where((a) => a.feasible).toList();
    if (feasible.isEmpty) return null;

    // Forced move: current configuration became infeasible.
    if (!cur.feasible) {
      final target = _bestByMean(feasible) ?? feasible.first;
      final reason = cur.infeasibleReason == 'memory_cap' ? SwitchReason.memoryCap : SwitchReason.accuracyGuard;
      return _commit(target.config, reason);
    }
    if (_sinceSwitch < params.minDwell) return null;

    final best = _bestByMean(feasible);
    final curMean = cur.mean;

    // Exploration candidate.
    _Arm? explore;
    switch (params.algorithm) {
      case SelectorAlgorithm.discountedUcb:
        final total = feasible.fold<double>(0, (s, a) => s + a.w);
        double score(_Arm a) {
          final m = a.mean;
          if (m == null) return double.negativeInfinity;
          return m - params.ucbC * math.sqrt(math.log(math.max(total, math.e)) / a.w);
        }
        final byScore = feasible.reduce((a, b) => score(a) <= score(b) ? a : b);
        if (byScore != best) explore = byScore;
      case SelectorAlgorithm.epsilonGreedy:
        if (_rng.nextDouble() < params.epsilon) {
          final others = feasible.where((a) => a != cur).toList();
          if (others.isNotEmpty) explore = others[_rng.nextInt(others.length)];
        }
    }

    if (explore != null && explore != cur && curMean != null) {
      final costIter = switchCostMs(_current, explore.config) / math.exp(curMean);
      final projected = _exploreSpent + params.minDwell + costIter;
      if (projected <= params.explorationBudget * math.max(_iterations + params.minDwell, 1)) {
        _exploreSpent += costIter;
        return _commit(explore.config, SwitchReason.explore);
      }
    }

    // Exploit: move to the best known arm if the saving pays for the switch (hysteresis).
    if (best != null && best != cur && curMean != null && best.mean != null) {
      final curMs = math.exp(curMean);
      final bestMs = math.exp(best.mean!);
      final saving = curMs - bestMs;
      if (saving / curMs >= params.minImprovement &&
          saving * params.switchHorizon > switchCostMs(_current, best.config)) {
        return _commit(best.config, SwitchReason.exploit);
      }
    }
    if (_lastReason == SwitchReason.explore && best == cur) _lastReason = SwitchReason.exploit;
    return null;
  }

  /// Executes an externally decided move (drift re-plan, oracle schedule, thermal).
  Decision force(AdaptiveConfig to, SwitchReason reason) => _commit(to, reason);

  _Arm? _bestByMean(List<_Arm> arms) {
    _Arm? best;
    for (final a in arms) {
      final m = a.mean;
      if (m == null) continue;
      if (best == null || m < best.mean!) best = a;
    }
    return best;
  }

  Decision _commit(AdaptiveConfig to, SwitchReason reason) {
    final d = Decision(_current, to, reason, switchCostMs(_current, to));
    _arms.putIfAbsent(to.id, () => _Arm(to));
    _current = to;
    _sinceSwitch = 0;
    _lastReason = reason;
    return d;
  }
}
