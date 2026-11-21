// SYNTHETIC DATA (synthetic: true): generated latency traces for unit tests ONLY (CLAUDE.md rule 7).
// Never copy these values into data/, docs/ or any paper. They are not measurements.
import 'dart:math' as math;

const bool synthetic = true;

/// Log-normal latency samples around [medianMs] with log-scale sd [sigma].
List<double> lognormalTrace(int n, double medianMs, {double sigma = 0.08, int seed = 1}) {
  final rng = math.Random(seed);
  return List.generate(n, (_) {
    // Box-Muller
    final u1 = rng.nextDouble().clamp(1e-12, 1.0);
    final u2 = rng.nextDouble();
    final z = math.sqrt(-2 * math.log(u1)) * math.cos(2 * math.pi * u2);
    return medianMs * math.exp(sigma * z);
  });
}

/// A trace whose median changes by [factor] at [changeAt] (a synthetic "drift").
List<double> stepTrace(int n, double medianMs, int changeAt, double factor, {double sigma = 0.08, int seed = 2}) {
  final base = lognormalTrace(n, 1.0, sigma: sigma, seed: seed);
  return [for (var i = 0; i < n; i++) base[i] * medianMs * (i >= changeAt ? factor : 1.0)];
}
