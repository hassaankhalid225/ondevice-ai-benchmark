# 03 · Metric Definitions

Every metric has one definition, used identically on every platform. Field names match
`benchmark-spec/result-schema.json`.

## Latency (per iteration, milliseconds)

Timeline of one iteration:
```
t0 ── raw input in memory (encoded JPEG bytes for vision | raw UTF-8 string for NLP)
 │  preprocess   decode/resize/normalise (vision) | tokenize (NLP) → input buffer filled
t1
 │  inference    interpreter.run(input, output) only
t2
 │  postprocess  argmax/top-k | NMS + box decode | span extraction → plain result object
t3 ── result available to app code (Dart object in Flutter, Kotlin object natively)
```
| Field | Definition |
|---|---|
| `preprocess_ms` | t1 − t0 |
| `inference_ms` | t2 − t1, the whole `run()` call as app code sees it (input copy + invoke + output copy + wrapper) |
| `inference_native_ms` | invoke call only, as reported by the runtime wrapper (see `harness-contract.md` §2). Required |
| `postprocess_ms` | t3 − t2 |
| `end_to_end_ms` | t3 − t0, measured with its own start/stop (not summed) |

Derived in analysis (ADR-0006):
- `boundary_overhead_ms` = `inference_ms − inference_native_ms`: tensor copying and wrapper code.
  The single FFI/JNI transition stays inside `inference_native_ms` on both platforms and is not
  isolated. Small negative values are possible because the timers differ; they are kept, not clipped.
- `timer_residual_ms` = `end_to_end_ms − (pre + inf + post)`: sanity check only, expected near zero.

`inference_ms` is measured in the app's own language around the `run()` call. That is deliberate:
it is what a developer experiences.

## Startup
| Field | Definition |
|---|---|
| `cold_start_ms` | process start → first frame (`am start -W` TotalTime, WaitTime also logged in separate `app_baseline` `cold_start` runs) |
| `model_load_ms` | interpreter creation + allocateTensors (+ delegate init), recorded at iteration `0` of `warmup` runs |

## Memory (PSS reported in MiB = KiB / 1024; binary sizes in SI decimal MB = 10^6 bytes)
| Field | Definition |
|---|---|
| `pss_mb` | total PSS of the app process after the iteration (`Debug.MemoryInfo.getTotalPss()` KiB ÷ 1024) |
| `idle_pss_mb` | settled idle PSS of the same app after launch before loading any model (`dumpsys meminfo TOTAL` KiB ÷ 1024 in `app_baseline` `idle` runs) |
Derived: `model_pss_delta_mb = peak(pss_mb) − idle_pss_mb`. Note: field names retain the `*_mb` schema identifiers per v1.1.

## CPU
| Field | Definition |
|---|---|
| `cpu_pct` | (Δ process CPU time / Δ wall time) × 100 over the iteration. Can exceed 100 % with multiple threads |

## Energy (separate energy runs only)
| Field | Definition |
|---|---|
| `charge_counter_uah` | `BATTERY_PROPERTY_CHARGE_COUNTER` sample (µAh) |
Derived: `energy_per_inference_uah = (Δ charge over 10 min − Δ idle baseline) / number of inferences`.
This is a **proxy**, with coarse resolution. Report it as such.

## Throughput / sustained
| Field | Definition |
|---|---|
| `fps` | completed end-to-end iterations per second, 1 s windows, during the 5 min sustained run |
| `thermal_status` | Android `PowerManager.getCurrentThermalStatus()` mapped to `none/light/moderate/severe/critical/emergency/shutdown` |

## Footprint
| Metric | Definition |
|---|---|
| `apk_size_mb` | size of the release APK (universal) and per-ABI `arm64-v8a` split. Report both |
| `size_delta_mb` | harness app with model minus the same app without the model/runtime |

## Correctness (parity check, not a performance metric)
| Field | Definition |
|---|---|
| `output_digest` | top-1 class id (cls) / count of boxes with score ≥ 0.5 (det) / answer span (qa) |

---

## Phase 2 metrics (protocol-adaptive v1.0.0, schema 1.2)
Phase 1 definitions above are frozen. In Phase 2, t0 = encoded input already in memory on both
pre-processing paths (harness-contract §7.2), so Phase 2 `preprocess_ms` is not comparable with Phase 1.

| Field / metric | Definition |
|---|---|
| `decode_ms` | image decode only, inside `preprocess_ms` (Dart: `decodeImage`; native: `BitmapFactory.decodeByteArray`, timed in Kotlin) |
| `ffi_marshal` (detector stage) | `inference_ms − inference_native_ms` (= Phase 1 `boundary_overhead_ms`) |
| `loop_overhead_ms` | MAPE-K monitor + analyze + plan time after t3 for one inference; excludes executed switches |
| `adaptation_event.switch_cost_ms` | time to build the new interpreter (delegate init included); 0 for a pre-processing-path switch |
| `runtime_fingerprint.threads_observed` | process thread-count increase over interpreter creation + 1 (CPU configs); an estimate |
| `runtime_fingerprint.cpu_wall_ratio` | process CPU time / wall time over 20-inference windows |
| detection delay | inferences (and Σ `end_to_end_ms`) from `injection.at_iteration` to the first `drift_detected_at.iteration` at or after it |
| false alarms | detections before the injection (drift runs) and all detections in steady runs, per 1,000 inferences |
| recovery | inferences from injection until the 20-inference rolling median of `end_to_end_ms` is within (1 + tolerance) × the oracle's post-injection median (tolerance pre-registered, H-A2₃) |
| `energy_mj` | Σ \|I\| × V × Δt per sample window (ADR-0014); whole-device |
| energy per inference | Σ `energy_mj` of a run / number of measure inferences in it; idle baseline reported separately |
| overhead share | median over a run of `loop_overhead_ms / end_to_end_ms` × 100 |
