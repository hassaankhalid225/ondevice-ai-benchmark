# 0020 · P2-RQ2 analyze step: uncertainty envelope, set-valued attribution, scoring; RQ1 secondary relevance clause

- **Status:** accepted under delegation (2026-12-10). The author asked the agent to finish the open items and update
  the repository; the author still has to read this ADR. Until the protocol is frozen, any item can be changed by
  amending this ADR (dated), never silently.
- **Date:** 2026-12-10
- **Deciders:** Hassaan Khalid (delegated to the AI agent; review pending)
- **Affects:** `benchmark-spec/protocol-adaptive.yaml` (2.0.0 draft: `analyze.envelope`, `analyze.attribution_rules`,
  `analyze.accuracy_metric`, `analyze.detection_delay`, `analysis.rq1.more_likely`), `benchmark-spec/result-schema.json`
  (1.3, two optional fields), `apps/flutter_bench` (`lib/src/adaptive/analyze.dart`, `mape_k.dart`,
  `adaptive_runner.dart`, `adaptive_params.dart`), `analysis/benchkit` (`rq1`, new `rq2`, CLI `rq2-analyze`),
  `paper-phase2/sections/03-approach.tex`, `05-evaluation.tex`.

## Context
ADR-0018 item 5 fixed the order of the P2-RQ2 analyze step (fingerprint → envelope → attribution) and the labels
(U1, U3_thermal, U3_load, U4, U5), but not how the envelope is built, how a source is attributed, or how the answer
is scored. Until now the app attributed only Page-Hinkley alarms, to one label, from a ranking of latency stages;
there was no envelope and no accuracy metric, so RQ2 could not be answered.

The final version of the co-author's roadmap (Cámara et al., ACM TAAS 2026, DOI 10.1145/3846384, received
2026-12-09 and read in full on 2026-12-09/10) gives the vocabulary used here:

- §2.1: an interaction is *relevant* when the combination crosses a requirement threshold "or makes such crossing
  substantially more likely"; even additive composition can be an interaction.
- §2.2 / Table 3: an uncertainty *envelope* is a set of admissible deviations, e.g. model error bounds.
- §2.5: sources are often unobservable and are reasoned about through observable *surrogates*.
- §3.1: analysis workflow (identify sources, candidate tuples, qualitative filter, quantitative check).

Evidence from the device: on the Hot 8 (Android 9) thermal status is always "none", battery temperature is readable
and `/proc/stat` is not (EXP-003 §9). In RQ2 runs heat is preheated before iteration 0 (ADR-0019 item 7), so a
reference taken at the start of the run is already hot.

## Options considered
1. **Attribute from latency patterns** (which stage moved, by how much). Simple, but it reads the cause from the
   effect, and a combination of two sources has no unique pattern. Rejected: it cannot be tested as a diagnosis.
2. **Attribute from surrogates only, as a set (chosen).** Each source has an observable signal that does not come
   from latency; several signals can fire at once, so a pair is one answer. Latency decides only *whether* something
   happened (alarm or envelope), not *what*.
3. **Envelope from the knowledge base only** (prior per configuration ± width). Rejected as the only rule: the
   priors come from Phase 1 devices and builds, so a constant offset on a new device would raise a violation on every
   window. Kept as a one-time check of the reference (item 1 below).

## Decision
1. **Envelope** (`analyze.envelope`). Per stage (pre-processing, FFI marshal, kernel, post-processing, end-to-end)
   on log(stage time + 0.1 ms). After every reset (start of the run, executed configuration switch) the median of the
   first W samples is the reference; every later tumbling window of W samples whose median differs from the reference
   by more than `width_log_ratio` violates the envelope. One violation is reported per episode (the stage with the
   largest residual); the envelope re-arms after one window back inside. When the reference is set, its end-to-end
   value is also checked against `kb_expected_ms` of the configuration (`kb_check`): this catches a state that was
   already present at the start (preheated heat, a drifted build). W, width and the surrogate thresholds stay TBD
   until the steady traces of the calibration (they are RQ2 scope; P2-RQ1 factorial runs do not need them).
2. **Attribution** (`analyze.attribution_rules`), a set, from surrogates compared with their values at the last
   reference:
   - U1: start-up fingerprint mismatch (LiteRT version or library hash; the whole run), or the observed thread count
     of the current CPU build changed for the same configuration, or differs from the configured count on a device
     where observed and configured counts have matched before (devices that report a different count by design are
     not flagged).
   - U3_thermal: thermal status at or above the heat target or changed (API ≥ 29); battery temperature at or above
     the heat target or changed by at least `temp_change_c` (API < 29).
   - U3_load: other-process CPU changed by at least `bg_cpu_change_pct`; where it is unreadable (Android 9), the app's
     own CPU/wall ratio changed by at least `cpu_wall_change_pct` at an unchanged observed thread count (a thread
     change moves this ratio too, and is already U1).
   - No surrogate evidence: U4 (knowledge-model error) when the envelope is violated, else U5 (monitoring noise).
3. **Reaction.** In `interaction_aware`, an envelope violation re-explores like a drift alarm (planner discount);
   either event resets the Page-Hinkley detectors. `single_source` has no fingerprint check, no envelope and no
   attribution (ADR-0018 item 6): it reacts to latency only, and its records carry no attributed set.
4. **Records** (schema 1.3, optional, no version bump: no data with 1.3 exists yet). `drift_detected_at` and
   `envelope_violation` carry `uncertainty_attribution` (the set); `envelope_violation` also carries `kb_check`.
5. **Scoring** (`analyze.accuracy_metric`, `analyze.detection_delay`, `benchkit.rq2`). An analysis event (drift alarm,
   fingerprint mismatch or envelope violation) is correct when its set restricted to {U1, U3_thermal, U3_load} equals
   the factors applied at or before that iteration (from `injections[].active`; drift that was never applied, e.g. on
   a GPU build, does not count). U4 and U5 are fallbacks and never count as a source. Reported: first-event accuracy
   (a factor run with no event after the onset is a miss), all-event accuracy, false alarms per 1,000 inferences,
   detection delay from the earliest onset (iterations and ms), and per-factor attribution delay; per cell and
   macro-averaged over cells. In steady, a correct event blames no injectable source.
6. **P2-RQ1 secondary clause** (`analysis.rq1.more_likely`). For each pair: the share of pair-cell sessions whose p95
   is above the bound minus the larger single-cell share, with a bootstrap CI. It is reported, not used to label a
   pair relevant (the primary rule of ADR-0018 item 4 is unchanged). The paper says that an interaction contrast near
   0 means no super- or sub-additive effect on the log scale, not "no interaction".

## Consequences
- RQ2 can be answered with the same runs as RQ3 (`interaction_aware` records); no extra runs.
- Heat in RQ2 is visible only through the absolute thermal rule or the knowledge-base check, because its onset is
  iteration 0. Its detection delay is therefore about one window (W) by construction; the paper must say so and not
  compare it with the delay of drift or load.
- The attribution can only be as good as its surrogates. On Android 9 the load surrogate is indirect (CPU/wall
  ratio), so a lower U3_load accuracy on such devices is a limitation of the device, reported per device.
- The thresholds `window_iterations`, `width_log_ratio`, `temp_change_c`, `bg_cpu_change_pct`,
  `cpu_wall_change_pct`, the onset and load window of evaluation runs, `min_attribution_accuracy_pct` and
  `max_detection_delay_iterations` must be fixed from calibration traces before the RQ2/RQ3 campaign (rule 6:
  protocol freeze before data).
- Dev runs use dev defaults (W = 20, width 0.2, 2 °C, 25 %, 25 %) only so the app can be tested; they are not
  pre-registered values.
- Updated: protocol 2.0.0 draft (TBD count 24 → 27, none of them for RQ1), schema 1.3 (optional fields), app analyze
  step with 14 unit tests, `benchkit.rq2` (11 tests) and the RQ1 secondary measure (2 tests).
