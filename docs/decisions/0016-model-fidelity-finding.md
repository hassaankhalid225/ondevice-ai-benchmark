# 0016 · Benchmark models are architecture stubs, not the named pretrained models

- **Status:** proposed (finding recorded 2026-12-02; decision is the author's)
- **Date:** 2026-12-02
- **Deciders:** Hassaan Khalid (pending)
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
Not taken. The author decides, ideally before any arXiv upload or submission of the Phase 1 paper
(`paper_submission_bundle.zip` exists in the working tree). Phase 2 calibration and EXP-003 should not
start on these models until this is settled, because the accuracy guard (int8 vs fp32 digest
agreement) is trivially satisfied by `det:0`.

## Consequences
- Phase 1 paper: needs a correction whichever option is chosen; it is frozen, so changes follow ADR-0015.
- Phase 2: the knowledge-base priors and the dev smoke results describe the stubs, not the named models.
- `models/manifest.yaml` and `models/README.md` must state how the files were produced.
