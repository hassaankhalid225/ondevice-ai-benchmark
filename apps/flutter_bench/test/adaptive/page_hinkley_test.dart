import 'package:flutter_bench/src/adaptive/page_hinkley.dart';
import 'package:flutter_test/flutter_test.dart';

import 'synthetic_traces.dart';

void main() {
  // Parameters here are test values only, not the pre-registered protocol values.
  PageHinkley detector() => PageHinkley(delta: 0.05, lambda: 2.0, minSamples: 30);

  test('no alarm on a stationary trace (log-normal, sd 0.08)', () {
    for (var seed = 1; seed <= 20; seed++) {
      final d = detector();
      final alarms = lognormalTrace(2000, 100, seed: seed).map(d.addLatencyMs).whereType<PageHinkleyAlarm>();
      expect(alarms, isEmpty, reason: 'seed $seed');
    }
  });

  test('detects a 2x slowdown upward, within a bounded delay', () {
    final d = detector();
    int? detectedAt;
    final trace = stepTrace(1000, 100, 400, 2.0);
    for (var i = 0; i < trace.length; i++) {
      final a = d.addLatencyMs(trace[i]);
      if (a != null) {
        expect(a.direction, DriftDirection.up);
        detectedAt = i;
        break;
      }
    }
    expect(detectedAt, isNotNull);
    expect(detectedAt! >= 400, isTrue, reason: 'no false alarm before the change');
    expect(detectedAt - 400, lessThan(20));
  });

  test('detects a 2x speed-up downward', () {
    final d = detector();
    final alarms = stepTrace(1000, 100, 400, 0.5).map(d.addLatencyMs).whereType<PageHinkleyAlarm>().toList();
    expect(alarms, isNotEmpty);
    expect(alarms.first.direction, DriftDirection.down);
  });

  test('small change below delta is tolerated', () {
    final d = detector();
    final alarms = stepTrace(1000, 100, 400, 1.02, sigma: 0.02).map(d.addLatencyMs).whereType<PageHinkleyAlarm>();
    expect(alarms, isEmpty);
  });

  test('resets after an alarm and respects minSamples', () {
    final d = detector();
    for (final x in stepTrace(600, 100, 300, 3.0)) {
      if (d.addLatencyMs(x) != null) break;
    }
    expect(d.samples, 0);
    // fewer than minSamples after reset: no alarm even on a huge jump
    for (var i = 0; i < 29; i++) {
      expect(d.addLatencyMs(i < 10 ? 100 : 10000), isNull);
    }
  });

  test('ignores non-positive and non-finite values', () {
    final d = detector();
    expect(d.addLatencyMs(0), isNull);
    expect(d.addLatencyMs(-1), isNull);
    expect(d.add(double.nan), isNull);
    expect(d.samples, 0);
  });

  test('rejects invalid parameters', () {
    expect(() => PageHinkley(delta: -1, lambda: 1), throwsArgumentError);
    expect(() => PageHinkley(delta: 0, lambda: 0), throwsArgumentError);
  });
}
