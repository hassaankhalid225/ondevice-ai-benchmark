"""Phase 2 models (ADR-0016, ADR-0019): official pretrained weights, verified by SHA-256.

* ``efficientdet_lite0_coco``: the official EfficientDet-Lite0 detector (int8, NMS inside the graph), downloaded
  as published. Two official sources serve the same bytes (``models/manifest-phase2.yaml``).
* ``mobilenetv3_large_imagenet``: Keras MobileNetV3-Large with the official ImageNet weights file, converted to
  LiteRT fp32 and full-integer int8. The int8 calibration uses the COCO calibration images selected by
  ``fetch_coco_inputs.py`` (disjoint from the 50 evaluation inputs).

Usage (from the repo root; TensorFlow needed only for MobileNetV3):
    python models/scripts/export_phase2_models.py --out models/phase2 --calibration-dir <dir with calibration jpgs>
Writes the model files (git-ignored) and ``models/phase2/export-lock.json`` with the SHA-256, size and tool versions
of every file, and the input/output tensor dtypes and quantization. Copy the hashes (and the int8 input
quantization) into ``models/manifest-phase2.yaml``; ``benchkit export-models --lock`` checks the two agree. Converter output can differ between TensorFlow
versions, so the lock records the version used.

Sanity check: the fp32 classifier must label the TensorFlow example image (Grace Hopper) as "military uniform".
"""

from __future__ import annotations

import argparse
import hashlib
import json
import platform
import urllib.request
from pathlib import Path

EFFDET_URLS = [
    ("https://storage.googleapis.com/download.tensorflow.org/models/tflite/task_library/object_detection/android/"
     "lite-model_efficientdet_lite0_detection_metadata_1.tflite"),
    "https://www.kaggle.com/api/v1/models/tensorflow/efficientdet/tfLite/lite0-detection-metadata/1/download",
]
EFFDET_SHA256 = "2e04c53bfeac0ac2a30c057c7e2a777594ce39baaac35a92f74fb1e8c4fc4e0b"
MNV3_WEIGHTS_URL = ("https://storage.googleapis.com/tensorflow/keras-applications/mobilenet_v3/"
                    "weights_mobilenet_v3_large_224_1.0_float.h5")
MNV3_WEIGHTS_SHA256 = "9bd517bb07585a1c9ae70654e21b8384827e9aa9cbd1ca47721eb0f3d0fad33c"
SANITY_IMAGE_URL = "https://storage.googleapis.com/download.tensorflow.org/example_images/grace_hopper.jpg"
SANITY_IMAGE_SHA256 = "a8ca6d734765703b09728ab47fe59f473d93ae3967fc24c7c0288c3c7adb7130"
LABELS_URL = "https://storage.googleapis.com/download.tensorflow.org/data/ImageNetLabels.txt"
SIZE = 224


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def fetch(urls: list[str] | str, dest: Path, expected_sha256: str | None) -> Path:
    """Download to ``dest`` (skipped if already there with the right hash); refuse a hash mismatch."""
    if dest.exists() and (expected_sha256 is None or sha256(dest) == expected_sha256):
        return dest
    last: Exception | None = None
    for url in [urls] if isinstance(urls, str) else urls:
        try:
            urllib.request.urlretrieve(url, dest)
        except Exception as exc:  # noqa: BLE001 (try the next official source)
            last = exc
            continue
        got = sha256(dest)
        if expected_sha256 is None or got == expected_sha256:
            return dest
        dest.unlink()
        last = ValueError(f"{url}: SHA-256 {got} != expected {expected_sha256}")
    raise RuntimeError(f"could not fetch {dest.name}: {last}")


def _load_rgb(path: Path):
    import numpy as np
    from PIL import Image

    img = Image.open(path).convert("RGB").resize((SIZE, SIZE), Image.BILINEAR)
    return np.asarray(img, dtype=np.float32)[None, ...]  # [1,224,224,3], 0..255 (the model rescales inside)


def export_mobilenetv3(out: Path, weights: Path, calibration_dir: Path | None) -> dict[str, Path]:
    import tensorflow as tf

    model = tf.keras.applications.MobileNetV3Large(
        input_shape=(SIZE, SIZE, 3), include_top=True, classes=1000, weights=str(weights),
        include_preprocessing=True,
    )
    files = {}
    fp32 = out / "mobilenetv3_large_imagenet_fp32.tflite"
    fp32.write_bytes(tf.lite.TFLiteConverter.from_keras_model(model).convert())
    files["fp32"] = fp32
    if calibration_dir is not None:
        images = sorted(calibration_dir.glob("*.jpg"))
        if not images:
            raise SystemExit(f"no calibration images in {calibration_dir}")

        def representative():
            for p in images:
                yield [_load_rgb(p)]

        conv = tf.lite.TFLiteConverter.from_keras_model(model)
        conv.optimizations = [tf.lite.Optimize.DEFAULT]
        conv.representative_dataset = representative
        conv.target_spec.supported_ops = [tf.lite.OpsSet.TFLITE_BUILTINS_INT8]
        conv.inference_input_type = tf.uint8
        conv.inference_output_type = tf.uint8
        int8 = out / "mobilenetv3_large_imagenet_int8.tflite"
        int8.write_bytes(conv.convert())
        files["int8"] = int8
    return files


def top1(model_path: Path, image: Path, labels: list[str]) -> tuple[str, float]:
    """Top-1 ImageNet label of ``image`` (labels file has 'background' first, the Keras model 1000 classes)."""
    import numpy as np
    import tensorflow as tf

    interp = tf.lite.Interpreter(model_path=str(model_path))
    interp.allocate_tensors()
    inp, outp = interp.get_input_details()[0], interp.get_output_details()[0]
    x = _load_rgb(image)
    if inp["dtype"] == np.uint8:
        scale, zero = inp["quantization"]
        x = np.clip(np.round(x / scale + zero), 0, 255).astype(np.uint8)
    interp.set_tensor(inp["index"], x)
    interp.invoke()
    y = interp.get_tensor(outp["index"])[0].astype(np.float32)
    if outp["dtype"] == np.uint8:
        scale, zero = outp["quantization"]
        y = (y - zero) * scale
    i = int(np.argmax(y))
    return labels[i + 1], float(y[i])


def io_details(model_path: Path) -> dict:
    """Input/output dtype and quantization (scale, zero point) of a LiteRT file, for the lock and the app catalog."""
    import tensorflow as tf

    interp = tf.lite.Interpreter(model_path=str(model_path))
    interp.allocate_tensors()  # output shapes of the detector are only known after allocation

    def one(d: dict) -> dict:
        scale, zero = d["quantization"]
        q = {"scale": float(scale), "zero_point": int(zero)} if scale else None
        return {"dtype": d["dtype"].__name__, "shape": [int(x) for x in d["shape"]], "quantization": q}

    ins, outs = interp.get_input_details(), interp.get_output_details()
    return {"inputs": [one(d) for d in ins], "outputs": [one(d) for d in outs],
            "input_quantization": one(ins[0])["quantization"]}


def check_raw_u8_input(name: str, details: dict) -> None:
    """The app feeds uint8 RGB pixels unchanged (encoding raw_u8). For the converted int8 classifier that is only
    right when the calibrated input quantization is the identity (scale 1, zero point 0); anything else would need
    a different encoding (and an ADR), so stop here instead of shipping a silently wrong model."""
    q = details["input_quantization"]
    if q is None or abs(q["scale"] - 1.0) > 1e-6 or q["zero_point"] != 0:
        raise SystemExit(f"{name}: input quantization {q} is not scale 1 / zero point 0; raw_u8 input would be wrong")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--out", type=Path, default=Path("models/phase2"))
    ap.add_argument("--calibration-dir", type=Path, default=None,
                    help="COCO calibration images (fetch_coco_inputs.py); without it no int8 classifier is exported")
    ap.add_argument("--skip-mobilenet", action="store_true", help="only fetch and verify the detector")
    a = ap.parse_args(argv)
    a.out.mkdir(parents=True, exist_ok=True)
    cache = a.out / "_downloads"
    cache.mkdir(exist_ok=True)

    lock: dict = {"python": platform.python_version(), "files": {}}
    det = fetch(EFFDET_URLS, a.out / "efficientdet_lite0_coco_int8.tflite", EFFDET_SHA256)
    lock["files"]["efficientdet_lite0_coco/int8"] = {"file": det.name, "sha256": sha256(det),
                                                     "size": det.stat().st_size, "source": EFFDET_URLS[0]}
    try:
        lock["files"]["efficientdet_lite0_coco/int8"].update(io_details(det))
    except ImportError:
        print("note: TensorFlow not installed; detector tensor details not recorded in the lock")
    if not a.skip_mobilenet:
        import tensorflow as tf

        weights = fetch(MNV3_WEIGHTS_URL, cache / "weights_mobilenet_v3_large_224_1.0_float.h5", MNV3_WEIGHTS_SHA256)
        image = fetch(SANITY_IMAGE_URL, cache / "grace_hopper.jpg", SANITY_IMAGE_SHA256)
        labels = fetch(LABELS_URL, cache / "ImageNetLabels.txt", None).read_text(encoding="utf-8").splitlines()
        lock["tensorflow"] = tf.__version__
        for prec, path in export_mobilenetv3(a.out, weights, a.calibration_dir).items():
            label, score = top1(path, image, labels)
            if label != "military uniform":
                raise SystemExit(f"sanity check failed for {path.name}: top-1 {label!r} ({score:.3f})")
            lock["files"][f"mobilenetv3_large_imagenet/{prec}"] = {
                "file": path.name, "sha256": sha256(path), "size": path.stat().st_size,
                "source": f"Keras MobileNetV3Large + {MNV3_WEIGHTS_URL} (sha256 {MNV3_WEIGHTS_SHA256})",
                "sanity_top1": [label, round(score, 4)],
                **io_details(path),
            }
            if prec == "int8":
                check_raw_u8_input(path.name, lock["files"][f"mobilenetv3_large_imagenet/{prec}"])
    (a.out / "export-lock.json").write_text(json.dumps(lock, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(lock, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
