"""benchkit.phase2_models: manifest → app models.json and asset sync (no model files: tiny stand-in bytes)."""

from __future__ import annotations

import copy
import hashlib
from pathlib import Path

import pytest

from benchkit import phase2_models as pm


def test_committed_manifest_builds() -> None:
    cat, notes = pm.build_models_json(pm.load_manifest())
    by_id = {m["id"]: m for m in cat["models"]}
    det = by_id["efficientdet_lite0_coco"]
    assert det["task"] == "detection" and det["input_size"] == 320
    assert det["variants"]["int8"]["input_quantization"] == {"scale": 0.0078125, "zero_point": 127}
    assert det["variants"]["int8"]["asset"] == "assets/phase2/models/efficientdet_lite0_coco_int8.tflite"
    cls = by_id["mobilenetv3_large_imagenet"]
    assert cls["task"] == "classification" and cls["input_size"] == 224
    assert cls["variants"]["fp32"]["input_encoding"] == "raw_f32"
    # unpinned values are reported, never invented
    assert any("sha256 unpinned" in n for n in notes)


def _tiny_manifest(sha: str | None) -> dict:
    return {"models": [{
        "id": "m", "task": "object_detection", "input": {"shape": [1, 8, 8, 3]},
        "variants": {"int8": {"file": "m_int8.tflite", "sha256": sha, "input_encoding": "raw_u8",
                              "input_quantization": {"scale": 1.0, "zero_point": 0}}}}]}


def test_lock_mismatch_is_an_error_and_lock_never_pins() -> None:
    with pytest.raises(ValueError, match="export-lock SHA-256"):
        pm.build_models_json(_tiny_manifest("aa"), {"files": {"m/int8": {"sha256": "bb"}}})
    cat, notes = pm.build_models_json(_tiny_manifest(None), {"files": {"m/int8": {"sha256": "bb"}}})
    assert cat["models"][0]["variants"]["int8"]["sha256"] is None
    assert any("copy into the manifest" in n for n in notes)


def test_bad_encoding_and_float_quantization_rejected() -> None:
    bad = _tiny_manifest(None)
    bad["models"][0]["variants"]["int8"]["input_encoding"] = "int4"
    with pytest.raises(ValueError, match="input_encoding"):
        pm.build_models_json(bad)
    flt = copy.deepcopy(_tiny_manifest(None))
    flt["models"][0]["variants"]["int8"]["input_encoding"] = "raw_f32"
    with pytest.raises(ValueError, match="float input"):
        pm.build_models_json(flt)


def test_sync_checks_hashes(tmp_path: Path) -> None:
    models, inputs, app = tmp_path / "models", tmp_path / "inputs", tmp_path / "app"
    models.mkdir()
    inputs.mkdir()
    (models / "m_int8.tflite").write_bytes(b"model")
    for i in range(50):
        (inputs / f"input_{i:02d}.jpg").write_bytes(bytes([i]))
    good = hashlib.sha256(b"model").hexdigest()
    copied = pm.sync_assets(_tiny_manifest(good), models, inputs, app=app)
    assert len(copied) == 51
    assert (app / "assets/phase2/models/m_int8.tflite").read_bytes() == b"model"
    assert (app / "assets/phase2/inputs/input_49.jpg").exists()
    with pytest.raises(ValueError, match="SHA-256 mismatch"):
        pm.sync_assets(_tiny_manifest("0" * 64), models, inputs, app=app)
    images = [{"split": "eval", "asset": f"input_{i:02d}.jpg", "sha256": hashlib.sha256(bytes([i])).hexdigest()}
              for i in range(50)]
    pm.sync_assets(_tiny_manifest(good), models, inputs, app=app, inputs_manifest={"images": images})
    images[3]["sha256"] = "0" * 64
    with pytest.raises(ValueError, match="SHA-256 mismatch"):
        pm.sync_assets(_tiny_manifest(good), models, inputs, app=app, inputs_manifest={"images": images})
