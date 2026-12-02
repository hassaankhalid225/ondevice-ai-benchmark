import 'package:flutter_bench/src/adaptive/config_space.dart';
import 'package:flutter_bench/src/adaptive/knowledge_base.dart';
import 'package:flutter_bench/src/adaptive/mape_k.dart';
import 'package:flutter_bench/src/adaptive/selector.dart';
import 'package:flutter_test/flutter_test.dart';

import 'synthetic_traces.dart';

// SYNTHETIC stage traces (see synthetic_traces.dart). Parameters are test values only.
const det = DetectorParams(delta: 0.05, lambda: 2.0, graceIterations: 10, minSamples: 30);

MapeKLoop loop({bool planning = true}) {
  final a = AdaptiveConfig.parse('cpu4_fp32_dart');
  final b = AdaptiveConfig.parse('cpu4_fp32_native');
  final sel = Selector(
    arms: [a, b],
    initial: a,
    params: const SelectorParams(
      algorithm: SelectorAlgorithm.discountedUcb, explorationBudget: 0, discount: 0.995,
      switchHorizon: 200, minDwell: 20, minImprovement: 0.05),
    priorMs: {'cpu4_fp32_dart': 100, 'cpu4_fp32_native': 100},
  );
  return MapeKLoop(selector: sel, detectorParams: det, planning: planning);
}

StageSample sample(double pre, double kernel) =>
    StageSample(preprocessMs: pre, inferenceMs: kernel + 1, inferenceNativeMs: kernel, postprocessMs: 0.1,
        endToEndMs: pre + kernel + 1.1);

void main() {
  test('kernel drift is detected and localised to the kernel stage', () {
    final l = loop(planning: false);
    final pre = lognormalTrace(800, 30, seed: 11);
    final ker = stepTrace(800, 60, 400, 2.0, seed: 12);
    DriftEvent? first;
    for (var i = 0; i < 800; i++) {
      first ??= l.step(i, sample(pre[i], ker[i]), thermalStatus: 'none').drift;
    }
    expect(first, isNotNull);
    expect(first!.stage, 'kernel');
    expect(first.iteration, greaterThanOrEqualTo(400));
    expect(first.attribution, 'unknown');
  });

  test('alarm is attributed to thermal when thermal status rose', () {
    final l = loop(planning: false);
    final pre = stepTrace(800, 30, 400, 2.0, seed: 13);
    final ker = lognormalTrace(800, 60, seed: 14);
    DriftEvent? first;
    for (var i = 0; i < 800; i++) {
      first ??= l.step(i, sample(pre[i], ker[i]), thermalStatus: i < 390 ? 'none' : 'moderate').drift;
    }
    expect(first?.attribution, 'thermal');
  });

  test('alarm is attributed to background load when other-process CPU rose', () {
    final l = loop(planning: false);
    final pre = stepTrace(800, 30, 400, 2.0, seed: 15);
    final ker = lognormalTrace(800, 60, seed: 16);
    DriftEvent? first;
    for (var i = 0; i < 800; i++) {
      first ??= l.step(i, sample(pre[i], ker[i]), bgCpuPct: i < 390 ? 5 : 80).drift;
    }
    expect(first?.attribution, 'background_load');
  });

  test('non-planning controllers never produce decisions', () {
    final l = loop(planning: false);
    final pre = lognormalTrace(500, 80, seed: 17);
    for (var i = 0; i < 500; i++) {
      expect(l.step(i, sample(pre[i], 60)).decision, isNull);
    }
  });

  test('fingerprint mismatch only when both versions are known and differ', () {
    expect(MapeKLoop.fingerprintMismatch(expectedLitertVersion: '2.20.0', observedLitertVersion: '2.16.1'), isTrue);
    expect(MapeKLoop.fingerprintMismatch(expectedLitertVersion: '2.20.0', observedLitertVersion: '2.20.0'), isFalse);
    expect(MapeKLoop.fingerprintMismatch(expectedLitertVersion: null, observedLitertVersion: '2.16.1'), isFalse);
    // same version string, different library build -> mismatch; same hash -> no mismatch
    expect(
        MapeKLoop.fingerprintMismatch(
            expectedLitertVersion: '2.20.0-dev0+selfbuilt', observedLitertVersion: '2.20.0-dev0+selfbuilt',
            expectedLibSha256: 'aa', observedLibSha256: 'bb'),
        isTrue);
    expect(
        MapeKLoop.fingerprintMismatch(
            expectedLitertVersion: '2.20.0-dev0+selfbuilt', observedLitertVersion: '2.20.0-dev0+selfbuilt',
            expectedLibSha256: 'aa', observedLibSha256: 'aa'),
        isFalse);
  });

  test('knowledge base: exact device first, then device-class median', () {
    const json = '''
{"kb_schema": "1", "entries": [
 {"device_id": "dev-a", "device_class": "entry", "model_id": "m", "config_id": "cpu4_fp32_dart", "end_to_end_ms": 100, "basis": "synthetic"},
 {"device_id": "dev-b", "device_class": "entry", "model_id": "m", "config_id": "cpu4_fp32_dart", "end_to_end_ms": 200, "basis": "synthetic"},
 {"device_id": "dev-c", "device_class": "entry", "model_id": "m", "config_id": "cpu4_fp32_dart", "end_to_end_ms": 300, "basis": "synthetic"}],
 "switch_costs": [{"device_id": "dev-a", "model_id": "m", "config_id": "gpu_fp32_dart", "model_load_ms": 1500}],
 "fingerprints": [{"device_id": "dev-a", "platform": "flutter", "litert_version": "2.20.0"}]}''';
    final kb = KnowledgeBase.fromJsonString(json);
    expect(kb.expectedMs(deviceId: 'dev-a', modelId: 'm', configId: 'cpu4_fp32_dart'), 100);
    expect(kb.expectedMs(deviceId: 'dev-z', deviceClass: 'entry', modelId: 'm', configId: 'cpu4_fp32_dart'), 200);
    expect(kb.expectedMs(deviceId: 'dev-z', modelId: 'm', configId: 'cpu4_fp32_dart'), isNull);
    expect(kb.switchCostsFor(deviceId: 'dev-a', modelId: 'm'), {'gpu_fp32_dart': 1500.0});
    expect(kb.expectedLitertVersion('dev-q'), '2.20.0');
    expect(() => KnowledgeBase.fromJsonString('{"kb_schema": "9"}'), throwsFormatException);
  });
}
