"""Phase 2 model catalog for the Flutter adaptive app (ADR-0019).

``models/manifest-phase2.yaml`` (committed) → ``apps/flutter_bench/assets/adaptive/models.json``: per model the
task, input size and, per precision, the asset path, the pinned SHA-256, the input encoding and the input
quantization. The app verifies the SHA-256 and the quantization at load and refuses campaign runs while either
is unpinned (``null``).

Only the manifest is a source of pinned values. ``export-lock.json`` (written by ``export_phase2_models.py``) is
read to *check* it: a lock hash that differs from a pinned manifest hash is an error, and lock values for
unpinned fields are printed so the author can copy them into the manifest (a reviewed, committed change).

``sync_assets`` copies the git-ignored model files and COCO inputs into the app's asset folders, checking every
SHA-256 that is pinned.
"""

from __future__ import annotations

import hashlib
import shutil
from pathlib import Path
from typing import Any

import yaml

REPO = Path(__file__).resolve().parents[2]
MANIFEST = REPO / "models" / "manifest-phase2.yaml"
INPUTS_MANIFEST = REPO / "models" / "inputs-phase2.yaml"
APP = REPO / "apps" / "flutter_bench"
APP_MODELS_JSON = APP / "assets" / "adaptive" / "models.json"
APP_MODEL_DIR = "assets/phase2/models"
APP_INPUT_DIR = "assets/phase2/inputs"

# manifest task → task id the app's runner switches on
APP_TASK = {"image_classification": "classification", "object_detection": "detection"}
ENCODINGS = {"unit_f32", "centered_i8", "raw_f32", "raw_u8"}


def load_manifest(path: Path = MANIFEST) -> dict:
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def _input_size(model: dict) -> int:
    shape = model["input"]["shape"]
    if len(shape) != 4 or shape[1] != shape[2] or shape[3] != 3:
        raise ValueError(f"{model['id']}: expected an NHWC square RGB input, got {shape}")
    return int(shape[1])


def build_models_json(manifest: dict, lock: dict | None = None) -> tuple[dict, list[str]]:
    """App catalog from the manifest. Returns (catalog, notes); notes list unpinned fields and lock values."""
    notes: list[str] = []
    files = (lock or {}).get("files", {})
    models = []
    for m in manifest["models"]:
        if m["task"] not in APP_TASK:
            raise ValueError(f"{m['id']}: task {m['task']!r} has no app task")
        variants: dict[str, Any] = {}
        for prec, v in m["variants"].items():
            enc = v.get("input_encoding")
            if enc not in ENCODINGS:
                raise ValueError(f"{m['id']}/{prec}: input_encoding {enc!r} not one of {sorted(ENCODINGS)}")
            quant = v.get("input_quantization")
            if enc == "raw_u8" and quant is None:
                notes.append(f"{m['id']}/{prec}: input_quantization unpinned (campaign runs refused)")
            if enc != "raw_u8" and quant is not None:
                raise ValueError(f"{m['id']}/{prec}: input_quantization given for a float input ({enc})")
            sha = v.get("sha256")
            locked = files.get(f"{m['id']}/{prec}")
            if locked is not None:
                if sha is not None and locked["sha256"] != sha:
                    raise ValueError(f"{m['id']}/{prec}: export-lock SHA-256 {locked['sha256']} != manifest {sha}")
                lq = locked.get("input_quantization")
                if quant is not None and lq is not None and (
                        abs(lq["scale"] - quant["scale"]) > 1e-12 or lq["zero_point"] != quant["zero_point"]):
                    raise ValueError(f"{m['id']}/{prec}: export-lock input quantization {lq} != manifest {quant}")
                if sha is None:
                    notes.append(f"{m['id']}/{prec}: export-lock sha256 {locked['sha256']} (copy into the manifest)")
                if quant is None and lq is not None:
                    notes.append(f"{m['id']}/{prec}: export-lock input_quantization {lq} (copy into the manifest)")
            if sha is None:
                notes.append(f"{m['id']}/{prec}: sha256 unpinned (campaign runs refused)")
            variants[prec] = {
                "asset": f"{APP_MODEL_DIR}/{v['file']}",
                "sha256": sha,
                "input_encoding": enc,
                "input_quantization": quant,
            }
        models.append({"id": m["id"], "task": APP_TASK[m["task"]], "input_size": _input_size(m), "variants": variants})
    return {"source": "models/manifest-phase2.yaml", "models": models}, notes


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _copy_checked(src: Path, dest: Path, sha: str | None) -> None:
    if not src.exists():
        raise FileNotFoundError(src)
    if sha is not None and _sha256(src) != sha:
        raise ValueError(f"SHA-256 mismatch: {src}")
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(src, dest)


def sync_assets(manifest: dict, model_dir: Path, input_dir: Path, app: Path = APP,
                inputs_manifest: dict | None = None) -> list[str]:
    """Copy model files from ``model_dir`` and the 50 evaluation JPEGs from ``input_dir`` into the app.

    Every pinned SHA-256 (manifest, and ``models/inputs-phase2.yaml`` for inputs when given) is checked first.
    Returns the copied app-relative paths.
    """
    copied: list[str] = []
    for m in manifest["models"]:
        for v in m["variants"].values():
            rel = f"{APP_MODEL_DIR}/{v['file']}"
            _copy_checked(model_dir / v["file"], app / rel, v.get("sha256"))
            copied.append(rel)
    pinned = {r["asset"]: r["sha256"] for r in (inputs_manifest or {}).get("images", []) if r.get("split") == "eval"}
    for i in range(50):
        name = f"input_{i:02d}.jpg"
        if inputs_manifest is not None and name not in pinned:
            raise ValueError(f"{name} missing from models/inputs-phase2.yaml")
        rel = f"{APP_INPUT_DIR}/{name}"
        _copy_checked(input_dir / name, app / rel, pinned.get(name))
        copied.append(rel)
    return copied
