# EXP-003 · Phase 2 adaptive campaign: calibration sweep, controllers × scenarios, energy

- **Status:** PLANNED (not started). Nothing in this file is a result.
- **Date(s):** January 2027 (target, P2-M5)
- **Operator:** Hassaan Khalid
- **Protocol version:** `benchmark-spec/protocol-adaptive.yaml` **1.0.0** (must be `status: frozen`, no TBDs) · schema 1.2
- **ADRs:** 0011 (scope), 0012 (architecture), 0013 (drift detection), 0014 (energy)
- **Devices:** 4–6 Android devices across entry/mid/high tiers. See `docs/04-device-matrix.md` "Phase 2 device plan". TODO(author): list device_ids once registered.
- **App build:** `apps/flutter_bench` adaptive entry point (`app-release-adaptive.apk`), plus a drift build (`LITERT_OVERRIDE=<version>`, `app-release-adaptive-drift.apk`). Record both APK SHA-256 and the fingerprint (`TfLiteVersion`, library SHA-256) printed at start-up.
- **Raw data:** `data/raw/phase2/exp003/<device_id>/` (append-only). Energy sidecars: `.../<device_id>/energy_sidecar/`.

## 0. Pre-registration (before any data; dated, in an ADR)
- [ ] All `null  # TBD` values in `protocol-adaptive.yaml` fixed and `status: frozen` (`python -m benchkit export-protocol` prints 0 unresolved)
- [ ] Thresholds N, M, K, X and the other TBDs in `docs/01-research-questions.md` fixed
- [ ] Recovery tolerance for H-A2₃ fixed (passed as `RECOVERY_TOL` to `make phase2-analyze`)
- [ ] Planner algorithm chosen from synthetic-trace tests (`flutter test test/adaptive`)
- [ ] Page-Hinkley δ, λ calibrated on steady traces from **pilot** sessions that are not reused for evaluation
- [ ] Native pre-processing parity tolerances fixed (harness-contract §7.2)

## 1. Per-device setup (once per device)
1. Register: `python scripts/adb/register_device.py --out experiments/devices/<device_id>.json`; add the row to `docs/04-device-matrix.md` and the entry to `benchmark-spec/devices.yaml`.
2. Energy probe (unplugged if possible, or wireless): `python scripts/adb/energy.py probe --seconds 120 --out experiments/devices/<device_id>-energy-probe.json`. Decide the energy method per ADR-0014 and note it in the device matrix.
3. Install the adaptive APK. Run the parity test: `flutter test integration_test/native_preprocess_parity_test.dart -d <serial>`. Paste the `[PARITY]` lines into §6 below.
4. Thread check: run one `fixed` calibration run each for `cpu1`, `cpu2` and `cpu4`, and confirm that `runtime_fingerprint.threads_observed` matches. **If it does not, stop**: threads cannot be set in Flutter (ADR-0012 precondition), so write a follow-up ADR.
5. Drift build: confirm that its fingerprint differs (`litert_version`, `lib_sha256`) and that it loads without crashing. If it crashes, record "runtime_version injection infeasible on this plugin" and keep only thread-default drift.

## 2. Calibration sweep (offline knowledge for best_static and oracle)
For each model and each feasible config_id, 3 sessions × (20 warm-up + 100 measure), with the controller set to `fixed`, under these scenarios:
- `calibration` (steady)
- `background_load`
- `thermal`
```powershell
adb shell am start -n pk.edu.uos.bench.flutter_bench/.MainActivity --es mode calibration --es controller fixed `
  --es model efficientdet_lite0 --es config_id cpu4_fp32_native --es scenario calibration --ei session 1 --ez autorun true
```
Then build `campaign.json`, rebuild the APK so it is bundled, and record the new APK SHA-256:
```powershell
make phase2-campaign
```

## 3. Evaluation sessions
- 8 sessions per cell: device × model × controller {default, best_static, adaptive, oracle} × scenario {steady, drift_injected, background_load, thermal}.
- Order: controllers × scenarios shuffled per session (seed `20270101 + session`). Save the order here.
- Cooldown 60 s; start only at thermal status `none`/`light` (except the thermal scenario, which pre-heats itself).
- Latency runs plugged in; energy runs as in §4.
```powershell
adb shell am start -n pk.edu.uos.bench.flutter_bench/.MainActivity --es mode run --es model efficientdet_lite0 `
  --es controller adaptive --es scenario drift_injected --ei session 1 --ez autorun true
```
Orchestrated alternative (plugged in, latency runs only). It runs all cells of a session in the seeded order, with a cool-down between cells. It then pulls the files append-only and validates them. The order is saved to `experiments/logs/`.
```powershell
python -m benchkit phase2-run --device <device_id> --session 1 --models efficientdet_lite0 --dry-run   # print/log the order
python -m benchkit phase2-run --device <device_id> --session 1 --models efficientdet_lite0 --install
python -m benchkit phase2-run --device <device_id> --session 1 --mode calibration --models efficientdet_lite0 --config-ids cpu4_fp32_dart gpu_fp32_native
```
`--dev` runs (TBDs allowed, `1.0.0-dev`) land in `data/raw/phase2/dev/`, never in `exp003/`.
TODO(author): the protocol's order clause "scenario blocks alternate first controller across sessions" is ambiguous next to a full shuffle. The orchestrator does the full seeded shuffle only. Confirm or change this before the campaign.

## 4. Energy runs (ADR-0014)
- Battery 50–90 %, airplane mode, brightness 50 %, **USB disconnected**, no wireless ADB.
- For each device × model × controller (steady): `--ez energy true`, run length per `energy.run_seconds`. Also run an idle-app baseline of the same length:
  ```powershell
  adb shell am start -n pk.edu.uos.bench.flutter_bench/.MainActivity --es mode idle --es controller fixed --es scenario steady `
    --es model efficientdet_lite0 --es config_id cpudef_fp32_dart --ei session 1 --ez autorun true
  ```
  Then unplug, wait `energy.idle_baseline_seconds` (+ margin), reconnect, and run `python -m benchkit phase2-pull --device <device_id>`. `phase2-analyze` writes `idle_baseline.csv` (mean idle power, mW).
  TODO(author): ADR-0014 says "energy per inference above idle", but `energy_per_inference` does not subtract the idle baseline yet; both are reported separately. Decide which idle run is subtracted (same device × model × session?) before the campaign.
  Note: the launch above still uses USB. Start the run, then unplug. The first seconds before unplugging are sampled while charging (`is_charging: true`), so exclude them in the analysis.
- Optional cross-check: `python scripts/adb/energy.py start` before unplugging; after reconnecting, run `python scripts/adb/energy.py stop`, then `python scripts/adb/energy.py pull --out data/raw/phase2/exp003/<device_id>/energy_sidecar/<YYYYMMDD>_<model>_<controller>_s<NN>.csv`.

## 5. After each day
- [ ] `adb pull` `/sdcard/Android/data/pk.edu.uos.bench.flutter_bench/files/results_phase2/` to `data/raw/phase2/exp003/<device_id>/`
- [ ] `python -m benchkit validate data/raw/phase2` shows 100 % valid
- [ ] Session accounting table below updated; any exclusion goes in `data/exclusions.yaml` with a reason

## 6. Parity and fingerprint log
| Device | APK SHA-256 | LiteRT (fingerprint) | lib SHA-256 | threads 1/2/4 observed | Parity max diff fp32 / int8 | Digest mismatches |
|---|---|---|---|---|---|---|
| TODO | | | | | | |

Dev values (not campaign data), `dev-infinix-mobility-limited-infinix-x650c`, 2026-12-02: APK `44fc955b…` (threads fix),
fingerprint `2.20.0-dev0+selfbuilt`, lib `246a3e0f…`, threads_observed cpu1 → 2, cpu4 → 7 (cpu2 not run), parity test not
run. Dev smoke-test findings: §9 at the end of this file.

## 7. Session accounting
| Device | Session | Order (seed) | Files | Records | Excluded | Notes |
|---|---|---|---|---|---|---|
| TODO | | | | | | |

## 8. Smoke tests done before the campaign (not data)
- 2026-11-22, `dev-infinix-x6515` (Smart 7), `scripts/adb/energy.py probe --seconds 30` over adb:
  - sysfs `/sys/class/power_supply/battery`, `current_now` and `voltage_now` update about every 0.21 s;
  - `current_now` step is 300 µA; `charge_counter` did not change within 30 s.
  - This is a script check only. Repeat the full 120 s probe unplugged in §1.

## Analysis
`make phase2-analyze RECOVERY_TOL=<pre-registered>` writes:
- `data/processed/phase2/{summary,controller_comparisons,drift_metrics,overhead_metrics}.csv`
- `paper-phase2/figures/rqa1-*.pdf`
- `paper-phase2/tables/rqa{1,2,3}-*.tex`

## 9. Dev smoke test 2026-12-02 (`--dev`, `1.0.0-dev`; not campaign data)
Device `dev-infinix-mobility-limited-infinix-x650c` (Infinix Hot 8, Android 9), USB powered, battery 77 %, `efficientdet_lite0`.
Files: `data/raw/phase2/dev/dev-infinix-mobility-limited-infinix-x650c/` (9 files, 2,340 records; order logs in `experiments/logs/dev_*`).
They fail validation only on `protocol_version: 1.0.0-dev`, as designed; with the suffix removed (scratch copy) all are schema-valid.

| Session | Cells | Outcome |
|---|---|---|
| s01 (APK `2f5629ce…`) | default / best_static / adaptive / oracle × steady | 4/4 ended cleanly, 300 records each |
| s02 (same APK) | adaptive × drift_injected / background_load / thermal | 3/3 clean. The first attempt was cancelled: USB dropped once and the runner lost logcat, so the session was restarted |
| s03 (APK `44fc955b…`) | calibration cpu1_fp32_dart, cpu4_fp32_dart | 2/2 clean, 120 records each |

Observations (dev defaults, one device, one model; engineering notes, not paper results):
1. **Energy probe** (`experiments/devices/…_energy_probe.json`, 60 s at 1 s, charging): `current_now` updates every
   ~1.27 s (step 300 µA). `voltage_now` and `charge_counter` did not change in 60 s. A 120 s probe at 0.1 s hung on
   this phone (the adb loop is slower than the interval) and was killed.
2. **Fingerprint alarm in every run.** The loaded library reports `2.20.0-dev0+selfbuilt`, but the knowledge base
   expects `2.20.0` (the Phase 1 hard-coded string). Every run, steady included, starts with a `fingerprint` drift
   event. The KB expectation must come from an observed fingerprint, not from Phase 1 metadata.
3. **Page-Hinkley false alarms on steady** with the dev `delta`/`lambda`: 5–7 alarms per 300 iterations (mostly
   `preprocess`), about 20 per 1000. These TBDs must be calibrated on steady traces before H-A2.
4. **The selector walks through every arm.** Each arm's measured latency is above its Phase 1 prior, so an untried arm
   always looks better. The loop "exploits" to it every `min_dwell` iterations (6–8 switches in the first 150). These
   moves are labelled `exploit` and are not charged to the exploration budget. Decision needed (ADR-0012): debias the
   priors, or charge untried-arm trials to the budget.
5. **`threads_observed` was always 1.** Threads were counted only around interpreter creation, and XNNPACK creates its
   pool on the first invoke. Fixed on 2026-12-02: threads are re-counted once after the first invoke of each CPU build.
   On the phone this now gives cpu1 → 2 and cpu4 → 7 (threads created since the build + 1, so not an exact pool size).
   cpu/wall is about 1.0 vs about 2.0, and median inference is 202 vs 86.5 ms. The §6 acceptance rule ("matches
   threads_configured") needs to change accordingly.
6. **The thread-default injection is visible in cpu/wall:** about 1.2 on cpu1 configs before iteration 100, and
   2.1–2.3 after it.
7. **`bg_cpu_pct` is always null on Android 9.** Apps cannot read `/proc/stat` (SELinux, Android 8+), so
   background-load attribution cannot work on this device as designed. Decision needed.
8. **`thermal_status` is always `none` on API < 29.** `MainActivity.getThermalStatus` returns a constant "none" below
   Android 10. The preheat therefore ran its full 900 s, and every thermal-scenario record says `none`. This also means
   the Phase 1 thermal exclusion rule could never trigger on this phone. Battery temperature is readable and could serve
   as a proxy. Decision needed (shared Phase 1 code, frozen).
9. **Detection digests are all `det:0`, as in Phase 1.** The cause is that the model files are untrained architecture
   stubs (see ADR-0016, proposed). The int8 accuracy guard is meaningless until this is resolved.

## 10. P2-RQ1 factorial runs (protocol-adaptive 2.0.0, ADR-0018)

### 10.1 Design
Fixed configurations (`controller: fixed`, no loop) in the factor cells `steady`, `drift`, `heat`, `load`,
`drift+heat`, `drift+load`, `heat+load` (triple optional). Every factor is active from iteration 0; the 20 warm-up
iterations absorb the onset. `steady` is the re-measured Phase 1 baseline with the official models and real images.
Outputs: `<date>_flutter_<model>_<config_id>_factorial-<cell>_s<NN>.jsonl` (schema 1.3).
Analysis: `python -m benchkit rq1-analyze` → `data/processed/phase2/rq1_{sessions,cells,interactions,best_config}.csv`.

### 10.2 Before the campaign (pre-registration: ADR-0019)
- [x] Models, inputs, `rq1.configs`, `measure_iterations` 200, `sessions_per_cell` 8, drift `thread_default`
      (`swap_1_4`), order (heat blocks last) and start gate (battery ≤ 30 °C): ADR-0019, 2026-12-09. Amended
      2026-12-12 (ADR-0022): load = half the present cores (`half_present_cores`), stressor as a foreground service
      with measured duty, preheat on all cores; MobileNetV3 int8 deferred (RQ1 classification is fp32 only).
- [x] COCO inputs fetched on the author's PC → `models/inputs-phase2.yaml` committed (`b7601b4`, 2026-12-12).
- [ ] Models exported on the author's PC → SHA-256 from `models/phase2/export-lock.json` into
      `models/manifest-phase2.yaml` (step 2). Detector verified (`2e04c53b…`, 2026-12-12); the fp32 classifier hash
      still needs a written lock (re-test step R1).
- [ ] `factors.heat.target_battery_temp_c` from the dev re-test preheat curve (step 3, ADR-0019 item 7).
- [x] App integration of the official models (agent, 2026-12-10, ADR-0019: registry ids, raw uint8 detector input with
      quantisation check, outputs by index, 1000-class classifier, Phase 2 input folder, hash check of every model file).
- [ ] Parity re-check Dart vs native with the new models, `make phase2-assets`, adaptive APK rebuilt and its SHA-256
      recorded here (steps 3–5). 2026-12-12: **failed** (max diff 220/152 levels); cause found and fixed in ADR-0021
      (native resize = exact port of the Dart resize). Re-check on a device pending (re-test step R3).
- [ ] Stressor dose checked on a device after ADR-0022: duty near 1.0, process policy `fg`, a load effect on `cpu1`
      (re-test step R4).
- [ ] Pilot (dev session 90) → `requirement.p95_bound_ms` by `benchkit rq1-pilot-bounds` (step 4, ADR-0019 item 9),
      dated amendment to ADR-0019, `benchkit export-protocol`, APK rebuilt.
- [ ] Campaign s01–s08 per device (step 5).

### 10.3 Steps on the author's PC (PowerShell, repo root, branch `phase2-rq1-rq2`)
Updated 2026-12-10. The branch changed: `phase2-rq1-rq2` = the Phase 2 work of `phase2-rq1-prereg` (up to `288e699`)
+ the Phase 1 v0.3.1 corrections from `main` + the official-model integration
(ADR-0019) + the RQ2 analyze step (ADR-0020). Every run below is a **dev run** (`--dev`, files in
`data/raw/phase2/dev/`, never analysed) except step 9.

Step 0, once: branch, Python packages, PYTHONPATH for this PowerShell window. Commit or stash local changes first.
```powershell
git fetch origin
git switch phase2-rq1-rq2
pip install -r analysis/requirements.txt pillow tensorflow
$env:PYTHONPATH = "analysis"
```

Step 1, inputs (needs images.cocodataset.org; downloads the 241 MB annotation zip once into `models/cache/`).
Writes 50 test images to `assets/inputs-phase2/vision/`, 100 calibration images to
`assets/inputs-phase2/calibration/` and the manifest. Commit only the manifest (images are git-ignored):
```powershell
python models/scripts/fetch_coco_inputs.py
git add models/inputs-phase2.yaml; git commit -m "data(inputs): Phase 2 COCO input manifest (ADR-0019)"
```

Step 2, models (TensorFlow is needed only for MobileNetV3). Writes `models/phase2/*.tflite` (git-ignored) and
`models/phase2/export-lock.json`. Since ADR-0022 the int8 classifier is deferred and not built by default:
```powershell
python models/scripts/export_phase2_models.py --out models/phase2
Get-Content models/phase2/export-lock.json
```
Check in the lock: `efficientdet_lite0_coco/int8` sha256 starts with `2e04c53b`; `mobilenetv3_large_imagenet/fp32`
has `sanity_top1` 'military uniform'. Copy the fp32 `sha256` into `models/manifest-phase2.yaml`
(`variants.fp32.sha256`, replacing `null`) and commit the manifest. `models/phase2/` is git-ignored: paste the lock
text into the chat for the record. Dev runs work without the hash (the app logs the measured hash); campaign runs
refuse a `null` hash.

Step 3, app assets (what `make phase2-assets` does): protocol with model hashes, knowledge base, and the model and
image files copied into the app after their hashes are checked. `stage_phase2_assets.py` must end without `ERROR`:
```powershell
python -m benchkit export-protocol
python -m benchkit knowledge-base data/raw
python models/scripts/stage_phase2_assets.py
```

Step 4, build the adaptive APK:
```powershell
cd apps/flutter_bench
flutter pub get
flutter build apk --release -t lib/main_adaptive.dart
Move-Item build/app/outputs/flutter-apk/app-release.apk build/app/outputs/flutter-apk/app-release-adaptive.apk -Force
Get-FileHash build/app/outputs/flutter-apk/app-release-adaptive.apk
```
Write the APK SHA-256 in the results below.

Step 5, parity Dart vs native pre-processing with the new models (phone connected, `adb devices` shows it):
```powershell
flutter test integration_test/native_preprocess_parity_test.dart -d <serial>
cd ../..
```
Expect: `All tests passed!` and one `[PARITY] <model> <precision> max|diff|=… digest_mismatches=0/50
distinct_digests=…` line per model and precision (tolerance 4 levels, 4/255 for float inputs). `distinct_digests`
must be well above 1 (the model really reacts to the images). A failure blocks the campaign: send the `[PARITY]` lines.
If only `digest_mismatches` is above 0 while `max|diff|` is within tolerance, the two decoders differ on a borderline
image: that needs a documented decision, not a silent fix.

Step 6, Hot 8 heat curve and factorial check with the official detector (heat ends at the 900 s cap in dev mode, the
detail logs the battery temperature every 60 s):
```powershell
python -m benchkit phase2-run -d dev-infinix-mobility-limited-infinix-x650c -k 6 --mode factorial --models efficientdet_lite0_coco --config-ids cpudef_int8_dart cpu1_int8_native cpu4_int8_native --scenarios steady drift load drift+load heat --install --dev --cooldown 30
```
Expect: 15 files `*_factorial-<cell>_s06.jsonl`; `output_digest` like `det:<n>:<class>` (not all identical);
`threads_observed` changed in `drift` (cpu1 → 4, cpu4 → 1); the stressor on in `load`; in `heat` a detail like
`preheated 900 s, ended: timeout, api 28, … curve 0:… 60:… 600:…`. The 600 s value, rounded down, is
`factors.heat.target_battery_temp_c` (ADR-0019 item 7).

Step 7, RQ2 analyze step on the device (interaction-aware loop, 300 iterations in dev mode, drift at 100, load from
100 to 200). In a second window, `adb logcat -s flutter` shows the `[DRIFT]` and `[ENVELOPE]` lines with the
attributed set:
```powershell
python -m benchkit phase2-run -d dev-infinix-mobility-limited-infinix-x650c -k 7 --models efficientdet_lite0_coco --controllers interaction_aware single_source --scenarios steady drift load drift+load --dev --cooldown 30
```
Expect: in `drift` an event near iteration 100 with `U1`; in `load` one with `U3_load` (on Android 9 from the CPU/wall
ratio, so it may be missed); in `drift+load` both; in `steady` few or no events; `single_source` records with no
`uncertainty_attribution`. These are dev defaults (W 20, width 0.2), not calibrated values: send the files, do not
judge accuracy from them. The knowledge base has priors only for the Phase 1 stand-in model ids, so with the official
models the planner starts from the plugin default without priors and `kb_expected_ms` is empty (no knowledge-base
check): expected today; Phase 2 priors come from the calibration sweep (§2) before RQ2/RQ3.

Step 8, the same as steps 6 and 7 on the Smart 7 (Android 12: thermal status exists, so heat ends at `moderate`):
use `-d dev-infinix-x6515` (check the id with `python -m benchkit devices`).

Step 9, pilot (dev session 90, the full RQ1 session, about 2 h per device; never analysed), then the bound:
```powershell
python -m benchkit phase2-run -d <device_id> -k 90 --mode factorial --models mobilenetv3_large_imagenet efficientdet_lite0_coco --install --dev
python -m benchkit rq1-pilot-bounds data/raw/phase2/dev/<device_id>
```
Paste the printed `p95_bound_ms` mapping into `benchmark-spec/protocol-adaptive.yaml`, date it in ADR-0019 (with the
heat target from step 6), then `python -m benchkit export-protocol` and rebuild the APK (step 4). Run the pilot on
each campaign device before its s01.

Step 10, campaign (8 sessions per device; heat blocks run last in each session; non-heat runs wait for ≤ 30 °C):
```powershell
python -m benchkit phase2-run -d <device_id> -k 1 --mode factorial --models mobilenetv3_large_imagenet efficientdet_lite0_coco
python -m benchkit rq1-analyze
```

After each step, push the dev files and the commits to the branch, or send the files, so the agent can check them:
`git add data/raw/phase2/dev; git commit -m "data(exp-003): dev re-test <date> (not campaign data)"; git push`.

Results 2026-12-10: not run on that day; the steps ran on 2026-12-12 on the Smart 7 (below).

#### Results 2026-12-12/13, Smart 7 (`dev-infinix-x6515`), steps 1–7 (dev, never analysed)
Phone: Infinix Smart 7 (`Infinix_X6515`), MT6761 (four Cortex-A53 cores), Android 12 / API 31, wireless ADB, **not
charging** (author's decision; the protocol says plugged in). PC: Flutter 3.44.5, Python 3.11.9, TensorFlow 2.21.0.
Files: `data/raw/phase2/dev/dev-infinix-x6515/` (`e6e4237`; 15 factorial files `s06`, 8 RQ2 files `s07`). The full
report is in the conversation of 2026-12-12; the facts that matter are here.
- **Step 1** inputs: 50 + 100 COCO images, 0 skipped by rule 4, manifest committed (`b7601b4`).
- **Step 2** models: detector OK (`2e04c53b…`). MobileNetV3 int8 failed (XNNPACK prepare, node 130; without delegates
  top-1 'Windsor tie' 0.203); fp32 fine ('military uniform' 0.862). Rerun with `--skip-mobilenet`, so no lock for
  MobileNet and no hash in the manifest. → ADR-0022 item 1 (int8 deferred).
- **Step 4** APK SHA-256 `9D6DFC72754CE175D175A8D4C26A44465E088DEDE2C233C3CAC6702BE84E6770` (164,074,473 B). Gradle
  warned that Flutter will soon need Gradle ≥ 8.14, AGP ≥ 8.11.1 and Kotlin ≥ 2.2.20.
- **Step 5 parity: FAIL.** `[PARITY]` max|diff| / digest mismatches: `mobilenetv3_large_imagenet` fp32 220 / 11,
  int8 220 / 22; `efficientdet_lite0_coco` int8 152 / 17; stand-ins `mobilenetv3_large` fp32 0.282 / 0, int8 72 / 0;
  `efficientdet_lite0` fp32 and int8 0.0157 / 0. Cause: different resize sampling grids (ADR-0021). The Dart-vs-native
  comparisons in these dev files are confounded by different pre-processing.
- **Step 6 factorial** (detector, medians of `end_to_end_ms`, ms): cpudef steady 658.2, drift 399.8, load 642.7,
  drift+load 815.8, heat 654.8; cpu1 430.4, 200.6, 430.2, 633.0, 433.8; cpu4 204.7, 431.3, 625.1, 443.1, 681.4
  (heat cpu4 p95 1669). Drift worked (threads cpu1 → 3 observed, cpu4 → 1). Load slowed only cpu4 and heat matched
  steady in two of three cells: the stressor did not get its intended CPU share (ADR-0022 item 2). Thermal status
  stayed `none`; every preheat ran to the 900 s cap; battery at 600 s: 24.6, 25.1, 29.3 °C (flat or falling curves).
  `threads_observed` is noisy (steady cpu1 shows 4, cpu4 shows 7).
- **Step 7 RQ2** (interaction_aware / single_source × steady, drift, load, drift+load; 300 iterations): drift →
  envelope at it119 [U1] (correct), plus a change-detector event at it89 [U5] before the onset; load → no `U3_load`
  event (`bg_cpu_pct` null on Android 12 too; load did not reach cpudef); drift+load → it119 [U3_load] (U1 missed,
  threads 4 → 4) and it223 [U4] when the load ended; steady → two [U5] events. Every run made one `explore` switch
  near it185 (cpudef → cpu1_int8_dart, about 20 ms). `single_source` records carry no attribution (as designed);
  `kb_expected_ms` null (no priors yet). → ADR-0022 item 6 (for an ADR-0020 amendment).
- **Runner and session:** heat cells timed out at the runner's 900 s idle limit (= the preheat cap) and were
  force-stopped; two were rerun by a throwaway script. The screen locked between cells and wireless ADB dropped twice.
  A rerun overwrote the order log. → ADR-0022 item 5.
- Durations: step 6 took 2 h 27 min plus 56 min of reruns; step 7 29 min.

#### Re-test after ADR-0021 and ADR-0022 (next device session; dev runs)
Goal: show that parity passes, the stressor gets its dose, heat heats, and the runner survives a heat cell. Phone
**plugged in** (charger; wireless ADB still works), screen lock without PIN if possible. Pull the branch first
(`git pull`).

Step R1, models (fp32 lock) and assets, then commit the manifest hash:
```powershell
python models/scripts/export_phase2_models.py --out models/phase2
Get-Content models/phase2/export-lock.json
```
Copy `mobilenetv3_large_imagenet/fp32` `sha256` into `models/manifest-phase2.yaml`, then
`python -m benchkit export-protocol` (expect 2 factorial TBDs: the bound and the heat target),
`python models/scripts/stage_phase2_assets.py` (expect "int8: deferred (ADR-0022), not staged"), and commit:
`git commit -am "data(models): MobileNetV3 fp32 hash from export lock (ADR-0019, ADR-0022)"`.

Step R2, build the adaptive APK (step 4) and record its SHA-256. Optional JVM check of the resize port:
`cd apps/flutter_bench/android; ./gradlew :app:testReleaseUnitTest; cd ../../..` (expects 3 tests passed).

Step R3, parity (step 5). Expect for `mobilenetv3_large_imagenet` fp32 and `efficientdet_lite0_coco` int8 a max|diff|
of a few levels (desk check with libjpeg-turbo: 3) and `digest_mismatches=0/50`. The int8 classifier prints
"skipped: not offered". Send all `[PARITY]` lines. If a digest still differs, follow ADR-0021 "If parity still fails".

Step R4, stressor check (about 5 min). Start a load run:
```powershell
python -m benchkit phase2-run -d dev-infinix-x6515 -k 8 --mode factorial --models efficientdet_lite0_coco --config-ids cpu1_int8_native --scenarios load steady --install --dev --cooldown 30
```
While the `load` cell runs, in a second PowerShell window (single quotes, so the phone's shell expands `$(…)`):
```powershell
adb shell 'ps -A -o PID,PCY,NAME | grep stress'
adb shell 'cat /proc/$(pidof pk.edu.uos.bench.flutter_bench:stress)/cgroup'
```
Expect the policy column `fg` (not `bg`), the load injection detail `2 threads (half_present_cores, 4 cores present),
duty 0.9… over … s`, and `cpu1` slower under load than in steady. Send the `ps` and `cgroup` output and the detail.

Step R5, heat curve on the Smart 7 (and on the Hot 8 for its battery target), one cell each:
```powershell
python -m benchkit phase2-run -d dev-infinix-x6515 -k 8 --mode factorial --models efficientdet_lite0_coco --config-ids cpu1_int8_native --scenarios heat --dev
```
Expect `[PREHEAT] 60 s battery … thermal … duty …` lines every minute, the run ending `done` (no runner timeout), and
a preheat detail with `threads 4 of 4 cores, duty …` and a rising curve. On the Smart 7, note whether the thermal
status leaves `none` (if it never does, ADR-0022 item 4 needs the per-device battery target). On the Hot 8
(`-d dev-infinix-mobility-limited-infinix-x650c`), the 600 s value, rounded down, is `target_battery_temp_c`.

Step R6, only if R3–R5 pass: repeat steps 6 and 7 on the Smart 7 (plugged in) and send the files as before. Then the
pilot (step 9).
