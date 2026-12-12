"""Copy the Phase 2 model files and COCO evaluation images into the Flutter app (ADR-0019).

Sources (all git-ignored, produced on the author's PC):
* ``models/phase2/<file>`` from ``export_phase2_models.py`` (files listed in ``models/manifest-phase2.yaml``);
* ``assets/inputs-phase2/vision/input_00.jpg`` .. ``input_49.jpg`` from ``fetch_coco_inputs.py``.

Destinations: ``apps/flutter_bench/assets/models-phase2/`` and ``apps/flutter_bench/assets/inputs-phase2/vision/``.

Every file is hashed. A model whose manifest hash is set must match it; a model whose hash is still ``null``
is compared with ``models/phase2/export-lock.json`` when present and its hash is printed, to be copied into the
manifest (then ``python -m benchkit export-protocol``; the app refuses campaign runs while a hash is null).
Images are checked against ``models/inputs-phase2.yaml`` when it exists. Exit code 1 on any missing file or
mismatch, so a stale or partial copy never reaches an APK.

Usage (repo root):  python models/scripts/stage_phase2_assets.py
"""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import sys
from pathlib import Path

import yaml

N_EVAL = 50


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def lock_hashes(lock_path: Path) -> dict[str, str]:
    """file name → SHA-256 from export-lock.json (any list/dict layout that names files and hashes)."""
    if not lock_path.exists():
        return {}
    found: dict[str, str] = {}

    def walk(node: object) -> None:
        if isinstance(node, dict):
            name, digest = node.get("file"), node.get("sha256")
            if isinstance(name, str) and isinstance(digest, str):
                found[Path(name).name] = digest
            for v in node.values():
                walk(v)
        elif isinstance(node, list):
            for v in node:
                walk(v)

    walk(json.loads(lock_path.read_text(encoding="utf-8")))
    return found


def stage_models(manifest: Path, src: Path, dest: Path, lock: dict[str, str]) -> list[str]:
    """Copy and check every model variant. Returns error messages (empty = all fine)."""
    errors: list[str] = []
    doc = yaml.safe_load(manifest.read_text(encoding="utf-8")) or {}
    dest.mkdir(parents=True, exist_ok=True)
    for m in doc.get("models") or []:
        for prec, v in (m.get("variants") or {}).items():
            if v.get("status") == "deferred":  # ADR-0022: on record, not bundled
                print(f"  {m['id']} {prec}: deferred (ADR-0022), not staged")
                continue
            name, expected = v["file"], v.get("sha256")
            f = src / name
            if not f.exists():
                errors.append(f"missing {f} (run export_phase2_models.py)")
                continue
            actual = sha256(f)
            if expected and actual != expected:
                errors.append(f"{name}: SHA-256 {actual} != manifest {expected}")
                continue
            if not expected:
                in_lock = lock.get(name)
                if in_lock and in_lock != actual:
                    errors.append(f"{name}: SHA-256 {actual} != export-lock {in_lock}")
                    continue
                print(f"  {m['id']} {prec}: sha256 {actual} NOT IN MANIFEST yet -> copy into "
                      f"models/manifest-phase2.yaml, then `python -m benchkit export-protocol`")
            shutil.copy2(f, dest / name)
            print(f"  {name} ({f.stat().st_size:,} B) ok")
    return errors


def stage_inputs(inputs_manifest: Path, src: Path, dest: Path, n: int = N_EVAL) -> list[str]:
    errors: list[str] = []
    expected: dict[str, str] = {}
    if inputs_manifest.exists():
        doc = yaml.safe_load(inputs_manifest.read_text(encoding="utf-8")) or {}
        expected = {e["asset"]: e["sha256"] for e in doc.get("images") or [] if e.get("split") == "eval"}
    else:
        errors.append(f"missing {inputs_manifest} (run fetch_coco_inputs.py)")
    dest.mkdir(parents=True, exist_ok=True)
    for i in range(n):
        name = f"input_{i:02d}.jpg"
        f = src / name
        if not f.exists():
            errors.append(f"missing {f}")
            continue
        if expected and expected.get(name) != sha256(f):
            errors.append(f"{name}: SHA-256 differs from {inputs_manifest.name}")
            continue
        shutil.copy2(f, dest / name)
    if not errors:
        print(f"  {n} COCO evaluation images ok")
    return errors


def main(argv: list[str] | None = None) -> int:
    root = Path(__file__).resolve().parents[2]
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--models-src", type=Path, default=root / "models" / "phase2")
    ap.add_argument("--inputs-src", type=Path, default=root / "assets" / "inputs-phase2" / "vision")
    ap.add_argument("--app-assets", type=Path, default=root / "apps" / "flutter_bench" / "assets")
    ap.add_argument("--manifest", type=Path, default=root / "models" / "manifest-phase2.yaml")
    ap.add_argument("--inputs-manifest", type=Path, default=root / "models" / "inputs-phase2.yaml")
    a = ap.parse_args(argv)

    print("models:")
    errors = stage_models(a.manifest, a.models_src, a.app_assets / "models-phase2",
                          lock_hashes(a.models_src / "export-lock.json"))
    print("inputs:")
    errors += stage_inputs(a.inputs_manifest, a.inputs_src, a.app_assets / "inputs-phase2" / "vision")
    for e in errors:
        print(f"ERROR {e}", file=sys.stderr)
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
