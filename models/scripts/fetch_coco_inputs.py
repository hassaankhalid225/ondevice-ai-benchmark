"""Phase 2 vision inputs (ADR-0016, ADR-0019): real COCO val2017 images chosen by a fixed rule.

Selection rule (protocol-adaptive.yaml ``inputs.vision.selection_rule``), applied to ``instances_val2017.json``:
  1. Images in ascending ``id`` order.
  2. Licence id in {4, 5, 7, 8} (CC BY 2.0, CC BY-SA 2.0, no known copyright restrictions, US Government work):
     licences that allow redistribution, so the inputs can ship inside the benchmark APK with attribution.
  3. At least one annotation with ``iscrowd == 0`` (the detector has a real object to find).
  4. The JPEG decodes to 3-channel RGB and has no EXIF orientation other than 1. Grayscale/CMYK files and rotated
     files are decoded differently by the Dart ``image`` package and Android ``BitmapFactory`` (parity, rule 4).
The first 50 qualifying images are the evaluation inputs (``input_00.jpg`` .. ``input_49.jpg``, in that order); the
next 100 are the int8 calibration set (``cal_000.jpg`` ..), so calibration and evaluation never share an image.

The files are the original COCO bytes, renamed, not re-encoded (decode and resize stay inside the timed pipeline,
as in a real app). They are git-ignored; ``models/inputs-phase2.yaml`` (committed) records per image the COCO id,
URLs, licence, size and SHA-256, so anyone can fetch and verify the same bytes.

Usage (from the repo root; needs network access to images.cocodataset.org):
    python models/scripts/fetch_coco_inputs.py                      # first time: select, download, write the yaml
    python models/scripts/fetch_coco_inputs.py --verify             # later: re-download/check against the yaml
``--annotations`` takes ``instances_val2017.json`` or ``annotations_trainval2017.zip``; without it the zip is
downloaded (about 241 MB) into ``models/cache/``.
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import urllib.request
import zipfile
from collections.abc import Callable, Iterable
from datetime import date
from pathlib import Path

ANNOTATIONS_ZIP_URL = "http://images.cocodataset.org/annotations/annotations_trainval2017.zip"
ANNOTATIONS_MEMBER = "annotations/instances_val2017.json"
ALLOWED_LICENSES = frozenset({4, 5, 7, 8})
N_EVAL, N_CAL = 50, 100
RULE = ("COCO val2017 images in ascending id order with licence id in {4,5,7,8}, >= 1 annotation with iscrowd=0, "
        "a 3-channel RGB JPEG and no EXIF orientation other than 1; the first 50 are the evaluation inputs, "
        "the next 100 the int8 calibration set (ADR-0019)")


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def candidates(ann: dict, allowed_licenses: Iterable[int] = ALLOWED_LICENSES) -> list[dict]:
    """Images passing rules 1-3 (annotation-only), ascending id. Pure: no I/O."""
    allowed = set(allowed_licenses)
    objects: dict[int, int] = {}
    for a in ann.get("annotations", []):
        if not a.get("iscrowd", 0):
            objects[a["image_id"]] = objects.get(a["image_id"], 0) + 1
    out = []
    for img in sorted(ann.get("images", []), key=lambda i: i["id"]):
        if img.get("license") in allowed and objects.get(img["id"], 0) > 0:
            out.append({**img, "n_objects": objects[img["id"]]})
    return out


def usable_jpeg(data: bytes) -> tuple[bool, str]:
    """Rule 4: (ok, reason). 3-channel RGB JPEG without a rotating EXIF orientation."""
    from PIL import Image

    try:
        with Image.open(io.BytesIO(data)) as im:
            if im.format != "JPEG":
                return False, f"format {im.format}"
            if im.mode != "RGB":
                return False, f"mode {im.mode}"
            orientation = im.getexif().get(0x0112, 1)
            if orientation != 1:
                return False, f"EXIF orientation {orientation}"
    except Exception as exc:  # noqa: BLE001 (any undecodable file is skipped and logged)
        return False, f"undecodable: {exc}"
    return True, "ok"


def select(cands: Iterable[dict], fetch: Callable[[dict], bytes], n_eval: int = N_EVAL, n_cal: int = N_CAL
           ) -> tuple[list[tuple[dict, bytes]], list[tuple[dict, str]]]:
    """Walk the candidates in order, keep the first ``n_eval + n_cal`` usable ones. Returns (kept, skipped)."""
    kept: list[tuple[dict, bytes]] = []
    skipped: list[tuple[dict, str]] = []
    for img in cands:
        if len(kept) == n_eval + n_cal:
            break
        data = fetch(img)
        ok, why = usable_jpeg(data)
        if ok:
            kept.append((img, data))
        else:
            skipped.append((img, why))
    if len(kept) < n_eval + n_cal:
        raise SystemExit(f"only {len(kept)} usable images, need {n_eval + n_cal}")
    return kept, skipped


def asset_name(split: str, index: int) -> str:
    return f"input_{index:02d}.jpg" if split == "eval" else f"cal_{index:03d}.jpg"


def manifest_entries(kept: list[tuple[dict, bytes]], licenses: dict[int, dict], n_eval: int = N_EVAL) -> list[dict]:
    rows = []
    for k, (img, data) in enumerate(kept):
        split, idx = ("eval", k) if k < n_eval else ("calibration", k - n_eval)
        lic = licenses.get(img["license"], {})
        rows.append({
            "split": split, "index": idx, "asset": asset_name(split, idx), "coco_id": img["id"],
            "file_name": img["file_name"], "coco_url": img["coco_url"], "flickr_url": img.get("flickr_url"),
            "width": img["width"], "height": img["height"], "n_objects": img["n_objects"],
            "license": {"id": img["license"], "name": lic.get("name"), "url": lic.get("url")},
            "bytes": len(data), "sha256": sha256_bytes(data),
        })
    return rows


def _http_get(url: str) -> bytes:
    last: Exception | None = None
    for u in (url, url.replace("http://", "https://", 1)):
        try:
            with urllib.request.urlopen(u, timeout=60) as r:
                return r.read()
        except Exception as exc:  # noqa: BLE001
            last = exc
    raise RuntimeError(f"download failed: {url}: {last}")


def load_annotations(path: Path | None, cache: Path) -> tuple[dict, str]:
    """(annotation dict, SHA-256 of the instances_val2017.json bytes)."""
    if path is None:
        cache.mkdir(parents=True, exist_ok=True)
        path = cache / "annotations_trainval2017.zip"
        if not path.exists():
            print(f"downloading {ANNOTATIONS_ZIP_URL} (about 241 MB) ...")
            urllib.request.urlretrieve(ANNOTATIONS_ZIP_URL, path)
    if path.suffix == ".zip":
        with zipfile.ZipFile(path) as z:
            raw = z.read(ANNOTATIONS_MEMBER)
    else:
        raw = path.read_bytes()
    return json.loads(raw), sha256_bytes(raw)


def _yaml_dump(doc: dict) -> str:
    import yaml

    return yaml.safe_dump(doc, sort_keys=False, allow_unicode=True, width=120)


def main(argv: list[str] | None = None) -> int:
    root = Path(__file__).resolve().parents[2]
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--annotations", type=Path, default=None, help="instances_val2017.json or the 2017 annotations zip")
    ap.add_argument("--out", type=Path, default=root / "assets" / "inputs-phase2")
    ap.add_argument("--manifest", type=Path, default=root / "models" / "inputs-phase2.yaml")
    ap.add_argument("--verify", action="store_true", help="fetch the images listed in the manifest and check SHA-256")
    a = ap.parse_args(argv)
    eval_dir, cal_dir = a.out / "vision", a.out / "calibration"
    eval_dir.mkdir(parents=True, exist_ok=True)
    cal_dir.mkdir(parents=True, exist_ok=True)

    if a.verify:
        import yaml

        doc = yaml.safe_load(a.manifest.read_text(encoding="utf-8"))
        bad = 0
        for e in doc["images"]:
            dest = (eval_dir if e["split"] == "eval" else cal_dir) / e["asset"]
            data = dest.read_bytes() if dest.exists() else _http_get(e["coco_url"])
            if sha256_bytes(data) != e["sha256"]:
                print(f"MISMATCH {e['asset']} (coco id {e['coco_id']})")
                bad += 1
                continue
            dest.write_bytes(data)
        print(f"{len(doc['images']) - bad}/{len(doc['images'])} images verified in {a.out}")
        return 1 if bad else 0

    ann, ann_sha = load_annotations(a.annotations, root / "models" / "cache")
    licenses = {lic["id"]: lic for lic in ann.get("licenses", [])}
    kept, skipped = select(candidates(ann), lambda img: _http_get(img["coco_url"]))
    rows = manifest_entries(kept, licenses)
    for row, (_, data) in zip(rows, kept):
        ((eval_dir if row["split"] == "eval" else cal_dir) / row["asset"]).write_bytes(data)
    doc = {
        "generated_by": "models/scripts/fetch_coco_inputs.py",
        "generated_on": date.today().isoformat(),
        "source": {"dataset": "COCO 2017 val", "annotations": ANNOTATIONS_MEMBER,
                   "annotations_sha256": ann_sha, "annotations_licence": "CC BY 4.0 (COCO Consortium)",
                   "images_note": "COCO does not own the image copyright; each image keeps its own Flickr licence below"},
        "selection_rule": RULE,
        "counts": {"eval": N_EVAL, "calibration": N_CAL},
        "skipped_by_rule_4": [{"coco_id": img["id"], "reason": why} for img, why in skipped],
        "images": rows,
    }
    a.manifest.write_text("# Phase 2 inputs (ADR-0019). Generated; do not edit by hand.\n" + _yaml_dump(doc),
                          encoding="utf-8")
    print(f"{len(rows)} images ({N_EVAL} eval + {N_CAL} calibration) -> {a.out}; manifest {a.manifest}; "
          f"{len(skipped)} skipped by rule 4")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
