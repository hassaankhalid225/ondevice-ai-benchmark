# 0017 · Fixes from the first on-device dev test (fingerprint, prior level, threads, thermal covariate)

- **Status:** accepted (2026-12-02; the author delegated the choice to the agent; review before the pre-registration ADR)
- **Date:** 2026-12-02
- **Deciders:** Hassaan Khalid (delegated)
- **Affects:** Phase 2 only. `apps/flutter_bench` adaptive mode (`selector.dart`, `mape_k.dart`, `adaptive_runner.dart`,
  `knowledge_base.dart`, `platform_bridge.dart`, `AdaptiveChannels.kt`), `benchkit knowledge-base`,
  `benchmark-spec/devices.yaml`, schema 1.2 (one optional field). Protocol stays 1.0.0 draft; no Phase 1 file changes.
  Amends ADR-0012 (selector) and ADR-0013 (fingerprint).

## Context
The 2026-12-02 dev smoke test on the Infinix Hot 8 (`experiments/EXP-003-adaptive.md` §9) showed four problems that
would have biased EXP-003:
1. Every run, steady included, started with a fingerprint drift alarm. The knowledge base expected the audited
   label `2.20.0`, but the library reports `TfLiteVersion() = 2.20.0-dev0+selfbuilt`.
2. The selector walked through every arm. Phase 1 priors were measured without the adaptive loop, so every arm
   measured slower than its prior, and each untried arm looked better. The first plan came after a single
   observation (GPU was left after one inference).
3. `threads_observed` was always 1 (counted before XNNPACK creates its pool).
4. Below API 29 the app has no thermal signal (`thermal_status` is a constant `none`), and `/proc/stat` is
   unreadable (no `bg_cpu_pct`).

## Decision
1. **Fingerprint expectation = observed bundled library.** `devices.yaml` gains `flutter_bundled_runtime`
   (`tflite_version`, `lib_sha256`, source). The knowledge base uses it, and the start-up check also compares
   the library SHA-256 when both sides have one. Update the entry whenever `tflite_flutter` or its LiteRT
   dependency changes; the drift build is then detected by hash.
2. **Prior level correction.** When an arm reaches `min_dwell` own observations, the mean log-ratio
   (measured / prior) over such arms is applied to the priors of untried arms. Relative prior order is kept.
   The first plan now also waits `min_dwell` observations (forced moves are not delayed).
   On synthetic traces with all priors 1.5× optimistic, the selector makes 0 switches (was a walk through all arms),
   and it still moves to an arm that is truly faster (`selector_test.dart`).
3. **`threads_observed` re-counted after the first invoke** of each CPU build. On the Hot 8: cpu1 → 2, cpu4 → 7.
   It counts threads created since the build (+1), so it separates configurations but is not an exact pool size.
   The §6 acceptance check becomes "monotone in configured threads, plus cpu/wall ratio", not equality.
4. **Battery temperature as thermal covariate.** Schema 1.2 gains optional `battery_temp_c`, sampled with
   thermal status. The thermal preheat records how it ended and the battery temperature before and after.
   `thermal_status` is kept as is. Background-CPU attribution stays unavailable where `/proc/stat` is blocked;
   this is reported as a limitation, not worked around.

## Consequences
- The selector change alters behaviour that the TBD parameters (budget, dwell, h) will be tuned on; tune after this ADR.
- RQ-A2 attribution on Android < 10 can use only the fingerprint and battery temperature.
- The Phase 1 benchmark-mode `getThermalStatus` is unchanged (frozen); its limitation is disclosed in the
  Phase 1 paper (ADR-0016).
