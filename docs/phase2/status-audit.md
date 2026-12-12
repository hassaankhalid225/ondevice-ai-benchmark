# Phase 2 status audit

**Date:** 2026-12-09 · **Branch:** `phase2-rq1-prereg` (was `claude/determined-wozniak-5oo0e5`; from `phase2-adaptive` at `c5a5022`) ·
**Protocol:** `protocol-adaptive.yaml` 2.0.0 (draft, 33 TBDs) · **RQs:** P2-RQ1..P2-RQ3 (ADR-0018)

Audited against `AGENT_PROMPT_self_adaptive_extension.md` Tasks 1–8 and section 5, with the RQ change of
2026-12-04 (ADR-0018). "Done" means the item exists and a test or command was run on it here. Nothing here has
been run on a phone since 2026-12-02.

> **Update later on 2026-12-09 (ADR-0019):** RQ1 pre-registration done under the author's delegation. Models
> registered (`models/manifest-phase2.yaml`; EfficientDet hash verified, MobileNetV3 fp32 export and sanity check run
> in the container), COCO input script with tests, protocol TBDs 33 → 22 (RQ1 needs only the bound and the API < 29
> heat target, both set by dated rules from dev runs), mode-scoped TBD guard, per-device bound, battery-temperature
> preheat, heat-last order with a battery start gate, `benchkit rq1-pilot-bounds`. Still open for RQ1: run the two
> scripts on the author's PC, integrate the official models in both apps, parity re-check, pilot, campaign.
> The table below is the state before this update.

> **Update 2026-12-10 (branch `phase2-rq1-rq2`, ADR-0020):** official models integrated in the adaptive
> app (registry, hash checks, uint8 inputs with quantisation check, tasks, parity test, asset staging); TAAS read in
> full (note §0) and the paper aligned; RQ2 analyze step (envelope, set-valued attribution, single_source without
> attribution) and `benchkit rq2-analyze`; RQ1 secondary "more likely" measure. The table below is updated to this
> state. Device verification of all of it is EXP-003 §10.3 (planned 2026-12-10).

> **Update 2026-12-12 (ADR-0021, ADR-0022):** first device test with the official models (Smart 7, dev data
> `e6e4237`). Inputs fetched (`b7601b4`); detector verified; parity **failed** (resize sampling grids) and is fixed in
> code (exact Kotlin port, bit-identical on the JVM); MobileNet int8 deferred; the stressor did not get its CPU share
> (no load effect on cpu1, no heating) and now runs as a foreground service with measured duty; load = half the
> present cores; runner heat timeout, keep-awake and charging check fixed. Device re-test pending (EXP-003 §10.3
> R1–R6). Rows 4.3, 4.8 and 4.9 below are updated to this state.

## Status table

| # | Item | Status | Evidence | What is missing |
|---|---|---|---|---|
| 1.1 | Project overview, Phase 2 section | Done | `docs/00-project-overview.md` (RQ ids updated 2026-12-09) | – |
| 1.2 | RQs and hypotheses | Done | `docs/01-research-questions.md` (P2-RQ1..3, H-P2.1a–H-P2.3c), ADR-0018 | thresholds TBD (author) |
| 1.3 | Roadmap milestones | Done | `docs/05-roadmap.md` (P2-M3b RQ1 results 2026-12-31, devices in January; 2026-12-10) | – |
| 1.4 | PROGRESS collaboration log | Done | `docs/PROGRESS.md` (entries to 2026-12-09) | – |
| 1.5 | ADRs: scope/freeze, architecture, drift detection, energy | Done | ADR-0011..0014, plus 0015–0018 | – |
| 1.6 | Literature: TAAS roadmap and Li 2024 | Done | TAAS manuscript received 2026-12-09, read in full; `literature/notes/camara2026-uncertainty-interaction.md` §0 | author to re-read; manuscript not stored |
| 2 | Refined plan for the co-author | Done | `docs/phase2/refined-plan.md`; sent 2026-12-04 | superseded in its RQ part by ADR-0018 |
| 3.1 | `protocol-adaptive.yaml` | Partial | 2.0.0 draft: factors, cells, requirement, rq1, analyze (ADR-0020), controllers, model files; `benchkit export-protocol` runs | 27 TBDs; RQ1 needs 4 (bound, heat target, two MobileNet hashes) |
| 3.2 | Result schema + tests | Done | schema 1.3; `analysis/tests/test_schema_v13.py`, `test_schema_v12.py` pass; Phase 1 sample still validates | – |
| 3.3 | Harness contract, adaptive mode | Done | `benchmark-spec/harness-contract.md` §7 (2.0.0 naming, factorial mode) | – |
| 4.1 | Runtime fingerprint | Done | `fingerprint.dart`; Hot 8 dev test 2026-12-02 | re-test after ADR-0017 fix (**blocked on me**) |
| 4.2 | Per-stage monitor | Done | `adaptive_runner.dart`; Hot 8 dev test | – |
| 4.3 | Native pre-processing + parity test | Partial | parity test ran on the Smart 7 2026-12-12: FAIL (max diff 220); fixed by `DartLinearResize.kt` (ADR-0021), bit-identical on the JVM, golden tests on both sides | device re-run (EXP-003 §10.3 R3) |
| 4.4 | Drift-injection build flavor | Partial | `LITERT_OVERRIDE` in `android/app/build.gradle` | never built and loaded on a phone |
| 4.5 | Analyze: fingerprint → envelope → attribution | Done | `analyze.dart`, `mape_k.dart`, `analyze_test.dart` (14 tests); ADR-0020 | thresholds TBD; device run; Android 9 load surrogate is indirect |
| 4.6 | Selector with hysteresis | Done | `selector.dart`, `selector_test.dart` (pass) | device re-test |
| 4.7 | Controllers incl. single-source | Done | `single_source`: no fingerprint, envelope or attribution (unit-tested) | device run |
| 4.8 | Factor cells and factorial mode (RQ1) | Partial | factorial mode ran on the Smart 7 (15 dev files, 2026-12-12); drift works; load/heat dose too low → stressor fix (ADR-0022) | device re-test R4–R5 (duty, heat curve) |
| 4.9 | Official models and real images (ADR-0016) | Partial | ADR-0019; COCO inputs fetched (`b7601b4`); detector verified and run on the Smart 7; int8 classifier deferred (ADR-0022) | MobileNet fp32 export lock and hash (R1) |
| 5.1 | `benchkit knowledge-base` | Done | `knowledge_base.py`, tests pass | priors for the official models from the Phase 2 calibration sweep (ADR needed) |
| 5.2 | Controller comparison | Done | `phase2.compare_controllers` (interaction_aware vs default, best_static, single_source, oracle) | – |
| 5.3 | RQ1 analysis | Done | `benchkit/rq1.py`, `rq1-analyze`, `test_rq1.py` (synthetic) | – |
| 5.4 | RQ2 metrics (attribution accuracy, delay) | Done | `benchkit/rq2.py`, `rq2-analyze`, `test_rq2.py` (11 synthetic tests) | – |
| 5.5 | Runner (ADB orchestration) | Done | `phase2-run` modes run / calibration / factorial; `test_runner_phase2.py` | – |
| 6.1 | Device matrix, 4–6 devices | Partial | `docs/04-device-matrix.md` | device names TODO (**blocked on me**) |
| 6.2 | EXP log | Done | `experiments/EXP-003-adaptive.md` (§10 RQ1 plan added) | – |
| 6.3 | ADB helpers (register, energy) | Done | `scripts/adb/register_device.py`, `energy.py` | – |
| 7 | Paper skeleton (elsarticle) | Done | `paper-phase2/`; RQ1–RQ3 in intro, evaluation, results; compiles (13 pages, 0 undefined citations) | results are `\todo{}` |
| 8 | Bookkeeping | Done | CHANGELOG, PROGRESS, README | – |

## Percentage done

Counting: each row weighs the same; Done = 1, Partial = 0.5, Not started = 0. Device-only work is not
counted as done until it has run on a phone.

| Task | Rows | Done | Partial | Not started | % |
|---|---|---|---|---|---|
| 1 Docs | 6 | 6 | 0 | 0 | 100 |
| 2 Plan | 1 | 1 | 0 | 0 | 100 |
| 3 Spec | 3 | 2 | 1 | 0 | 83 |
| 4 App | 9 | 6 | 3 | 0 | 83 |
| 5 Analysis | 5 | 5 | 0 | 0 | 100 |
| 6 Devices | 3 | 2 | 1 | 0 | 83 |
| 7 Paper skeleton | 1 | 1 | 0 | 0 | 100 |
| 8 Bookkeeping | 1 | 1 | 0 | 0 | 100 |
| **All** | **29** | **24** | **5** | **0** | **91** |

This measures the code and documents only. No Phase 2 data exists yet: the RQ1 campaign (official models, factorial
cells on the Hot 8 and Smart 7) has not started, so progress towards the paper's results is near 0 %.

## Build health (2026-12-12 in the cloud container)

| Check | Result |
|---|---|
| Python `benchkit` tests | 159 passed; `test_find_adb` fails only because the container has no `adb` |
| `ruff check analysis/benchkit analysis/tests` | clean |
| Flutter analyzer | no issues (only the pre-existing missing `assets/models/` warning: Phase 1 binaries are git-ignored) |
| Flutter tests | 64 passed |
| Kotlin: `DartLinearResize` vs Dart output, 50 COCO inputs × 224/320 | bit-identical (JVM, kotlinc 2.1.0); JVM unit test 3 passed |
| Kotlin: `AdaptiveChannels.kt`, `StressService.kt`, `DartLinearResize.kt` | compile against `android.jar` (API 36) + Flutter embedding; APK not built (no Android SDK) |
| `paper-phase2` | not re-compiled (no TeX engine in this container) |

## Build health (2026-12-10 in the cloud container)

| Check | Result |
|---|---|
| Python `benchkit` tests | 156 passed; `test_find_adb` fails only because the container has no `adb` |
| `ruff check analysis/benchkit analysis/tests` | clean |
| Flutter analyzer (`lib`, `test`, `integration_test`) | no issues |
| Flutter tests (`test/adaptive`) | 60 passed |
| Android APK builds, Kotlin (`AdaptiveChannels.kt`) | **not run**: no Android SDK in the container |
| `paper-phase2` | not re-compiled (no TeX engine in this container) |

## Build health (run 2026-12-09 in the cloud container)

| Check | Result |
|---|---|
| Python `benchkit` tests | 126 passed; `test_find_adb` fails only because the container has no `adb` |
| `ruff check analysis` | 11 findings, all in the one-off script `analysis/auto_run_smart7.py`; package and tests clean |
| JSON Schema | Draft 2020-12 meta-schema check passes |
| Flutter analyzer (adaptive code, tests) | no issues |
| Flutter tests (`test/adaptive`) | all pass, including the new factor tests |
| Android APK builds (benchmark, adaptive), Kotlin native app | **not run**: no Android SDK in the container. Build on the author's PC |
| `paper-phase2` | compiles with XeLaTeX + BibTeX |

## Phase 1 check

`git diff --name-status v0.3.0-multidevice HEAD -- paper data/raw data/processed benchmark-spec/protocol.yaml data/exclusions.yaml`
shows no modified or deleted file. Added: 10 Phase 2 dev files under `data/raw/phase2/dev/` (allowed, ADR-0011) and
three built PDFs in `paper/` (`c5a5022`). The tag `phase1-final` named in ADR-0011 was never created; the freeze
point is `v0.3.0-multidevice` (`afaa30a`). The text corrections (ADR-0015, ADR-0016) live on `phase1-corrections`
as the planned v0.3.1 release, not on this branch.

`sha256sum -c docs/phase2/phase1-freeze.sha256` in a Linux (LF) checkout reports 5 of 604 files as FAILED
(`data/raw/dev-infinix-x650c/20261110_{android_native,flutter}_app_baseline_fp32_cpu_s01.jsonl`,
`paper/tables/rq{1-inference,2-e2e,3-cpu}.tex`). Their content is identical to the tag (empty `git diff`); the freeze
hashes were taken from CRLF copies on Windows (the stored hash equals the hash of the file with CRLF line ends,
checked 2026-12-09). Not a change to Phase 1. On Windows the check passes; a future freeze list should hash `git show
<tag>:<path>` blobs so it does not depend on line endings.

## Docs out of date (found in this audit)
- `docs/05-roadmap.md`: Phase 2 milestones end at the 4 Dec plan. (Fixed 2026-12-10.)
- `docs/04-device-matrix.md`: Phase 2 device names still TODO.
- `literature/notes/camara2026-uncertainty-interaction.md`, `docs/phase2/refined-plan.md`: use the retired RQ-A ids
  (kept as dated records of what was sent).
