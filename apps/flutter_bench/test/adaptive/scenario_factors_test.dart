import 'package:flutter_bench/src/adaptive/adaptive_params.dart';
import 'package:flutter_bench/src/adaptive/scenario_factors.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  group('ScenarioFactors.parse', () {
    test('cell names map to factor sets and back', () {
      const cells = ['steady', 'drift', 'heat', 'load', 'drift+heat', 'drift+load', 'heat+load', 'drift+heat+load'];
      for (final c in cells) {
        expect(ScenarioFactors.parse(c).cellName, c);
        expect(ScenarioFactors.isCellName(c), isTrue);
      }
      expect(ScenarioFactors.parse('drift+load').toJson(), {'drift': true, 'heat': false, 'load': true});
      expect(ScenarioFactors.parse('heat+load').count, 2);
      expect(ScenarioFactors.parse('steady').none, isTrue);
    });

    test('1.0.0 scenario names map to one factor', () {
      expect(ScenarioFactors.parse('drift_injected'), const ScenarioFactors(drift: true));
      expect(ScenarioFactors.parse('thermal'), const ScenarioFactors(heat: true));
      expect(ScenarioFactors.parse('background_load'), const ScenarioFactors(load: true));
      expect(ScenarioFactors.parse('calibration').none, isTrue);
      expect(ScenarioFactors.isCellName('thermal'), isFalse);
    });

    test('out-of-order or unknown names are rejected', () {
      for (final bad in ['load+drift', 'heat+drift', 'drift+drift', 'drift+', 'cold', '']) {
        expect(() => ScenarioFactors.parse(bad), throwsArgumentError, reason: bad);
      }
    });
  });

  test('driftThreadsAfter follows threads_after, else 1 <-> 4', () {
    expect(driftThreadsAfter(1), 4);
    expect(driftThreadsAfter(-1), 4);
    expect(driftThreadsAfter(4), 1);
    expect(driftThreadsAfter(2), 1);
    expect(driftThreadsAfter(4, threadsAfter: 2), 2);
    expect(driftThreadsAfter(2, threadsAfter: 2), 1); // same as configured: no drift, fall back to the rule
  });

  group('AdaptiveParams.fromProtocol (2.0.0 layout)', () {
    final proto = <String, dynamic>{
      'version': '2.0.0',
      'factors': {
        'drift': {
          'variants': {
            'thread_default': {'threads_after': 2},
          },
        },
        'load': {'stress_threads': 3},
        'onset': {
          'rq2_rq3': {'at_iteration': 150},
          'load_window_rq2_rq3': {'start_iteration': 100, 'end_iteration': 400},
        },
      },
      'rq1': {'measure_iterations': 200},
      'requirement': {
        'p95_bound_ms': {'model_a': 80, 'model_b': 120.5},
      },
    };

    test('dev run reads factors, rq1 and the requirement bound', () {
      final p = AdaptiveParams.fromProtocol(proto, dev: true);
      expect(p.protocolVersion, '2.0.0-dev');
      expect(p.stressThreads, 3);
      expect(p.bgWindowStart, 100);
      expect(p.bgWindowEnd, 400);
      expect(p.threadDriftAt, 150);
      expect(p.driftThreadsAfter, 2);
      expect(p.rq1MeasureIterations, 200);
      expect(p.requirementBoundMs('model_a'), 80);
      expect(p.requirementBoundMs('model_b'), 120.5);
      expect(p.requirementBoundMs('other'), isNull);
    });

    test('campaign run with a TBD bound is refused', () {
      final tbd = Map<String, dynamic>.from(proto)..['requirement'] = {'p95_bound_ms': null};
      expect(() => AdaptiveParams.fromProtocol(tbd, dev: false), throwsStateError);
    });

    test('per-device bounds, threads_after rule string and heat targets (ADR-0019)', () {
      final q = <String, dynamic>{
        'version': '2.0.0',
        'factors': {
          'drift': {
            'variants': {
              'thread_default': {'threads_after': 'swap_1_4'},
            },
          },
          'heat': {'target_thermal_status': 'moderate', 'target_battery_temp_c': 38, 'preheat_max_seconds': 600},
        },
        'requirement': {
          'p95_bound_ms': {
            'model_a': {'dev-x': 85, 'dev-y': 140},
            'model_b': 60,
          },
        },
      };
      final p = AdaptiveParams.fromProtocol(q, dev: true);
      expect(p.driftThreadsAfter, isNull); // rule: 1 -> 4, otherwise -> 1
      expect(p.heatTargetBatteryTempC, 38);
      expect(p.preheatMaxSeconds, 600);
      expect(p.heatTargetThermalStatus, 'moderate');
      expect(p.requirementBoundMs('model_a', 'dev-x'), 85);
      expect(p.requirementBoundMs('model_a', 'dev-y'), 140);
      expect(p.requirementBoundMs('model_a', 'dev-z'), isNull);
      expect(p.requirementBoundMs('model_a'), isNull);
      expect(p.requirementBoundMs('model_b', 'dev-x'), 60); // model-wide bound applies to every device
    });

    test('factorial runs check only the P2-RQ1 parameters', () {
      final q = <String, dynamic>{
        'version': '2.0.0',
        'models': ['model_a'],
        'requirement': {
          'p95_bound_ms': {'model_a': 80},
        },
        'factors': {
          'heat': {'target_battery_temp_c': 38},
          'onset': {
            'rq2_rq3': {'at_iteration': null},
          },
        },
        'rq1': {'measure_iterations': 200},
        'planner': {'algorithm': null, 'discount': null},
      };
      expect(unresolvedFor(q, 'factorial'), isEmpty);
      expect(unresolvedFor(q, 'run'), containsAll(['planner.algorithm', 'factors.onset.rq2_rq3.at_iteration']));
      expect(AdaptiveParams.fromProtocol(q, dev: false, mode: 'factorial').protocolVersion, '2.0.0');
      expect(() => AdaptiveParams.fromProtocol(q, dev: false, mode: 'run'), throwsStateError);
      final heatTbd = Map<String, dynamic>.from(q)
        ..['factors'] = {
          'heat': {'target_battery_temp_c': null},
        };
      expect(unresolvedFor(heatTbd, 'factorial'), ['factors.heat.target_battery_temp_c']);
      final modelTbd = Map<String, dynamic>.from(q)..['models'] = [null];
      expect(unresolvedFor(modelTbd, 'factorial'), ['models[0]']);
    });

    test('thermal status ordering', () {
      expect(thermalAtOrAbove('moderate', 'moderate'), isTrue);
      expect(thermalAtOrAbove('severe', 'moderate'), isTrue);
      expect(thermalAtOrAbove('light', 'moderate'), isFalse);
      expect(thermalAtOrAbove(null, 'moderate'), isFalse);
      expect(thermalAtOrAbove('unknown', 'moderate'), isFalse);
    });

    test('stressor dose rules (ADR-0022)', () {
      final rule = AdaptiveParams.fromProtocol({
        'version': '2.0.0',
        'factors': {
          'load': {'stress_threads': 'half_present_cores'},
          'heat': {'preheat_threads': 'all_present_cores'},
        },
      }, dev: true);
      expect(rule.stressThreadsRule, 'half_present_cores');
      expect(rule.heatPreheatThreads, 'all_present_cores');
      expect(resolveStressThreads(rule.stressThreadsRule, presentCores: 8, fallback: 2), 4); // Hot 8
      expect(resolveStressThreads(rule.stressThreadsRule, presentCores: 4, fallback: 2), 2); // Smart 7
      expect(resolveStressThreads('half_present_cores', presentCores: 1, fallback: 2), 1);
      expect(resolveStressThreads(rule.heatPreheatThreads, presentCores: 4, fallback: 2), 4);
      expect(resolveStressThreads(3, presentCores: 8, fallback: 2), 3);
      expect(resolveStressThreads(null, presentCores: 8, fallback: 2), 2);
      expect(() => resolveStressThreads('twice_the_cores', presentCores: 8, fallback: 2), throwsArgumentError);
    });

    test('1.0.0 layout still parses (fallback)', () {
      final old = <String, dynamic>{
        'version': '1.0.0',
        'scenarios': {
          'background_load': {
            'stress_threads': 2,
            'window': {'start_iteration': 10, 'end_iteration': 20},
          },
          'drift_injected': {
            'injections': {
              'thread_default': {'at_iteration': 5},
            },
          },
        },
      };
      final p = AdaptiveParams.fromProtocol(old, dev: true);
      expect(p.stressThreads, 2);
      expect(p.bgWindowStart, 10);
      expect(p.threadDriftAt, 5);
      expect(p.rq1MeasureIterations, 100); // dev default
      expect(p.p95BoundMs, isEmpty);
    });
  });
}
