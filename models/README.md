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
