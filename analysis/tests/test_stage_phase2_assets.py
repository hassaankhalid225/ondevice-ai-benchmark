"""models/scripts/stage_phase2_assets.py: copies only verified Phase 2 model files and COCO inputs (ADR-0019).
Synthetic byte strings only; nothing here is a real model or image."""
from __future__ import annotations

import hashlib
import importlib.util
import json
from pathlib import Path

import yaml

_SPEC = importlib.util.spec_from_file_location(
    "stage_phase2_assets", Path(__file__).resolve().parents[2] / "models" / "scripts" / "stage_phase2_assets.py")
spa = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(spa)  # type: ignore[union-attr]


def _h(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def _manifest(tmp: Path, det_sha: str | None, cls_sha: str | None) -> Path:
    doc = {"models": [
        {"id": "efficientdet_lite0_coco", "variants": {"int8": {"file": "det.tflite", "sha256": det_sha}}},
        {"id": "mobilenetv3_large_imagenet", "variants": {"fp32": {"file": "cls.tflite", "sha256": cls_sha}}},
    ]}
    p = tmp / "manifest.yaml"
    p.write_text(yaml.safe_dump(doc), encoding="utf-8")
    return p


def test_models_checked_against_manifest_and_lock(tmp_path: Path) -> None:
    src, dest = tmp_path / "src", tmp_path / "dest"
    src.mkdir()
    (src / "det.tflite").write_bytes(b"det")
    (src / "cls.tflite").write_bytes(b"cls")
    lock = {"files": {"mobilenetv3_large_imagenet/fp32": {"file": "cls.tflite", "sha256": _h(b"cls")}}}
    (src / "export-lock.json").write_text(json.dumps(lock), encoding="utf-8")

    ok = spa.stage_models(_manifest(tmp_path, _h(b"det"), None), src, dest, spa.lock_hashes(src / "export-lock.json"))
    assert ok == []
    assert (dest / "det.tflite").read_bytes() == b"det" and (dest / "cls.tflite").exists()

    bad = spa.stage_models(_manifest(tmp_path, _h(b"other"), None), src, tmp_path / "d2", {})
    assert len(bad) == 1 and "det.tflite" in bad[0]
    assert not (tmp_path / "d2" / "det.tflite").exists()

    lock_bad = spa.stage_models(_manifest(tmp_path, None, None), src, tmp_path / "d3", {"cls.tflite": _h(b"x")})
    assert len(lock_bad) == 1 and "export-lock" in lock_bad[0]


def test_missing_model_is_an_error(tmp_path: Path) -> None:
    (tmp_path / "src").mkdir()
    errs = spa.stage_models(_manifest(tmp_path, None, None), tmp_path / "src", tmp_path / "dest", {})
    assert len(errs) == 2 and all("missing" in e for e in errs)


def test_inputs_checked_against_input_manifest(tmp_path: Path) -> None:
    src, dest = tmp_path / "src", tmp_path / "dest"
    src.mkdir()
    rows = []
    for i in range(3):
        data = f"img{i}".encode()
        (src / f"input_{i:02d}.jpg").write_bytes(data)
        rows.append({"split": "eval", "asset": f"input_{i:02d}.jpg", "sha256": _h(data)})
    rows.append({"split": "calibration", "asset": "cal_000.jpg", "sha256": "x"})
    man = tmp_path / "inputs.yaml"
    man.write_text(yaml.safe_dump({"images": rows}), encoding="utf-8")
    assert spa.stage_inputs(man, src, dest, n=3) == []
    assert sorted(p.name for p in dest.iterdir()) == ["input_00.jpg", "input_01.jpg", "input_02.jpg"]

    (src / "input_01.jpg").write_bytes(b"changed")
    errs = spa.stage_inputs(man, src, tmp_path / "d2", n=3)
    assert errs == ["input_01.jpg: SHA-256 differs from inputs.yaml"]
    assert spa.stage_inputs(tmp_path / "absent.yaml", src, tmp_path / "d3", n=3)[0].startswith("missing")
