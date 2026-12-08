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
