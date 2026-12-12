# Models

Model binaries (`*.tflite`) are not committed. This folder holds the registry
(`manifest.yaml`) and instructions to reproduce the exact files.

## Phase 1 model provenance (ADR-0016)
The Phase 1 ids `mobilenetv3_large`, `efficientdet_lite0` and `mobilebert_qa` were **not** downloaded from an
official source. `scripts/export_benchmark_models.py` builds them from Keras code with untrained weights:
MobileNetV3-Large is the real architecture with `weights=None`; the other two are stand-ins that share only the
input/output signature of EfficientDet-Lite0 and MobileBERT-QA. `scripts/generate_shared_inputs.py` makes the
50 synthetic images and 50 hand-written QA pairs. These ids stay registered so Phase 1 remains reproducible.
Official pretrained models get **new** ids (rule below).

## Steps
1. Download each model from its **official** source (record the URL in `manifest.yaml`).
   Prefer pre-converted LiteRT models from the official model zoo so both apps use a
   publicly reproducible artifact.
2. If you have to convert or quantise yourself, put the conversion script in
   `models/scripts/` and record the TensorFlow version. INT8 = full-integer post-training
   quantisation with a 100-image representative dataset (record which).
3. Compute hashes and fill `sha256` and `size_mb`:
   ```bash
   sha256sum models/*.tflite            # Windows PowerShell: Get-FileHash -Algorithm SHA256 <file>
   ```
4. Copy the files into both apps' asset folders (each app's README says where).
5. Commit `manifest.yaml` with message `feat(spec): pin model hashes`.

## Rules
- A model file never changes under the same `id` + `variant`. New file means a new id or variant, plus an ADR.
- Check each model's license allows redistribution before publishing the benchmark suite.

## Phase 2 (ADR-0016, ADR-0019)
Phase 2 uses official pretrained models and real COCO images; the Phase 1 stubs in `manifest.yaml` stay frozen.
- Registry: `manifest-phase2.yaml` (sources, SHA-256, I/O). Model files go to `models/phase2/` (git-ignored).
- Inputs: `python models/scripts/fetch_coco_inputs.py` selects 50 evaluation + 100 calibration images by the fixed
  rule, writes them to `assets/inputs-phase2/` (git-ignored) and the committed manifest `inputs-phase2.yaml`
  (COCO id, URLs, licence, SHA-256). `--verify` re-checks the bytes later.
- Models: `python models/scripts/export_phase2_models.py --out models/phase2` (fp32 classifier + detector; the int8 classifier is deferred, ADR-0022, and is built only with `--int8 --calibration-dir assets/inputs-phase2/calibration`)
  downloads and checks EfficientDet-Lite0, converts MobileNetV3-Large (fp32 and int8), runs a sanity check and
  writes `models/phase2/export-lock.json`; copy its hashes into `manifest-phase2.yaml`.
