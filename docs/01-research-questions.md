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

# Phase 2: Self-adaptive extension (RQ-A1..RQ-A3)

Phase 1 RQ1..RQ5 and H1..H5 above are frozen. Phase 2 questions use the prefix `A` so IDs never
clash. Thresholds marked **TBD** are fixed by the author **before** the Phase 2 campaign starts
(pre-registration), recorded with a date here and in an ADR, and never changed after data is seen.

Definitions used below:
- **Configuration** = (delegate, threads, precision, preprocess_path); see `benchmark-spec/protocol-adaptive.yaml`.
- **Device–model combination** = one device × one model (task).
- **Controllers:** `default` (what a developer gets out of the box), `best_static` (best fixed
  configuration per device–model, chosen from the offline calibration sweep), `adaptive` (MAPE-K
  loop), `oracle` (offline per-scenario best; an upper bound, not deployable). See ADR-0012.

## RQ-A1: Whole-pipeline adaptation
*How much does pipeline-level adaptation (delegate, threads, precision, and whether
pre-processing runs in Dart or natively) improve end-to-end latency and memory compared with the
default and the best static configuration, across devices and scenarios?*

- **H-A1₁:** The adaptive controller has lower median end-to-end latency than `best_static` (practically
  significant, rule below) on at least **N = TBD** of **M = TBD** device–model combinations in the
  non-steady scenarios (drift-injected, background-load, thermal), and is not practically worse
  than `best_static` in the steady scenario (equivalence within ±**TBD** %).
- **H-A1b₁:** Adding the pre-processing path to the adaptation space (whole pipeline) gives a
  larger improvement over `default` than adapting the model configuration alone, for vision models.
- *Expectation from Phase 1:* the largest gains come from moving vision pre-processing out of Dart;
  for MobileBERT-QA the gain should be small because tokenization is cheap.

## RQ-A2: Dependency drift as runtime uncertainty
*Can the app detect dependency-induced drift at runtime (a changed LiteRT version or thread
default), and how quickly does it recover by re-adapting?*

- **H-A2₁:** Drift that changes the runtime fingerprint is detected at start-up (0 inferences).
- **H-A2₂:** Drift that does not change the fingerprint but changes latency is detected within
  **K = TBD** inferences after injection, with a false-alarm rate below **TBD** per 1,000 inferences
  in the steady scenario.
- **H-A2₃:** After detection, the controller returns to within ±**TBD** % of the post-drift
  oracle latency within **TBD** inferences.

## RQ-A3: Overhead of the adaptation loop
*What overhead does the MAPE-K loop add, especially on entry-tier devices?*

- **H-A3₁:** Loop overhead (monitor + analyze + plan per inference, excluding executed switches)
  is below **X = TBD** % of the median end-to-end latency on every device.
- **H-A3₂:** Memory overhead of the loop (adaptive vs best_static at the same configuration) is
  below **TBD** MiB.
- Reported separately: the one-off cost of each executed switch (interpreter rebuild, delegate init).

## Analysis mapping (Phase 2)
| RQ | Primary metric(s) | Test | Effect size |
|---|---|---|---|
| RQ-A1 | `end_to_end_ms`, `pss_mb`, energy per inference | Mann–Whitney U on session medians, adaptive vs each baseline, per device × model × scenario | Cliff's δ + median ratio with bootstrap 95% CI; TOST for equivalence |
| RQ-A2 | detection delay (inferences, ms), false alarms per 1,000 inferences, recovery time | descriptive per injection + bootstrap CI across sessions | – |
| RQ-A3 | `loop_overhead_ms` share of `end_to_end_ms`, switch cost | descriptive, bootstrap CI | – |

Statistical standards are the same as Phase 1 (ADR-0005, ADR-0007): session medians as the unit,
Holm–Bonferroni per RQ family, α = 0.05, practical significance = |δ| ≥ 0.33 and ratio CI outside
[0.95, 1.05]. Phase 1 and Phase 2 data are never pooled (different protocols).
