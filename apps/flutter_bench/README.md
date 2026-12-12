# Flutter Benchmark Harness (`flutter_bench`)

**Status:** Phase 2 Complete (Ready for device execution).

A Flutter/Dart benchmark harness application adhering strictly to [`benchmark-spec/harness-contract.md`](../../benchmark-spec/harness-contract.md) and emitting records compliant with [`benchmark-spec/result-schema.json`](../../benchmark-spec/result-schema.json).

## Specifications & Toolchain (ADR-0008)
- **Framework:** Flutter SDK 3.44.5 (channel stable)
- **Language:** Dart 3.12.2
- **Key Plugins:**
  - `tflite_flutter: 0.10.4` (pins LiteRT/TFLite C runtime with `lastNativeInferenceDurationMicroSeconds`)
  - `image: 4.3.0` (pure Dart bilinear resize and decoding for realistic developer baseline)
  - `crypto: 3.0.8` (runtime model SHA-256 verification)
  - `path_provider: 2.1.6` (file I/O)
- **Package:** `pk.edu.uos.bench.flutter_bench`

## Architecture & Modules
```
lib/
├── main.dart                # App entrypoint and headless argument parsing
└── src/
    ├── config/              # Protocol constants & SHA-256 asset verification
    ├── export/              # JSONL record serializer conforming to schema 1.1
    ├── harness/             # Benchmark execution loop, timing boundaries, cooldown
    ├── metrics/             # PSS, CPU %, and thermal status via platform channel
    ├── tasks/               # Classification, Detection, and QA pipelines
    └── ui/                  # Static UI and headless autorun handler
```

## Build & Run Instructions

### 1. Build Release APK
> [!IMPORTANT]
> Never collect benchmark data using `flutter run` (debug JIT). Always use an AOT release APK.
```bash
cd apps/flutter_bench
flutter build apk --release
```

### 2. Install on Device
```bash
adb install -r build/app/outputs/flutter-apk/app-release.apk
```

### 3. Headless Execution
Trigger automated benchmark sessions headlessly via ADB intent extras:
```bash
# Run Session 1 automatically
adb shell am start -n pk.edu.uos.bench.flutter_bench/.MainActivity --es session 1 --ez autorun true
```

### 4. Pull Exported Benchmark Results
```bash
adb pull /sdcard/Android/data/pk.edu.uos.bench.flutter_bench/files/results/ data/raw/<device_id>/
```

---

## Adaptive mode (Phase 2, protocol-adaptive 2.0.0 draft)

A separate Dart entry point (`lib/main_adaptive.dart`) implements the MAPE-K loop of ADR-0012/0013/0020.
Benchmark mode (`lib/main.dart`, `lib/src/{config,harness,tasks,metrics,export,ui}`) is unchanged; the
only shared edits are one channel registration line in `MainActivity.kt`, the `:stress` service in the
manifest, an opt-in `LITERT_OVERRIDE` block in `android/app/build.gradle`, and two small asset folders.

| File | MAPE-K role |
|---|---|
| `lib/src/adaptive/config_space.dart` | configuration space and `config_id` |
| `lib/src/adaptive/fingerprint.dart` | runtime fingerprint: `TfLiteVersion()`, library SHA-256, threads observed (Analyze) |
| `lib/src/adaptive/page_hinkley.dart` | two-sided Page-Hinkley change detector (Analyze) |
| `lib/src/adaptive/mape_k.dart` | Monitor → Analyze → Plan step |
| `lib/src/adaptive/analyze.dart` | uncertainty envelope per stage and set-valued attribution from surrogates (U1, U3_thermal, U3_load; U4/U5), ADR-0020 |
| `lib/src/adaptive/adaptive_models.dart` | model registry: Phase 2 official models (files and SHA-256 from `protocol.json` `model_files`) and Phase 1 stand-ins (dev only) |
| `lib/src/adaptive/phase2_tasks.dart` | ImageNet classifier and COCO detector tasks for the official models (outputs by index) |
| `lib/src/adaptive/selector.dart` | prior-seeded discounted-UCB / ε-greedy planner with budget, switch cost, hysteresis, memory cap |
| `lib/src/adaptive/knowledge_base.dart` | Knowledge: reads `assets/kb/knowledge_base.json` |
| `lib/src/adaptive/vision_preprocess.dart` | Dart and native pre-processing paths, input encodings (float 0..1, float 0..255, int8, raw uint8) |
| `lib/src/adaptive/adaptive_runner.dart` | Execute, injections, energy sampling, model hash and input-quantisation checks, schema 1.3 records |
| `android/.../AdaptiveChannels.kt`, `StressService.kt` | native decode, battery, library hash, present cores; stressor as a foreground service with measured duty (ADR-0022) |
| `android/.../DartLinearResize.kt` | native resize: exact port of the Dart `copyResize` linear (ADR-0021), checked by `android/app/src/test/.../DartLinearResizeTest.kt` (`./gradlew :app:testReleaseUnitTest`) and `test/adaptive/resize_parity_golden_test.dart` |

### Build (APK goes to a separate file so the Phase 1 benchmark APK is not overwritten)
```powershell
cd apps/flutter_bench
flutter build apk --release -t lib/main_adaptive.dart
Move-Item build/app/outputs/flutter-apk/app-release.apk build/app/outputs/flutter-apk/app-release-adaptive.apk -Force
# Drift-injection build (runtime_version scenario): set LITERT_OVERRIDE=<litert version> before building.
```
Before building, generate the assets (repo root, `PYTHONPATH=analysis`; `make phase2-assets` does all three):
```powershell
python -m benchkit export-protocol              # assets/adaptive/protocol.json (with model_files and hashes)
python -m benchkit knowledge-base data/raw      # assets/kb/knowledge_base.json
python models/scripts/stage_phase2_assets.py    # assets/models-phase2/*.tflite + assets/inputs-phase2/vision/*.jpg, hash-checked
```
`assets/adaptive/campaign.json` comes from `benchkit campaign-config` after the calibration sweep. The model files and
COCO images are git-ignored; they come from `models/scripts/export_phase2_models.py` and `fetch_coco_inputs.py`
(EXP-003 §10.3). Campaign runs refuse a model whose hash is `null` in the protocol or differs from the file.

### Run
```powershell
adb shell am start -n pk.edu.uos.bench.flutter_bench/.MainActivity --es mode run --es model efficientdet_lite0_coco `
  --es controller interaction_aware --es scenario steady --ei session 1 --ez dev true --ez autorun true
# P2-RQ1 factorial run (fixed configuration, factor cell, no loop; ADR-0018):
adb shell am start -n pk.edu.uos.bench.flutter_bench/.MainActivity --es mode factorial --es model efficientdet_lite0_coco `
  --es controller fixed --es config_id cpu4_int8_native --es scenario drift+load --ei session 1 --ez autorun true
```
Extras: `mode` (`run`|`calibration`|`factorial`|`idle`), `model`, `controller` (`default`|`best_static`|
`single_source`|`interaction_aware`|`oracle`|`fixed`; 1.0.0 `adaptive` still accepted), `scenario` (factor cell:
`steady`, `drift`, `heat`, `load`, `drift+heat`, `drift+load`, `heat+load`, `drift+heat+load`; 1.0.0 names still
accepted), `config_id` (calibration, factorial, idle), `session`, `energy` (true = unplugged energy run), `dev`.
Output: `/sdcard/Android/data/pk.edu.uos.bench.flutter_bench/files/results_phase2/*.jsonl` (schema 1.3).
Usually you do not launch by hand: `python -m benchkit phase2-run` (modes `run`, `calibration`, `factorial`) does it.

- **Models:** Phase 2 ids are `mobilenetv3_large_imagenet` (fp32, int8) and `efficientdet_lite0_coco` (int8 only).
  The Phase 1 stand-ins (`efficientdet_lite0`, `mobilenetv3_large`, …) run only in dev runs.
- **Pre-registration guard:** with unresolved (`null`) protocol parameters a run is refused unless `dev=true`
  (factorial runs check only the RQ1 parameters). Dev runs stamp `protocol_version: "<version>-dev"`, which fails
  the result schema, so they can never be validated into `data/raw/`.
- **Logs:** `adb logcat -s flutter` shows `[DRIFT]` and `[ENVELOPE]` lines with the attributed set of sources.
- **Threads:** set through `InterpreterOptions.threads` only. The explicit `XNNPackDelegateOptions`
  path crashed on 2026-11-21 (struct mismatch with LiteRT 2.20), so it is not used. Whether the requested
  threads are effective is **not yet verified on a device**: check `runtime_fingerprint.threads_observed`.
- **Parity test (device):** `flutter test integration_test/native_preprocess_parity_test.dart`.
- Unit tests (no device): `flutter test test/adaptive` (synthetic traces only).
