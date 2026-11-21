# Self-Adaptive On-Device Inference for Cross-Platform Mobile Apps: Adapting the Whole Pipeline under Dependency-Induced Uncertainty

*Refined plan (draft, 2026-11-22), Hassaan Khalid, University of Sargodha. For discussion with the co-author.*
*Slots marked **[TO FILL AFTER READING]** depend on the full text of Cámara et al. (TAAS 2026), which I have not yet read.*

**Motivation.** In our benchmark of Flutter and native Android apps (two entry-tier phones, 46,316 retained
records), GPU kernel time was equivalent between the stacks (median ratios 0.99–1.00). The real costs were
outside inference: pure-Dart image decoding was up to 10.5× slower than native codecs, which made
end-to-end GPU detection 1.57–2.00× slower. Default dependency resolution also silently changed the LiteRT
version and thread defaults, which changed FP32 CPU latency by up to 2×. The paper ends with a static
decision matrix. A static rule cannot react to the device, to load or temperature, or to a runtime that is
not the one the developer declared.

**Gap.** Existing adaptive on-device inference work (e.g. runtime model selection [Taylor et al. 2018],
processor coordination [Band, 2022], runtime reconfiguration [LiteReconfig, 2022]) adapts the model or the
processor, mostly in native or system-level settings. To our knowledge *(to be confirmed in the literature
review)*: (i) no approach adapts pipeline steps outside the model, such as where pre-processing runs, in
cross-platform apps; (ii) uncertainty research on self-adaptive systems does not treat dependency
resolution as a runtime uncertainty source.

**Contributions.**
1. A whole-pipeline adaptation space for cross-platform apps: delegate, threads and precision, plus the
   pre-processing path (Dart or native).
2. Dependency drift as a runtime uncertainty source: a runtime fingerprint at start-up plus online
   change detection, with a method to inject drift for experiments.
3. An evaluation on 4–6 Android devices (entry/mid/high) with energy, against default, best-static and
   oracle baselines, under four uncertainty scenarios.
4. An open artifact: apps, protocol, data and analysis, extending the Phase 1 benchmark.

**Research questions.**
- **RQ-A1:** How much does whole-pipeline adaptation improve latency, memory and energy compared with the
  default and the best static configuration, across devices?
- **RQ-A2:** Can the app detect dependency-induced drift at runtime, and how quickly does it recover?
- **RQ-A3:** What overhead does the adaptation loop add on entry-tier devices?

**Approach (MAPE-K inside the Flutter app).**
- *Monitor:* per-stage latency (decode, pre-process, FFI, kernel), memory, thermal status, background CPU load.
- *Analyze:* compare observations with a knowledge base built from the benchmark data. Fingerprint the loaded
  runtime at start-up (version from the library, library hash, effective threads). Run a Page-Hinkley
  change detector on the log latency of each stage.
- *Plan:* a selector initialised from the decision matrix, with a small exploration budget. It respects a
  memory cap and an accuracy guard for INT8, weighs switch cost (GPU initialisation takes seconds on
  entry-tier GPUs), and uses hysteresis.
- *Execute:* switch delegate, threads or precision between inferences, and switch pre-processing between
  Dart and a native codec through a platform channel.

**Uncertainty model.** The vocabulary is from Cámara et al.'s abstract: sources, propagation, confluence,
interaction, relevance. The exact definitions are **[TO FILL AFTER READING]**.

| Our source | How it shows | Where it propagates | Expected interactions | Classification in the roadmap |
|---|---|---|---|---|
| Dependency/build drift | runtime version, thread defaults | CPU kernel latency | with device (thread contention differs by SoC), with thermal | [TO FILL AFTER READING] |
| Device heterogeneity | SoC, GPU driver, delegate support, RAM | all stages; feasible configurations | with drift; with memory cap | [TO FILL AFTER READING] |
| Thermal state | thermal status, DVFS | kernel and pre-processing | with background load; with switch decisions (GPU vs CPU heat) | [TO FILL AFTER READING] |
| Background load | other-process CPU | Dart pre-processing, CPU kernel | with thermal; may mask or mimic drift | [TO FILL AFTER READING] |
| Input modality | image vs text, input size | which stage dominates | changes the value of the pre-processing knob | [TO FILL AFTER READING] |

The key point for the paper: background load or heat can look like drift. Separating them (per-stage
detectors plus thermal and load covariates) is an uncertainty-interaction problem, not just tuning.
**[TO FILL AFTER READING: link to the roadmap's workflow for identifying, filtering and assessing interactions.]**

**Evaluation.**
- *Devices:* 4–6 Android devices across entry, mid and high tiers.
- *Controllers:* default, best static, adaptive, oracle.
- *Scenarios:* steady, injected dependency drift (thread default; a different LiteRT build), background CPU
  load, thermal pre-heat.
- *Metrics:* end-to-end latency, memory, energy (battery fuel gauge, unplugged), detection delay, false
  alarms, recovery time, loop overhead.
- *Statistics:* the same as the benchmark (session medians, Mann–Whitney U, Cliff's δ, bootstrap CIs, Holm).

**Threats.**
- Energy comes from the battery fuel gauge, not an external monitor.
- Injected drift may not represent real-world drift.
- Thresholds tuned on the same devices risk optimism, so calibration and evaluation use separate sessions.
- One runtime (LiteRT), Android only.
- Device availability for the mid and high tiers.

**Timeline.** December 2026: loop and drift detection. January 2027: devices and experiments. February
2027: analysis and writing. March 2027: full draft.

**Venue.** JSS or IST. ACM TAAS if the self-adaptive contribution is strong enough.
