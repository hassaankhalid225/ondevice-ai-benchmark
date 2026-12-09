# Models

Model binaries (`*.tflite`) are not committed. This folder holds the registry
(`manifest.yaml`) and instructions to reproduce the exact files.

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
- Models: `python models/scripts/export_phase2_models.py --out models/phase2 --calibration-dir assets/inputs-phase2/calibration`
  downloads and checks EfficientDet-Lite0, converts MobileNetV3-Large (fp32 and int8), runs a sanity check and
  writes `models/phase2/export-lock.json` (SHA-256, size, tensor dtypes and quantization); copy its hashes and the
  int8 classifier's `input_quantization` into `manifest-phase2.yaml`. The script stops if that quantization is not
  scale 1 / zero point 0, because the app feeds the pixel bytes unchanged (`raw_u8`).
- App: `make phase2-models LOCK=models/phase2/export-lock.json` writes `apps/flutter_bench/assets/adaptive/models.json`
  (committed) and copies the model files and the 50 evaluation images into `apps/flutter_bench/assets/phase2/`
  (git-ignored), checking every pinned SHA-256 (models from the manifest, images from `inputs-phase2.yaml`).
