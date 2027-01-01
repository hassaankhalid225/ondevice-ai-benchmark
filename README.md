# On-Device AI Benchmark: Flutter vs Native

[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.24128933.svg)](https://doi.org/10.5281/zenodo.24128933)
[![ORCID](https://img.shields.io/badge/ORCID-0009--0002--4289--2011-A6CE39?logo=orcid&logoColor=white)](https://orcid.org/0009-0002-4289-2011)

> **Research question:** What does it cost, in latency, memory, CPU, energy, startup time and
> app size, to run on-device deep learning through **Flutter** instead of **native** Android/iOS
> code, when the model, runtime and inputs are held identical?

**Status:** Phase 1 is complete and frozen. Current release: [`v0.3.1-multidevice`](https://github.com/hassaankhalid225/ondevice-ai-benchmark/releases/tag/v0.3.1-multidevice), the corrected two-device paper (Infinix Hot 8 and Infinix Smart 7, 16 sessions, 46,316 retained records; text corrections in [ADR-0015](docs/decisions/0015-phase1-text-corrections.md) and [ADR-0016](docs/decisions/0016-model-fidelity-finding.md)). It replaces `v0.3.0-multidevice`, whose text described the stand-in models as the published ones; the raw data are unchanged. The earlier single-device release [`v0.2.0-paper1`](https://github.com/hassaankhalid225/ondevice-ai-benchmark/releases/tag/v0.2.0-paper1) (DOI [`10.5281/zenodo.24128933`](https://doi.org/10.5281/zenodo.24128933)) has the same model caveat. Phase 2 (a self-adaptive extension with the official pretrained models and real images) is in progress on a separate branch.

> **Model provenance (ADR-0016, 2026-12-09).** The Phase 1 benchmark models were exported by
> `models/scripts/export_benchmark_models.py` with **untrained weights**. Only MobileNetV3-Large has the
> published architecture; the "EfficientDet-Lite0" and "MobileBERT-QA" files are stand-ins that share only
> the input/output signature. The 50 images are synthetic and the 50 QA pairs are hand-written (not SQuAD).
> Framework-level findings (Dart decoding, FFI boundary, runtime packaging drift, start-up, footprint) do not
> depend on the weights; kernel, end-to-end and memory values for detection and QA describe the stand-ins.
> The corrected paper is release `v0.3.1-multidevice`. A re-measurement with the official pretrained models and
> real images is part of Phase 2.

> **Phase 1 (frozen):** the two-device study (Infinix Hot 8 + Smart 7, 46,316 retained records, protocol v0.3.0)
> is frozen at tag `phase1-final` (= `v0.3.0-multidevice`).
>
> **Phase 2 (in progress):** a self-adaptive extension. A MAPE-K loop inside the Flutter app selects the whole
> inference pipeline at runtime (delegate, threads, precision, Dart or native pre-processing), fingerprints the
> runtime it actually loaded, and detects dependency drift online. It will be evaluated on 4–6 devices with
> energy measurement for a journal paper. No Phase 2 results exist yet. See
> [`docs/phase2/refined-plan.md`](docs/phase2/refined-plan.md),
> [`benchmark-spec/protocol-adaptive.yaml`](benchmark-spec/protocol-adaptive.yaml) and
> [`paper-phase2/`](paper-phase2/).

## Why this matters

Cross-platform frameworks like Flutter now ship a large share of new mobile apps, and on-device
AI is moving from flagship demos into everyday apps. Developers choosing a stack have little
controlled evidence about the inference overhead Flutter introduces (Dart↔native FFI calls,
tensor marshalling, image preprocessing in Dart, isolate scheduling). This project gives
that evidence under a controlled, reproducible protocol.

## What's compared

| Dimension | Levels |
|---|---|
| App platform | Flutter (Dart + `tflite_flutter`), Native Android (Kotlin + LiteRT), Native iOS (Swift + LiteRT, optional) |
| Model / task (Phase 1) | Untrained LiteRT graphs: MobileNetV3-Large architecture (classification), plus two lightweight stand-ins with the input/output signatures of EfficientDet-Lite0 (detection) and MobileBERT-QA (QA), on synthetic inputs. See the note above. |
| Precision | FP32, INT8 |
| Delegate | CPU (XNNPACK), GPU, NNAPI (Android) / Core ML (iOS) where supported |
| Device tier | Low-end, mid-range, high-end Android (+ one iPhone if available) |

Metrics: inference latency, end-to-end latency, cold start, peak/steady memory, CPU utilisation,
energy proxy (battery drain), sustained FPS, APK/IPA size delta. Definitions are in
[`docs/03-metrics.md`](docs/03-metrics.md).

## Repository layout

See [CLAUDE.md §4](CLAUDE.md#4-repository-map) for the full map. In short: `docs/` (plan and
method), `benchmark-spec/` (protocol and data contract), `apps/` (harness apps), `data/` (raw
and processed results), `analysis/` (Python statistics pipeline), `paper/` (IEEE LaTeX).

## Quickstart (analysis pipeline)

```bash
python -m venv .venv
. .venv/bin/activate                 # Windows: .venv\Scripts\activate
pip install -r analysis/requirements.txt
make test                            # or: cd analysis && python -m pytest
make validate summarize compare figures
```

## Reproducibility

- Protocol is versioned in `benchmark-spec/protocol.yaml`; each raw record stores the version.
- Models are pinned by SHA-256 in `models/manifest.yaml`.
- Device state (OS, battery, thermal, build mode) is logged with every run.
- All figures and tables in the paper are regenerated from `data/raw/` with one command.

## Citation

To cite the paper, use the corrected two-device version, release `v0.3.1-multidevice`. It has not been peer
reviewed and has no DOI yet:

```bibtex
@misc{khalid2026flutter,
  author       = {Khalid, Hassaan},
  title        = {Flutter vs.\ Native Android for On-Device Inference: An Empirical Benchmark Across Entry-Tier Hardware},
  year         = {2026},
  month        = dec,
  howpublished = {Manuscript, GitHub release v0.3.1-multidevice},
  url          = {https://github.com/hassaankhalid225/ondevice-ai-benchmark/releases/tag/v0.3.1-multidevice}
}
```

The Zenodo DOI [`10.5281/zenodo.24128933`](https://doi.org/10.5281/zenodo.24128933) archives the earlier
single-device software release `v0.2.0-paper1` (paper title "...on Entry-Tier Hardware", with the same model caveat).
Cite it only when you mean that version:

```bibtex
@software{khalid2026ondevice,
  author  = {Khalid, Hassaan},
  title   = {On-Device AI Benchmark: Flutter vs Native},
  year    = {2026},
  version = {0.2.0},
  doi     = {10.5281/zenodo.24128933},
  url     = {https://doi.org/10.5281/zenodo.24128933}
}
```

[`CITATION.cff`](CITATION.cff) carries both: the paper as `preferred-citation`, the archived software at the top level.

## License

Code: MIT ([`LICENSE`](LICENSE)). Paper text and figures: © the authors, all rights reserved until publication.
