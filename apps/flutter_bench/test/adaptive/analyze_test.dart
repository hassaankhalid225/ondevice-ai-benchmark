// P2-RQ2 analyze step (ADR-0020): envelope and set-valued attribution.
// SYNTHETIC stage traces (see synthetic_traces.dart). Parameters are test values only.
import 'package:flutter_bench/src/adaptive/analyze.dart';
import 'package:flutter_bench/src/adaptive/config_space.dart';
import 'package:flutter_bench/src/adaptive/mape_k.dart';
import 'package:flutter_bench/src/adaptive/selector.dart';
import 'package:flutter_test/flutter_test.dart';

import 'synthetic_traces.dart';

const det = DetectorParams(delta: 0.05, lambda: 2.0, graceIterations: 10, minSamples: 30);
const ap = AnalyzeParams(
  windowIterations: 20,
  widthLogRatio: 0.2,
  tempChangeC: 2,
  bgCpuChangePct: 25,
  cpuWallChangePct: 25,
  heatTargetBatteryC: 38,
);

MapeKLoop loopFor(String configId, {bool attribution = true, bool planning = false}) {
  final c = AdaptiveConfig.parse(configId);
  final sel = Selector(
    arms: [c],
    initial: c,
    params: const SelectorParams(
        algorithm: SelectorAlgorithm.discountedUcb,
        explorationBudget: 0,
        discount: 0.995,
        switchHorizon: 200,
        minDwell: 20,
        minImprovement: 0.05),
    priorMs: {configId: 100},
  );
  return MapeKLoop(selector: sel, detectorParams: det, planning: planning, attribution: attribution, analyzeParams: ap);
}

StageSample sample(double pre, double kernel) => StageSample(
    preprocessMs: pre, inferenceMs: kernel + 1, inferenceNativeMs: kernel, postprocessMs: 0.1, endToEndMs: pre + kernel + 1.1);

/// Runs a synthetic trace; [surrogates] gives the observations at iteration i. Returns all analysis events.
List<(int, String, List<String>?)> run(MapeKLoop l, List<double> pre, List<double> ker,
    {Surrogates Function(int i)? surrogates, double? kbMs}) {
  final out = <(int, String, List<String>?)>[];
  for (var i = 0; i < pre.length; i++) {
    final s = surrogates?.call(i) ?? const Surrogates();
    final o = l.step(i, sample(pre[i], ker[i]),
        thermalStatus: s.thermalStatus,
        batteryTempC: s.batteryTempC,
        bgCpuPct: s.bgCpuPct,
        cpuWallRatio: s.cpuWallRatio,
        threadsObserved: s.threadsObserved,
        kbExpectedMs: kbMs);
    if (o.drift != null) out.add((i, 'drift:${o.drift!.stage}', o.drift!.sources));
    if (o.envelope != null) out.add((i, 'envelope:${o.envelope!.stage}', o.envelopeSources));
  }
  return out;
}

void main() {
  group('StageEnvelope', () {
    test('steady trace: reference set after one window, no violation', () {
      final e = StageEnvelope(ap);
      final x = lognormalTrace(400, 50, seed: 3);
      var refSet = 0;
      for (var i = 0; i < x.length; i++) {
        expect(e.add(i, {for (final s in envelopeStages) s: x[i]}, refJustSet: () => refSet++), isNull);
      }
      expect(refSet, 1);
      expect(e.reference, isNotNull);
    });

    test('one violation per episode, re-armed after a window back inside', () {
      final e = StageEnvelope(ap);
      final base = lognormalTrace(600, 50, sigma: 0.03, seed: 4);
      final x = [for (var i = 0; i < 600; i++) base[i] * (i >= 200 && i < 400 ? 1.6 : 1.0)];
      final hits = <int>[];
      for (var i = 0; i < x.length; i++) {
        final v = e.add(i, {'kernel': x[i], 'preprocess': 10, 'ffi_marshal': 0.2, 'postprocess': 0.1, 'end_to_end': 10 + x[i]});
        if (v != null) {
          hits.add(i);
          expect(v.stage, 'kernel');
          expect(v.residualLogRatio, greaterThan(0.2));
        }
      }
      expect(hits, [219]); // first full window after the onset at 200
      // back inside at 400; a new episode would be reported again
    });

    test('knowledge-base check when the reference is set', () {
      final e = StageEnvelope(ap);
      EnvelopeViolation? v;
      for (var i = 0; i < 20; i++) {
        v ??= e.add(i, {for (final s in envelopeStages) s: 50.0}, kbExpectedMs: 30);
      }
      expect(v?.kbCheck, isTrue);
      expect(e.violated, isTrue);
    });
  });

  group('attribution (ground truth known in each synthetic case)', () {
    test('drift: thread count changes behind the loop -> U1 only', () {
      final l = loopFor('cpu1_fp32_native');
      final pre = lognormalTrace(600, 10, sigma: 0.03, seed: 5);
      final ker = stepTrace(600, 60, 300, 0.45, sigma: 0.03, seed: 6);
      final ev = run(l, pre, ker, surrogates: (i) => Surrogates(threadsObserved: i < 300 ? 1 : 4, batteryTempC: 25));
      expect(ev, isNotEmpty);
      expect(ev.first.$1, greaterThanOrEqualTo(300));
      expect(ev.first.$3, ['U1']);
    });

    test('load (other-process CPU readable) -> U3_load', () {
      final l = loopFor('cpu4_fp32_native');
      final pre = lognormalTrace(600, 10, sigma: 0.03, seed: 7);
      final ker = stepTrace(600, 40, 300, 1.8, sigma: 0.03, seed: 8);
      final ev = run(l, pre, ker, surrogates: (i) => Surrogates(bgCpuPct: i < 300 ? 5 : 70, threadsObserved: 4));
      expect(ev.first.$3, ['U3_load']);
    });

    test('load on Android 9 (no /proc/stat): own cpu/wall ratio drop at unchanged threads -> U3_load', () {
      final l = loopFor('cpu4_fp32_native');
      final pre = lognormalTrace(600, 10, sigma: 0.03, seed: 9);
      final ker = stepTrace(600, 40, 300, 1.8, sigma: 0.03, seed: 10);
      final ev = run(l, pre, ker, surrogates: (i) => Surrogates(cpuWallRatio: i < 300 ? 3.2 : 1.9, threadsObserved: 4));
      expect(ev.first.$3, ['U3_load']);
    });

    test('drift + load at the same time -> the combination {U1, U3_load}', () {
      final l = loopFor('cpu4_fp32_native');
      final pre = lognormalTrace(600, 10, sigma: 0.03, seed: 11);
      final ker = stepTrace(600, 40, 300, 3.0, sigma: 0.03, seed: 12);
      final ev = run(l, pre, ker,
          surrogates: (i) => Surrogates(threadsObserved: i < 300 ? 4 : 1, bgCpuPct: i < 300 ? 5 : 70));
      expect(ev.first.$3, ['U1', 'U3_load']);
    });

    test('a thread change alone does not look like load (cpu/wall rule needs unchanged threads)', () {
      final l = loopFor('cpu4_fp32_native');
      final pre = lognormalTrace(600, 10, sigma: 0.03, seed: 13);
      final ker = stepTrace(600, 40, 300, 2.5, sigma: 0.03, seed: 14);
      final ev = run(l, pre, ker,
          surrogates: (i) => Surrogates(threadsObserved: i < 300 ? 4 : 1, cpuWallRatio: i < 300 ? 3.2 : 1.0));
      expect(ev.first.$3, ['U1']);
    });

    test('heat on Android 9: battery temperature at the heat target -> U3_thermal', () {
      final l = loopFor('cpu4_fp32_native');
      final pre = lognormalTrace(600, 10, sigma: 0.03, seed: 15);
      final ker = stepTrace(600, 40, 300, 1.5, sigma: 0.03, seed: 16);
      final ev = run(l, pre, ker, surrogates: (i) => Surrogates(batteryTempC: i < 300 ? 30 : 39, threadsObserved: 4));
      expect(ev.first.$3, ['U3_thermal']);
    });

    test('no surrogate: envelope violation -> U4; change inside the envelope -> U5', () {
      final l = loopFor('gpu_fp32_native');
      final pre = lognormalTrace(600, 10, sigma: 0.03, seed: 17);
      final ker = stepTrace(600, 40, 300, 2.0, sigma: 0.03, seed: 18);
      final ev = run(l, pre, ker, surrogates: (i) => const Surrogates(batteryTempC: 25, bgCpuPct: 5));
      expect(ev.map((e) => e.$3).expand((x) => x!).toSet().difference({'U4', 'U5'}), isEmpty);
      expect(ev.any((e) => e.$2.startsWith('envelope') && e.$3!.single == 'U4'), isTrue);
    });

    test('steady trace: no event at all', () {
      final l = loopFor('cpu4_fp32_native');
      final ev = run(l, lognormalTrace(600, 10, sigma: 0.03, seed: 19), lognormalTrace(600, 40, sigma: 0.03, seed: 20),
          surrogates: (i) => const Surrogates(threadsObserved: 4, bgCpuPct: 5, batteryTempC: 25));
      expect(ev, isEmpty);
    });

    test('single_source: alarms without attribution and no envelope', () {
      final l = loopFor('cpu1_fp32_native', attribution: false);
      final pre = lognormalTrace(600, 10, sigma: 0.03, seed: 21);
      final ker = stepTrace(600, 60, 300, 0.45, sigma: 0.03, seed: 22);
      final ev = run(l, pre, ker, surrogates: (i) => Surrogates(threadsObserved: i < 300 ? 1 : 4));
      expect(ev, isNotEmpty);
      expect(ev.every((e) => e.$2.startsWith('drift') && e.$3 == null), isTrue);
      expect(l.sourcesNow(), isNull);
    });

    test('start-up fingerprint mismatch is U1 for the whole run', () {
      final l = loopFor('gpu_fp32_native')..markFingerprintMismatch();
      expect(l.sourcesNow(), ['U1']);
    });

    test('legacy 1.2 label from the set', () {
      expect(Attributor.legacyLabel(['U1', 'U3_thermal']), 'thermal');
      expect(Attributor.legacyLabel(['U3_load']), 'background_load');
      expect(Attributor.legacyLabel(['U4']), 'unknown');
    });
  });
}
