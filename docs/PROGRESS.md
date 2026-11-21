# PROGRESS: Live Status

> **Update this file at the end of every working session.** It is the first thing the next
> person or agent reads. Keep "Next actions" concrete (a stranger should be able to start on it).

**Last updated:** 2026-11-22 · **Current phase:** Phase 2 (self-adaptive extension), P2-M0 scope & docs · **Protocols:** v0.3.0 (Phase 1, frozen) · v1.0.0 (Phase 2, `protocol-adaptive.yaml`, draft) · **Branch:** `phase2-adaptive`

## Current focus
Phase 1 is frozen at tag `phase1-final` (= `v0.3.0-multidevice`, `afaa30a`; checksums in
`docs/phase2/phase1-freeze.sha256`). Phase 2 turns the static decision matrix into a self-adaptive
MAPE-K loop in the Flutter app (whole-pipeline adaptation + dependency drift as runtime uncertainty),
evaluated on 4–6 devices with energy, for a journal paper (JSS / IST; TAAS if strong).

## Next actions (in order)
1. [x] Freeze Phase 1 (tag, branch, checksum manifest); Phase 2 docs + ADR-0011..0014 (P2-M0).
2. [ ] Refined one-page plan for the co-author: `docs/phase2/refined-plan.md` + email text (P2-M1, due ~2026-12-05).
3. [ ] Phase 2 spec: `benchmark-spec/protocol-adaptive.yaml`, schema 1.2, harness contract §7 (P2-M2).
4. [ ] Flutter adaptive mode: native pre-processing channel, MAPE-K loop, drift injection (P2-M3; skill `benchmark-app-dev`).
5. [ ] `benchkit knowledge-base`, controller comparison, drift/overhead metrics (skill `analyze-results`).
6. [ ] Device/energy setup scripts, `EXP-003-adaptive.md`, `paper-phase2/` skeleton.

## Collaboration log
- **2026-11-20 · Co-author comments (TBD, Prof. Jialong Li, pending confirmation).** Replace the
  static decision matrix with a runtime configuration-selection mechanism (self-adaptive approach).
  Angle 1: whole-pipeline adaptation (decode, pre-processing, FFI, native vs Dart), not only model
  knobs. Angle 2: dependency drift (runtime version / thread defaults) as a runtime uncertainty source
  to detect and re-adapt to. Read Cámara et al., "Uncertainty Interaction in Software-Intensive
  Systems: A Community Roadmap" (ACM TAAS, 2026) to frame uncertainty sources and interactions.
  Venues: JSS or IST; TAAS if the self-adaptive part is strong; IEEE IoT Journal would need many
  devices plus energy. Working mode: no frequent meetings; direction comments, Overleaf notes,
  proofreading; may support the APC.
- **2026-11-21 · Commitments made by Hassaan.** Refined one-page plan built on the TAAS roadmap by
  ~2026-12-05. Evaluation on 4–6 Android devices (entry/mid/high) with energy measurements.
  Timeline: Dec 2026 adaptation loop + drift detection; Jan 2027 devices + experiments; Feb 2027
  analysis + writing; Mar 2027 full draft. Plan sent: working title "Self-Adaptive On-Device
  Inference for Cross-Platform Mobile Apps: Adapting the Whole Pipeline under Dependency-Induced
  Uncertainty", RQ-A1..A3, MAPE-K approach, baselines default / best-static / oracle, scenarios
  steady / drift / background load / thermal.
- Author order: **not yet confirmed**. Confirm when the Overleaf project is created.

## Phase 2 checklist
- [x] P2-M0 · Scope & freeze (2026-11-22)
- [ ] P2-M1 · Refined plan to co-author (~2026-12-05)
- [ ] P2-M2 · Spec (protocol-adaptive v1.0.0, schema 1.2)
- [ ] P2-M3 · Adaptive loop, native pre-processing, drift detection/injection (Dec 2026)
- [ ] P2-M4 · Devices registered + energy probe (4–6 devices)
- [ ] P2-M5 · Campaign `EXP-003` (Jan 2027)
- [ ] P2-M6 · Analysis
- [ ] P2-M7 · Writing (`paper-phase2/`)
- [ ] P2-M8 · Full draft to co-author (Mar 2027)

## Open questions / blockers (Phase 2)
- Thresholds N, M, K, X and the other TBDs in `docs/01-research-questions.md`: **author to fix before the campaign**.
- Explicit XNNPACK thread options crash in `tflite_flutter` 0.12.1 (2026-11-21): must be solved for `threads` ∈ {1,2,4} on Flutter CPU (ADR-0012).
- Whether older LiteRT builds load with the plugin's FFI bindings (needed for version-drift injection).
- Which mid/high-tier devices are available; whether their fuel gauges pass the energy probe (ADR-0014).

## Phase 1 release items (manual, still open)
- [x] Tag `v0.3.0-multidevice` (exists and is pushed, `afaa30a`).
- [ ] Create GitHub release for `v0.3.0-multidevice`.
- [ ] arXiv `cs.SE` endorsement.
- [ ] Upload Version 2 to Zenodo under concept DOI `10.5281/zenodo.24128933`.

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
