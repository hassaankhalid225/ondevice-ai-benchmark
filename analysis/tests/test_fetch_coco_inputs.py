"""Selection rule of models/scripts/fetch_coco_inputs.py (ADR-0019) on a synthetic annotation dict.

synthetic: true (in-memory annotations and generated images; nothing here is COCO data).
"""

from __future__ import annotations

import importlib.util
import io
from pathlib import Path

import pytest

PIL = pytest.importorskip("PIL")
from PIL import Image

_SPEC = importlib.util.spec_from_file_location(
    "fetch_coco_inputs", Path(__file__).resolve().parents[2] / "models" / "scripts" / "fetch_coco_inputs.py")
fci = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(fci)


def _jpeg(mode: str = "RGB", orientation: int | None = None) -> bytes:
    im = Image.new(mode, (8, 8), 128 if mode == "L" else (10, 20, 30))
    buf = io.BytesIO()
    exif = Image.Exif()
    if orientation is not None:
        exif[0x0112] = orientation
    im.save(buf, "JPEG", exif=exif.tobytes())
    return buf.getvalue()


def _ann() -> dict:
    imgs = [{"id": i, "license": lic, "file_name": f"{i:012d}.jpg", "coco_url": f"http://x/{i}.jpg",
             "flickr_url": None, "width": 8, "height": 8}
            for i, lic in [(30, 4), (10, 1), (20, 5), (40, 7), (50, 8), (60, 4), (70, 6)]]
    anns = [{"image_id": 30, "iscrowd": 0}, {"image_id": 20, "iscrowd": 1},   # 20: crowd only
            {"image_id": 10, "iscrowd": 0}, {"image_id": 40, "iscrowd": 0}, {"image_id": 40, "iscrowd": 0},
            {"image_id": 50, "iscrowd": 0}, {"image_id": 60, "iscrowd": 0}, {"image_id": 70, "iscrowd": 0}]
    return {"info": {"description": "synthetic: true"}, "images": imgs, "annotations": anns,
            "licenses": [{"id": k, "name": f"lic{k}", "url": None} for k in range(1, 9)]}


def test_candidates_order_licence_and_noncrowd():
    c = fci.candidates(_ann())
    assert [i["id"] for i in c] == [30, 40, 50, 60]   # ascending; 10 (licence 1), 20 (crowd only), 70 (licence 6) out
    assert [i["n_objects"] for i in c] == [1, 2, 1, 1]


def test_usable_jpeg_rejects_gray_and_rotated():
    assert fci.usable_jpeg(_jpeg())[0]
    assert fci.usable_jpeg(_jpeg(orientation=1))[0]
    assert fci.usable_jpeg(_jpeg("L")) == (False, "mode L")
    assert fci.usable_jpeg(_jpeg(orientation=6)) == (False, "EXIF orientation 6")
    assert not fci.usable_jpeg(b"not a jpeg")[0]


def test_select_skips_unusable_and_splits_eval_then_calibration():
    files = {30: _jpeg(), 40: _jpeg("L"), 50: _jpeg(), 60: _jpeg()}
    kept, skipped = fci.select(fci.candidates(_ann()), lambda img: files[img["id"]], n_eval=2, n_cal=1)
    assert [img["id"] for img, _ in kept] == [30, 50, 60]
    assert [(img["id"], why) for img, why in skipped] == [(40, "mode L")]
    rows = fci.manifest_entries(kept, {k: {"name": f"lic{k}", "url": None} for k in range(1, 9)}, n_eval=2)
    assert [(r["split"], r["asset"], r["coco_id"]) for r in rows] == [
        ("eval", "input_00.jpg", 30), ("eval", "input_01.jpg", 50), ("calibration", "cal_000.jpg", 60)]
    assert rows[0]["sha256"] == fci.sha256_bytes(files[30]) and rows[0]["license"]["id"] == 4


def test_select_refuses_too_few():
    with pytest.raises(SystemExit):
        fci.select(fci.candidates(_ann()), lambda img: _jpeg(), n_eval=4, n_cal=1)
