# camara2022addressing: Addressing the Uncertainty Interaction Problem in Software-intensive Systems

- **Citation key:** `camara2022addressing` (in `literature/references.bib`, verified ✔)
- **Link / DOI:** https://doi.org/10.1145/3550355.3552438 · open accepted version: https://eprints.whiterose.ac.uk/id/eprint/189617/1/UIP_MODELS22_CRC.pdf
- **Read on:** 2026-11-22 (by a research agent) and 2026-12-02 (full accepted version, used for `camara2026-uncertainty-interaction.md`); the author must still re-read it · **Relevance:** ★★★

## One-sentence summary
A position paper (MODELS 2022). It argues that uncertainty sources in self-adaptive systems
interact, with compound effects that neither source has alone. It lists challenges for modelling,
analysis, mitigation and exploration, plus desiderata for tool support.

## Content (section numbers from the accepted version)
- **§2.1 Sources of uncertainty.** A list of categories built around a Znn.com MAPE-K example:
  - model (abstraction level);
  - adaptation functions (tactic outcome, imperfect sensing, actuation latency);
  - goals;
  - environment;
  - resources;
  - managed system.

  The introduction also names third-party components and services, and ML-enabled components.
  This paper has **no** location / nature / level / emergence-time taxonomy.
- **§2.2 Uncertainty interaction.** Sources interact when their compound effect produces outcomes
  that neither produces alone. Main example: sensing error combined with model discretisation
  causes spurious or missed adaptations near a threshold (PRISM analysis). Pairwise examples:
  time with measurement, and model abstraction with environment.
- **§3.2 Analysis challenges**, notably **A3 "multiple changes in uncertainty"**: detect gradual or
  sudden changes in the uncertainty characteristics of several sources at run time, and re-run the analyses.
- **§3.3 Mitigation interaction patterns:** Mt1 dominance, Mt2 augmentation, Mt3 conflicts.
- **§4 Desiderata D1–D7:** patterns, DSML hierarchy, robustness, reusability, compositionality,
  configurability, executability.

## Relevance to our study
- A3 matches our online drift detection (ADR-0013).
- Mt2 and Mt3 give us words for the trade-offs between drift and thermal state, and between
  native pre-processing and memory.
- "Third-party components" as an uncertainty source is the closest existing hook for dependency
  drift. That link is our own inference, not a claim the paper makes.

## Limitations / gap we fill
No mobile or on-device ML case, no dependency or supply-chain source, and no empirical evaluation at runtime.
