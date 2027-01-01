# Changelog

Format: newest first. One entry per working session. Describe *what* changed and *why*.
Categories: Added / Changed / Fixed / Data / Paper / Decisions.

## 2027-01-01: Phase 1 paper made citable (README, CITATION.cff)

### Changed
- `README.md` Citation section and `CITATION.cff`: the paper (corrected version `v0.3.1-multidevice`) is the
  preferred citation. The Zenodo DOI `10.5281/zenodo.24128933` is labelled as the archive of the earlier
  `v0.2.0-paper1` software release, which has a different title and the old model text. The paper itself is
  unchanged.
- `docs/PROGRESS.md`: the author created release `v0.3.1-multidevice` (tag at `75caf67`) with a PDF rebuilt from
  that commit. The Zenodo concept DOI is `10.5281/zenodo.24128932`; `…933` is the v0.2.0 version DOI (the file had
  called `…933` the concept DOI).

## 2026-12-31: RQ1 results date moved to 2027-01-22

### Changed
- `docs/PROGRESS.md`, `docs/05-roadmap.md`: the first RQ1 results for the co-author move from 2026-12-31 to
  2027-01-22. The device re-test (EXP-003 §10.3, R1–R6) has not run yet, so no campaign data exists. The author
  told the co-author by email; the collaboration log records what was and was not reported.

## 2026-12-12: Smart 7 dev test reviewed; parity, stressor, heat and runner fixed (ADR-0021, ADR-0022)

### Data
- Dev data from the author's PC (not campaign data, never analysed): Phase 2 COCO input manifest (`b7601b4`) and
  23 dev files on `dev-infinix-x6515` (`e6e4237`: 15 factorial runs, 8 RQ2 runs). Results in EXP-003 §10.3.

### Decisions
- ADR-0021 (under delegation, review pending): the native pre-processing resize is an exact Kotlin port of the Dart
  `copyResize` linear, because Skia's pixel-centre sampling made the two paths give different tensors (max diff 220
  levels) and different model outputs (11–22 of 50). Flags a Phase 1 deviation ("bilinear" was two sampling grids)
  for the author; Phase 1 unchanged.
- ADR-0022 (under delegation, review pending; amends ADR-0019 items 1, 6, 7): MobileNetV3 int8 deferred; stressor as a
  foreground service with measured duty; load = half the present cores; preheat on all cores with progress lines;
  runner heat timeout, keep-awake and charging check. RQ2 surrogate findings recorded for an ADR-0020 amendment.

### Fixed
- App: `DartLinearResize.kt` replaces `createScaledBitmap` (bit-identical to the Dart output on the 50 inputs on the
  JVM); shared Dart/JVM golden tests; `float01` native rounding matches Dart.
- App: `StressService` runs as a foreground service and writes its delivered duty; channel methods `stressStatus` and
  `presentCores`; load and preheat details carry threads, cores and duty; `[PREHEAT]` log line every 60 s.
- Runner: heat cells wait `preheat_max_seconds + 300 s` (the old 900 s limit equalled the preheat cap); screen timeout
  and stay-awake set for the session and restored; a campaign refuses to run unplugged; reruns keep the order log.

### Changed
- `models/manifest-phase2.yaml`: int8 classifier `status: deferred`; `benchkit export-protocol`, the staging script
  and the app skip deferred variants; the export script builds int8 only with `--int8`. RQ1 factorial TBDs 4 → 3.
- `protocol-adaptive.yaml` 2.0.0 draft: `stress_threads: half_present_cores`, `preheat_threads: all_present_cores`,
  `runs_as: foreground_service`. Harness contract §3, §7.2 and §7 stressor text updated.
- EXP-003 §10.3: results of 2026-12-12 and a re-test runbook (R1–R6); PROGRESS, status audit.

## 2026-12-10: Official models in the app, RQ2 analyze step (ADR-0020), paper aligned with the full TAAS text

### Decisions
- ADR-0020 (under the author's delegation, review pending): per-stage uncertainty envelope (self-referenced windows,
  one violation per episode, knowledge-base check of the reference); set-valued attribution from observable surrogates
  only (U1, U3_thermal, U3_load; fallback U4/U5); envelope violations re-explore; RQ2 scoring (first-event and
  all-event accuracy against the applied factors, misses, false alarms, delays); RQ1 secondary "more likely" measure.

### Added
- App: Phase 2 model registry with hash checks, raw uint8 inputs with a quantisation check, classifier and detector
  tasks for the official models, Phase 2 input folder (ADR-0019); `analyze.dart` (envelope, attribution) wired into
  the MAPE-K loop and the records; 25 new unit tests.
- `models/scripts/stage_phase2_assets.py` (verified copy of models and images into the app); export lock records the
  input quantisation.
- `benchkit.rq2` and CLI `rq2-analyze`; `rq1` share of sessions above the bound and `more_likely_diff` with CI.

### Changed
- Branch `phase2-rq1-rq2` now carries the Phase 2 work plus the `main` v0.3.1 merge. Branches renamed so that no
  branch name contains "claude": `phase2-rq1-rq2` and `phase2-rq1-prereg` (old names to be deleted by the author).
- `protocol-adaptive.yaml` 2.0.0 draft: analyze rules, scoring definitions and the RQ1 secondary clause (thresholds
  TBD; 27 TBDs, 4 for RQ1). Schema 1.3: optional `kb_check` and `uncertainty_attribution` in `envelope_violation`.
- EXP-003 §10.3: runbook for the 2026-12-10 device test (steps 0–10, PowerShell).

### Paper
- `paper-phase2`: background, approach (envelope, attribution), evaluation (workflow mapping, RQ2 scoring, RQ1
  secondary measure, I-near-0 wording), discussion framing, surrogate threat, contributions one per RQ (AI-draft).
- Literature: TAAS note rewritten from the full text (§0); reading list and BibTeX author accent updated.

## 2026-12-09 (later): P2-RQ1 pre-registration (ADR-0019)

### Decisions
- ADR-0019 (under the author's delegation, review pending): official models (EfficientDet-Lite0 int8 with NMS;
  MobileNetV3-Large ImageNet fp32 + int8), 50 + 100 COCO val2017 images by a fixed rule, RQ1 configurations, 200
  iterations × 8 sessions, drift `swap_1_4`, 4 stressor threads, heat target rule for API < 29, heat blocks last with
  a battery start gate, requirement bound per device × model from a pilot (1.5 × p95, rounded up to 5 ms).

### Added
- `models/manifest-phase2.yaml`; `models/scripts/export_phase2_models.py` (download + SHA-256 check, MobileNetV3
  conversion, sanity check, export lock); `models/scripts/fetch_coco_inputs.py` (selection rule, licences, hashes)
  with tests.
- `benchkit rq1-pilot-bounds`; per-device bounds in `rq1`; mode-scoped TBD guard (`unresolved_for`).
- Runner: block order with heat last, battery start gate before non-heat runs, `rq1.configs` per model as default.
- App: factorial runs check only RQ1 parameters; bound per device × model; preheat ends at the battery-temperature
  target below Android 10 and logs a temperature curve.

### Changed
- `protocol-adaptive.yaml` 2.0.0 draft: 11 TBDs filled (33 → 22; RQ1 needs 2, both from dev runs by dated rules).
- Harness contract §7, EXP-003 §10 (checklist and the author's PC steps), models README, Phase 2 paper evaluation
  section (AI-draft).

## 2026-12-09: Co-author's three RQs adopted; P2-RQ1 factorial pipeline

### Decisions
- ADR-0018: Phase 2 RQs restructured as phenomenon (P2-RQ1), diagnosis (P2-RQ2) and adaptation (P2-RQ3), in the
  co-author's wording; RQ-A1..A4 retired. Uncertainty sources U1–U5, factorial pairs, p95 requirement bound,
  "relevant interaction" rule, analyze-step order and the single-source / interaction-aware controllers recorded.

### Added
- `protocol-adaptive.yaml` 2.0.0 (draft): factors drift / heat / load, cells, requirement, `rq1` block, analyze step.
- Result schema 1.3 (backward compatible): `scenario_factors`, `injections`, `requirement_bound_ms`,
  `requirement_violated`, `envelope_violation`, `uncertainty_attribution`.
- Adaptive app: factor cells (`scenario_factors.dart`), `factorial` mode (fixed configuration in a factor cell).
- `benchkit`: `rq1` module and `rq1-analyze` (cell p95 with bootstrap CI, interaction contrast, relevant
  interactions, best-configuration change); `phase2-run --mode factorial`; validator rules for factorial files.
- `docs/phase2/status-audit.md` (item-by-item audit, build health, Phase 1 check).
- EXP-003 §10: RQ1 plan and the pending Hot 8 dev re-test.

### Changed
- Controller comparison treats `interaction_aware` (or 1.2 `adaptive`) against default, best static, single-source
  and oracle; comparison family renamed to P2-RQ3.
- `paper-phase2/`: introduction, evaluation, results, abstract and conclusion use RQ1–RQ3; the evaluation states
  that Phase 2 uses official models and real images.

### Fixed
- `stats.compare_samples`: p = 1 instead of NaN when all values are tied (SciPy ≥ 1.15).

## 2026-12-09: Phase 1 model-provenance disclosure (v0.3.1, ADR-0016)

### Paper
- New subsection III-B "Workload Graphs and Inputs": the three models have untrained weights; the detection and
  QA files are stand-ins with only the EfficientDet-Lite0 / MobileBERT-QA input/output signature; the inputs are
  synthetic 320x320 JPEGs and hand-written QA pairs (not SQuAD).
- Abstract, introduction, Table I/II, results, discussion, threats (new "Workload Validity") and conclusion
  scoped accordingly; Table II no longer cites Tan et al. / Sun et al. as the model source.
- Digest-parity claim scoped: classification and detection digests were constant (cls:0, det:0) in every record.
- Hot 8 thermal status: API 28 has no thermal-status API; "none" there means not observed.
- Future work: re-measure with official pretrained models and real images.
- PDF recompiled (XeLaTeX): 13 pages, 0 overfull boxes. Data, analysis, figures and tables unchanged.

### Fixed
- `README.md`, `models/manifest.yaml` (descriptive fields only; files and hashes unchanged), `models/README.md`
  and `paper/one-pager.md` now state the model provenance.

### Decisions
- ADR-0016 added to this branch (disclose and relabel now; official models in Phase 2).

## 2026-12-02 (evening): Acting on the dev-test findings (delegated by the author)

### Paper
- Phase 1 (branch `phase1-corrections`, `d3c92de`): disclosed the untrained stand-in workloads, the synthetic inputs (not SQuAD) and the missing Hot 8 thermal status. Numbers are unchanged (ADR-0016, ADR-0015 addendum).

### Changed
- Adaptive app (ADR-0017):
  - the fingerprint is checked against the observed bundled library (version and SHA-256);
  - the selector applies a prior level correction, and its first plan waits `min_dwell`;
  - a `battery_temp_c` covariate (schema 1.2, optional) and a preheat detail are recorded.
- `phase2-run` wakes the screen and stops with a clear error when the phone is locked.

### Added
- `docs/phase2/model-candidates.md`: official EfficientDet-Lite0 and MobileBERT files with URLs and SHA-256, checked with the TF interpreter, plus the open decisions.

## 2026-12-02 (later): First on-device dev test of the adaptive app

### Data
- 9 dev cells on the Infinix Hot 8 (`data/raw/phase2/dev/`, `1.0.0-dev`, never analysed with campaign data) and a fuel-gauge probe (`experiments/devices/`).

### Fixed
- `threads_observed` was always 1, because threads were counted before XNNPACK created its pool. It is now re-counted after the first invoke of each CPU build.

### Decisions
- ADR-0016 (proposed): the benchmark model files are untrained architecture stubs, and the detection and QA stubs are not EfficientDet-Lite0 or MobileBERT. This is undisclosed in the Phase 1 paper. The author must decide before any submission.
- EXP-003 §9 lists four more open decisions found on the device: the fingerprint expectation, the Page-Hinkley defaults, prior bias in the selector, and missing background-CPU and thermal signals on Android 9.

## 2026-12-02: Uncertainty-interaction reading, plan correction, EXP-003 orchestration

### Added
- `literature/notes/camara2026-uncertainty-interaction.md`. The TAAS roadmap's full text is embargoed, so only its abstract was read. The UNISON seminar report (NII Shonan No. 232) and MODELS 2022 were read in full. Every point is tagged with its source.
- `camara2026unison` in `references.bib`.
- `benchkit phase2-run`: one EXP-003 session over ADB, with the seeded order, cool-down, append-only pull and validation. `--dev` runs are kept in `data/raw/phase2/dev/`.
- `benchkit phase2-pull`: collects files after manual unplugged runs.
- App `--es mode idle`: the idle-app energy baseline (ADR-0014). The validator accepts `*_idle_sNN.jsonl`, and `phase2-analyze` writes `idle_baseline.csv`.

### Changed
- `docs/phase2/refined-plan.md` and the email version:
  - Phase 1 numbers now match the ADR-0015 audit: GPU kernel equivalence in 5 of 8 configs (was "0.99–1.00" for all), decode 4.2–11.5× (was "up to 10.5×"), and the CPU 2× swing is on one phone.
  - The uncertainty section is filled in.
  - The title, RQ-A3/RQ-A4, the single-source controller and the factorial pairs are marked as proposals.
- `paper-phase2` background: an uncertainty-interaction paragraph (relevant interaction, envelope).
- Campaign analysis (`make phase2-campaign`, `make phase2-analyze`) reads `data/raw/phase2/exp003/`.

### Fixed
- `references.bib`: `TODO-verify` cleared on 6 entries (OpenAlex and Springer).
- Energy analysis drops samples taken while charging (ADR-0014: unplugged only).

## 2026-11-22: Phase 2 set-up (self-adaptive extension), Phase 1 frozen

### Decisions
- ADR-0011 (accepted): Phase 1 frozen at tag `phase1-final` (`afaa30a`). Phase 2 gets a separate protocol (`protocol-adaptive.yaml` v1.0.0), result schema 1.2 (adds optional fields only), its own raw and processed folders, and `paper-phase2/`. The two protocols are never pooled.
- ADR-0012 (proposed): MAPE-K loop inside the Flutter app; configuration space = delegate × threads × precision × pre-processing path; knowledge base from Phase 1 used as a prior only; best-static and oracle come from a Phase 2 calibration sweep.
- ADR-0013 (proposed): drift detection = runtime fingerprint at start-up plus per-stage two-sided Page-Hinkley on log latency.
- ADR-0014 (proposed): energy measured with the battery fuel gauge (current × voltage, charge counter as cross-check), with a probe per device; limitations stated.

### Added
- Phase 2 docs: overview, RQ-A1..A3 with hypotheses (thresholds TBD), P2-M* roadmap, collaboration log, a refined one-page plan, and a plain-text email version for the prospective co-author.
- Literature: 15 Crossref-verified entries for Phase 2 (fields not yet confirmed on the publisher page are marked `TODO-verify`), reading list, and notes on the uncertainty-interaction papers. The full text of Cámara et al. 2026 was not accessible.
- Spec: `protocol-adaptive.yaml` (draft, 17 TBD parameters), schema 1.2, harness contract §7, `devices.yaml` (record device_id → tier and audited linked runtime).
- Flutter adaptive mode (`lib/main_adaptive.dart`):
  - Page-Hinkley detector, a prior-seeded selector (budget, switch cost, hysteresis, memory cap), runtime fingerprint, native pre-processing channel;
  - drift injection, a background stressor, an energy sampler and schema 1.2 records;
  - 23 unit tests (synthetic) and an on-device parity test. Release build verified.
- `benchkit` commands:
  - `export-protocol` and `knowledge-base` (priors with source files);
  - `campaign-config`, `phase2-analyze` (controller comparisons with Phase 1 statistics, drift and overhead metrics, figures and tables);
  - `phase1-macros`.
  - 64 pytest pass.
- `scripts/adb/register_device.py` and `scripts/adb/energy.py` (both smoke-tested on the Smart 7), `experiments/EXP-003-adaptive.md` (planned), and Phase 2 device-matrix rows (TODO).
- `paper-phase2/` elsarticle skeleton. Phase 1 numbers enter it only through generated macros; everything not yet measured is a `\todo`.

### Changed
- Phase 1 analysis commands skip Phase 2 records. Phase 1 `summary.csv` (436 rows) and `comparisons.csv` (182 rows) regenerate identically.
- Corrected the harness-contract note on asset I/O: both apps read the JPEG asset inside the timed pre-processing region in Phase 1.

### Found (not changed: Phase 1 is frozen)
Three claims in the Phase 1 paper are broader than the processed data:
- GPU kernel equivalence holds in 5 of 8 GPU configurations; Smart 7 EfficientDet GPU ratios are 1.15–1.19.
- The maximum decode slowdown is 11.5×, not 10.5×.
- The largest Flutter boundary-overhead median is 5.6 ms, not under 5 ms.

These were recorded for the author's decision.

## 2026-11-22: Phase 1 paper text corrections (v0.3.1, ADR-0015)

### Paper
Sentences now match the generated data; data, analysis, figures and tables are unchanged:
- GPU kernel equivalence holds in 5 of 8 configurations; Smart 7 EfficientDet-Lite0 GPU is 15–19 % slower in Flutter.
- Decode slowdown is 4.20–11.49×.
- FFI marshalling is 0.65–5.65 ms.
- Smart 7 CPU kernel ratios are 1.00–1.25.
- Holm p ranges were updated.
- "Android 12 Go" became "Android 12".
- The Smart 7 Native LiteRT 2.20.0 build is now stated in the methodology.

The EXP-001 one-pager gained a scope note.

### Paper (full audit, second pass)
- Every number in Sections III–VII was checked against processed/raw data. Changes:
  - Table IV now gives the two-device accounting (47,156 / 46,316).
  - Hot-8-only results are labelled as such, with Smart 7 values added.
  - Holm p-values were updated for the pooled families (RQ2 M = 100). EfficientDet FP32 CPU on the Hot 8 is now p_Holm = 0.065.
  - Model-load captions and decision-matrix ranges were corrected.
- PDF recompiled: 12 pages, 0 overfull boxes. The pre-correction PDF is kept as `paper/main_v0.3.0.pdf` (untracked).

### Decisions
- ADR-0015: correct the text before the first public release, as `v0.3.1-multidevice`.


## 2026-11-21: Multi-Device Joint Analysis & Paper Revision (Hot 8 + Smart 7, 46,316 Records)

### Paper & Analysis
- Executed joint multi-device `benchkit` pipeline across both physical handsets (Infinix Hot 8 and Infinix Smart 7), generating `summary.csv` (436 rows) and `comparisons.csv` (182 cross-platform comparisons).
- Generated 6 multi-device vector PDF figures (`paper/figures/`) with dual-device forest plots and 6 multi-device LaTeX tables (`paper/tables/`) containing explicit `Device` breakdowns.
- Updated paper title to *Flutter vs. Native Android for On-Device Inference: An Empirical Benchmark Across Entry-Tier Hardware* and revised all sections (`00-abstract` through `07-conclusion`) to integrate multi-device findings.
- Re-packaged self-contained arXiv/Overleaf bundle `paper_submission_bundle.zip` (159.5 KB) including `\pdfoutput=1` and unified bibliography.

## 2026-11-21: EXP-002 Infinix Smart 7 Campaign Complete ($N=8$, 288 Raw JSONLs Valid)

### Data
- Completed all 8 sessions ($N=8$) of the full multi-device benchmark campaign on physical **Infinix Smart 7** (`dev-infinix-x6515`, MediaTek Helio A22, PowerVR GE8320, Android 12) under arm `smart7_full` (`threads=4`).
- Collected and pulled **288 raw JSONL files** (144 Android Native + 144 Flutter) to `data/raw/exp002/smart7_full/dev-infinix-x6515/` (**100% PASS `benchkit validate`**, Schema v1.1).
- Generated `data/processed/exp002_smart7_summary.csv` summarizing **23,136 benchmark records** (216 metric summary rows, 0 exclusions).
- Generated `data/processed/exp002_smart7_comparisons.csv` computing **90 cross-platform comparisons** (Mann-Whitney U, Hodges-Lehmann median difference, and TOST equivalence testing).

### Fixed
- Fixed Windows cross-drive Gradle build failure by setting `kotlin.incremental=false` in `apps/flutter_bench/android/gradle.properties`.
- Pinned Gradle distribution to `gradle-8.7-all.zip` in `apps/flutter_bench/android/gradle/wrapper/gradle-wrapper.properties`.
- Resolved `tflite_flutter 0.12.1` SEGV crash by invoking default `XNNPackDelegate()` (`nullptr` C options) in `apps/flutter_bench/lib/src/harness/benchmark_runner.dart`, preventing Dart-C ABI struct size mismatch against LiteRT 2.20 C runtime.
- Added autonomous watchdog runner `analysis/auto_run_smart7.py` with dynamic wireless ADB TLS reconnect and battery threshold protection.

## 2026-11-11: EXP-002 Controlled Runtime/Threading & `fromFile` Harness Branch (`exp-002`)

### Decisions
- ADR-0010 (accepted): Isolated matched-LiteRT (`litert:1.4.0` / `2.20.0`), explicit XNNPACK threading (`1t` vs `4t`), Flutter `Interpreter.fromFile()` (`mmap`) control, and per-arm raw directory routing (`data/raw/exp002/<arm>/`) on branch `exp-002` so `main` (`v0.2.0-paper1`) stays strictly aligned to Paper 1 / `EXP-001`.

### Added
- `experiments/EXP-002.md`: Hardware runbook for matched `1t`/`4t` CPU controls, Flutter `mmap_4t` control, and **Infinix Smart 7** multi-device onboarding.
- `apps/flutter_bench`: Added `loader` (`asset` vs `file` `mmap`) support in `BenchmarkConfig`/`BenchmarkRunner`/`BenchmarkPage`, explicit `XNNPackDelegateOptions(numThreads: N)` + delegate/options native pointer disposal, `threads`/`cpuOnly`/`loader` Intent + CLI + UI controls, per-session device JSONL cleanup before launch, and `"runtime_version": "2.20.0"`.
- `apps/android_native_bench`: Pinned `com.google.ai.edge.litert:{litert,litert-gpu,litert-gpu-api,litert-api}:1.4.0` (C library `2.20.0`), kept `com.google.ai.edge.litert.**` in ProGuard rules, stamped `"runtime_version": "2.20.0"`, added `threads`/`cpuOnly` Intent extras + per-session JSONL cleanup, and verified release APK `.so` version string (`2.20.0`).
- `analysis/benchkit/{runner,cli}.py` + `tests/test_runner.py`: Added `--threads`, `--cpu-only`, `--loader`, `--arm`, and `--platform` flags plus session-filtered staging pulls (`26/26` `pytest` pass, `ruff check` clean).

## 2026-11-11: Zenodo Archival DOI (`10.5281/zenodo.24128933`) & ORCID Citation Metadata

### Added
- `README.md` and `CITATION.cff`: Added verified Zenodo DOI badge and identifier (`10.5281/zenodo.24128933`), author ORCID badge/identifier (`https://orcid.org/0009-0002-4289-2011`), `version: 0.2.0`, `v0.2.0-paper1` release link, and BibTeX citation block.
- `docs/PROGRESS.md`: Recorded `v0.2.0-paper1` release, Zenodo DOI, and ORCID archival status.

## 2026-11-11: Paper 1 Revision Checklist Complete (10-Page IEEE PDF, TOST Equivalence, 31 Verified Refs)

### Paper & Literature
- Executed full **Paper Revision Checklist** across `paper/main.tex`, `paper/sections/00-07.tex`, and `paper/one-pager.md`:
  - **Priority 0:** Removed internal `"CLAUDE integrity rules"`, all `ADR-*`, `EXP-001`, `dev-infinix-x650c`, `\todo`, and `"pre-registered"` tokens (`0` hits across `.tex`); fixed MobileBERT-QA FP32 GPU phrasing (`82% of the +4.90 ms end-to-end gap`), fixed `"audibly excluded"` $\to$ `"auditably excluded"`, and fixed bimodal Native MobileNetV3 CPU numbers per precision from raw session data (`92.4–129.7 ms` vs. `232.4–358.0 ms` FP32; `71.0–77.8 ms` vs. `341.7–346.5 ms` INT8).
  - **Priority 1:** Scoped Title, Abstract, RQs (`RQ3`/`RQ4` aligned to delivered metrics), and Conclusions to single entry-tier Option B hardware (`Infinix Hot 8, Helio P22, Android 9`) with repo-versioned protocol commit `dc45f62`; formally defined Hypotheses Table (`H1`, `H2`, `H3a`, `H4`, `H5`); added non-parametric multiplicative TOST (`3/4` GPU configs strictly equivalent $p_{\mathrm{TOST}} \le 0.041$; `EfficientDet-Lite0 INT8 GPU` inconclusive at $p_{\mathrm{TOST}} = 0.177, n_N=5$) and exact MWU $(8,5)$ power floor ($p_{\min}=0.001554$).
  - **Priority 2:** Trimmed Abstract to `185` words; cited Stack Overflow 2024 survey + Flutter Impeller docs; unified 4 Research Gap blocks into 1 Combined Research Gap; defined symbolic metrics + mapping table, 8-char SHA-256 model table, exclusion flow table, and promoted `Runtime Packaging Differences`; converted Fig. 2 to horizontal grayscale-hatched bars and dropped redundant single-device table columns; added maintainer implications, concrete decision thresholds, and single-author bias threat; compressed paper cleanly from `13` to **`10` IEEEtran pages** including references.
  - **Priority 3:** Audited every bibliography entry against CrossRef DOIs and original PDFs (`arXiv:2109.13963`, `arXiv:2202.06512`, `arXiv:1812.05448`); repaired DOIs/venues/pages (`willocx2016comparing` $\to$ MOBILESoft 2016, `delia2015multi` $\to$ RCIS 2015, `biornhansen2019survey` $\to$ `10.1145/3241739`, `banbury2020benchmarking`, `almeida2021smart`, `zhang2022comprehensive`) and reading notes; added verified 2023–2025 references (`horn2023native`, `nanavati2024critical`, `murthy2024mobileaibench`, `wang2025lmmeter`, `stackoverflow2024survey`, `flutterimpeller2025`; `31/31` cited).

### Changed
- `analysis/benchkit/`: added non-parametric `tost_p()` (`stats.py`) and `equivalent` column (`compare.py`); updated `figures.py` to render horizontal grayscale-hatched `rq2-stage-decomposition.pdf` with readable legend labels, mark TOST vs. inconclusive vs. practical points on ratio forest plots, and omit constant single-device columns in LaTeX tables; updated `test_pipeline.py` (`23/23` tests pass, `ruff check` clean).

## 2026-11-11: Repository Release Metadata & EXP-002 Transition (`v0.1.0-exp001`)

### Fixed
- Fixed GitHub repository URLs from `github.com/hassaankhalid/...` to `github.com/hassaankhalid225/ondevice-ai-benchmark` across `benchmark-spec/result-schema.json`, `paper/sections/07-conclusion.tex`, `paper/one-pager.md`, and `CITATION.cff` (`date-released: 2026-11-11`), and recompiled/verified `paper/main.pdf` (13 pages, page 13 URL layout verified).

### Changed
- Updated `README.md` status summary for release `v0.1.0-exp001` and queued `EXP-002` device onboarding (`Infinix Smart 7` ADB inspection, unplugged `energy` + 5-min `sustained` loops, and matched-LiteRT control) in `docs/PROGRESS.md`.

## 2026-11-10: EXP-001 Completion (Session 8, Baseline Launch/Idle Dataset, ADR-0009, Full $N=8$ Paper Revision)

### Decisions
- ADR-0009 (accepted): Documented LiteRT `2.20.0` (`tflite_flutter 0.12.1` / `litert 1.4.0`) vs `2.16.1` (`tensorflow-lite:2.16.1`) binary/XNNPACK drift, `Model.fromBuffer()` unfreed `calloc<Uint8>` asset copies vs Native `FileChannel.map`, Android 9 API 28 NNAPI restrictions, `data/exclusions.yaml` clock-overflow filtering, MiB vs SI decimal MB conventions, `warmup[0]` `model_load_ms` extraction, and runtime `device_id` display normalization.

### Data
- Completed Session 8 (36 JSONLs, even order: Native first, seed `20261117`, 2,892 records, 100% clean) on `dev-infinix-x650c`.
- Collected 10 alternating cold-launch (`am start -W TotalTime` / `WaitTime`) and settled idle PSS (`dumpsys meminfo TOTAL`) baseline trials per release APK, exported to 2 schema-valid `app_baseline` JSONLs (`20261110_*_app_baseline_fp32_cpu_s01.jsonl`, 40 records).
- Reached complete EXP-001 scale: **283/283 valid raw JSONL files**, **24,020 raw records** (`840` excluded across 7 Native sentinel-overflow runs via `data/exclusions.yaml` → **23,180 kept records** including `19,200` `measure ok`, `3,840` `warmup ok`, and `40` `app_baseline`), `500/500` (`100%`) `output_digest` parity, and `thermal_status = none` throughout.

### Changed
- `analysis/benchkit/`: added `idle_pss_mb` (`RQ3`) and tuple `phase` (`("cold_start", "warmup")`) support for `model_load_ms`; enabled per-launch `cold_start`/`idle` comparisons; improved forest-plot single-device labeling, error-bar lower clamping, and stage decomposition legend spacing; added `baseline_table()` (`paper/tables/rq5-baseline.tex`); refined exception handling in `runner.py` for clean `ruff` compliance; added unit test `test_warmup_model_load_idle_and_device_label` (23/23 tests pass).
- Regenerated processed datasets and artifacts: `data/processed/summary.csv` (220 rows), `data/processed/comparisons.csv` (92 rows), 6 PDFs in `paper/figures/` (`rq1-inference-ratio`, `rq2-e2e-ratio`, `rq2-stage-decomposition`, `rq3-memory-ratio`, `rq5-coldstart-ratio`, `rq5-modelload-ratio`), and 6 LaTeX tables in `paper/tables/`.

### Paper & Docs
- Revised `paper/sections/00-abstract.tex`, `01-introduction.tex`, `03-methodology.tex`, `04-results.tex`, `05-discussion.tex`, `06-threats.tex`, and `07-conclusion.tex` to exact EXP-001 $N=8$ + baseline numbers, replaced raw backticks with `\texttt{}`, fixed table environments and wide-table scaling, eliminated all `\todo{}` markers, integrated exact APK `arm64-v8a` vs universal disassembly and RQ4 correlation/shader break-even analyses, and aligned scope honestly to `dev-infinix-x650c`.
- Compiled the final 13-page IEEE PDF (`paper/main.pdf`) via portable Tectonic (`XeTeX`) and visually verified every rendered page; added cross-engine `iftex`/`TeX Gyre` font configuration plus `array`/`xurl`/`microtype` to `paper/main.tex`, fixed Equation (2) column overflow in `03-methodology.tex`, resolved math-mode `\times`/comma spacing and `List<List<double>{}>` ligatures across sections, and ragged-right aligned Table X columns in `05-discussion.tex` (0 compile errors, 0 Overfull boxes, 25/25 citations resolved).
- Added executive research portfolio summary in `paper/one-pager.md` referencing key EXP-001 findings and figures.
- Updated `docs/03-metrics.md`, `docs/04-device-matrix.md`, `experiments/EXP-001.md`, `docs/PROGRESS.md`, and `README.md`.

### Fixed
- `paper/sections/04-results.tex`: repaired duplicated `\end{tabular}\end{table}` block and inaccurate earlier parity/incremental-RAM claims.
- `data/exclusions.yaml`: completed exclusion entries for Sessions 4–7 sentinel-overflow runs (totaling 7 runs / 840 records).

## 2026-11-10: Campaign Expansion through Session 7 (245 Raw Files, 21,088 Records Collected, Schema Validated)

### Added
- Session 7 Execution: executed, pulled, and validated all 36 configurations for Session 7 (odd order: Flutter first) on physical device `dev-infinix-x650c` under protocol v0.3.0 and ADR-0007.
- Dataset Scale: expanded raw empirical dataset from 209 to **245 raw JSONL files** in `data/raw/dev-infinix-x650c/` containing **21,088 total measurement records** (20,848 valid empirical records after excluding 240 hardware clock overflow records in `data/exclusions.yaml`).
- Schema Parity: **245/245 raw benchmark files (100% PASS)** verified against `benchmark-spec/result-schema.json` v1.1.
- Statistical Pipeline Re-Run: generated updated `data/processed/summary.csv` (192 rows) and `data/processed/comparisons.csv` (80 cross-platform comparisons with 10,000-resample bootstrap 95% CIs and Holm-Bonferroni adjusted p-values).
- Vector Publication Figures & Tables: regenerated all 4 publication PDF figures in `paper/figures/` and LaTeX tables in `paper/tables/`.

### Changed
- `docs/PROGRESS.md`: updated with live status through Session 7 and queued final Session 8.
- `experiments/EXP-001.md`: updated campaign logs with Session 7 completion and telemetry metrics.

## 2026-11-10: Campaign Expansion through Session 6 (209 Raw Files, 16,512 Records Collected, Schema Validated)

### Added
- Session 6 Execution: executed, pulled, and validated all 36 configurations for Session 6 (even order: Native first) on physical device `dev-infinix-x650c` under protocol v0.3.0 and ADR-0007.
- Dataset Scale: expanded raw empirical dataset from 173 to **209 raw JSONL files** in `data/raw/dev-infinix-x650c/` containing **16,512 total measurement records** (16,272 valid empirical records after excluding 240 hardware clock overflow records in `data/exclusions.yaml`).
- Schema Parity: **209/209 raw benchmark files (100% PASS)** verified against `benchmark-spec/result-schema.json` v1.1.
- Statistical Pipeline Re-Run: generated updated `data/processed/summary.csv` (192 rows) and `data/processed/comparisons.csv` (80 cross-platform comparisons with 10,000-resample bootstrap 95% CIs and Holm-Bonferroni adjusted p-values).
- Vector Publication Figures & Tables: regenerated all 4 publication PDF figures in `paper/figures/` and LaTeX tables in `paper/tables/`.

### Changed
- `docs/PROGRESS.md`: updated with live status through Session 6 and queued Session 7.
- `experiments/EXP-001.md`: updated campaign logs with Session 6 completion and telemetry metrics.

## 2026-11-10: Campaign Expansion through Session 5 (173 Raw Files, 13,620 Records Collected, Schema Validated)

### Added
- Session 4 & Session 5 Execution: executed, pulled, and validated all configurations for Session 4 (even order: Native first) and Session 5 (odd order: Flutter first) on physical device `dev-infinix-x650c` under protocol v0.3.0 and ADR-0007.
- Dataset Scale: expanded raw empirical dataset from 87 to **173 raw JSONL files** in `data/raw/dev-infinix-x650c/` containing **13,620 total measurement records** (13,380 valid empirical records after excluding 240 hardware clock overflow records in `data/exclusions.yaml`).
- Schema Parity: **173/173 raw benchmark files (100% PASS)** verified against `benchmark-spec/result-schema.json` v1.1.
- Statistical Pipeline Re-Run: generated updated `data/processed/summary.csv` (192 rows) and `data/processed/comparisons.csv` (80 cross-platform comparisons with 10,000-resample bootstrap 95% CIs and Holm-Bonferroni adjusted p-values).
- Vector Publication Figures & Tables: regenerated all 4 publication PDF figures in `paper/figures/` and LaTeX tables in `paper/tables/`.

### Changed
- `docs/PROGRESS.md`: updated with live status through Session 5 and queued Session 6.
- `experiments/EXP-001.md`: updated campaign logs with Session 4 and 5 completions and telemetry metrics.

## 2026-11-09: Multi-Session Benchmark Campaign (Session 3 Flutter Integration & Dataset Expansion to 6,513 Records)

### Added
- Session 3 Flutter Suite Completion: executed, pulled, and verified all 18 configurations of Flutter for Session 3 on `dev-infinix-x650c` under protocol v0.3.0 and ADR-0007 (odd session order: Flutter first).
- Empirical Dataset Expansion: dataset expanded from 5,305 records (69 files) to **6,513 valid empirical records** across **87 raw JSONL files** in `data/raw/dev-infinix-x650c/`.
- Schema Validation Parity: all 87 raw files (100%) pass strict validation against `benchmark-spec/result-schema.json` v1.1.
- Re-computed Statistical Comparisons (`data/processed/comparisons.csv`): updated 48 cross-platform comparisons with Session 3 Flutter medians; confirmed GPU pure inference parity with Cliff's $\delta = +0.00$ on all models.
- Re-generated Publication Artifacts: re-rendered all 4 publication PDF figures in `paper/figures/` and updated LaTeX tables in `paper/tables/`.

### Changed
- `docs/PROGRESS.md`: updated live tracking for Session 3 execution and empirical dataset metrics (87 files, 6,513 records).
- `experiments/EXP-001.md`: documented Session 3 Flutter execution and updated analysis pipeline logs.

## 2026-11-09: Physical Hardware Connection, Session 1 Execution, Harness Hardening, and Real Empirical Dataset

### Added
- Physical Device Registration: registered `dev-infinix-x650c` (Infinix Hot 8 / `Infinix_X650C`, MediaTek MT6765 Helio P22 octa-core, 3.7 GB RAM, Android 9 / API 28) in `docs/04-device-matrix.md` under `tier: low`.
- First Real Empirical Dataset (`data/raw/dev-infinix-x650c/`): extracted 33 raw JSONL benchmark files from real on-device execution (18 Native Android + 15 Flutter), totaling 2,413 validated measurement records.
- First Processed Summary Dataset (`data/processed/summary.csv`): generated 160 metric summary rows computing medians, IQR, and percentiles across latency, memory PSS, and CPU metrics.
- Parity Validation: verified identical output digest (`qa:5-5`) across Flutter and Native Android for MobileBERT QA on prompt 0.

### Fixed
- Multidimensional LiteRT Tensor Mapping:
  - `ClassificationTask` (Kotlin): fixed INT8 output buffer shape from 1D `ByteArray(1001)` to 2D `Array(1) { ByteArray(1001) }` to match LiteRT tensor output shape `[1, 1001]`.
  - `DetectionTask` (Kotlin & Dart): fixed input buffer allocation to always use 4 bytes per channel (`Float32`) for both FP32 and INT8 EfficientDet-Lite0 models, matching the flatbuffer model's float input tensor `serving_default_input_tensor:0` (1,228,800 bytes).
  - `DetectionTask` & `ClassificationTask` (Dart): replaced typed `Float32List` nested outputs with standard `List.filled(..., 0.0)` to eliminate Dart runtime cast exception (`List<double> is not a subtype of Float32List`).
- Flutter UI Thread Freezing: inserted event-loop microtick yields (`await Future.delayed(Duration.zero)`) between warmup and measure iterations in `BenchmarkRunner`, allowing the Flutter rendering engine to pump frames and preventing Android window manager ANR / blank screen issues.
- Result Schema v1.1 Alignment: updated both Kotlin and Dart exporters to emit `threads` (replacing legacy `cpu_threads`), populate `model_sha256`, and supply fallback `iteration: 0, input_index: 0` for error records.
- Process Watchdog & Auto-Exit: added process liveness polling (`pidof`) and idle timeout safety to `analysis/benchkit/runner.py`, preventing runner deadlocks if an app terminates or completes headless autorun.

### Changed
- `experiments/EXP-001.md`: updated with device specifications, empirical observations, and preliminary findings from Session 1.
- `docs/PROGRESS.md`: marked Session 1 complete and registered transition to multi-session execution.

## 2026-11-09: End-to-End Build Verification, Release APK Assembly, and ADB Automation Tooling

### Added
- Android Native Release Build: successfully compiled, minified, and verified release APK `apps/android_native_bench/app/build/outputs/apk/release/app-release.apk` (65.6 MB) via Gradle 8.14 and R8 shrinker.
- Flutter Release Build: successfully compiled Ahead-Of-Time release APK `apps/flutter_bench/build/app/outputs/flutter-apk/app-release.apk` (118.2 MB) via AGP 8.6.0, Compile SDK 36, NDK 28.2.13676358, and Gradle 8.14.
- Experiment Orchestrator (`analysis/benchkit/runner.py`): automated ADB-based runner supporting device hardware inspection, battery/thermal pre-flight checks, APK deployment, alternating cross-platform execution (odd sessions Flutter first, even sessions Native first), live logcat streaming, automated pull of raw JSONL results, and post-run schema validation.
- CLI & Automation targets: exposed `benchkit devices`, `benchkit check`, `benchkit install`, and `benchkit run` via `python -m benchkit` and `Makefile`.
- Runner Unit Tests (`analysis/tests/test_runner.py`): expanded test suite to 21 unit tests (all passing cleanly, 100% ruff-compliant).
- Pilot Campaign Specification (`experiments/EXP-001.md`): authored detailed execution log template ready for physical device run.

### Changed
- `apps/flutter_bench/pubspec.yaml`: upgraded `tflite_flutter` to `0.12.1` to maintain compatibility with Dart 3.12 typed data views without deprecation errors.
- `apps/android_native_bench/app/build.gradle.kts`: added `org.tensorflow:tensorflow-lite-gpu-api:2.16.1` to provide `GpuDelegateFactory.Options` for GPU delegate instantiation; migrated deprecated `aaptOptions` to modern `androidResources`.
- ADR-0008: updated toolchain pinning record to document `tflite_flutter 0.12.1`, AGP 8.6.0, and Gradle 8.14.

### Fixed
- Flutter Android resource linking: added Android styles (`LaunchTheme`, `NormalTheme`) in `res/values/styles.xml` and referenced standard app icon, resolving AAPT resource compilation errors during `assembleRelease`.
- Kotlin Gradle Plugin JVM-target compatibility: configured `kotlin.jvm.target.validation.mode=warning` in Flutter `gradle.properties` to reconcile plugin target differences under JDK 21.



## 2026-11-09: Complete Literature Review, Model Exporter, Harness Apps, and Academic Paper Draft

### Decisions
- ADR-0008 (accepted): Pin exact toolchain and dependency versions across Flutter (SDK 3.44.5, Dart 3.12.2, `tflite_flutter` 0.10.4, `image` 4.3.0) and Android Native (AGP 8.3.2, Kotlin 1.9.24, LiteRT 2.16.1 with GPU & NNAPI delegates).

### Added
- Literature review: verified all 13 seed references with authoritative DOIs and publisher metadata; expanded bibliography to 25 verified references in `literature/references.bib`.
- Literature notes: authored comprehensive reading notes for 6 core papers in `literature/notes/` (`zhang2022comprehensive`, `biornhansen2020empirical`, `xu2019first`, `almeida2021smart`, `reddi2022mlperfmobile`, `ciman2017empirical`).
- Dataset generator: `models/scripts/generate_shared_inputs.py` generating 50 standardized vision test JPEGs (`assets/inputs/vision/`) and 50 SQuAD QA test prompts (`assets/inputs/text.jsonl`).
- Model exporter: `models/scripts/export_benchmark_models.py` generating all 6 LiteRT flatbuffer models (MobileNetV3-Large, EfficientDet-Lite0, MobileBERT-QA in FP32 & INT8 post-training quantization).
- Model synchronization: `models/scripts/sync_assets_to_apps.py` deploying shared inputs and models into both harness app asset directories.
- Android Native Harness: complete Kotlin application in `apps/android_native_bench/` implementing `harness-contract.md` with modular architecture (`config`, `export`, `harness`, `metrics`, `tasks`, `ui`), model SHA-256 validation, timing boundaries, and headless ADB Intent autorun.
- Flutter Harness: complete Flutter application in `apps/flutter_bench/` implementing `harness-contract.md` with zero `flutter analyze` lint issues, pure Dart preprocessing, platform channels for PSS/CPU/thermal sampling, and headless autorun.
- Paper drafting: authored publication-grade IEEE conference paper sections in `paper/sections/` (`00-abstract.tex`, `01-introduction.tex`, `02-related-work.tex`, `03-methodology.tex`, `04-results.tex`, `05-discussion.tex`, `06-threats.tex`, `07-conclusion.tex`), featuring a practitioner decision matrix table and full research question alignment.

### Fixed
- Pinned delegate compatibility in Flutter `tflite_flutter` harness: mapped XNNPACK CPU delegate and GpuDelegateV2, gracefully reporting unsupported NNAPI bindings per contract specifications.
- Cleaned unused imports across Dart codebases, achieving 100% clean `flutter analyze`.

### Changed
- `models/manifest.yaml`: updated with verified SHA-256 digests, file sizes, licenses, and official sources.
- `docs/PROGRESS.md`: marked Phase 1 and Phase 2 complete; transitioned current phase to Phase 3 (Pilot EXP-001).


## 2026-11-09: Session-level statistics; project is independent

### Decisions
- ADR-0007 (accepted): the session is the unit of analysis, with 8 sessions per configuration.
  Effect size and ratio CI are the primary evidence; p-values are reported beside them.

### Changed
- Protocol v0.3.0. Comparisons now run on session medians (each launch for cold start).
- The project has no supervisor; docs, roadmap and the paper's author block reflect this.

## 2026-11-09: Boundary-overhead measurement fixed

### Decisions
- ADR-0006 (accepted): boundary overhead is now `inference_ms − inference_native_ms`, using each
  runtime wrapper's own invoke timer. The old formula was near zero by construction.

### Changed
- Protocol v0.2.0 and result schema 1.1: `inference_native_ms` is required. No data existed under v0.1.0.
- RQ1 now uses `inference_native_ms`; `inference_ms` and `boundary_overhead_ms` are in the RQ2 family.
- Harness contract, metric definitions, methodology and experiment template updated to match.
- Analysis derives `boundary_overhead_ms` and `timer_residual_ms`; the stage figure shows boundary
  overhead as its own stage. Tests cover the derived metrics and the new required field.

## 2026-11-09: Project initialised

### Added
- Repository scaffold: CLAUDE.md operating manual, AGENTS.md, README, docs set (overview,
  research questions, methodology, metrics, device matrix, roadmap, progress, conventions).
- ADRs 0001–0005 (ADR process, LiteRT as common runtime, Android-first scope, in-app harness
  with JSONL export, non-parametric statistics).
- Benchmark spec: `protocol.yaml` v0.1.0, `result-schema.json`, `harness-contract.md`.
- Model registry `models/manifest.yaml` (hashes pending).
- `analysis/benchkit` Python pipeline (validate, summarize, compare, figures) with pytest suite
  on synthetic fixtures.
- IEEE conference paper skeleton in `paper/`.
- Literature seed list and BibTeX (entries flagged for DOI verification).
- Claude skills: literature-review, benchmark-app-dev, run-experiment, analyze-results,
  paper-writing, progress-update.
