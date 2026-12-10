# 0016 · Benchmark models are architecture stubs, not the named pretrained models

- **Status:** accepted (2026-12-02; the author delegated the choice to the agent, to be confirmed at the v0.3.1 read-through).
  Implemented on `phase1-corrections` on 2026-12-09. The 2026-12-02 commit `d3c92de` that first carried the
  disclosure was never pushed and is lost; the text was rewritten from this ADR.
- **Date:** 2026-12-02
- **Deciders:** Hassaan Khalid (delegated)
- **Affects:** Phase 1 paper text (frozen, tag `phase1-final`; correction route as in ADR-0015), Phase 2 models and
  accuracy guard, `models/manifest.yaml`, `models/README.md`, possibly a protocol bump for Phase 2.

## Context
During the 2026-12-02 dev smoke test of the adaptive app on `dev-infinix-mobility-limited-infinix-x650c`, every
detection record had `output_digest: "det:0"`. Checking why:

1. `models/scripts/export_benchmark_models.py` (commit 55c8037, 2026-11-09) builds all three models from
   Keras code with **untrained weights**. The registry SHA-256 values match the files used in every Phase 1
   raw record (e.g. `efficientdet_lite0` fp32 `70ae8c44…`).
   - `mobilenetv3_large`: the real MobileNetV3-Large architecture (`tf.keras.applications.MobileNetV3Large`)
     with `weights=None`. Compute graph matches the named model; outputs are meaningless.
   - `efficientdet_lite0`: **not EfficientDet-Lite0.** Four strided `Conv2D` layers, global pooling and
     three dense heads with the EfficientDet output signature (boxes [1,10,4], classes, scores, count).
     About 0.4 M parameters (1.62 MB), so its compute is far below the real model.
   - `mobilebert_qa`: **not MobileBERT.** Embedding plus dense layers with the BERT-QA input/output
     signature; no transformer blocks.
2. The 50 vision inputs (`models/scripts/generate_shared_inputs.py`) are seeded synthetic images
   (gradients with random shapes), not photographs.
3. Run locally with TensorFlow 2.21 on `input_00..07`, the detection stub never gives a score ≥ 0.5 for
   [0,1] input (the harness scaling), hence `det:0` on all 3840 Flutter and 6000 native Phase 1 detection
   records on this device. The detection digest therefore cannot reveal a parity error.
4. The Phase 1 paper names the models "EfficientDet-L0" and "MobileBERT-QA", cites Tan et al. 2020 and
   Sun et al. 2020 for them, and reports "500/500 output-digest checks" as a parity mitigation. None of
   the items above is disclosed in the paper, `models/README.md` or the manifest (`source:` fields name
   "LiteRT Object Detection Reference" and "LiteRT NLP Reference").

What is unaffected: decode and pre-processing timings (independent of the model), runtime-linking and
thread-default findings, cold start, app size of the harness code, and MobileNetV3 latency (real graph;
weight values do not change the operation count). What is affected: any inference, end-to-end, memory or
energy number attributed to EfficientDet-Lite0 or MobileBERT, and every ratio built on them (e.g. the
end-to-end detection ratio, where a light stub kernel inflates the share of decode time).

## Options considered
1. **Disclose and rename (minimum).** Correct the Phase 1 paper via the ADR-0015 route: call the models
   "EfficientDet-Lite0-shaped stub" / "BERT-QA-shaped stub", state untrained weights and synthetic inputs,
   drop the citations as sources of the models, remove the digest-parity claim for detection/QA, and
   qualify every affected number. Cheapest; weakens the paper.
2. **Re-run with official pretrained models.** Use the official LiteRT EfficientDet-Lite0 and MobileBERT-QA
   files (record URLs and hashes, new model ids/variants per `models/README.md`), real images, new protocol
   version, new EXP. Keeps the paper's intended claims, costs device time; old and new data never pooled.
3. **Withdraw the detection and QA results** and keep only MobileNetV3 plus pre-processing findings.

## Decision
Options 1 and 2 together, in two steps.
1. **Phase 1 (now):** disclose and relabel on branch `phase1-corrections`, as part of the ADR-0015 patch release
   `v0.3.1-multidevice`. Numbers, data and analysis are unchanged. The paper gains a "Workload Graphs"
   subsection, a relabelled model table (no longer citing Tan et al. / Sun et al. as the model source), a scoped
   digest claim, the input description (synthetic images, hand-written QA pairs, not SQuAD), the Hot 8
   thermal-status limitation, threats, and a future-work item. Edited blocks are marked `% ... (ADR-0016)`.
   Do not post or submit the earlier bundle (`paper_submission_bundle.zip`, built before this correction).
2. **Phase 2 (before calibration):** use the official pretrained LiteRT models and real images under **new**
   model ids (`models/README.md` rule: a new file is a new id). The stub ids stay in the manifest for Phase 1
   reproducibility. Phase 2 data on stubs is dev data only. A full Phase 1 re-run with the official models is
   future work, run as a new EXP under a new protocol version and never pooled with v0.3.0.

Why not option 3: the decode, packaging and memory findings do not depend on the graph and are the paper's main
contribution; dropping two workloads would hide data instead of explaining it.

## Consequences
- Phase 1 paper: needs a correction whichever option is chosen; it is frozen, so changes follow ADR-0015.
- Phase 2: the knowledge-base priors and the dev smoke results describe the stubs, not the named models.
- `models/manifest.yaml` and `models/README.md` must state how the files were produced.
