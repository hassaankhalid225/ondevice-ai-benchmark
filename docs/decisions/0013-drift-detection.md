# 0013 · Drift detection: runtime fingerprint at start-up + Page-Hinkley on per-stage log latency

- **Status:** proposed (parameters to be calibrated on steady-state traces before the campaign)
- **Date:** 2026-11-22
- **Deciders:** Hassaan Khalid
- **Affects:** `apps/flutter_bench` (adaptive mode: Analyze), `protocol-adaptive.yaml` (`drift_detection`), `result-schema.json` 1.2 (`runtime_fingerprint`, `drift_detected_at`), `analysis/benchkit` (drift metrics), RQ-A2

## Context
In Phase 1 the declared runtime (TFLite 2.16.1) was not the one that ran in Flutter: `tflite_flutter`
0.12.1 resolved LiteRT 1.4.0 (C library 2.20.0) and created XNNPACK with default options, which
changed FP32 CPU latency by up to 2x (ADR-0009). The exporter also wrote a hard-coded
`runtime_version`, so the data did not reveal the drift; a binary audit did. Phase 2 treats this as
runtime uncertainty: the app must find out what it is actually running, and notice when performance
changes.

Two kinds of drift:
1. **Visible at start-up:** the linked library version or the effective thread count differs from
   what the knowledge base assumes.
2. **Visible only in behaviour:** same fingerprint, but latency of a stage shifts (e.g. a changed
   default inside the library, or environmental change such as thermal or background load).

## Options considered
For (1):
- **Declared version string from build config.** Useless: it is exactly what drifted in Phase 1.
- **Runtime fingerprint read from the loaded library.** Chosen (details below).

For (2):
- **Fixed threshold against the knowledge base** (e.g. alarm if latency > 1.3x expected). Simple, but
  device-to-device variance makes thresholds fragile; no false-alarm control.
- **CUSUM (Page 1954).** Optimal for a known pre- and post-change mean; needs the post-change shift
  size specified; O(1) per sample.
- **Page-Hinkley (PH) test.** CUSUM-type test against the running mean, needs only a tolerated
  magnitude δ and a threshold λ; O(1) time and memory; widely used for concept-drift detection on
  data streams.
- **ADWIN / windowed two-sample tests (e.g. KS).** No magnitude parameter, but more memory and CPU
  per sample, which matters on entry-tier devices (RQ-A3).

## Decision
**(1) Runtime fingerprint at start-up**, written into every record as `runtime_fingerprint`:
- `litert_version`: string returned by the C API `TfLiteVersion()` of the library actually loaded
  (looked up through FFI in the same `DynamicLibrary` the plugin uses);
- `lib_sha256`: SHA-256 of the loaded `libtensorflowlite_jni.so` (path from the app's native library dir);
- `threads_configured`: thread count requested by the app;
- `threads_observed`: effective parallelism measured during a short CPU probe at start-up: increase in
  the process thread count (`/proc/self/task`) after interpreter creation, and process CPU-time /
  wall-time ratio during the probe invokes;
- `plugin_version`: from the build.
A mismatch with the knowledge-base fingerprint is reported at inference 0 and makes the planner
discount the prior for that configuration.

**(2) Two-sided Page-Hinkley test on log latency, one detector per stage** (preprocess, FFI
marshal, kernel, postprocess, end-to-end):
- log transform because latency is right-skewed and changes are multiplicative;
- per-stage detectors localise the change (kernel drift points to the runtime; preprocess drift to
  the pre-processing path; all stages together point to thermal or CPU contention), which feeds the
  uncertainty-interaction analysis;
- the detector is reset after every executed switch and after each alarm (with a grace period of
  G inferences);
- an alarm is attributed using covariates: thermal status change and other-process CPU load at the
  alarm time (attribution is reported, not used to suppress alarms);
- δ (tolerated change, in log units) and λ (threshold) are calibrated per device class on
  steady-state traces from the calibration sweep to meet a target false-alarm rate (TBD per 1,000
  inferences, H-A2₂), and frozen in `protocol-adaptive.yaml` before the campaign.
CUSUM is kept as an alternative run offline on the same logged traces (sensitivity analysis only).

## Consequences
- Records gain `runtime_fingerprint` and `drift_detected_at`; analysis computes detection delay
  (inferences and ms), false alarms per 1,000 inferences in steady runs, and recovery time.
- Reading `TfLiteVersion()` and hashing the library add start-up cost (measured once, reported).
- `threads_observed` is an estimate; its method and limits are stated in the paper.
- Thresholds tuned on the same devices risk optimism: calibration and evaluation use different sessions.
- Page (1954) and a PH reference must be verified before citing (literature-review skill).
