# 0019 · P2-RQ1 pre-registration: models, inputs, configurations, factor doses and the requirement bound

- **Status:** accepted under delegation (2026-12-09). The author asked the agent to implement the approach it judged
  best; the author still has to read this ADR. Until the protocol is frozen, any item can be changed by amending this
  ADR (dated), never silently.
- **Date:** 2026-12-09
- **Deciders:** Hassaan Khalid (delegated to the AI agent; review pending)
- **Affects:** `benchmark-spec/protocol-adaptive.yaml` (2.0.0 draft: TBDs filled), `models/manifest-phase2.yaml` (new),
  `models/inputs-phase2.yaml` (generated), `models/scripts/export_phase2_models.py`, `models/scripts/fetch_coco_inputs.py`,
  `analysis/benchkit` (`rq1`, `runner_phase2`, `protocol`, CLI `rq1-pilot-bounds`), `apps/flutter_bench` (mode-scoped TBD
  guard, per-device bound, heat target), `experiments/EXP-003-adaptive.md` §10, `paper-phase2/sections/05-evaluation.tex`.

## Context
ADR-0018 defined P2-RQ1 (phenomenon) as a factorial design, but 2.0.0 left 33 pre-registration parameters TBD, among
them everything RQ1 needs: the model ids, the input set, the configurations, iteration and session counts, the factor
doses and the requirement bound. The author wrote to the co-author (email of 2026-12-09, PKT) that RQ1 results would
follow by the end of December 2026, so these must be fixed now, before any campaign data exists. Evidence used:

- `docs/phase2/model-candidates.md` (2026-12-02): official EfficientDet-Lite0 with NMS exists only as an int8 file;
  MediaPipe's fp32/int8 pair has no NMS in the graph. No official pretrained MobileNetV3 LiteRT file was found.
- Container check (2026-12-09): the Keras MobileNetV3-Large ImageNet weights file (SHA-256 `9bd517bb…`) converts to a
  LiteRT fp32 file that labels the TensorFlow example image "military uniform" (p = 0.862), so the weights are real.
- EXP-003 §9 (dev test 2026-12-02, Hot 8, Android 9): thermal status is always "none" below Android 10; battery
  temperature is readable (21–22 °C during the dev runs); `/proc/stat` is not readable.
- The app's campaign guard refused a run while any protocol value was null, including RQ2/RQ3 values (planner,
  detector, envelope) that can only be calibrated later. That would block RQ1 until RQ3 is ready.

## Options considered
1. **Leave the TBDs to the author.** Safest for authorship, but blocks the December RQ1 timeline; the author delegated.
2. **Fix every TBD now, RQ2/RQ3 included.** Rejected: planner and detector thresholds need steady traces first.
3. **Fix the RQ1 parameters now, by rules where a value needs data (chosen).** Values that depend on the device (bound,
   heat target) are fixed by a rule written before the data that sets them, from runs that are never analysed.

## Decision
1. **Models.** Classification: `mobilenetv3_large_imagenet` (Keras MobileNetV3-Large + official ImageNet weights),
   fp32, plus a full-integer int8 variant calibrated on 100 COCO images. Detection: `efficientdet_lite0_coco`, the
   official int8 file with NMS in the graph (SHA-256 `2e04c53b…`), int8 only. MobileBERT-QA is not part of EXP-003.
2. **Inputs.** 50 COCO val2017 images: ascending image id; licence id in {4, 5, 7, 8} (redistributable); at least one
   annotation with `iscrowd = 0`; a 3-channel RGB JPEG without EXIF rotation (grey/CMYK/rotated files decode
   differently in Dart and Android, which would break parity). The next 100 qualifying images are the int8 calibration
   set. The original files are used, not re-encoded. Script: `models/scripts/fetch_coco_inputs.py`.
3. **RQ1 configurations per model** (`rq1.configs`): the default path (`cpudef_<p>_dart`) and `cpu1_<p>_native`,
   `cpu4_<p>_native`, `gpu_<p>_native`, with p = fp32 for classification and int8 for detection. The default path
   shows the factors on what developers ship; the other three span the thread count and the delegate with the faster
   native pre-processing, so kernel effects are not hidden by Dart decoding. A configuration that fails the feasibility
   probe on a device is dropped for that device and logged.
4. **Run size.** 20 warm-up + 200 measured inferences per run (10 samples above the session p95); 8 sessions per cell
   (as Phase 1, ADR-0007); required cells only (the triple only if time allows).
5. **Drift** = `thread_default` with `threads_after: swap_1_4` (1 thread or the plugin default → 4; otherwise → 1).
   It acts on CPU configurations only; in GPU configurations the drift cells are kept as a negative control (the
   interaction contrast should be near 0). Runtime-version drift (a second build flavor) is not part of EXP-003.
6. **Load** = 4 stressor threads in the `:stress` process: half of the 8 cores of every registered device.
7. **Heat.** API ≥ 29: preheat until thermal status ≥ `moderate`. API < 29: preheat until the battery temperature
   reaches `target_battery_temp_c`, fixed by this rule: the temperature reached after 600 s of preheat in the Hot 8 dev
   re-test (EXP-003 §10.3), rounded down to a whole °C, so the campaign preheat normally ends before the 900 s cap.
   The app now logs the battery temperature every 60 s of every preheat.
8. **Order and carry-over.** Model × cell blocks are shuffled per session (seeded), configurations shuffled inside
   each block, and blocks with heat run after all other blocks: a heated phone cannot be cooled quickly, so heat in
   the middle would leak into later cells. Every non-heat run waits until the battery is ≤ 30 °C (`rq1.start_gate`;
   dev runs were at 21–22 °C). Heat runs skip the cool-down because their preheat sets the state.
9. **Requirement bound** (`requirement.bound_rule`): per device × model, 1.5 × the p95 of `end_to_end_ms` in the steady
   cell of the default configuration in the pilot session, rounded up to 5 ms, computed by `benchkit rq1-pilot-bounds`
   and written into `requirement.p95_bound_ms` before session s01. The pilot is a dev run of the whole session with
   the reserved session number 90 (`rq1.pilot_session`; the schema needs session ≥ 1) and is never analysed otherwise. 1.25 and 2.0 are reported only as an exploratory sensitivity check. A bound per device (not one
   per model) gives every device the same relative headroom; with one bound per model a fast device would meet it in
   every cell by construction, and RQ1's violation analysis would only ever see the slowest phone.
10. **Mode-scoped guard.** A factorial (RQ1) campaign run requires only the parameters under `models`, `inputs`,
    `requirement.p95_bound_ms`, `factors.drift|heat|load` and `rq1` (app `factorialScope`, benchkit `FACTORIAL_SCOPE`);
    every other mode still requires all. After this ADR exactly two RQ1 values remain TBD, both set by the rules above:
    `requirement.p95_bound_ms` and `factors.heat.target_battery_temp_c`.

## Consequences
- RQ1 can start once the official models are integrated in both apps and parity is re-checked (EXP-003 §10.2); RQ2/RQ3
  calibration can follow on its own schedule. RQ1 data carry `protocol_version 2.0.0`; if later RQ2/RQ3 fixes change
  the protocol version, RQ1 data are still analysed only among themselves (never pooled, rule 6).
- Detection has no precision axis in Phase 2; the paper says so.
- Classification int8 calibrates on COCO, not ImageNet, images (ImageNet needs registration and its images cannot be
  redistributed). The int8 accuracy guard (agreement with fp32) stays TBD and is fixed before RQ3 calibration.
- The bound and the heat target come from data the analysis never sees; the rule is dated here, before that data.
- Session length estimate (Hot 8, unverified until the pilot): 56 runs, about 1.5–2.5 h with heat last; a heat block in
  the middle would add a long cool-down after each of six heat blocks.
- Model licences are not yet confirmed from the model pages: `models/manifest-phase2.yaml` marks them TODO; they must
  be checked before an APK with these files is published.
- Updated: protocol 2.0.0 draft (TBDs 33 → 22, of which 2 for RQ1), app guard and preheat, benchkit runner order and
  start gate, `rq1-pilot-bounds`, EXP-003 §10, paper evaluation section (AI-draft).

## Amendments
- **2026-12-12 (ADR-0021, ADR-0022), after the Smart 7 dev test.**
  - Item 1: the MobileNetV3 int8 variant is **deferred** (XNNPACK prepare failure and a wrong top-1 with TensorFlow
    2.21). It is not exported, bundled or required for RQ1. Classification in RQ1 stays fp32, as item 3 already said.
  - Item 6: load = **half of the present cores** per device (`half_present_cores`), not 4 threads everywhere. The
    "8 cores on every registered device" premise was wrong: the Smart 7 has 4 cores. The stressor runs as a foreground
    service, and its delivered duty is logged.
  - Item 7: the rule is unchanged; the preheat now burns every present core and logs progress every 60 s. Open: a
    per-device battery-temperature target if the Smart 7's thermal status never moves (ADR-0022 item 4).
  - Item 3 (pre-processing paths): the native path's resize is now an exact port of the Dart resize (ADR-0021),
    because the old Skia resize made the two paths give different tensors and different answers.
