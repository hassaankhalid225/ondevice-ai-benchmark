import 'dart:math' as math;

import 'package:flutter_bench/src/adaptive/config_space.dart';
import 'package:flutter_bench/src/adaptive/selector.dart';
import 'package:flutter_test/flutter_test.dart';

import 'synthetic_traces.dart';

// All latencies below are SYNTHETIC test values (see synthetic_traces.dart).
final a = AdaptiveConfig.parse('cpu4_fp32_dart');
final b = AdaptiveConfig.parse('cpu4_fp32_native'); // path-only switch: no rebuild
final g = AdaptiveConfig.parse('gpu_fp32_native'); // rebuild

SelectorParams params({
  SelectorAlgorithm algo = SelectorAlgorithm.discountedUcb,
  double budget = 0.1,
  int dwell = 20,
  double h = 0.05,
  int horizon = 200,
}) =>
    SelectorParams(
      algorithm: algo,
      explorationBudget: budget,
      discount: 0.995,
      switchHorizon: horizon,
      minDwell: dwell,
      minImprovement: h,
    );

/// Simulates the closed loop: true medians per config (optionally changing at [changeAt]).
({List<String> visited, int switches, AdaptiveConfig last}) simulate(
  Selector s,
  int n,
  Map<String, double> medians, {
  int? changeAt,
  Map<String, double>? after,
  void Function(Decision d)? onDecision,
}) {
  final noise = lognormalTrace(n, 1.0, seed: 7);
  final visited = <String>[];
  var switches = 0;
  for (var i = 0; i < n; i++) {
    final m = (changeAt != null && i >= changeAt ? after! : medians)[s.current.id]!;
    s.observe(m * noise[i]);
    visited.add(s.current.id);
    final d = s.decide();
    if (d != null) {
      switches++;
      onDecision?.call(d);
    }
  }
  return (visited: visited, switches: switches, last: s.current);
}

void main() {
  test('prior level correction stops the walk through every arm when all priors are optimistic', () {
    // SYNTHETIC: every arm is truly 1.5x its prior; prior order a < b < g is correct.
    final priors = {a.id: 100.0, b.id: 110.0, g.id: 120.0};
    final truth = {for (final e in priors.entries) e.key: e.value * 1.5};
    final s = Selector(arms: [a, b, g], initial: a, params: params(budget: 0), priorMs: priors);
    final r = simulate(s, 300, truth);
    expect(r.switches, 0);
    expect(s.priorLevelShift, closeTo(math.log(1.5), 0.05));
  });

  test('without a level shift a truly better arm is still taken', () {
    // SYNTHETIC: a is measured 1.5x its prior, b is truly much faster than a.
    final s = Selector(arms: [a, b], initial: a, params: params(budget: 0), priorMs: {a.id: 100.0, b.id: 60.0});
    final r = simulate(s, 300, {a.id: 150.0, b.id: 80.0});
    expect(r.last, b);
  });

  test('config ids round-trip and match the protocol pattern', () {
    for (final c in [...enumerateConfigSpace(vision: true), AdaptiveConfig.pluginDefault]) {
      expect(configIdPattern.hasMatch(c.id), isTrue, reason: c.id);
      expect(AdaptiveConfig.parse(c.id), c);
    }
    expect(enumerateConfigSpace(vision: true).length, 3 * 2 * 2 + 2 * 2 * 2); // cpu 1/2/4 + gpu + nnapi
    expect(enumerateConfigSpace(vision: false).every((c) => c.preprocessPath == PreprocessPath.dart), isTrue);
    expect(AdaptiveConfig.pluginDefault.id, 'cpudef_fp32_dart');
    expect(b.needsRebuildFrom(a), isFalse);
    expect(g.needsRebuildFrom(a), isTrue);
    expect(() => AdaptiveConfig.parse('cpu3_fp32_dart'), throwsFormatException);
  });

  test('exploits a clearly better arm known from the prior', () {
    final s = Selector(arms: [a, b], initial: a, params: params(), priorMs: {'cpu4_fp32_dart': 200, 'cpu4_fp32_native': 100});
    final r = simulate(s, 300, {'cpu4_fp32_dart': 200, 'cpu4_fp32_native': 100});
    expect(r.last, b);
    expect(r.visited.where((v) => v == 'cpu4_fp32_native').length, greaterThan(250));
  });

  test('a wrong prior is corrected by observations', () {
    final s = Selector(arms: [a, b], initial: b, params: params(budget: 0.15),
        priorMs: {'cpu4_fp32_dart': 300, 'cpu4_fp32_native': 100});
    final r = simulate(s, 2000, {'cpu4_fp32_dart': 100, 'cpu4_fp32_native': 200});
    expect(r.last, a);
  });

  test('hysteresis: no thrashing between near-equal arms', () {
    final s = Selector(arms: [a, b], initial: a, params: params(budget: 0.05), priorMs: {'cpu4_fp32_dart': 100, 'cpu4_fp32_native': 101});
    final r = simulate(s, 2000, {'cpu4_fp32_dart': 100, 'cpu4_fp32_native': 101});
    expect(r.switches, lessThan(15));
  });

  test('exploration stays within budget (inference-equivalents incl. switch cost)', () {
    final s = Selector(arms: [a, b, g], initial: a, params: params(budget: 0.1),
        switchCostPriorMs: {'gpu_fp32_native': 2000});
    simulate(s, 3000, {'cpu4_fp32_dart': 100, 'cpu4_fp32_native': 90, 'gpu_fp32_native': 95});
    expect(s.explorationSpent, lessThanOrEqualTo(0.1 * 3000 + 20 + 2000 / 90));
  });

  test('switch cost blocks an exploit that cannot pay for itself within H', () {
    final s = Selector(arms: [a, g], initial: a, params: params(horizon: 10, budget: 0),
        priorMs: {'cpu4_fp32_dart': 100, 'gpu_fp32_native': 95}, switchCostPriorMs: {'gpu_fp32_native': 3000});
    final r = simulate(s, 500, {'cpu4_fp32_dart': 100, 'gpu_fp32_native': 95});
    expect(r.switches, 0);
  });

  test('re-adapts after drift once onDrift is signalled', () {
    final s = Selector(arms: [a, b], initial: a, params: params(budget: 0.1),
        priorMs: {'cpu4_fp32_dart': 100, 'cpu4_fp32_native': 150});
    // synthetic drift at 500: the incumbent becomes 2.5x slower
    final noise = lognormalTrace(1500, 1.0, seed: 3);
    for (var i = 0; i < 1500; i++) {
      final med = i < 500 ? {'cpu4_fp32_dart': 100.0, 'cpu4_fp32_native': 150.0} : {'cpu4_fp32_dart': 250.0, 'cpu4_fp32_native': 150.0};
      s.observe(med[s.current.id]! * noise[i]);
      if (i == 520) s.onDrift(); // detector fires ~20 inferences after the change
      s.decide();
    }
    expect(s.current, b);
  });

  test('memory cap makes the current arm infeasible and forces a move', () {
    final s = Selector(arms: [a, b], initial: a, params: params(), memoryCapMib: 150,
        priorMs: {'cpu4_fp32_dart': 100, 'cpu4_fp32_native': 120});
    s.observe(100, pssMb: 200);
    final d = s.decide();
    expect(d?.reason, SwitchReason.memoryCap);
    expect(s.current, b);
    expect(s.feasibleArms, isNot(contains(a)));
  });

  test('epsilon-greedy variant converges to the better arm', () {
    final s = Selector(arms: [a, b], initial: a,
        params: params(algo: SelectorAlgorithm.epsilonGreedy, budget: 0.1), rng: math.Random(5));
    final r = simulate(s, 2000, {'cpu4_fp32_dart': 200, 'cpu4_fp32_native': 100});
    // Converged = most of the second half on the better arm (the final iteration may be an exploration step).
    final secondHalf = r.visited.sublist(1000);
    expect(secondHalf.where((id) => id == b.id).length / secondHalf.length, greaterThan(0.9));
  });

  test('reason names match schema 1.2 enum', () {
    const schemaEnum = {
      'initial', 'explore', 'exploit', 'drift', 'fingerprint_mismatch', 'memory_cap', 'thermal', 'accuracy_guard',
      'oracle_schedule',
    };
    expect(SwitchReason.values.map(reasonToSchema).toSet(), schemaEnum);
  });
}
