# PROGRESS: Live Status

> **Update this file at the end of every working session.** It is the first thing the next
> person or agent reads. Keep "Next actions" concrete (a stranger should be able to start on it).

**Last updated:** 2027-01-01 · **Current phase:** Phase 2 (self-adaptive extension). Three RQs (P2-RQ1 phenomenon, P2-RQ2 diagnosis, P2-RQ3 adaptation; ADR-0018). First dev device test with the official models on the Smart 7 (2026-12-12): parity failed and the stressor/heat did not deliver their dose; both fixed in code (ADR-0021, ADR-0022), **device re-test pending**; no Phase 2 campaign data yet · **Protocols:** v0.3.0 (Phase 1, frozen) · v2.0.0 (Phase 2, `protocol-adaptive.yaml`, **draft**, 26 TBDs; RQ1 needs 3: the bound and heat target by dated rules, the MobileNet fp32 hash from the author's export lock; MobileNet int8 deferred, ADR-0022) · **Branch:** `phase2-rq1-rq2` (pushed; old `claude/*` names may be deleted on GitHub by the author) · **Audit:** `docs/phase2/status-audit.md`

## Current focus
Phase 1 is frozen at `v0.3.0-multidevice` (`afaa30a`; the tag `phase1-final` named in ADR-0011 was never created). The checksums of 604 frozen files are in
`docs/phase2/phase1-freeze.sha256`; verify with `sha256sum -c docs/phase2/phase1-freeze.sha256` (on Linux, 5 files show FAILED only because their hashes were taken from Windows CRLF copies; content equals the tag, see `docs/phase2/status-audit.md`).

Phase 2 turns the static decision matrix into a self-adaptive MAPE-K loop in the Flutter app (whole-pipeline
adaptation plus dependency drift as runtime uncertainty). It will be evaluated on 4–6 devices with energy, for a
journal paper (JSS / IST; TAAS if strong). The spec, app code, analysis pipeline, scripts and paper skeleton
exist. **No Phase 2 data exists yet.**

## Next actions (in order)
0. [x] **Phase 1 correction released (2026-12-09, author approved the v0.3.1 PDF):** `phase1-corrections` and `main`
   fast-forwarded to `75caf67` (README status points to v0.3.1 and states the model caveat; raw data unchanged).
   Tag `v0.3.1-multidevice` is created locally but **not yet on GitHub** (the cloud session cannot push tags): the
   author pushes it. Still open: a GitHub release / Zenodo version for v0.3.1 if wanted (author's decision).
   **2027-01-01 (author needs to cite the paper elsewhere):** GitHub still has only the tags v0.1.0, v0.2.0 and
   v0.3.0, so the README link to the v0.3.1 release is dead, and no corrected PDF is public (the only public PDF is
   the v0.3.0 release asset). The agent rebuilt the PDF from `75caf67` (XeLaTeX + TeX Gyre as in v0.3.0; 13 pages;
   no undefined references; sha256 `f60cc037b1830e9c761b1639797a73461bf34820b341fcd835bb91f5d473027f`) and gave
   it to the author. README and `CITATION.cff` now cite the paper (`preferred-citation`) and say that the Zenodo
   DOI is the v0.2.0 software archive. **Release `v0.3.1-multidevice` created by the author on 2027-01-01
   (12:40 UTC; tag at `75caf67`, marked Latest).** The PDF is linked in the release notes (a GitHub
   user-attachment), not attached as a release asset. Zenodo (API, 2027-01-01): `10.5281/zenodo.24128933` is the
   **version** DOI of `v0.2.0-paper1`; the concept DOI is `10.5281/zenodo.24128932`. Whether Zenodo made a version
   for v0.3.1 was not checked (rate limit). Still open: the README/CITATION change on `main`.
1. [x] **Phase 2 model and RQ1 decisions** (ADR-0019, 2026-12-09, under delegation; **author to read**): official
   EfficientDet-Lite0 int8 only, MobileNetV3-Large ImageNet fp32 + int8, no QA; 50 + 100 COCO images by a fixed rule;
   RQ1 configs, 200 iterations, 8 sessions, drift `swap_1_4`, 4 stressor threads, heat blocks last with a 30 °C start
   gate, bound = 1.5 × pilot p95 per device × model. Amended 2026-12-12 (ADR-0022): int8 classifier deferred, load =
   half the present cores; open: per-device heat target if the Smart 7's thermal status never moves.
2. [x] **Author's PC, device test (EXP-003 §10.3, steps 1–7, run 2026-12-12/13 on the Smart 7, dev data `e6e4237`).**
   Inputs committed (`b7601b4`); detector verified; results in EXP-003 §10.3. Findings and fixes (agent, 2026-12-12,
   **author to read**): parity failed because the native resize (Skia, pixel-centre sampling) differs from the Dart
   `copyResize` → native resize is now an exact Kotlin port, bit-identical on the JVM (ADR-0021; also flags a Phase 1
   deviation in harness-contract §3 for the author); MobileNet int8 export broken on TF 2.21 → deferred (ADR-0022);
   stressor got too little CPU (no load effect on cpu1, heat did not heat) → foreground service with measured duty,
   load = half the present cores, preheat on all cores, `[PREHEAT]` progress lines; runner killed heat cells at its
   900 s idle limit → heat cells wait preheat cap + 300 s; screen kept awake and charging checked per session.
2b. [ ] **Author's PC, re-test (EXP-003 §10.3 "Re-test", steps R1–R6, phone plugged in):** fp32 export lock → manifest
   hash; APK; parity (expect a few levels, 0 digest mismatches); stressor policy `fg` and duty near 1.0; heat curves on
   the Smart 7 and Hot 8 (Hot 8 600 s value → `target_battery_temp_c`; Smart 7: does thermal status leave `none`?).
   Then steps 6–7 again on the Smart 7. Send the outputs listed there.
3. [ ] **Pilot and campaign (EXP-003 §10.3 steps 9–10, after 2b passes):** pilot (dev session 90) per device → `benchkit
   rq1-pilot-bounds` → bound and heat target into the protocol with a dated ADR-0019 amendment → `export-protocol`,
   rebuild → campaign s01–s08 on the Hot 8 and Smart 7 → `benchkit rq1-analyze`.
   **First RQ1 results are promised to the co-author by 2027-01-22** (moved from 2026-12-31 in the author's
   2026-12-31 email, after the dev-test fixes).
4. [x] **Official models in the adaptive app** (2026-12-10, ADR-0019): Phase 2 model registry from `protocol.json`
   `model_files`, SHA-256 check of every model file (campaign refuses a `null` hash), raw uint8 detector input with an
   input-quantisation check, classifier and detector tasks with outputs by index, inputs from `assets/inputs-phase2/`,
   `stage_phase2_assets.py`, parity test over the official models. The separate native benchmark app is Phase 1 only
   and is not used in Phase 2 runs.
5. [x] **TAAS final version read in full** (2026-12-10; manuscript received 2026-12-09, not committed, not ours to
   redistribute). Literature note §0 rewritten from the full text; paper background, approach, evaluation,
   discussion and threats aligned (AI-draft; **author to read**). Changes it caused: the second relevance clause
   ("substantially more likely") as an RQ1 secondary measure, the I-near-0 wording, envelope as a model error bound,
   attribution from surrogates (ADR-0020).
6. [x] **RQ2 analyze step** (2026-12-10, ADR-0020; **author to read**): per-stage envelope with knowledge-base check,
   set-valued attribution from surrogates (U1, U3_thermal, U3_load; fallback U4/U5), re-exploration on violation,
   single_source without fingerprint/envelope/attribution; `benchkit rq2-analyze` (first-event and all-event accuracy,
   misses, false alarms, detection and attribution delay, macro over cells). Thresholds TBD until calibration.
   Open: the knowledge base has priors only for the Phase 1 stand-in model ids; RQ2/RQ3 need priors for the official
   models from the Phase 2 calibration sweep (extend `benchkit knowledge-base`, ADR needed).
6b. [ ] Device checks still open from 2026-12-02: cpu2 calibration; build with `LITERT_OVERRIDE` and check it loads.
6c. [ ] **RQ2 surrogates (from the 2026-12-12 runs, ADR-0022 item 6):** `threads_observed` is noisy, `bg_cpu_pct` is
   null on Android 12 too, drift+load gave [U3_load] then [U4] (U1 missed). Evaluate a steadier thread surrogate and an
   own-process load surrogate (`/proc/self/task/*/schedstat` run delay) in an ADR-0020 amendment before calibration.
6d. [ ] Toolchain: Flutter warns that Gradle 8.7 / AGP 8.6.0 / Kotlin 2.0.0 will soon be unsupported (needs Gradle ≥
   8.14, AGP ≥ 8.11.1, Kotlin ≥ 2.2.20). Upgrade only between campaigns (a toolchain change mid-campaign is a confound).
7. [ ] Fix the remaining TBDs (planner, detector, envelope, energy) in the pre-registration ADR, set `status: frozen`.
   Runbook decisions: the order clause; which idle run is subtracted for "energy above idle".
8. [ ] Register mid and high tier devices (`scripts/adb/register_device.py`, `scripts/adb/energy.py probe`) (P2-M4).
9. [x] `benchkit phase2-run` / `phase2-pull` orchestration and the app's idle-baseline mode (2026-12-02).
10. [x] P2-RQ1 factorial design: protocol 2.0.0 draft, schema 1.3, factorial mode in app and runner, `rq1-analyze` (2026-12-09).

## Collaboration log
- **2026-11-20 · Co-author comments (TBD, Prof. Jialong Li, pending confirmation).**
  - Replace the static decision matrix with a runtime configuration-selection mechanism (a self-adaptive approach).
  - Angle 1: whole-pipeline adaptation (decode, pre-processing, FFI, native vs Dart), not only model knobs.
  - Angle 2: dependency drift (runtime version, thread defaults) as a runtime uncertainty source to detect and re-adapt to.
  - Read Cámara et al., "Uncertainty Interaction in Software-Intensive Systems: A Community Roadmap" (ACM TAAS, 2026) to frame the uncertainty sources and their interactions.
  - Venues: JSS or IST; TAAS if the self-adaptive part is strong. IEEE IoT Journal would need many devices plus energy.
  - Working mode: no frequent meetings; direction comments, Overleaf notes and proofreading; may support the APC.
- **2026-11-21 · Commitments made by Hassaan.**
  - A refined one-page plan built on the TAAS roadmap by ~2026-12-05.
  - Evaluation on 4–6 Android devices (entry/mid/high) with energy measurements.
  - Timeline: Dec 2026 adaptation loop and drift detection; Jan 2027 devices and experiments; Feb 2027 analysis and writing; Mar 2027 full draft.
  - Plan sent: working title "Self-Adaptive On-Device Inference for Cross-Platform Mobile Apps: Adapting the Whole Pipeline under Dependency-Induced Uncertainty"; RQ-A1..A3; MAPE-K approach; baselines default / best-static / oracle; scenarios steady / drift / background load / thermal.
- **2026-11-22 · Note.** Verification showed that the co-author (and Kenji Tei) are among the 25 authors of the Cámara et al. roadmap (DOI 10.1145/3846384).
- **2026-12-02 · Refined plan drafted; due to Prof. Li by 4 Dec 2026.**
  - Phase 1 numbers corrected (ADR-0015).
  - Uncertainty framing filled from the UNISON seminar report and MODELS 2022. The TAAS full text is embargoed and was not read.
  - Title, RQ-A3/A4, the single-source controller and the factorial pairs are proposals for the author.
- **2026-12-04 · Refined plan sent; co-author replied the same day.** He found that RQ-A1..A4 do not build on each other and
  proposed three RQs (phenomenon, diagnosis, adaptation = Monitor, Analyze, Plan/Execute). RQ1 can start now with
  re-measured Phase 1 data and the factorial pairs. He wrote that the accepted TAAS manuscript was attached; the email
  has no attachment.
- **2026-12-09 · Reply sent to the co-author.** Adopted the three RQs as written (ADR-0018); overhead reported under RQ3.
  Promised: re-measured baseline with official models and real COCO images on the two current phones, the factorial
  pairs with a p95 bound per model, the Analyze step in parallel, and **first RQ1 results by the end of December**, more
  devices in January.
- **2026-12-09 · Agent work under the author's delegation.** RQ1 pre-registration written (ADR-0019). One refinement
  to report to the co-author with the first results: the p95 bound is per device × model (same relative headroom on
  every phone), not one value per model.
- **2026-12-09 · TAAS accepted manuscript received** from the co-author (email with the PDF attached; the 2026-12-04 email
  had none). Not stored in the repo.
- **2026-12-10 · Agent work under the author's delegation.** Branch moved to `phase2-rq1-rq2` (includes the
  `main` v0.3.1 merge). Official models integrated in the adaptive app; RQ2 analyze step and scoring (ADR-0020); paper
  and literature note aligned with the full TAAS text. To report with the first RQ1 results: the secondary "more likely"
  measure and the wording that I ≈ 0 is not "no interaction".
- **2026-12-10 · Branches renamed at the author's request (no "claude" in branch names).** `claude/kind-pasteur-reu8w4`
  → `phase2-rq1-rq2` (7bd4f2b); `claude/determined-wozniak-5oo0e5` → `phase2-rq1-prereg` (9176b02). The old names
  still exist on GitHub until the author deletes them (the cloud session may not delete branches).
  `phase2-rq1-prereg` has one commit not in `phase2-rq1-rq2`: `9176b02` (2026-12-09, another agent session), a second
  implementation of the official-model integration (`phase2_models.dart`, `benchkit export-models`, `models.json`). It
  is **not merged**: `phase2-rq1-rq2` carries its own implementation (`dc8f0cf`) plus the RQ2 work. Keep `9176b02` for
  reference only; do not merge it without reconciling the two.
- **2026-12-31 · Update sent to the co-author by the author.** The 2026-12-31 date for the first RQ1 results is
  missed. The email reported the three dev-test problems and their fixes (parity, stressor/heat dose, MobileNet int8
  deferred) and gave **2027-01-22** as the new date. It did not mention the Phase 1 resize deviation (ADR-0021); tell
  the co-author once the author decides on an erratum. A second note told the co-author that a researcher on
  uncertainty modelling had offered to discuss RQ1 (by email for now; possibly a joint call after the RQ1 results)
  and asked whether he is open to that.
- **2026-12-31 · Co-author replied the same day.** The delay is fine ("take your time to make sure the experimental
  setup is reliable"). He copied the uncertainty-modelling researcher into the thread and agreed to a joint call
  once the first RQ1 results are available. Next: send the RQ1 results to both by 2027-01-22, then arrange the call.
- Author order: **not yet confirmed**. Confirm it when the Overleaf project is created.

## Phase 2 checklist
- [x] P2-M0 · Scope & freeze (2026-11-22)
- [x] P2-M1 · Refined plan to the co-author (sent 2026-12-04; RQs restructured by the co-author, ADR-0018)
- [ ] P2-M2 · Spec. Draft is done (protocol-adaptive v2.0.0, schema 1.3); RQ1 parameters fixed (ADR-0019) except the two pilot-derived values; RQ2/RQ3 TBDs open.
- [ ] P2-M3 · Adaptive loop, native pre-processing, drift detection/injection, official models, RQ2 analyze step (envelope, attribution). Code and unit tests are done (Flutter 60, pytest 156 + 1 adb-only failure in the container); **device verification is pending** (EXP-003 §10.3).
- [ ] P2-M4 · Devices registered + energy probe (4–6 devices). Scripts are ready.
- [ ] P2-M5 · Campaign `EXP-003` (Jan 2027). Runbook is drafted.
- [ ] P2-M6 · Analysis. Pipeline is ready (`make phase2-analyze`).
- [ ] P2-M7 · Writing (`paper-phase2/`). Skeleton exists with 35 `\todo`s.
- [ ] P2-M8 · Full draft to the co-author (Mar 2027)

## Paper section status (Phase 2, `paper-phase2/sections/`)
| Section | Status |
|---|---|
| 00-abstract | structure only (AI-draft) |
| 01-introduction | AI-draft from Phase 1 macros and the design; author rewrite needed |
| 02-background | AI-draft; uncertainty-interaction paragraph rewritten 2026-12-10 from the full TAAS text. NestDNN, Band, LiteReconfig and Raemaekers are verified in the BibTeX but still unread |
| 03-phase1 | AI-draft; numbers via generated macros only |
| 01-introduction (contributions) | one item per RQ since 2026-12-10 (AI-draft) |
| 04-approach | AI-draft from ADR-0012/0013/0020 (envelope and attribution added 2026-12-10); parameters `\todo` |
| 05-evaluation | AI-draft from the protocol; RQ2 scoring and the RQ1 secondary measure added 2026-12-10; TBDs `\todo` |
| 06-results / 09-conclusion | `\todo` only (no data) |
| 07-discussion / 08-threats | framing (confluence, interaction profiles, CH-T2) plus known threats (surrogate threat added 2026-12-10) |

## Open questions / blockers (Phase 2)
- Thresholds N, M, K, X and the other TBDs in `docs/01-research-questions.md` and `protocol-adaptive.yaml`: **author to fix before the campaign**.
- Can Flutter CPU threads be set through `InterpreterOptions.threads` alone? Explicit `XNNPackDelegateOptions` crashed on 2026-11-21. Not yet verified on a device (ADR-0012 precondition).
- Do other LiteRT releases load with `tflite_flutter` 0.12.1's FFI bindings? This is needed for runtime-version drift injection.
- Which mid and high tier devices are available, and do their fuel gauges pass the energy probe (ADR-0014)? Smart 7 smoke test: sysfs current and voltage update about every 0.21 s; `charge_counter` was static over 30 s.
- The `paper-phase2` skeleton has not been compiled (no TeX engine here); the first Overleaf compile must be checked.
- **Phase 1 paper vs data (author decision; Phase 1 is frozen):**
  - GPU kernel equivalence holds in 5 of 8 GPU configs, not "across shared configurations"; Smart 7 EfficientDet GPU ratios are 1.15–1.19.
  - The maximum Dart decode slowdown is 11.5× (Smart 7), not 10.5×.
  - The largest Flutter boundary-overhead median is 5.6 ms, not "< 5 ms".
  - `ro.config.low_ram` = false on the Smart 7, although the paper says "Android 12 Go".

  Consider an erratum or a v2 before the arXiv release.

## Phase 1 release items (manual, still open)
- [x] Tag `v0.3.0-multidevice` (exists and is pushed, `afaa30a`); `phase1-final` added locally on 2026-11-22 (not pushed).
- [ ] Create GitHub release for `v0.3.0-multidevice`.
- [ ] arXiv `cs.SE` endorsement.
- [ ] Upload Version 2 to Zenodo under concept DOI `10.5281/zenodo.24128932` (`…933` is the v0.2.0 version DOI; corrected 2027-01-01).

## Data collected (Phase 2)
- None. Phase 1 data: see the archive below.

---

# Archive: Phase 1 status (frozen, as of 2026-11-21)

> Kept verbatim for history. Do not update; Phase 1 is frozen (ADR-0011).

### Current focus
Multi-device benchmark integration across physical **Infinix Hot 8** (`dev-infinix-x650c`, Helio P22, Android 9) and **Infinix Smart 7** (`dev-infinix-x6515`, Helio A22, Android 12 Go). Full joint statistical analysis (`436` summary rows, `182` comparisons), dual-device vector figures and LaTeX tables, updated paper manuscript, and self-contained submission bundle (`paper_submission_bundle.zip`).

- **Completed Multi-Device Datasets (571 raw files, 47,156 records, 100% PASS `benchkit validate`):**
  - **Device 1 (Infinix Hot 8 / `dev-infinix-x650c`):** 283 raw JSONL files (`24,020` records, `23,180` retained after clock overflow exclusions).
  - **Device 2 (Infinix Smart 7 / `dev-infinix-x6515`):** 288 raw JSONL files (`23,136` records, 0 exclusions) across Sessions 1–8 under arm `smart7_full`.
  - **Total Retained Clean Records:** **46,316 records** (16 alternating sessions).
  - **Zenodo Archival:** Base dataset archived at `10.5281/zenodo.24128933` (v0.2.0-paper1); preparing v0.3.0-multidevice release.

### Next actions (in order)
1. [x] Execute complete $N=8$ alternating campaign on `dev-infinix-x650c` (Hot 8) + $n=10$ baseline cold-start/idle trials.
2. [x] Execute complete $N=8$ alternating campaign on `dev-infinix-x6515` (Smart 7) (288 raw files, 23,136 records, 0 exclusions).
3. [x] Merge Smart 7 campaign into `main` and execute joint `benchkit` pipeline (`summary.csv`: 436 rows, `comparisons.csv`: 182 rows, 6 multi-device figures, 6 multi-device tables).
4. [x] Revise all paper sections (`00-abstract` through `07-conclusion`) and update title to multi-device framing.
5. [x] Package self-contained arXiv/Overleaf submission bundle (`paper_submission_bundle.zip`, 159.5 KB).
6. [ ] Tag git commit as `v0.3.0-multidevice`, push to GitHub, and create release.
7. [ ] Forward arXiv endorsement link to academic supervisor/contact for category `cs.SE`.
8. [ ] Upload Version 2 to Zenodo under concept DOI `10.5281/zenodo.24128932` (`…933` is the v0.2.0 version DOI; corrected 2027-01-01).

### Phase checklist
- [x] Phase 0 · Setup (2026-11-09)
- [x] Phase 1 · Literature (2026-11-09; 25 verified references, 6 reading notes)
- [x] Phase 2 · Harness apps: Flutter & Android Native (2026-11-09)
- [ ] Phase 2b · iOS app (optional / deferred)
- [x] Phase 3 · EXP-001 Entry-Tier Campaign on `dev-infinix-x650c` ($N=8$ + baseline, 2026-11-10)
- [x] Phase 4 · Multi-device expansion (`EXP-002` Smart 7 campaign, 2026-11-21)
- [x] Phase 5 · Analysis (`benchkit`: joint 436 summary rows, 182 comparisons, 6 PDF figures, 6 LaTeX tables)
- [x] Phase 6 · Writing (All 8 `paper/sections/*.tex` updated to multi-device empirical study)
- [ ] Phase 7 · Release (Overleaf PDF proof + author review + arXiv preprint & conference submission)

- **Device Evaluated:** `dev-infinix-x650c` (Infinix Hot 8 / `Infinix_X650C`, MediaTek Helio P22 MT6765, PowerVR GE8320, 3.7 GB RAM, Android 9 / API 28; runtime JSONL slug `dev-infinix-mobility-limited-infinix-x650c`).
- **Completed Dataset & Validation (`data/raw/dev-infinix-x650c/`):**
  - **283 raw JSONL files (100% PASS `benchkit validate`)**: Sessions 1–8 benchmark runs (`23,980` records) + 2 `app_baseline` JSONLs from 10 alternating cold launches (`40` records) = **24,020 raw records**.
  - **Exclusions (`data/exclusions.yaml`):** 7 Native runs (`840` records hitting MT6765/Android 9 `9223372036854776` ms clock-overflow sentinel) excluded during analysis while preserved immutable in `data/raw/`.
  - **Retained Records (`23,180`):** `19,200` `measure ok` (`11,200` Native, `8,000` Flutter), `3,840` `warmup ok` (`192` `model_load_ms` initializations), `40` `app_baseline` (`20 cold_start`, `20 idle`), `4` Session-1 early Native INT8 errors, and `96` `unsupported` delegate markers.
  - **Integrity Checks:** `500/500` comparable `(model, precision, delegate, input_index)` `output_digest` pairs match (100%); `timer_residual_ms` median = `0.0000 ms` (`max |r| = 0.0010 ms`); `thermal_status = none` across all kept records.
- **Root-Cause & Ecosystem Audit (ADR-0009):**
  - Audited release APKs (`123.83 MB` Flutter vs `65.63 MB` Native universal; `24.06 MB` vs `7.27 MB` `arm64-v8a` non-model footprint; `54.74 MB` identical `.tflite` models) and Pub/Gradle transitive bindings: traced CPU gains to `tflite_flutter 0.12.1` pulling LiteRT `1.4.0`/`2.20.0` + default single-thread `XNNPackDelegate(nullptr)` vs Maven TFLite `2.16.1` 4-thread contention, traced incremental memory (`1.25x–3.06x` over Native above idle) & CPU loading slowdowns (`3.74x–11.71x`) to `Model.fromBuffer()` unfreed `calloc<Uint8>` copies vs Native `mmap`, and updated `benchkit` to extract `warmup[0]` `model_load_ms` and `idle_pss_mb`.
- **Analysis & Paper Generation (`analysis/benchkit` + `paper/`):**
  - `data/processed/summary.csv`: **220 rows**; `data/processed/comparisons.csv`: **92 cross-platform comparisons** across RQ1, RQ2, RQ3, and RQ5 families (`n_F = 8`, `n_N \in \{5, 7, 8\}`, `n = 10` baseline launches).
  - Generated **6 vector PDFs** (`paper/figures/`) and **6 LaTeX tables** (`paper/tables/`), visually inspected for layout clarity.
  - Revised all paper sections (`00-abstract.tex` through `07-conclusion.tex`) per the Nov 11 Paper Revision Checklist: scoped Title/Option-B hardware framing, `<200`-word Abstract (`185` PDF words), protocol commit `dc45f62` wording, verified CrossRef/arXiv literature + 2023–2025 references (`31/31` cited), single Combined Research Gap, promoted `Runtime Packaging Differences`, math symbol mapping & Hypotheses table (`H1`–`H5`, `H3b` omitted), `8`-char SHA-256 table, exclusion audit flow table, horizontal hatched Fig. 2, non-parametric TOST (`3/4` GPU equivalence) & MWU `n=(8,5)` power analysis, `82%` MobileBERT FFI fix, exact per-precision bimodal Native CPU clusters, maintainer implications, thresholded practitioner matrix, and single-author bias threat; compiled exact **10-page IEEEtran PDF (`paper/main.pdf`)** with `0` leak tokens (`CLAUDE`/`ADR-`/`EXP-001`/`dev-infinix`/`TODO`), `0` Overfull boxes, clean visual PNG proof inspection, `ruff check` clean, and `23/23` `pytest` passing.

### Next actions (in order)
1. [x] Execute complete $N=8$ alternating campaign on `dev-infinix-x650c` + $n=10$ baseline cold-start/idle trials.
2. [x] Validate raw JSONLs (`283/283`), finalize exclusions (`840` sentinel records), and run `benchkit` pipeline (`summary.csv`, `comparisons.csv`, 6 figures, 6 tables).
3. [x] Audit APKs/dependencies and record ADR-0009; refine `benchkit` tests (`23/23` pass, `ruff` clean).
4. [x] Revise all paper sections (`paper/sections/*.tex`), `experiments/EXP-001.md`, `docs/`, and `CHANGELOG.md` to final verified EXP-001 numbers (`0` `\todo{}`).
5. [x] Compile `paper/main.tex` to PDF (`paper/main.pdf`, 10 pages) and visually verify all rendered proof pages (0 errors, 0 Overfull boxes, 31/31 refs resolved, 0 leak hits; Overleaf `pdflatex` path also remains supported).
6. [ ] Execute `EXP-002` hardware runs on **Infinix Hot 8** (`dev-infinix-x650c`) and **Infinix Smart 7** per `experiments/EXP-002.md` (`matched_1t`, `matched_4t`, `mmap_4t`, and Smart 7 full suite), validate raw JSONLs, and analyze controlled runtime vs ecosystem effects (`benchkit summarize/compare`).
7. [ ] Perform final author read-through of `paper/main.pdf`, confirm university department supervisor/template rules, and verify arXiv `cs.SE` / `cs.LG` endorsement status before Phase 7 arXiv/conference submission (or fold `EXP-002` results into revised manuscript if running full multi-device update).

### Phase checklist
- [x] Phase 0 · Setup (2026-11-09)
- [x] Phase 1 · Literature (2026-11-09; 25 verified references, 6 reading notes)
- [x] Phase 2 · Harness apps: Flutter & Android Native (2026-11-09)
- [ ] Phase 2b · iOS app (optional / deferred)
- [x] Phase 3 · EXP-001 Entry-Tier Campaign on `dev-infinix-x650c` ($N=8$ + baseline, 2026-11-10)
- [ ] Phase 4 · Multi-tier, unplugged energy, and 5-min sustained expansion (`EXP-002+`)
- [x] Phase 5 · Analysis (`benchkit`: `summary.csv`, `comparisons.csv`, 6 PDF figures, 6 LaTeX tables)
- [x] Phase 6 · Writing (All 8 `paper/sections/*.tex` drafted & empirically revised; 0 `\todo{}`)
- [ ] Phase 7 · Release (Overleaf PDF proof + author review + arXiv preprint & conference submission)

### Paper section status
| Section | File | Status | Reviewed |
|---|---|---|---|
| Abstract | `paper/sections/00-abstract.tex` | complete (EXP-001 $N=8$ verified) | – |
| Introduction | `paper/sections/01-introduction.tex` | complete (scope aligned to EXP-001) | – |
| Related work | `paper/sections/02-related-work.tex` | complete (25 verified refs) | – |
| Methodology | `paper/sections/03-methodology.tex` | complete (ADR-0009, hygiene & stats updated) | – |
| Results | `paper/sections/04-results.tex` | complete (RQ1–RQ5 tables/figs, APK disassembly, RQ4 analysis) | – |
| Discussion | `paper/sections/05-discussion.tex` | complete (`fromBuffer`/XNNPACK fixes + decision matrix) | – |
| Threats to validity | `paper/sections/06-threats.tex` | complete (drift, glitches, USB scope, MWU power) | – |
| Conclusion | `paper/sections/07-conclusion.tex` | complete (RQ1–RQ5 answers + `EXP-002+` roadmap) | – |

### Open questions / blockers
- Does the university's mandatory research paper need a faculty supervisor assigned? **confirm with department**
- Does the first arXiv submission need an endorsement? **check arXiv `cs.LG` / `cs.SE` requirements**
- Does the department require a specific paper template vs.\ IEEEtran? **confirm with department**

### Data collected
- Device: `dev-infinix-x650c` (MediaTek Helio P22 MT6765, PowerVR GE8320, Android 9 / API 28)
- Total files: **283 raw JSONL files** in `data/raw/dev-infinix-x650c/` (**100% pass `benchkit validate`**)
- Raw records: **24,020** (`840` excluded via `data/exclusions.yaml` → **23,180 kept** = `19,200` `measure ok`, `3,840` `warmup ok`, `40` `app_baseline`, `4` s01 `error`, `96` `unsupported`)
- Processed: `data/processed/summary.csv` (**220 metric summary rows**)
- Comparisons: `data/processed/comparisons.csv` (**92 statistical comparison rows**)
