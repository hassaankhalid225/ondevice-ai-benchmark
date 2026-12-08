# 0018 · Phase 2 research questions restructured: phenomenon, diagnosis, adaptation

- **Status:** accepted (2026-12-09; RQ wording from the co-author's email of 2026-12-04, adopted on the author's instruction)
- **Date:** 2026-12-09
- **Deciders:** Hassaan Khalid; RQ wording proposed by the co-author (TBD, Prof. Jialong Li, pending confirmation)
- **Affects:** `docs/01-research-questions.md`, `benchmark-spec/protocol-adaptive.yaml` (2.0.0, draft),
  `benchmark-spec/result-schema.json` (1.3), `analysis/benchkit` (RQ1 analysis, factorial runner cells),
  `apps/flutter_bench` (scenario factors, requirement bound), `experiments/EXP-003-adaptive.md`,
  `paper-phase2/` (introduction, evaluation, results skeleton), `docs/phase2/refined-plan.md`.
  Supersedes the RQ parts of ADR-0011 (RQ-A1..A3) and the four-RQ proposal sent on 2026-12-04 (RQ-A1..A4).

## Context
The refined plan sent on 2026-12-04 had four RQs: (A1) benefit of whole-pipeline adaptation, (A2) drift detection,
(A3) relevant interactions and an interaction-aware loop, (A4) loop overhead. The co-author replied the same day
(email, 2026-12-04) that these do not build on each other: A1 measures the benefit before showing the problem exists,
the interaction (the main link to the Cámara et al. roadmap) only appears in A3, the same comparison is split between
A1 and A3, and overhead (A4) is a metric, not a question. He proposed three RQs ordered as phenomenon → diagnosis →
adaptation, matching Monitor → Analyze → Plan/Execute of MAPE-K.

The spec update of 2026-12-01 (`AGENT_PROMPT_self_adaptive_extension.md` §5) had also introduced items that were
never written into the repo: the uncertainty sources U1–U5, the analyze-step order (fingerprint, envelope,
attribution), the single-source controller, the factorial scenario design and new schema fields. They are recorded
here together, because the new RQs depend on them.

ADR-0016 already decided that Phase 2 uses the official pretrained models and real images. The co-author's RQ1 builds
on "re-measured Phase 1 data", which is exactly that re-measurement.

## Options considered
1. **Keep RQ-A1..A4.** Rejected: the co-author's structural objections are correct and he is the domain expert.
2. **Adopt the three RQs verbatim (chosen).** Each RQ uses the output of the previous one; overhead moves into RQ3 as
   a cost; the interaction question becomes the empirical basis (RQ1) instead of an add-on.

## Decision
Adopt the co-author's three RQs **verbatim** (repo ids `P2-RQ1..P2-RQ3`; in `paper-phase2/` simply RQ1–RQ3):

- **P2-RQ1 (phenomenon, Monitor).** How do runtime uncertainties (device heterogeneity, dependency drift, thermal
  stress, background load) affect on-device inference pipelines, individually and in pairs, and which interactions
  cause violations that single-source analysis misses?
- **P2-RQ2 (diagnosis, Analyze).** Can the adaptation loop attribute an observed deviation to its source or
  combination of sources at runtime, and how accurately and quickly?
- **P2-RQ3 (adaptation, Plan/Execute).** Does interaction-aware adaptation improve latency, memory and energy over
  the default, best static, and single-source adaptive configurations, and at what overhead?

The ids `RQ-A1..RQ-A4` are retired and never reused.

Design items fixed with this ADR (thresholds stay TBD until the pre-registration ADR):

1. **Uncertainty sources** (names used everywhere): U1 dependency-induced drift (resolved LiteRT version, thread
   defaults, delegate availability differ from what was declared; epistemic, introduced at build time, visible at
   runtime); U2 device heterogeneity (SoC, GPU driver, vendor NNAPI); U3 runtime environment (thermal state,
   background load, memory pressure; aleatory); U4 knowledge-model error (profiles learned on some devices transfer
   imperfectly); U5 monitoring noise (timer resolution, observer overhead).
2. **Confluence points:** the planner's configuration decision, and the end-to-end latency requirement, a **p95 bound
   per model** (`requirement.p95_bound_ms`, configurable).
3. **RQ1 design = pairwise factorial.** Factors drift (U1), heat (U3 thermal) and load (U3 background), each
   {off, on}. Cells: `steady`, the three single factors, and the three pairs (`drift+heat`, `drift+load`,
   `heat+load`). The triple is optional (it would be the only 3-way cell; pruning to pairs follows the roadmap's
   combinatorial-explosion challenge). Device heterogeneity (U2) is the device factor. Runs use **fixed**
   configurations (no loop), so RQ1 needs no adaptation code. Cell names are factor sets joined with `+`; each record
   stores `scenario_factors` as separate booleans.
4. **"Relevant interaction" (RQ1, operational):** for device d, model m, configuration c and pair (A, B): the pair
   cell violates the requirement (session-median p95 of `end_to_end_ms` > bound, with the bootstrap CI lower limit
   above the bound) while neither single-factor cell does. Also reported, as the effect size: the interaction contrast
   on log medians, `I = log m(AB) − log m(A) − log m(B) + log m(∅)` with a bootstrap CI (I > 0 augmentation,
   I < 0 sub-additive/masking), and whether the best static configuration in a cell differs from the one in `steady`.
5. **Analyze order (RQ2):** (1) fingerprint check (library version, effective threads, available delegates) first,
   identifying U1 without timing (observable surrogate); (2) windowed per-stage residuals against the knowledge base,
   checked against a per-stage **uncertainty envelope** (admissible deviation, configurable); (3) attribution to
   U1 / U3-thermal / U3-load / U4 / U5 or a combination, logged in every `adaptation_event` and drift event
   (`uncertainty_attribution`). Ground truth for accuracy and delay is the injected factor set and onset.
6. **Controllers (RQ3):** `default`, `best_static`, `single_source` (reacts to latency only: no fingerprint, no
   attribution), `interaction_aware` (the full loop, formerly `adaptive`), `oracle`. Loop overhead is reported here
   as a cost (former RQ-A4). The 1.0.0-dev controller id `adaptive` maps to `interaction_aware`.
7. **Schema 1.3** (backward compatible): `scenario_factors`, `injections` (one entry per active factor),
   `requirement_bound_ms`, `requirement_violated` (per inference: `end_to_end_ms` > bound), `uncertainty_attribution`,
   `envelope_violation`.
8. **Models:** official pretrained models and real images under new ids (ADR-0016). Because the model set changes,
   `protocol-adaptive.yaml` goes to **2.0.0** (MAJOR: not comparable with 1.0.0-dev data, which stays dev-only).

## Consequences
- RQ1 can start as soon as the official models are registered and the factorial cells run on the two current
  phones; it does not wait for the planner TBDs.
- New TBDs to pre-register: p95 bound per model (or a rule deriving it from the steady baseline), heat target on
  API < 29 (battery-temperature proxy; Android 9 has no thermal-status API, EXP-003 §9 item 8), load stressor
  threads, drift operationalisation per delegate, sessions per cell, envelope widths.
- Known RQ2 limitation to resolve before the campaign: Android 9 apps cannot read `/proc/stat` (EXP-003 §9 item 7),
  so background load is not directly observable there; attribution must use a surrogate (e.g. the process cpu/wall
  ratio) or the limitation is reported.
- Docs, protocol, schema, analysis, app and paper skeleton updated in the same change set.
