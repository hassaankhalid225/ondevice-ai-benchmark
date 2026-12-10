# Uncertainty interaction: notes on the TAAS roadmap and its two open sources

- **Main paper:** `camara2026uncertainty`. J. Cámara, R. Mirandola, K. Tei, … J. Li, et al., "Uncertainty
  Interaction in Software-Intensive Systems: A Community Roadmap", ACM TAAS, DOI 10.1145/3846384 (verified on
  Crossref, 25 authors).
- **Open sources used:** `camara2026unison` (NII Shonan Meeting Report No. 232) and `camara2022addressing`
  (MODELS 2022, accepted version).
- **Written:** 2026-12-02 (abstract + open sources). **Updated:** 2026-12-10, after reading the full TAAS text
  (§0 below). **Relevance:** ★★★ (frames the uncertainty model of Phase 2).

## 0. The TAAS text, read in full (2026-12-10)

**Access.** Prof. Jialong Li (Waseda; one of the 25 authors) sent the accepted manuscript by email on
2026-12-09 (32 pages, ACM TAAS format). It is **not** in the repository and must not be committed or shared: it
is an accepted manuscript sent for reading, not ours to redistribute. Cite the DOI.

**Tags.** **[T §N]** = TAAS section N (or Table N). Sections 2–8 below were written from the seminar report
([SR]) and MODELS 2022 ([M22]) before the TAAS text was available; where TAAS changes them, this section wins.

### 0.1 What TAAS says that we use

| Concept | What TAAS says (my words) | Where | Where it is in our work |
|---|---|---|---|
| Sources vs uncertainties | Sources are where uncertainty arises; uncertainties are the epistemic/aleatory limits at that place. | T §2 | U1–U5 table (ADR-0018) |
| Propagation, confluence, interaction | Propagation (also across formalisms) is a precondition, not interaction. Confluence = paths meet at a shared variable. **Even additive composition can be interaction** when the combined effect differs operationally. | T §2.1, Table 2 | RQ1: latency of one inference is the confluence variable. Paper wording: I ≈ 0 means no super-/sub-additivity, never "no interaction" (ADR-0020). |
| Relevant interaction | Crosses a decision or requirement boundary that no proper subset crosses, **or makes such crossing substantially more likely**. | T §2.1, Table 2 | RQ1 primary flag (bootstrap CI vs bound) + secondary `more_likely_diff` (ADR-0020) |
| Uncertainty envelope | Admissible bounds of uncertainty within which guarantees stay valid; dimensions (preliminary): belief confidence, **model error bounds**, prediction error tolerance, goal satisfaction probability, interaction consistency. Leaving it does not mean failure; it can trigger adaptation. Acceptability and safety envelopes are distinct (state space vs uncertainty about knowledge). | T §2.2, Table 3 | RQ2 per-stage envelope = model error bound between expected and observed stage times; violation re-explores (ADR-0020) |
| Composition | Interactions may be more than additive (augmentation, conflict); the inverse problem (system bound → per-source tolerances) is open. | T §2.3 | Not claimed |
| Surrogates | Hidden quantities are estimated from observable proxies; the mapping adds "meta-uncertainty" that belongs in the envelope. | T §2.5 | RQ2 attribution uses surrogates only: fingerprint (U1), thermal status / battery temperature (U3_thermal), other-process CPU or own CPU/wall ratio (U3_load). The Android 9 load proxy is the weakest mapping. |
| Analysis workflow | (1) identify sources and the assumptions/specification they affect; (2) candidate tuples of ≥ 2 sources, restricted by causal knowledge or a **maximum interaction order**; (3) optional qualitative filter (e.g. risk-impact matrix); (4) quantify with σρ(Δ), a signed distance to the satisfaction boundary (STL robustness convention); interactions can matter even inside the satisfied region (sensitivity, covariance); (5) output the quantified relevant interactions. | T §3.1, Fig. 2 | RQ1 = steps 2 and 4 with maximum order 2 (pairs; the triple only if time allows). bound − p95 is a σρ. |
| Analysis challenges | CH-A2 explosion of the space; CH-A4 degree of satisfaction; **CH-A5 meaningful interaction metrics**. | T §3.2 | We offer one metric (log-scale interaction contrast) for one domain; not a general answer. |
| Interaction categories | Dominance, augmentation, conflict (from [M22]); the category affects which mitigation works. | T §4.1 | Discussion only, with "in the sense of" |
| Feedback loops as mitigation | MAPE-K loops operationalise mitigation; **the managing system can itself add uncertainty**; more monitoring costs resources. | T §4.4, CH-M3 | RQ3 overhead and switch cost; U4/U5 labels |
| Envelope-violation response | Detect, analyse cause and severity, choose a response (sense more, move to a robust operating point, alert, degrade). No guidelines. | T §2.6 CH-U5 | One response type only: re-explore and switch configuration |
| Interaction profile | Output of analysis, input to mitigation: sources, affected elements, locations and propagation, confluence points, category, affected requirements, magnitude/likelihood/confidence, lifecycle stage, evidence. | T §6.1, §6.8 action 3 | RQ1 tables can be reported as one profile per device × model × pair (Discussion) |
| Benchmarks | **CH-T2**: no shared benchmarks. A benchmark case should hold a system description, assumptions and requirements, source models, known interactions, scenarios and data, ground truth where feasible, reference metrics and reproducibility instructions. Evaluation should cover more than detection accuracy (false-negative risk, robustness to model error, residual risk, effort). | T §5, §6.5.2 | Our open suite with injected ground truth fits this list; RQ2 reports misses and false alarms, not only accuracy |
| Progress criteria | "Analytical validity": do methods distinguish interaction effects from strong individual effects; detection accuracy where ground truth exists. | T §6.7, Table 10 | RQ1 contrast vs single effects; RQ2 accuracy against injected factors |

### 0.2 Challenge IDs changed between the seminar report and TAAS

TAAS renumbers the challenges. **Use the TAAS IDs in the paper.** Understanding: CH-U1 cross-formalism translation,
CH-U2 composition and decomposition, CH-U3 measurable vs non-measurable, CH-U4 normative requirements,
**CH-U5 envelope-violation response**, CH-U6 community building. Analysis: CH-A1 … CH-A7 (same topics as SR).
Mitigation: CH-M1 characterisation, CH-M2 selection guidance, **CH-M3 trade-off evaluation**, CH-M4 GenAI
architecture, CH-M5 dynamic context. Tooling: CH-T1 tooling, **CH-T2 shared benchmarks**, CH-T3 collaboration.
The tables in §4 and §7 below use the **seminar-report** numbering (e.g. SR CH-U6 = TAAS CH-U5, SR CH-U8 ≈ TAAS
CH-U6 + CH-T2, SR CH-M4 = TAAS CH-M3).

### 0.3 What we can and cannot claim (TAAS numbering; replaces §7 below)

- **Can claim, partly, in one domain:** CH-T2 (a reproducible empirical case with injected ground truth and open
  data); CH-A2 (a justified small design: pairs only); CH-U5 (one response type: adaptation to another
  configuration, evaluated); CH-M3 (latency, memory and energy cost of each tactic measured, including the loop's
  own overhead); CH-A5 (one interaction metric for this domain, not a general one).
- **Cannot claim:** CH-U1, CH-U2 (inverse budgeting), CH-U3, CH-U4, CH-T1 general tooling, CH-A1 completeness of
  sources, CH-A3 general filtering criteria, CH-M1/M4/M5, any roadmap phase beyond naming it.

### 0.4 What TAAS does not cover (checked 2026-12-10)

The worked example is a healthcare service robot; the motivating domain for mitigation is GenAI-based systems.
The text does not discuss mobile or on-device inference, cross-platform apps, or dependency resolution as an
uncertainty source. This supports, but does not by itself establish, the gap sentence in the paper; the
literature search must still confirm it.

### 0.5 Sentences for the paper (own words; replace §8 below)

1. *(Background)* An interaction is relevant when the combination crosses a requirement boundary that no proper
   subset of the sources crosses, or makes crossing substantially more likely \cite{camara2026uncertainty}.
2. *(Background)* Even additive composition can be an interaction when the combined effect differs operationally
   from each single effect \cite{camara2026uncertainty}.
3. *(Approach)* The envelope bounds the deviation between the knowledge base's expected stage times and the
   observed ones, one of the envelope dimensions in \cite{camara2026uncertainty}.
4. *(Approach)* Each source is attributed from an observable surrogate rather than from latency itself, following
   the surrogate view of \cite{camara2026uncertainty}; the surrogate mapping adds its own uncertainty.
5. *(Evaluation)* We restrict candidate tuples to pairs, the maximum-order restriction the workflow allows
   \cite{camara2026uncertainty}.
6. *(Discussion)* The roadmap lists shared benchmarks as an open challenge (CH-T2) \cite{camara2026uncertainty};
   our suite with injected ground truth is one case for mobile inference.

## 2. Summary in plain English (about 300 words)

Software that runs under uncertainty is usually designed as if each source of uncertainty were separate. Each
has its own model or mitigation: sensor noise, a coarse model, an unpredictable environment, an ML component.
The authors argue that these sources rarely stay separate. When two of them meet at the same variable or
decision, they can **interact**. Their combined effect can break a requirement that neither would break alone.
They call this the uncertainty interaction problem [TAAS-abs; M22 §1].

The MODELS 2022 paper makes the problem concrete with the self-adaptive news service Znn.com [M22 §2]:
- A MAPE-K loop compares a measured response time with a threshold.
- Sensing error alone, or the coarse discretisation of the model alone, does not cause a wrong decision.
- Together, they cause both spurious and missed adaptations.
- In a PRISM model, the combined case accrued more utility error (584) than either source alone (380 and 217).

The paper then lists challenges in modelling, analysis, mitigation and exploration, and desiderata for future
modelling notations.

The UNISON seminar (March 2026) took this further [SR p.8–21]:
- **Vocabulary.** It separates sources, propagation, confluence, interaction and relevant interaction.
- **Uncertainty envelope.** It defines the bounds within which the system's guarantees still hold.
- **Analysis workflow.** List the sources, expand them to tuples, filter qualitatively, then quantify.
- **Formalisation.** Each requirement gets a robustness function over the uncertainty parameters.
- **Mitigation.** It discusses mitigation across the whole lifecycle, including MAPE-K loops.

The TAAS roadmap reports these outcomes [TAAS-abs]:
1. a shared vocabulary;
2. an abstract workflow to identify, filter and assess relevant interactions;
3. a lifecycle-oriented framework for choosing mitigation strategies;
4. a staged research roadmap.

The roadmap's six stages are conceptual consolidation, reusable methods, engineering integration, validation,
tooling and community adoption [TAAS-abs].

**Contribution in one line:** the authors turn "uncertainties interact" from an observation into a vocabulary,
a workflow and an agenda. Empirical case studies that make interactions measurable are part of that agenda
[SR p.19].

## 3. Key concepts

| Concept | Short definition (my words) | Source |
|---|---|---|
| Uncertainty source | The place where uncertainty arises (environment, sensors, models, goals). "Uncertainties" are the epistemic or aleatory limits of knowledge at that place. | SR p.8 |
| Propagation, within-formalism | Uncertainty flows from inputs to outputs inside one modelling formalism (e.g. Monte Carlo through one model). | SR p.8 |
| Propagation, cross-formalism ("translation") | Uncertainty must be mapped between different representations (distributions, intervals, fuzzy sets). There is no general method. Propagation is a precondition for interaction, but it is not interaction itself. | SR p.8 |
| Confluence | A point where several propagation paths meet at a shared variable. This is where interaction becomes possible. | SR p.8 |
| Interaction | The combined effect of several uncertainties at a confluence point. Even an additive combination counts. | SR p.8 |
| Relevant interaction | The combination makes the system cross a decision boundary that no proper subset would cross, or makes crossing much more likely, and crossing it affects requirement satisfaction. | SR p.8 |
| Uncertainty envelope | The admissible bounds of uncertainty within which guarantees (safety, performance, trust) stay valid. Proposed dimensions: belief confidence, model error bounds, prediction error tolerance, goal satisfaction probability, interaction consistency. The group calls this "preliminary". Leaving the envelope means guarantees may no longer hold, not that a failure has happened. It can trigger adaptation. | SR p.12 |
| Acceptability envelope | The requirement boundaries in the state space: the region where requirements are met. | SR p.12 |
| Viability zone | From control theory: whether the system can still plan a path that stays in the acceptable region, given what it knows. | SR p.12 |
| Dominance (Mt1) | One uncertainty subsumes another: reducing the dominant one necessarily reduces the other. | M22 §3.3 |
| Augmentation (Mt2) | Correlated uncertainties, neither dominant: reducing one partly reduces the other. The seminar report uses "augmentation" for uncertainties that amplify each other non-linearly (SR p.13). | M22 §3.3; SR p.13 |
| Conflict (Mt3) | Reducing one uncertainty increases another (e.g. extra sensors improve localisation but make the power reserve less certain). The seminar report describes it as uncertainties that "push in opposing directions" (SR p.13). | M22 §3.3; SR p.13 |
| Analysis workflow | (1) **Identify** the sources and list them. (2) **Expand** the list with tuples of sources that interact (1-tuples stay). (3) **Qualitative filter:** drop tuples judged irrelevant. (4) **Quantify** the rest and drop those with a small impact. (5) **Output:** the relevant, quantified interactions that need mitigation (Figure 1 of the report). | SR p.14 |
| Robustness-function formalisation | Start from Jackson and Zave: (A, S) ⊨ R. Mark the uncertain assumptions and specification clauses with "?". Give each a parameter vector δ; together they form Δ, a point in the uncertainty space. For each requirement ρᵢ, v_ρᵢ(Δ) is a signed distance to the satisfaction boundary (Signal Temporal Logic robustness convention): < 0 means violated, ≥ 0 means satisfied. Interactions can matter even inside the satisfied region. Sensitivity, covariance, spikes or strong correlation in v_ρᵢ point to them. | SR p.14–15 |
| Mitigation: design-time preparation | Runtime mitigation depends on design-time choices: monitoring capability, adaptation tactics, controllable parameters. | SR p.11, p.16 |
| Mitigation: MAPE-K loops | Monitor–analyse–plan–execute loops detect uncertainty and trigger mitigation. The managing system itself can also be uncertain. | SR p.11 |
| Mitigation: windowed averaging | Continuous monitoring and averaging over time windows limit sensor noise and stop uncertainty from accumulating. Decisions on single measurements are more exposed. (M22 §2.1.2 also mentions averaging windows at the load balancer.) | SR p.9; M22 §2.1.2 |
| Mitigation: observable surrogates | Estimate a hidden quantity from an observable proxy (state observers, derived runtime metrics). The proxy mapping adds its own "meta-uncertainty", which belongs in the envelope. | SR p.13 |
| Mitigation: envelope-violation response | Detect the violation, analyse its cause and severity, then choose a response: sense more often, move to a more robust operating point, alert a human, or enter a safe degraded mode. No guidelines exist yet (CH-U6). | SR p.18 |
| Mitigation function | A concept still under development: maps (interaction category, uncertainty types and sources, architecture, goal criticality) to tactics and their expected quality impact. | SR p.10–11 |
| Forward vs inverse problem | Forward: propagate component uncertainty up to the system (analysis). Inverse: split a system-level envelope into component budgets (design). The inverse problem is open. | SR p.13 |

## 4. Conclusion and open challenges

**MODELS 2022 conclusion [M22 §5].**
- Uncertainty interaction should be a first-class modelling concern.
- Future work is a repository of interaction patterns, with their sources, levels of abstraction, effects and
  properties of interest.
- Desiderata D1–D7: patterns, a hierarchy of DSMLs, robustness, reusability, compositionality, configurability,
  executability.

**Seminar conclusion [SR p.10, p.16].**
- The proposed workflow gives a structured process to identify, filter and quantify interactions.
- The robustness formalisation lets designers reason about how uncertainties affect requirement satisfaction.
- Scalable analysis and interpretation still need work.
- Mitigation must span the lifecycle and depends on design-time preparation.

**Open challenges [SR p.17–21].**

*Understanding:*

| ID | Challenge |
|---|---|
| CH-U1 | Cross-formalism translation |
| CH-U2 | The chicken-and-egg problem: which tuples are worth analysing? |
| CH-U3 | Composition and decomposition (uncertainty budgets) |
| CH-U4 | Measurable vs non-measurable uncertainties |
| CH-U5 | Integrating normative requirements |
| CH-U6 | Response to envelope violations |
| CH-U7 | Tooling and practical application |
| CH-U8 | Community building, including benchmark case studies that make notions of interaction comparable |

*Analysis:*

| ID | Challenge |
|---|---|
| CH-A1 | Completeness of the source list |
| CH-A2 | Explosion of the tuple space |
| CH-A3 | Filtering criteria |
| CH-A4 | Defining the "degree of violation" |
| CH-A5 | Meaningful interaction metrics |
| CH-A6 | Robustness under evolving requirements and environments |
| CH-A7 | Interpretability of results |

*Mitigation:*

| ID | Challenge |
|---|---|
| CH-M1 | Characterising interactions in Gen-AI systems |
| CH-M2 | Guidance to select mitigation strategies |
| CH-M3 | Architectural complexity of Gen-AI systems |
| CH-M4 | Evaluating trade-offs of mitigation strategies |

**TAAS roadmap stages [TAAS-abs only].** Conceptual consolidation → reusable methods → engineering integration
→ validation → tooling → community adoption. What each stage contains: **not read (embargoed).**

## 5. How it helps our project (status of 2026-12-02; current status in §0.1)

Status key:

| Mark | Meaning |
|---|---|
| ✅ | exists in the repo now (branch `phase2-adaptive`) |
| 🟡 | partly exists |
| ⬜ | planned, not yet implemented |

U1–U5, RQ-A3 (as an interaction test), the envelope check, factorial scenarios and the single-source controller
come from section 5 of `AGENT_PROMPT_self_adaptive_extension.md`. **That file is not in the repo yet**, so
those rows describe the intended design and do not point to code.

| Concept from the papers | Where it appears in our design | Files |
|---|---|---|
| Uncertainty sources (SR p.8) → U1–U5 | 🟡 Five sources are named: dependency/build drift, device heterogeneity, thermal state, background load, input modality. They are not yet labelled U1–U5, and the final list depends on section 5 of the spec. | `docs/phase2/refined-plan.md` (uncertainty table), ADR-0013, `docs/01-research-questions.md` |
| Confluence point (SR p.8): the **planner decision** | ✅ The selector's configuration choice is where drift, thermal state, load and device all meet. | `apps/flutter_bench/lib/src/adaptive/selector.dart`, `mape_k.dart` |
| Confluence point: the **p95 latency bound** | ⬜ No requirement bound exists yet. The field `requirement_bound_ms` / `requirement_violated` is listed in spec §5. | `benchmark-spec/result-schema.json` (to add) |
| Augmentation (M22 Mt2; SR p.13): drift + thermal | 🟡 Both slow the CPU kernel. The scenarios exist one at a time, not combined, so we cannot yet measure whether they amplify each other. | `adaptive_runner.dart` (scenarios), `protocol-adaptive.yaml` |
| Thermal (or load) mistaken for drift | 🟡 A drift alarm is attributed to `thermal`, `background_load` or `unknown` from the covariates. *Caution:* this is closest to the sensing-plus-model pattern of M22 §2.2 (two sources at one decision threshold cause a spurious adaptation). It is **not** "conflict" as M22 defines it (reducing one uncertainty increases another). "Masking" is our word, not the papers'. | `mape_k.dart` (`_attribute`), ADR-0013 |
| Conflict in the papers' sense (Mt3) | ⬜ A possible example: switching to the GPU to escape CPU contention adds shader warm-up and heat. Another: exploration probes reduce knowledge uncertainty but cost latency. Neither is measured yet. | `selector.dart` (switch cost, exploration budget) |
| Dominance (Mt1): Dart decode over kernel | 🟡 Phase 1 data: Dart pre-processing, not the kernel, sets most of the end-to-end gap for vision GPU configs. That moving pre-processing to native removes most of the gap is a Phase 2 hypothesis, not yet measured. *Caution:* Mt1 is about one *uncertainty* subsuming another. Our case is a dominant *cost and variance* term. We should call it "dominance in the sense of" M22, or rephrase. | `config_space.dart` (pre-process knob), `vision_preprocess.dart`, `platform_bridge.dart` |
| Uncertainty envelope in Analyze (SR p.12) | ⬜ Today, Analyze runs Page-Hinkley per stage on log latency, not an envelope check. Spec §5 asks for windowed residuals checked against an envelope. | `page_hinkley.dart`, `mape_k.dart`, ADR-0013 |
| Windowed averaging (SR p.9) | 🟡 Page-Hinkley accumulates over time rather than deciding on one sample. A windowed-residual check is planned. | `page_hinkley.dart` |
| Observable surrogate (SR p.13) | ✅ Latency drift cannot see the linked runtime, so the runtime fingerprint (`TfLiteVersion()`, library hash, threads from `/proc/self/task`) observes it directly. Thermal status and background CPU act as covariates. | `fingerprint.dart`, `AdaptiveChannels.kt`, ADR-0013 |
| Relevant interaction (SR p.8) → RQ-A3 | ⬜ RQ-A3 is currently "loop overhead". Spec §5 turns it into a test of whether a combination crosses the p95 bound when no single source does. That is exactly the report's definition. | `docs/01-research-questions.md` (to change) |
| "Expand to tuples" (SR p.14) → factorial scenarios | ⬜ Today there are 4 single-factor scenarios. A factorial design (e.g. drift × thermal × load) is the tuple-expansion step. CH-A2 warns that the space explodes, so the factor levels must stay small. | `protocol-adaptive.yaml`, `adaptive_runner.dart` |
| Single-source vs interaction-aware controllers | ⬜ Today: default, best-static, adaptive, oracle. A single-source controller (reacts to latency drift only, no attribution or fingerprint) would show whether interaction-awareness matters. | `adaptive_runner.dart`, `selector.dart` |
| Design-time preparation (SR p.11) | ✅ The knowledge base is built from Phase 1 data, and the config space and tactics are fixed in the protocol. | `analysis/benchkit/knowledge_base.py`, `protocol-adaptive.yaml` |
| MAPE-K (SR p.11; M22 §2) | ✅ The loop runs inside the Flutter app. | `mape_k.dart`, ADR-0012 |
| Robustness function v_ρ(Δ) (SR p.14–15) | ⬜ Possible: v = bound − p95 latency, measured per scenario cell, gives a signed distance per factor combination. Not implemented. | analysis (to add) |

## 6. What changed in our project because of this paper

**Before.** The first plan, sent on 21 Nov 2026 (summary in the `docs/PROGRESS.md` collaboration log), had:
- the title "Self-Adaptive On-Device Inference for Cross-Platform Mobile Apps: Adapting the Whole Pipeline
  under Dependency-Induced Uncertainty";
- RQ-A1..A3;
- MAPE-K;
- baselines default, best-static and oracle;
- four single-factor scenarios.

**After.** The refined plan in the repo (`docs/phase2/refined-plan.md`, draft of 22 Nov) was written before the
seminar report and the MODELS paper were read. Changes so far, from the abstract only:

| Change | Status | Motivated by |
|---|---|---|
| An uncertainty-source table and the point that load or heat can look like drift | in the draft | the abstract's "sources … interaction" framing |
| Covariate attribution of drift alarms (thermal / load / unknown) | in the code | the same idea |

The changes below are **proposed** by spec §5 or by the prompt. They are **not yet** in the repo. Each comes
with the concept that motivates it:

| Change | Concept that motivates it | Source |
|---|---|---|
| New title that names uncertainty *interaction* | interaction as a first-class concern | TAAS-abs; M22 §1 |
| New RQ-A3: does a combination of sources cross the p95 bound when no single source does? | relevant interaction | SR p.8 |
| Drift attributed by fingerprint **before** timing-based detection | observe the hidden variable directly when you can; a timing alarm alone mixes drift with heat and load | surrogates and observability, SR p.13 |
| Envelope check in Analyze (windowed residuals against bounds) | uncertainty envelope; windowed averaging | SR p.12; SR p.9 |
| Single-source baseline controller | the papers' claim that treating sources separately fails | TAAS-abs; M22 §1 |
| Factorial scenarios | "expand to tuples" step; tuple explosion, so keep levels small | SR p.14; CH-A2 |
| New schema fields: `uncertainty_attribution`, `envelope_violation`, `requirement_bound_ms`, `requirement_violated`, `scenario_factors` | make sources, envelope and decision boundary traceable per record | SR p.12, p.14–15 |

## 7. Which open challenges we can honestly claim to address (seminar-report numbering; superseded by §0.3)

**Can claim, partly and in one domain only:**

| Challenge | What we can claim |
|---|---|
| CH-U8 | A benchmark case study. A measured, reproducible case of interacting uncertainties (drift, thermal, load, device) in mobile on-device inference, with open data. |
| CH-U6 | Envelope-violation response, *for one response type*: adaptation to another configuration. Only if the envelope check is implemented and evaluated. We do not cover degraded modes or human alerts. |
| CH-M4 | Trade-off evaluation. The latency, memory and energy cost of each tactic (delegate, threads, precision, pre-processing path) is measured, not assumed. |
| CH-A2 | Tuple explosion. We show a small, justified factorial design, not a general solution. |

**Cannot claim:**
- CH-U1 cross-formalism translation;
- CH-U3 budget decomposition (the inverse problem);
- CH-U4 non-measurable uncertainty;
- CH-U5 normative requirements;
- CH-U7 general tooling;
- CH-A1 completeness of sources;
- CH-A3 filtering criteria in general;
- CH-M1 / CH-M3 Gen-AI systems;
- any TAAS roadmap stage beyond naming it (the full text is unread).

Also, our "dominance" example is an analogy (see §5). Say "in the sense of" or rephrase.

## 8. Sentences for `paper-phase2/` (2026-12-02; superseded by §0.5)

Written when only the TAAS abstract was available. Since 2026-12-10, cite `camara2026uncertainty` for the
details it contains (§0); keep `camara2026unison` for the seminar itself and `camara2022addressing` for the
categories and the Znn.com example.

1. *(Related Work)* Research on uncertainty in self-adaptive systems has mostly handled each source of
   uncertainty on its own, even though sources that meet at the same decision can combine and threaten
   requirements that no single source would \cite{camara2022addressing,camara2026uncertainty}.
2. *(Related Work)* A recent community roadmap gives a shared vocabulary for this problem (sources,
   propagation, confluence, interaction, relevance) and a workflow to find the interactions that matter
   \cite{camara2026uncertainty}.
3. *(Related Work)* In that vocabulary, an interaction is *relevant* when the combination pushes the system
   across a decision boundary that no subset of the sources would cross alone, and that boundary matters for a
   requirement \cite{camara2026unison}.
4. *(Approach)* We treat the configuration choice of the planner and the p95 latency bound as the confluence
   points of our system: dependency drift, thermal state, background load and device differences all act on
   them \cite{camara2026unison}.
5. *(Approach)* Because a latency alarm alone cannot tell drift from heat or load, the Analyze step first
   compares a runtime fingerprint with the knowledge base. This observes the linked runtime directly instead of
   inferring it, in the spirit of the observable surrogates discussed in \cite{camara2026unison}.
6. *(Approach)* Our scenarios follow the identify-then-expand step of the workflow: single sources first, then a
   small factorial set of combinations, because the space of tuples grows quickly \cite{camara2026unison}.
7. *(Approach)* Following the uncertainty-envelope idea, a violation of the expected latency bounds does not
   prove a fault. It means the knowledge base may no longer hold, and it triggers re-analysis and possibly
   adaptation \cite{camara2026unison}.
8. *(Related Work)* The uncertainty interaction problem was first framed for self-adaptive systems with a
   MAPE-K example. There, sensing error and model discretisation together caused adaptations that neither
   caused alone \cite{camara2022addressing}.

Sentences 4–7 describe design that is partly ⬜ (see §5). Use them only once that design exists.
