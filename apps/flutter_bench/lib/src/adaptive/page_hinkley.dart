/// Two-sided Page-Hinkley change detector (ADR-0013).
///
/// Applied to log latency of one pipeline stage. For an upward change it accumulates
/// `m_t = Σ (x_i − mean_i − delta)` and alarms when `m_t − min(m) > lambda`; the downward
/// test is symmetric. `mean_i` is the running mean of the samples since the last reset.
/// O(1) time and memory per sample.
library;

import 'dart:math' as math;

enum DriftDirection { up, down }

class PageHinkleyAlarm {
  final DriftDirection direction;

  /// Test statistic at the alarm (m_t − min m, or max m' − m'_t).
  final double statistic;

  /// Number of samples seen since the last reset, including the alarming one.
  final int samplesSinceReset;

  const PageHinkleyAlarm(this.direction, this.statistic, this.samplesSinceReset);
}

class PageHinkley {
  /// Tolerated change magnitude (in the units of the input, i.e. log-latency units).
  final double delta;

  /// Alarm threshold.
  final double lambda;

  /// No alarm before this many samples after a reset (lets the running mean settle).
  final int minSamples;

  int _n = 0;
  double _mean = 0;
  double _mUp = 0, _minUp = 0;
  double _mDown = 0, _maxDown = 0;

  PageHinkley({required this.delta, required this.lambda, this.minSamples = 30}) {
    if (delta < 0 || lambda <= 0 || minSamples < 1) {
      throw ArgumentError('delta >= 0, lambda > 0, minSamples >= 1 required');
    }
  }

  int get samples => _n;
  double get mean => _mean;
  double get upStatistic => _mUp - _minUp;
  double get downStatistic => _maxDown - _mDown;

  /// Feeds one value (already log-transformed by the caller). Returns an alarm or null.
  /// After an alarm the detector resets itself.
  PageHinkleyAlarm? add(double x) {
    if (x.isNaN || x.isInfinite) return null;
    _n++;
    _mean += (x - _mean) / _n;
    _mUp += x - _mean - delta;
    _minUp = math.min(_minUp, _mUp);
    _mDown += x - _mean + delta;
    _maxDown = math.max(_maxDown, _mDown);

    if (_n < minSamples) return null;
    PageHinkleyAlarm? alarm;
    if (upStatistic > lambda) {
      alarm = PageHinkleyAlarm(DriftDirection.up, upStatistic, _n);
    } else if (downStatistic > lambda) {
      alarm = PageHinkleyAlarm(DriftDirection.down, downStatistic, _n);
    }
    if (alarm != null) reset();
    return alarm;
  }

  /// Convenience: feeds `log(latencyMs)`; non-positive values are ignored.
  PageHinkleyAlarm? addLatencyMs(double ms) => ms > 0 ? add(math.log(ms)) : null;

  void reset() {
    _n = 0;
    _mean = 0;
    _mUp = _minUp = 0;
    _mDown = _maxDown = 0;
  }
}
