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
