# 01 · Research Questions & Hypotheses

Hypotheses are written **before** data collection (pre-registration style) so the analysis
can't be bent to fit results. If a hypothesis changes, record it in an ADR. Never edit history.

## RQ1: Inference latency
*Is there a statistically and practically significant difference in pure inference latency
(the runtime invoke call only, `inference_native_ms`, ADR-0006) between Flutter and native apps for
the same model, delegate and device?*

- **H1₀:** No difference in median inference latency.
- **H1₁:** Flutter median inference latency differs from native.
- *Expectation:* small or no difference, because both call the same C runtime. Overhead should be
  mostly outside the kernel. A null result here is a **valid and useful finding**.

## RQ2: End-to-end latency and its decomposition
*How much of the end-to-end time (input → result) differs, and which stage accounts for it?*

- **H2₁:** Flutter end-to-end latency is higher than native, and the gap is driven by
  preprocessing and tensor marshalling, not by inference.
- Stages measured: `preprocess_ms`, `inference_ms`, `inference_native_ms`, `postprocess_ms`,
  `end_to_end_ms` (boundary overhead = `inference_ms − inference_native_ms`, ADR-0006).

## RQ3: Resource cost
*Do Flutter apps use more memory (PSS), CPU, and energy for the same workload?*

- **H3a₁:** Flutter peak/steady PSS is higher (Dart VM + engine baseline). Report both absolute
  and *delta over idle app baseline*.
- **H3b₁:** Energy per inference differs. Measured as battery-drain proxy (see `03-metrics.md`).

## RQ4: Interaction effects
*Does the Flutter–native gap depend on model size/type, precision (FP32/INT8), delegate
(CPU/GPU/NNAPI), or device tier?*

- **H4₁:** The relative gap shrinks as model compute grows (fixed overhead amortised).
- **H4₂:** The gap is largest on low-end devices.

## RQ5: Startup and footprint
*What is the cold-start time to first inference and the app size delta?*

- **H5₁:** Flutter has longer cold start to first inference and a larger binary.

## Analysis mapping
| RQ | Primary metric(s) | Test | Effect size |
|---|---|---|---|
| RQ1 | `inference_native_ms` | Mann–Whitney U (per config) | Cliff's δ + median ratio with bootstrap 95% CI |
| RQ2 | stage times | same, per stage | share of gap per stage |
| RQ3 | `pss_mb`, `cpu_pct`, energy | same | Cliff's δ |
| RQ4 | ratio Flutter/native | trend across configs (Spearman ρ vs model FLOPs) | ρ with CI |
| RQ5 | `cold_start_ms`, size | Mann–Whitney U / descriptive | Cliff's δ |

All tests use one median per session (each launch for cold start), per ADR-0007.
Multiple comparisons: Holm–Bonferroni within each RQ family. α = 0.05.
Practical significance: |Cliff's δ| ≥ 0.33 (medium) **and** the ratio's 95% CI lies outside [0.95, 1.05].
This is the primary evidence; Holm-adjusted p-values are reported beside it.

---

# Phase 2: Self-adaptive extension (P2-RQ1..P2-RQ3)

Phase 1 RQ1..RQ5 and H1..H5 above are frozen. Phase 2 uses the ids `P2-RQ1..P2-RQ3` in the repo (in
`paper-phase2/` they are simply RQ1–RQ3). The RQs are the co-author's wording of 2026-12-04, adopted verbatim
(ADR-0018). They replace RQ-A1..RQ-A4, whose ids are retired. Thresholds marked **TBD** are fixed by the author
**before** the campaign (pre-registration), recorded with a date here and in an ADR, and never changed after data
is seen.

Definitions:
- **Uncertainty sources:** U1 dependency-induced drift, U2 device heterogeneity, U3 runtime environment (thermal,
  background load, memory pressure), U4 knowledge-model error, U5 monitoring noise (ADR-0018).
- **Configuration** = (delegate, threads, precision, preprocess_path); see `benchmark-spec/protocol-adaptive.yaml`.
- **Factor cell** = set of active factors among {drift, heat, load}: `steady`, `drift`, `heat`, `load`,
  `drift+heat`, `drift+load`, `heat+load` (the triple is optional).
- **Requirement** = p95 of `end_to_end_ms` ≤ **bound** per model (**TBD**, `requirement.p95_bound_ms`). A run's p95 is
  computed per session; the cell's p95 is the median of session p95s with a bootstrap 95 % CI.
- **Controllers:** `default`, `best_static`, `single_source` (latency only), `interaction_aware` (full loop),
  `oracle` (offline per-cell best; upper bound, not deployable).

## P2-RQ1 (phenomenon; Monitor)
*How do runtime uncertainties (device heterogeneity, dependency drift, thermal stress, background load) affect
on-device inference pipelines, individually and in pairs, and which interactions cause violations that single-source
analysis misses?*

Design: fixed configurations (the calibration set) × factor cells × device × model, re-measured with the official
pretrained models and real images (ADR-0016). No adaptation loop is needed.

- **H-P2.1a (best static changes):** the configuration with the lowest median `end_to_end_ms` in `steady` is not the
  best in at least one other factor cell, on at least one device–model combination.
- **H-P2.1b (relevant interactions exist):** at least one (device, model, configuration, pair) has a requirement
  violation in the pair cell (CI lower limit above the bound) while neither single-factor cell violates it.
- **H-P2.1c (non-additivity):** for at least one pair, the interaction contrast on log medians
  `I = log m(AB) − log m(A) − log m(B) + log m(steady)` has a bootstrap 95 % CI that excludes 0.
- Either outcome of H-P2.1b is reported: if relevant interactions are rare, that supports pruning to pairs.

## P2-RQ2 (diagnosis; Analyze)
*Can the adaptation loop attribute an observed deviation to its source or combination of sources at runtime, and
how accurately and quickly?*

Analyze order: fingerprint first (U1 without timing), then windowed per-stage residuals against the envelope, then
attribution (ADR-0018). Ground truth = the injected factor set and its onset.

- **H-P2.2a:** drift that changes the runtime fingerprint is attributed to U1 at start-up (0 inferences).
- **H-P2.2b:** attribution accuracy (macro-averaged over factor cells, set-valued match) ≥ **TBD** %.
- **H-P2.2c:** detection delay after onset ≤ **K = TBD** inferences; false attributions in `steady` below **TBD** per
  1,000 inferences; in particular, heat mistaken for drift (U3 → U1) is reported separately.

## P2-RQ3 (adaptation; Plan/Execute)
*Does interaction-aware adaptation improve latency, memory and energy over the default, best static, and
single-source adaptive configurations, and at what overhead?*

- **H-P2.3a:** `interaction_aware` has a lower requirement-violation rate than `single_source` in the pair cells on
  at least **N = TBD** of **M = TBD** device–model combinations.
- **H-P2.3b:** `interaction_aware` is not practically worse than `best_static` in `steady` (TOST ±**TBD** %).
- **H-P2.3c (cost):** loop overhead (monitor + analyze + plan per inference) < **X = TBD** % of the median
  end-to-end latency on every device; memory overhead < **TBD** MiB; executed-switch costs reported separately.

## Analysis mapping (Phase 2)
| RQ | Primary metric(s) | Test | Effect size |
|---|---|---|---|
| P2-RQ1 | session p95 and median of `end_to_end_ms` and stages, per cell | violation = bootstrap CI of the cell p95 above the bound; relevant interaction rule above | interaction contrast `I` with bootstrap CI; best-config change |
| P2-RQ2 | attribution accuracy, detection delay (inferences, ms), false attributions per 1,000 | descriptive per injection, bootstrap CI across sessions | – |
| P2-RQ3 | violation rate, `end_to_end_ms`, `pss_mb`, energy per inference, `loop_overhead_ms` | Mann–Whitney U on session medians, controller vs each baseline, Holm per family | Cliff's δ + median ratio with bootstrap 95 % CI; TOST for equivalence |

Statistical standards are the same as Phase 1 (ADR-0005, ADR-0007): session medians (and session p95s) as the unit,
Holm–Bonferroni per RQ family, α = 0.05, practical significance = |δ| ≥ 0.33 and ratio CI outside [0.95, 1.05].
Phase 1 and Phase 2 data are never pooled (different protocols).

## Superseded (kept for history)
- 2026-11-21 plan: RQ-A1 whole-pipeline benefit, RQ-A2 drift detection, RQ-A3 overhead.
- 2026-12-04 refined plan: RQ-A1..A4 (A3 relevant interactions, A4 overhead).
Mapping: A2 + the attribution part of A3 → P2-RQ2; A1 + the controller comparison of A3 + A4 (as a cost) → P2-RQ3;
the interaction question of A3 → P2-RQ1.
