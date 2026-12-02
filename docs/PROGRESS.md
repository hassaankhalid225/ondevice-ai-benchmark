# PROGRESS: Live Status

> **Update this file at the end of every working session.** It is the first thing the next
> person or agent reads. Keep "Next actions" concrete (a stranger should be able to start on it).

**Last updated:** 2026-12-02 · **Current phase:** Phase 2 (self-adaptive extension). Set-up is complete (P2-M0, plus drafts for P2-M1–M3); the refined plan is corrected and filled, due to the co-author by **2026-12-04** · **Protocols:** v0.3.0 (Phase 1, frozen) · v1.0.0 (Phase 2, `protocol-adaptive.yaml`, **draft**, 17 TBDs) · **Branch:** `phase2-adaptive` (pushed up to `6f94272`; later commits local)

## Current focus
Phase 1 is frozen at tag `phase1-final` (= `v0.3.0-multidevice`, `afaa30a`). The checksums of 604 frozen files are in
`docs/phase2/phase1-freeze.sha256`; verify with `sha256sum -c docs/phase2/phase1-freeze.sha256`.

Phase 2 turns the static decision matrix into a self-adaptive MAPE-K loop in the Flutter app (whole-pipeline
adaptation plus dependency drift as runtime uncertainty). It will be evaluated on 4–6 devices with energy, for a
journal paper (JSS / IST; TAAS if strong). The spec, app code, analysis pipeline, scripts and paper skeleton
exist. **No Phase 2 data exists yet.**

## Next actions (in order)
0. [ ] **Author, urgent (before any arXiv upload or submission of the Phase 1 paper):** the three benchmark models are
   untrained Keras stubs; "EfficientDet-L0" and "MobileBERT-QA" are not those architectures, and the inputs are
   synthetic (ADR-0016, accepted under delegation). The disclosure is written on `phase1-corrections` (`d3c92de`:
   Workload Graphs subsection, relabelled table, scoped digest/thermal claims, abstract 199 words). Read it, compile it
   (no LaTeX on this PC), then tag `v0.3.1-multidevice`. **Do not use `paper_submission_bundle.zip`** (built before the fix).
0b. [ ] **Phase 2 models:** official candidates found and hash-checked (`docs/phase2/model-candidates.md`). Decide detection
   precision (Kaggle int8-with-NMS only, or MediaPipe pair + own NMS) and whether QA stays in EXP-003; then register new
   ids, add the uint8 detector path, fetch 50 COCO val2017 images with licences, and re-run parity.
0c. [ ] **Phone:** the Hot 8 has a PIN lock; unlock it and rerun the ADR-0017 check
   (`python -m benchkit phase2-run -d dev-infinix-mobility-limited-infinix-x650c -k 4 --models efficientdet_lite0 --controllers adaptive --scenarios steady thermal --install --dev --cooldown 30`, APK `217a00cf…`).
   Expect: no fingerprint alarm, few switches, `battery_temp_c` filled. "Stay awake on USB" is now on (`svc power stayon usb`; undo with `svc power stayon false`).
1. [ ] **Author:** read the corrected and filled plan (`docs/phase2/refined-plan.md`, `refined-plan-email.txt`, 2026-12-02). Accept or change the **proposals** in it: the new title, RQ-A3 (relevant interaction) / RQ-A4 (overhead), the single-source controller and the factorial pairs. Then send it to the co-author by **2026-12-04**. In the email, ask for the accepted TAAS manuscript (embargoed on White Rose).
2. [ ] **Author:** provide `AGENT_PROMPT_self_adaptive_extension.md` (with its section 5: U1–U5, RQ-A1..A4, analyze-step order, controllers, factorial scenarios, new schema fields). It is not in the repo. The status audit (`docs/phase2/status-audit.md`) and the section 5 items wait for it. When the RQs change, write an ADR and update `docs/01-research-questions.md` and `protocol-adaptive.yaml` (still a draft).
3. [ ] **Device check (needs a phone):**
   - [x] 2026-12-02 on the Hot 8: APK rebuilt (idle mode + threads fix), 9 dev cells ran cleanly, energy probe done. Findings and four open decisions are in `experiments/EXP-003-adaptive.md` §9 (fingerprint expectation, Page-Hinkley false alarms, selector walking through arms, no `bg_cpu` / thermal status on Android 9);
   - [ ] cpu2 calibration and the Smart 7 (Android 12, where thermal status exists) are still to run;
   - run `flutter test integration_test/native_preprocess_parity_test.dart`;
   - build with `LITERT_OVERRIDE` and check that it loads.

   These decide the ADR-0012 and ADR-0013 preconditions.
4. [ ] Fix all TBDs (`docs/01-research-questions.md`, `protocol-adaptive.yaml`) in a dated pre-registration ADR, set `status: frozen`, then run `make phase2-assets` and rebuild the APK (P2-M2). Two runbook decisions are needed too (`experiments/EXP-003-adaptive.md` TODOs):
   - the order clause;
   - which idle run is subtracted for "energy above idle".
5. [x] `benchkit phase2-run` / `phase2-pull` orchestration and the app's idle-baseline mode (2026-12-02).
6. [ ] Register mid and high tier devices (`scripts/adb/register_device.py`, `scripts/adb/energy.py probe`) (P2-M4).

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
- Author order: **not yet confirmed**. Confirm it when the Overleaf project is created.

## Phase 2 checklist
- [x] P2-M0 · Scope & freeze (2026-11-22)
- [ ] P2-M1 · Refined plan to the co-author (~2026-12-05). Draft is done; slots need reading of the TAAS paper.
- [ ] P2-M2 · Spec. Draft is done (protocol-adaptive v1.0.0, schema 1.2); TBDs must be fixed and the protocol frozen.
- [ ] P2-M3 · Adaptive loop, native pre-processing, drift detection/injection. Code and unit tests are done; **device verification is pending**.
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
| 02-background | AI-draft; uncertainty-interaction paragraph added 2026-12-02 (TAAS cited for its abstract only). NestDNN, Band, LiteReconfig and Raemaekers are verified in the BibTeX but still unread |
| 03-phase1 | AI-draft; numbers via generated macros only |
| 04-approach | AI-draft from ADR-0012/0013; parameters `\todo` |
| 05-evaluation | AI-draft from the protocol; TBDs `\todo` |
| 06-results / 09-conclusion | `\todo` only (no data) |
| 07-discussion / 08-threats | framing plus known threats |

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
- [ ] Upload Version 2 to Zenodo under concept DOI `10.5281/zenodo.24128933`.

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
8. [ ] Upload Version 2 to Zenodo under concept DOI `10.5281/zenodo.24128933`.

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
