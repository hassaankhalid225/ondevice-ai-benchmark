# Harness Contract

Every benchmark app (Flutter, Android native, iOS native) **must** implement this contract
identically. This is what makes the comparison fair. Reviewers will look for exactly these
parity issues.

## 1. Inputs
- Reads `protocol.yaml` values compiled into the app (or a bundled `config.json` generated from it).
- Bundles the same input assets (`assets/inputs/...`) and the same model files.
- On start, computes SHA-256 of the model file and **refuses to run** if it doesn't match
  `models/manifest.yaml`.

## 2. Execution
```
for each config in shuffled(configs, seed = order_seed_base + session):
    wait until thermal_status <= max_thermal_status_to_start
    interpreter = create(model, delegate, threads)        # timed → model_load_ms
    for i in 0 ..< warmup + measure:
        input = inputs[i % n_inputs]
        t0; pre = preprocess(input); t1
        out = interpreter.run(pre); t2
        res = postprocess(out); t3
        native = interpreter.lastNativeInferenceDuration()    # read after t3, see below
        record(stage times, native, pss, cpu, thermal, digest(res))
    close(interpreter); sleep(cooldown)
```
- `inference_native_ms` comes from the runtime wrapper, never from an extra timer (ADR-0006):
  Flutter `interpreter.lastNativeInferenceDurationMicroSeconds / 1000`, Android
  `interpreter.getLastNativeInferenceDurationNanoseconds() / 1e6`. Both apps call the standard
  `run()` API, because this value is set only on that path.
- **No** logging, UI updates, allocations of new buffers, or disk writes inside t0–t3.
  Records are buffered in memory and flushed after the config finishes.
- Input/output buffers are allocated once per config and reused.
- Flutter: run the loop on the **main isolate** (default developer path) for the main
  study. A background-isolate variant is a separate, labelled config if added (ADR).
- UI shows only a static "running" screen (no animations) to avoid frame-rendering load.

## 3. Preprocessing (must be algorithmically identical)
| Task | Steps |
|---|---|
| Classification | decode JPEG → RGB → resize to model input (bilinear, no aspect crop) → float32 `[0,1]` (fp32) or uint8/int8 per model quantisation params → NHWC |
| Detection | same as classification at model input size |
| QA (MobileBERT) | WordPiece tokenize with the bundled vocab, max_seq_len 384, same truncation policy |

The Flutter app uses pure Dart (the `image` package) for decode/resize, because that is what
typical Flutter developers do. This is a **deliberate** realism choice and is stated in the paper.
A "native-preprocess" Flutter variant (preprocessing done via platform code) is a candidate
extension (ADR required).

> **Known Phase 1 deviation (found 2026-12-12, ADR-0021; Phase 1 data and paper unchanged).** "Bilinear"
> was not one algorithm in Phase 1. The Flutter app's `copyResize(linear)` samples the source at
> `x · (W_src / W_dst)`; the native app's `Bitmap.createScaledBitmap(filter = true)` (Skia) samples at pixel
> centres, `(x + 0.5) · (W_src / W_dst) − 0.5`. Both do one 2 × 2 interpolation per output pixel, so the
> amount of work is the same, but the pixels differ. Phase 1 inputs are 320 × 320, so detection (320) did no
> resize and was affected only by the decoders; classification (320 → 224) was affected by the resize too.
> The Phase 1 stand-in models give a constant output, so no Phase 1 result depends on these pixels; the
> latency stage still timed two slightly different resize routines. This is for the author to decide
> whether to mention as an erratum or threat (Phase 1 is frozen at `phase1-final`).

## 4. Postprocessing
| Task | Output → `output_digest` |
|---|---|
| Classification | argmax → `"cls:<id>"` |
| Detection | decode boxes, score ≥ 0.5, NMS IoU 0.5 → `"det:<count>"` |
| QA | best start/end logits span → `"qa:<start>-<end>"` |

## 5. Output
- One JSON object per iteration, conforming to `result-schema.json`, written as JSONL.
- File name: `<YYYYMMDD>_<platform>_<model>_<precision>_<delegate>_s<NN>.jsonl`.
- Unsupported delegate → a single record with `status: "unsupported"` and the error message.

## 6. Parity review checklist (run before any data collection; record in the EXP log)
- [ ] Same model SHA-256 printed by both apps
- [ ] Same LiteRT version family (or difference documented in ADR)
- [ ] Same thread count / delegate options
- [ ] `output_digest` identical across platforms for all 50 inputs × all configs
- [ ] Timer positions reviewed line-by-line in both codebases
- [ ] Release build confirmed (`build_mode` field = release)

## Known unavoidable differences (document here as they're found)
- `inference_native_ms` clock: `tflite_flutter` uses `DateTime.now()` (wall clock, µs); LiteRT Java
  uses `System.nanoTime()` (monotonic, ns). Both wrap the invoke call only (ADR-0006).
- Asset I/O position (found 2026-11-22, Phase 1, documented only): BOTH apps read the encoded JPEG from the
  APK asset *inside* `preprocess` (t0..t1): native `assets.open` + `decodeStream`, Flutter `rootBundle.load` +
  `decodeImage`. So Phase 1 `preprocess_ms` includes asset I/O on both platforms (not "raw input in memory" as in
  `docs/03-metrics.md`). Phase 1 data is
  frozen. In Phase 2 (§7) encoded bytes are preloaded before the loop on both paths, so t0 = bytes in memory;
  Phase 2 `preprocess_ms` is therefore not comparable with Phase 1 (never pooled anyway, ADR-0011).

---

## 7. Adaptive mode (Phase 2, protocol-adaptive v2.0.0, schema 1.3; ADR-0011..0014, ADR-0018)

§1–§6 define **benchmark mode** and stay unchanged. Adaptive mode is a separate entry point in the
Flutter app only. The native app is the **reference** for the native pre-processing path and is not
itself adaptive.

### 7.1 Inputs and parity (unchanged rules)
- Same model files (SHA-256 checked against `models/manifest-phase2.yaml` for Phase 2, ADR-0019), same 50 inputs
  (COCO val2017, `models/inputs-phase2.yaml`, original JPEG bytes), same order.
- Release build only. `build_mode` must be `release`.
- `protocol-adaptive.yaml` compiled into the app (or bundled `config.json` generated from it). The app
  **refuses to start a campaign run** if a pre-registration parameter the mode uses is `null`: P2-RQ1 factorial
  runs need the paths in `factorialScope` / `benchkit.protocol.FACTORIAL_SCOPE`, every other mode needs all
  (`benchkit.protocol.unresolved_for`, ADR-0019).
- Knowledge base: bundled `assets/kb/knowledge_base.json` generated by `benchkit knowledge-base`; its
  SHA-256 is written into the probe record.

### 7.2 Native pre-processing path (`preprocess_path = native`)
- Dart passes the **encoded JPEG bytes already in memory** (same t0 as the Dart path) over a platform
  channel `pk.edu.uos.bench/preprocess`, method `preprocessImage`, with `{bytes, size, encoding}`.
- Kotlin side (ADR-0021): `BitmapFactory.decodeByteArray` (ARGB_8888) → `getPixels` →
  `DartLinearResize.resize`, an exact port of the Dart path's `copyResize(..., Interpolation.linear)`
  from the `image` package 4.12.0 (same sampling `x · W_src / W_dst`, same double arithmetic, truncation
  to 8 bits) → NHWC RGB → element rule by `encoding`, the same four rules and arithmetic as the Dart
  `InputEncoding` (`float01` v / 255, `int8c` v − 128, `float255` v, `uint8` v).
  The resize therefore gives the same bytes as the Dart path for the same decoded pixels (checked on the
  50 Phase 2 inputs and by a shared golden: `test/adaptive/resize_parity_golden_test.dart` and the JVM test
  `android/app/src/test/.../DartLinearResizeTest.kt`). Only the JPEG decoders differ (libjpeg-turbo in
  `BitmapFactory` vs the `image` package decoder). Before ADR-0021 this step was
  `Bitmap.createScaledBitmap(filter = true)`, as in `apps/android_native_bench`, which failed parity.
- Returns a `Float32List` / `Uint8List` (typed data; no nested lists), copied once into the input buffer.
- Timers: `decode_ms` (decode only, measured in Kotlin and returned), `preprocess_ms` = t1 − t0 in Dart,
  so it includes channel transfer both ways. That is the cost a developer pays and is reported as such.
- **Parity test (required before data collection):** on-device `integration_test` runs all 50 inputs
  through both paths for each vision model and precision and checks
  (a) max absolute tensor difference ≤ tolerance (provisional: 4 levels of the 8-bit pixel value,
  i.e. 4/255 for `float01`; to be frozen in `protocol-adaptive.yaml` before the campaign; the JPEG decoders
  differ slightly, so exact equality is not expected), and
  (b) identical `output_digest` from both paths for every input (same interpreter). Results go in the
  EXP log. If (b) still fails after ADR-0021 because of the decoders alone, see ADR-0021 "If parity
  still fails".

### 7.3 Execution in adaptive mode
```
probe:   fingerprint (TfLiteVersion, lib sha256, threads_observed), feasibility of every config,
         accuracy guard for int8 → one `phase: probe` record per config, then
run:     for i in 0 ..< iterations_per_run:
            t0; pre = preprocess[path](input); t1
            out = interpreter.run(pre); t2
            res = postprocess(out); t3
            record(stage times, native, digest, config_id, controller, scenario)
            ── outside t0..t3 ──
            lo0; monitor(i); analyze(i); decision = plan(i); lo1   → loop_overhead_ms = lo1 − lo0
            if decision.switch: execute(decision) (timed → adaptation_event.switch_cost_ms on next record)
```
- Switches happen **only between iterations**, never inside t0..t3.
- `loop_overhead_ms` excludes the executed switch; the switch cost is reported separately.
- Records are buffered and flushed after the run (as in §2); PSS, thermal and other-process CPU are
  sampled every N iterations (`monitor` in the protocol), not every iteration.
- Controllers `default`, `best_static`, `oracle` use the same loop with the planner replaced by a fixed
  configuration (or, for `oracle`, a schedule keyed by the known scenario timeline). Monitor and analyze
  still run, so the measured overhead differs only by the planner.
- Drift injection (`scenario = drift_injected`) is performed by a harness component outside the loop,
  logged in `injection`, and never signalled to the loop.
- Analyze (ADR-0020): Page-Hinkley per stage plus a per-stage uncertainty envelope (`analyze.envelope`); every alarm
  or violation carries the attributed set `uncertainty_attribution`, computed only from surrogates (fingerprint and
  observed threads, thermal status / battery temperature, other-process CPU or own CPU/wall ratio), never from
  latency. `single_source` runs no fingerprint check, no envelope and no attribution.
- Models (ADR-0019): before the run every model file is hashed and compared with `model_files` in `protocol.json`
  (campaign runs refuse a mismatch or a `null` hash); a uint8 input must have the pre-registered quantisation.

### 7.4 Output
- Schema 1.3 records (`schema_version: "1.3"`, `protocol_version: "2.0.0"`), JSONL (ADR-0018). 1.0.0-dev
  files written with schema 1.2 stay valid but are never analysed with 2.x data.
- Every record carries `scenario` (the factor cell: `steady`, `drift`, `heat`, `load`, `drift+heat`,
  `drift+load`, `heat+load`, optional `drift+heat+load`; factors always in the order drift, heat, load),
  `scenario_factors` (`{drift, heat, load}` booleans, must agree with `scenario`), `injections` (one entry per
  active factor) and `requirement_bound_ms` (null while TBD; the bound for this device and model,
  `requirement.p95_bound_ms` is `{model: {device_id: ms}}` or `{model: ms}`, ADR-0019) with `requirement_violated`
  per inference.
- Stressor (ADR-0022): `StressService` runs as a **foreground service** in its own `:stress` process (so its CPU time
  is not the app's own and it keeps foreground scheduling priority), N busy threads. Each thread measures its own CPU
  time; the delivered dose `duty` (CPU time / wall time per thread) is written to a status file and copied into the
  injection detail. N for load = `factors.load.stress_threads` (`half_present_cores`: max(1, present cores / 2),
  from `/sys/devices/system/cpu/present`); the detail reads `N threads (half_present_cores, C cores present), duty D
  over T s`, updated every `bg_cpu_every_n_iterations`.
- Heat factor: the stressor burns `factors.heat.preheat_threads` threads (`all_present_cores`) until thermal status ≥
  `factors.heat.target_thermal_status` (API ≥ 29) or battery temperature ≥ `target_battery_temp_c` (API < 29), at most
  `preheat_max_seconds`; a `[PREHEAT]` log line every 60 s (battery, thermal status, duty) keeps the orchestrator
  informed; the injection detail records how it ended, the API level, threads and cores, duty and the battery
  temperature every 60 s (`curve`).
- File name: `<YYYYMMDD>_flutter_<model>_<controller>_<cell>_s<NN>.jsonl`; calibration sweep:
  `<YYYYMMDD>_flutter_<model>_<config_id>_calibration[-<heat|load>]_s<NN>.jsonl`; P2-RQ1 factorial run
  (`--es mode factorial`, fixed configuration, no loop, 20 warm-up + `rq1.measure_iterations`, every factor
  active from iteration 0): `<YYYYMMDD>_flutter_<model>_<config_id>_factorial-<cell>_s<NN>.jsonl`;
  idle-app energy baseline (ADR-0014): `<YYYYMMDD>_flutter_<model>_<config_id>_idle_s<NN>.jsonl`.
- Order (orchestrator, ADR-0019): model × cell blocks shuffled per session, configurations shuffled inside each
  block, heat blocks last; before every non-heat run the battery must be ≤ `rq1.start_gate.max_battery_temp_c`.
- Drift factor (`thread_default`) on a non-CPU configuration cannot change anything: the app records the
  injection with `active: false` and `detail: "not applied: delegate gpu"` instead of dropping it.
- Idle baseline (`--es mode idle`): the model is loaded in the given `config_id`, no inference runs,
  and the battery is sampled for `energy.idle_baseline_seconds`. Records have `phase: idle`,
  `controller: fixed`, `scenario: steady`.
- Raw path: `data/raw/phase2/<campaign>/<device_id>/` (ADR-0011); dev runs (`protocol_version`
  `<version>-dev`) go to `data/raw/phase2/dev/<device_id>/` and are never analysed with campaign data.

### 7.5 Adaptive-mode parity checklist (record in the EXP log)
- [ ] Native pre-processing parity test passes (tensor tolerance + digests) on this device
- [ ] Fingerprint printed and matches the build flavor (baseline vs drift flavor)
- [ ] `threads_observed` matches `threads_configured` for 1/2/4 on the baseline flavor
- [ ] No unresolved protocol parameters (`status: frozen`)
- [ ] Knowledge base SHA-256 recorded
- [ ] Release build confirmed
