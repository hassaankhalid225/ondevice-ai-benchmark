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

## Adaptive mode (Phase 2, protocol-adaptive v1.0.0)

A separate Dart entry point (`lib/main_adaptive.dart`) implements the MAPE-K loop of ADR-0012/0013.
Benchmark mode (`lib/main.dart`, `lib/src/{config,harness,tasks,metrics,export,ui}`) is unchanged; the
only shared edits are one channel registration line in `MainActivity.kt`, the `:stress` service in the
manifest, an opt-in `LITERT_OVERRIDE` block in `android/app/build.gradle`, and two small asset folders.

| File | MAPE-K role |
|---|---|
| `lib/src/adaptive/config_space.dart` | configuration space and `config_id` |
| `lib/src/adaptive/fingerprint.dart` | runtime fingerprint: `TfLiteVersion()`, library SHA-256, threads observed (Analyze) |
| `lib/src/adaptive/page_hinkley.dart` | two-sided Page-Hinkley change detector (Analyze) |
| `lib/src/adaptive/mape_k.dart` | Monitor → Analyze → Plan step, drift attribution |
| `lib/src/adaptive/selector.dart` | prior-seeded discounted-UCB / ε-greedy planner with budget, switch cost, hysteresis, memory cap |
| `lib/src/adaptive/knowledge_base.dart` | Knowledge: reads `assets/kb/knowledge_base.json` |
| `lib/src/adaptive/vision_preprocess.dart` | Dart and native pre-processing paths |
| `lib/src/adaptive/adaptive_runner.dart` | Execute, injections, energy sampling, schema 1.2 records |
| `android/.../AdaptiveChannels.kt`, `StressService.kt` | native decode/resize, battery, library hash, background stressor |

### Build (APK goes to a separate file so the Phase 1 benchmark APK is not overwritten)
```powershell
cd apps/flutter_bench
flutter build apk --release -t lib/main_adaptive.dart
Move-Item build/app/outputs/flutter-apk/app-release.apk build/app/outputs/flutter-apk/app-release-adaptive.apk -Force
# Drift-injection build (runtime_version scenario): set LITERT_OVERRIDE=<litert version> before building.
```
Before building, generate the assets with `benchkit` (Task 5): `assets/adaptive/protocol.json`,
`assets/adaptive/campaign.json`, `assets/kb/knowledge_base.json`.

### Run
```powershell
adb shell am start -n pk.edu.uos.bench.flutter_bench/.MainActivity --es mode run --es model efficientdet_lite0 `
  --es controller interaction_aware --es scenario steady --ei session 1 --ez autorun true
# P2-RQ1 factorial run (fixed configuration, factor cell, no loop; ADR-0018):
adb shell am start -n pk.edu.uos.bench.flutter_bench/.MainActivity --es mode factorial --es model efficientdet_lite0 `
  --es controller fixed --es config_id cpu4_fp32_dart --es scenario drift+load --ei session 1 --ez autorun true
```
Extras: `mode` (`run`|`calibration`|`factorial`|`idle`), `model`, `controller` (`default`|`best_static`|
`single_source`|`interaction_aware`|`oracle`|`fixed`; 1.0.0 `adaptive` still accepted), `scenario` (factor cell:
`steady`, `drift`, `heat`, `load`, `drift+heat`, `drift+load`, `heat+load`, `drift+heat+load`; 1.0.0 names still
accepted), `config_id` (calibration, factorial, idle), `session`, `energy` (true = unplugged energy run), `dev`.
Output: `/sdcard/Android/data/pk.edu.uos.bench.flutter_bench/files/results_phase2/*.jsonl` (schema 1.3).
Usually you do not launch by hand: `python -m benchkit phase2-run` (modes `run`, `calibration`, `factorial`) does it.

- **Pre-registration guard:** with unresolved (`null`) protocol parameters a run is refused unless `dev=true`.
  Dev runs stamp `protocol_version: "1.0.0-dev"`, which fails the result schema, so they can never be
  validated into `data/raw/`.
- **Threads:** set through `InterpreterOptions.threads` only. The explicit `XNNPackDelegateOptions`
  path crashed on 2026-11-21 (struct mismatch with LiteRT 2.20), so it is not used. Whether the requested
  threads are effective is **not yet verified on a device**: check `runtime_fingerprint.threads_observed`.
- **Parity test (device):** `flutter test integration_test/native_preprocess_parity_test.dart`.
- Unit tests (no device): `flutter test test/adaptive` (synthetic traces only).
