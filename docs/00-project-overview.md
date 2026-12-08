# 00 · Project Overview

## Working title
**Cross-Platform vs Native: A Performance Benchmark of On-Device Deep Learning Inference in
Flutter and Native Android/iOS Applications**

## People
| Role | Name | Contact | Notes |
|---|---|---|---|
| Author / PI (student) | Hassaan Khalid | – | BSSE final year, University of Sargodha |
| Supervisor | None | – | Independent work; to be shared with professors at other universities later |
| Co-supervisor / collaborator | _optional_ | – | e.g. a host professor (Sakura Science) |

## Problem
Flutter is widely used for production mobile apps, and on-device inference (LiteRT/TFLite,
Core ML, NNAPI) is becoming standard in consumer apps. In Flutter, every inference call
crosses a language boundary (Dart → C via FFI, or platform channels), and preprocessing such
as image decode, resize and normalise often runs in Dart. **No controlled, reproducible study
quantifies this overhead** across model types, precisions, hardware delegates and device tiers.
Developers choose stacks based on anecdotes.

## Goal
Quantify the performance difference between Flutter and native implementations of identical
on-device inference workloads, explain where the difference comes from, and give developers
evidence-based guidance.

## Contributions (planned, to be validated by results)
1. **C1, Benchmark suite:** open-source, parity-checked Flutter and native harness apps with a
   shared protocol and result schema.
2. **C2, Empirical study:** measurements across 3 tasks × 2 precisions × up to 3 delegates ×
   3+ devices, analysed with non-parametric statistics and effect sizes.
3. **C3, Overhead decomposition:** breakdown of end-to-end latency into preprocessing,
   boundary-crossing, inference and postprocessing, showing *where* Flutter pays (or doesn't).
4. **C4, Practitioner guidelines:** a decision table for when Flutter is good enough and when
   native code (or a native plugin) is justified.

## Scope
**In scope:** Android (primary), iOS (if hardware is available), LiteRT runtime, vision and
NLP models under 100 MB, single-model inference, foreground app.
**Out of scope (future work):** React Native / KMP / .NET MAUI, on-device LLMs > 1B params,
training on device, background or batch inference, ONNX Runtime / MediaPipe comparisons.
These may become a follow-up paper.

## Target venues (verify deadlines each cycle)
1. **arXiv** preprint (cs.LG / cs.SE / cs.PF): first public version.
2. University mandatory research paper submission (confirm format with the department).
3. IEEE-indexed conferences in Pakistan/region (e.g. ICOSST, FIT, ICET, INMIC). Check current CFPs.
4. Stretch: MobileSoft (ICSE co-located), EuroMLSys, or an edge-AI / TinyML workshop.

## Related use
This work is evidence for applications to short-term research programs (Sakura Science, KAUST VSRP,
Sabancı PURE, USTC FuSEP, EEML). Keep a 1-page summary + key figure ready in `paper/one-pager.md`
once results exist.

---

## Phase 1 (frozen)

Phase 1 is the two-device Flutter-vs-native benchmark. It is **finished and frozen** at git tag
`phase1-final` (= `v0.3.0-multidevice`, commit `afaa30a`). Nothing in its raw data, protocol
(`benchmark-spec/protocol.yaml` v0.3.0), processed outputs (`data/processed/`) or paper (`paper/`)
may change. Checksums of every frozen file are in `docs/phase2/phase1-freeze.sha256`
(`sha256sum -c docs/phase2/phase1-freeze.sha256`). See ADR-0011.

- **Paper:** "Flutter vs. Native Android for On-Device Inference: An Empirical Benchmark Across
  Entry-Tier Hardware" (IEEEtran, `paper/main.tex`).
- **Setup:** release Flutter and Kotlin harness apps; LiteRT; MobileNetV3-Large, EfficientDet-Lite0,
  MobileBERT-QA; FP32/INT8; CPU/GPU/NNAPI; 16 alternating sessions (8 per device), 46,316 retained records.
- **Devices:** Infinix Hot 8 (`dev-infinix-x650c`, Helio P22, Android 9) and Infinix Smart 7
  (`dev-infinix-x6515`, Helio A22, Android 12 Go).
- **Main findings:** GPU kernel latency TOST-equivalent across stacks; pure-Dart image decoding is
  the dominant Flutter cost on vision; FFI marshalling adds under 5 ms; Flutter has a large memory
  premium; dependency resolution silently changed the LiteRT version and XNNPACK thread defaults
  (ADR-0009). The paper ends with a static practitioner decision matrix.

## Phase 2: Self-adaptive extension (in progress)

**Working title:** *Self-Adaptive On-Device Inference for Cross-Platform Mobile Apps: Adapting the
Whole Pipeline under Dependency-Induced Uncertainty.*

### Goal
Replace Phase 1's static decision matrix with a runtime mechanism that selects the inference
configuration on the device, and evaluate it on 4–6 Android devices across tiers with energy
measurements. Two angles:

1. **Whole-pipeline adaptation.** Adaptive-inference work usually tunes only the model (delegate,
   threads, precision) and assumes native apps. In Flutter the bottleneck is often outside
   inference (decode, pre-processing, FFI). The adaptation space therefore includes pipeline-level
   choices, such as whether pre-processing runs in Dart or natively.
2. **Dependency drift as runtime uncertainty.** Dependency resolution can silently change the
   runtime version or thread defaults (observed in Phase 1, ADR-0009). The app fingerprints its
   runtime and detects performance drift online, then re-adapts.

Research questions P2-RQ1..P2-RQ3 (phenomenon, diagnosis, adaptation; ADR-0018, which retired RQ-A1..A4): see `docs/01-research-questions.md`. Architecture: ADR-0012.
Drift detection: ADR-0013. Energy: ADR-0014. Refined plan: `docs/phase2/refined-plan.md`.

### People
| Role | Name | Notes |
|---|---|---|
| Lead author | Hassaan Khalid | design, implementation, experiments, writing |
| Co-author | TBD (Prof. Jialong Li, pending confirmation) | direction comments, Overleaf notes, proofreading. Author order not yet confirmed: do not add to any author list |

### Target venues
1. Journal of Systems and Software (JSS), Elsevier.
2. Information and Software Technology (IST), Elsevier.
3. ACM Transactions on Autonomous and Adaptive Systems (TAAS), if the self-adaptive contribution is strong.
4. IEEE Internet of Things Journal: only with many more real devices and stronger energy
   measurement (external power monitor); not the current target.

### Timeline
| When | Work |
|---|---|
| by ~2026-12-05 | Refined one-page plan to the co-author (built on the TAAS uncertainty-interaction roadmap) |
| December 2026 | Adaptation loop (MAPE-K) and drift detection in the Flutter app |
| January 2027 | Additional devices (4–6 across tiers) and experiments, with energy |
| February 2027 | Analysis and writing |
| March 2027 | Full draft to the co-author |
