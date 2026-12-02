# Phase 2 model candidates (ADR-0016 step 2)

Status: candidates found and checked on 2026-12-02. **Not registered yet**: registration, app integration and
the input set are open items below. Binaries are not committed (`models/README.md`); this file records where they
come from and their hashes, so anyone can fetch and verify the same bytes.

## Detection: EfficientDet-Lite0 (Tan et al. 2020)

| Candidate | Source URL | Size (B) | SHA-256 | I/O |
|---|---|---|---|---|
| TF Hub / Kaggle `tensorflow/efficientdet/tfLite/lite0-detection-metadata/1` | `https://www.kaggle.com/api/v1/models/tensorflow/efficientdet/tfLite/lite0-detection-metadata/1/download` (tar.gz, `1.tflite`) | 4,563,519 | `2e04c53bfeac0ac2a30c057c7e2a777594ce39baaac35a92f74fb1e8c4fc4e0b` | in uint8 [1,320,320,3] (scale 1/128, zero 127); out boxes [1,25,4], classes [1,25], scores [1,25], count [1] (NMS in graph) |
| same, `lite0-int8/1` and `lite0-detection-default/1` (no metadata) | Kaggle, same pattern | 4,561,184 | `33a3b622c7cac0762f96089353cd61495f3e993968d133af7871bfc2d5396704` | same |
| MediaPipe `object_detector/efficientdet_lite0/float32/1` | `https://storage.googleapis.com/mediapipe-models/object_detector/efficientdet_lite0/float32/1/efficientdet_lite0.tflite` | 13,836,895 | `40338edf5ec70d43e318b0a716a84d4564cd1802759a7a07170c7e43796dbf58` | in float32 [1,320,320,3]; out raw anchors: scores [1,19206,90], boxes [1,19206,4] (no NMS) |
| MediaPipe `.../int8/1/` | same pattern | 4,602,795 | `0720bf247bd76e6594ea28fa9c6f7c5242be774818997dbbeffc4da460c723bb` | in uint8; raw anchors as above |

Check (TensorFlow 2.21 interpreter, `lite0-detection-metadata`): COCO val2017 image 139 gave top scores
0.80 / 0.61 / 0.54; image 39769 (two cats) gave class 16 three times (0.71 / 0.67 / 0.52). The model works.
On the synthetic benchmark images it gives scores up to 0.71 for one class on every image, i.e. synthetic inputs
produce arbitrary detections.

**Open decision (detection precision):** there is no official fp32 EfficientDet-Lite0 with NMS in the graph.
- (a) Use the Kaggle quantized model only, so detection is `int8`-only in the Phase 2 config space (the fp32 arms
  stay for classification). Least app work; smaller config space for detection.
- (b) Use the MediaPipe fp32/int8 pair and implement anchor decoding plus NMS identically in Dart and Kotlin.
  Full precision axis, but new post-processing code that must pass parity.
Recommendation: (a) for EXP-003, (b) only if the co-author wants precision as an adaptation knob for detection.

## QA: MobileBERT-SQuAD (Sun et al. 2020)

| Candidate | Source URL | Size (B) | SHA-256 |
|---|---|---|---|
| `mobilebert_float_20191023.tflite` in `mobilebert_qa_vocab.zip` | `https://storage.googleapis.com/download.tensorflow.org/models/tflite/bert_qa/mobilebert_qa_vocab.zip` | 100,456,296 | `883bf5d40f0b0ae435326bb21ed0f4c9004b22c3fd1539383fd16d68623696dd` |
| Kaggle `tensorflow/mobilebert/tfLite/default/1` | Kaggle download API | 100,456,296 | identical hash (two official sources agree) |
| `vocab.txt` (same zip) | as above | 231,508 | `07eced375cec144d27c900241f3e339478dec958f92fddbc551f295c992038a3` |

I/O: inputs `input_ids`, `input_mask`, `segment_ids` int32 [1,384]; outputs `end_logits`, `start_logits` float32
[1,384] (**order is end, start**: read outputs by name). 5,428 tensors with encoder layers (a real transformer).
No official int8 variant was found; MobileBERT would be fp32-only.

**Open decision (QA):** include it (fp32-only, about 100 MB, needs WordPiece tokenization with `vocab.txt` in both
apps) or keep Phase 2 to vision. Recommendation: keep EXP-003 to vision (MobileNetV3 + EfficientDet), which is
where Phase 1 found the pipeline effects; add QA only if time allows.

## Classification: MobileNetV3-Large
The current file is the real architecture with untrained weights. A pretrained ImageNet LiteRT file is still to be
found (candidates: Keras `MobileNetV3Large(weights="imagenet")` exported with the existing script, or a published
LiteRT file). Latency is unaffected by the weights, but digests and the int8 accuracy guard need trained weights.

## Inputs
Phase 2 needs real images. Proposal: 50 COCO val2017 images chosen by a fixed rule (e.g. the first 50 image ids
in the annotation file that have at least one object), with each image's licence and URL recorded from
`instances_val2017.json`. Images are under various Creative Commons licences, so record attribution per image.

## Registration steps (after the decisions)
1. New model ids (e.g. `efficientdet_lite0_official`, `mobilenetv3_large_imagenet`) in `models/manifest.yaml` with
   URL, SHA-256, size and licence; stub ids stay for Phase 1. `models/manifest.yaml` is in the Phase 1 freeze list,
   so either add a separate Phase 2 manifest or re-base the freeze checksum in the same commit (ADR note).
2. Harness: uint8 input path for the detector; outputs read by name; digest = boxes ≥ 0.5 (now informative).
3. Parity test Flutter vs native on the new files, then `make phase2-assets`, rebuild, dev calibration.
