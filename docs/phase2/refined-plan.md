# Self-Adaptive On-Device Inference for Cross-Platform Mobile Apps under Interacting Uncertainties

*Refined plan (draft, updated 2026-12-04: ADR-0016 correction added), Hassaan Khalid, University of Sargodha. For discussion with the co-author.*
*The full text of Cámara et al. (TAAS 2026) is embargoed and was not read. The uncertainty vocabulary below is taken
from its abstract and, in detail, from the two open sources it builds on: the UNISON seminar report (NII Shonan
No. 232) and Cámara et al. (MODELS 2022). Notes: `literature/notes/camara2026-uncertainty-interaction.md`.*
*Changed from the 22 Nov draft: (a) Phase 1 numbers corrected after the ADR-0015 audit; (b) the uncertainty
section filled in; (c) the title, RQ-A3/RQ-A4 and the evaluation design are new **proposals**. They still need the
author's approval and must be checked against spec §5 (`AGENT_PROMPT_self_adaptive_extension.md`, not yet in the repo).*

**Motivation.** We benchmarked Flutter against native Android apps on two entry-tier phones (46,316 retained
records):
- **GPU kernel.** Kernel time was equivalent (±5 %, TOST) in five of eight shared GPU configurations.
  Two were slower under Flutter (the detection workload on one phone, 15–19 %), and one was inconclusive.
- **Outside the kernel.** The larger costs were here. Pure-Dart image decoding was 4.2–11.5× slower than native
  codecs, which made the end-to-end GPU detection pipeline 1.57–2.00× slower.
- **Correction (ADR-0016, 2026-12-02).** Two of the three Phase 1 models were untrained stand-in graphs, not the
  published EfficientDet-Lite0 and MobileBERT, and the inputs were synthetic. Pipeline findings (decode,
  pre-processing, dependency drift) do not depend on the weights; kernel numbers for those two do not describe the
  real networks. Phase 2 uses official pretrained files (`docs/phase2/model-candidates.md`) and real COCO images.
- **Dependency defaults.** Default dependency resolution silently linked a different LiteRT version and thread
  default. This changed default CPU latency by up to 2× on one phone.

The paper ends with a static decision matrix. A static rule cannot react to the device, to load or temperature,
or to a runtime that is not the one the developer declared. These conditions also occur together.

**Gap.** Existing adaptive on-device inference adapts the model or the processor, mostly in native or
system-level settings: runtime model selection [Taylor et al. 2018], processor coordination [Band, 2022] and
runtime reconfiguration [LiteReconfig, 2022]. To our knowledge *(to be confirmed in the literature review)*:
- no approach adapts pipeline steps outside the model in cross-platform apps, such as where pre-processing runs;
- uncertainty research on self-adaptive systems has not treated dependency resolution as a runtime uncertainty
  source;
- no empirical mobile case study measures how such sources *interact* [Cámara et al. 2022; UNISON 2026].

**Contributions.**
1. A whole-pipeline adaptation space for cross-platform apps: delegate, threads and precision, plus the
   pre-processing path (Dart or native).
2. Dependency drift as a runtime uncertainty source, detected first by a runtime fingerprint (observed directly)
   and only then by latency change detection.
3. An empirical study of uncertainty interaction on 4–6 Android devices (entry/mid/high) with energy. It
   compares an interaction-aware loop with a single-source loop and with default, best-static and oracle
   baselines.
4. An open artifact: apps, protocol, data and analysis, extending the Phase 1 benchmark.

**Research questions** (RQ-A3 and RQ-A4 are proposals).
- **RQ-A1:** How much does whole-pipeline adaptation improve latency, memory and energy compared with the
  default and the best static configuration, across devices?
- **RQ-A2:** Can the app detect dependency-induced drift at runtime, and how quickly does it recover?
- **RQ-A3:** Do combinations of uncertainty sources (e.g. drift with heat) break the latency requirement when no
  single source does? Does an interaction-aware loop handle them better than a single-source loop?
- **RQ-A4:** What overhead does the adaptation loop add on entry-tier devices?

**Approach (MAPE-K inside the Flutter app).**
- *Monitor:* per-stage latency (decode, pre-process, FFI, kernel), memory, thermal status and background CPU
  load.
- *Analyze*, in this order:
  1. At start-up, compare the runtime fingerprint (library version, library hash, effective threads) with the
     knowledge base built from the benchmark data.
  2. Check windowed per-stage latency residuals against an expected envelope.
  3. Run a Page-Hinkley change detector per stage, and attribute each alarm to drift, heat or load using the
     covariates.
- *Plan:* a selector initialised from the decision matrix, with:
  - a small exploration budget;
  - a memory cap and an accuracy guard for INT8;
  - awareness of switch cost (GPU initialisation takes seconds on entry-tier GPUs);
  - hysteresis.
- *Execute:* switch delegate, threads or precision between inferences, and switch pre-processing between Dart
  and a native codec through a platform channel.

**Uncertainty model.** Terms follow the UNISON seminar, whose outcomes the TAAS roadmap reports:

| Term | Meaning |
|---|---|
| Source | where uncertainty arises |
| Propagation | how it flows to other variables |
| Confluence | where several paths meet at one variable |
| Interaction | their combined effect there |
| Relevant interaction | the combination crosses a requirement-relevant decision boundary that no subset crosses alone |

The source categories are from MODELS 2022 (§2.1).

| Our source | How it shows | Category (MODELS 2022) | Propagates to | How we observe it |
|---|---|---|---|---|
| Dependency/build drift | runtime version, thread defaults | managed system (parts evolve in unplanned ways) | CPU kernel latency | directly: runtime fingerprint |
| Device heterogeneity | SoC, GPU driver, delegate support, RAM | resources | all stages; the feasible configurations | device profile in the knowledge base |
| Thermal state | thermal status, DVFS | environment / resources | kernel and pre-processing | coarse surrogate: Android thermal status |
| Background load | other-process CPU | environment | Dart pre-processing, CPU kernel | surrogate: background CPU share |
| Input modality | image vs text, input size | environment | which stage dominates | known per request |
| Measurement noise | latency jitter | adaptation functions (imperfect sensing) | every Analyze decision | windowing, change detection |

*Confluence points:* the planner's configuration decision, and the latency requirement (a p95 bound, TBD).

*Expected interactions:*
- **Drift and heat** both slow the CPU kernel and may amplify each other (augmentation).
- **Heat or load can mimic drift** at the detector threshold. This is like the sensing-plus-model example in
  MODELS 2022, where two sources together cause spurious adaptation.
- **A tactic can trade one uncertainty for another** (conflict). For example, moving to the GPU avoids CPU
  contention but adds shader warm-up and heat.

*Workflow (UNISON):*
1. Identify the six sources above.
2. Expand to pairs that share a stage: drift × heat, drift × load, heat × load.
3. Filter qualitatively.
4. Quantify the remaining pairs in a small factorial experiment.
5. Report which interactions are relevant, i.e. cross the p95 bound.

**Evaluation.**
- *Devices:* 4–6 Android devices across entry, mid and high tiers.
- *Controllers:* default, best static, single-source adaptive (latency change only), interaction-aware adaptive,
  oracle.
- *Scenarios:*
  - single factors: steady, injected dependency drift (thread default; a different LiteRT build), background CPU
    load, thermal pre-heat;
  - a small factorial set of their pairs.
- *Metrics:*
  - end-to-end and p95 latency, and requirement violations;
  - memory;
  - energy (battery fuel gauge, unplugged);
  - detection delay, false alarms and wrong attributions;
  - recovery time and loop overhead.
- *Statistics:* the same as the benchmark (session medians, Mann–Whitney U, Cliff's δ, bootstrap CIs, Holm).

**Threats.**
- Energy comes from the battery fuel gauge, not an external monitor.
- Injected drift may not represent real-world drift.
- Thresholds tuned on the same devices risk optimism, so calibration and evaluation use separate sessions.
- Factorial cells multiply runs, so pairs only.
- One runtime (LiteRT), Android only.
- Device availability for the mid and high tiers.

**Timeline.**

| Month | Work |
|---|---|
| December 2026 | loop, fingerprint, envelope and drift detection |
| January 2027 | devices and experiments |
| February 2027 | analysis and writing |
| March 2027 | full draft |

**Venue.** JSS or IST. ACM TAAS if the self-adaptive contribution is strong enough.

**References in this plan.**

| Short form | Reference |
|---|---|
| Cámara et al. 2022 | MODELS 2022, doi:10.1145/3550355.3552438 |
| Cámara et al. 2026 | ACM TAAS, doi:10.1145/3846384 (full text not read) |
| UNISON 2026 | NII Shonan Meeting Report No. 232 |
| Taylor et al. 2018 | LCTES 2018 |
| Band | MobiSys 2022 |
| LiteReconfig | EuroSys 2022 |
