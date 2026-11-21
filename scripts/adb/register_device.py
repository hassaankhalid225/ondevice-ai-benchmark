"""Register an Android device for Phase 2 (docs/04-device-matrix.md, benchmark-spec/devices.yaml).

Reads hardware/OS facts over adb and prints:
  * the device_id exactly as the apps write it into records (Build.MANUFACTURER + Build.MODEL slug,
    same normalisation as MainActivity.getDeviceId), so registry and records cannot diverge;
  * a Markdown row for docs/04-device-matrix.md (tier left as TODO: the author decides it);
  * a YAML snippet for benchmark-spec/devices.yaml.
Facts are also saved as JSON (--out) for the EXP log. Nothing is invented: unreadable values stay null.

Usage:  python scripts/adb/register_device.py [-s SERIAL] [--out experiments/devices/<id>.json]
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "analysis"))
from benchkit.runner import find_adb  # same adb lookup as `benchkit run`


def adb(serial: str | None, *args: str) -> str:
    cmd = [find_adb(), *(["-s", serial] if serial else []), "shell", *args]
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=30, check=False).stdout.strip()
    except (OSError, subprocess.SubprocessError, FileNotFoundError) as e:
        sys.exit(f"adb failed: {e}")


def slug(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")


def app_device_id(manufacturer: str, model: str) -> str:
    """Mirror of MainActivity.getDeviceId (Flutter and native apps)."""
    mfr, mdl = slug(manufacturer), slug(model)
    if mdl.startswith(mfr):
        mdl = mdl.removeprefix(mfr).strip("-")
    return f"dev-{mfr}-{mdl}"


def collect(serial: str | None) -> dict:
    def prop(k: str) -> str | None:
        return adb(serial, "getprop", k) or None

    mem = adb(serial, "cat", "/proc/meminfo").splitlines()
    mem_kb = next((int(re.findall(r"\d+", ln)[0]) for ln in mem if ln.startswith("MemTotal")), None)
    gles = next((ln.strip() for ln in adb(serial, "dumpsys", "SurfaceFlinger").splitlines() if "GLES:" in ln), None)
    supplies = adb(serial, "ls", "/sys/class/power_supply").split()
    facts = {
        "manufacturer": prop("ro.product.manufacturer"),
        "model": prop("ro.product.model"),
        "device": prop("ro.product.device"),
        "soc_manufacturer": prop("ro.soc.manufacturer"),
        "soc_model": prop("ro.soc.model"),
        "board_platform": prop("ro.board.platform"),
        "hardware": prop("ro.hardware"),
        "android_release": prop("ro.build.version.release"),
        "sdk": prop("ro.build.version.sdk"),
        "build_fingerprint": prop("ro.build.fingerprint"),
        "abis": prop("ro.product.cpu.abilist"),
        "ram_total_gb": round(mem_kb / 1024 / 1024, 2) if mem_kb else None,
        "gpu": gles,
        "cpu_cores": adb(serial, "nproc") or None,
        "power_supplies": supplies,
        "go_edition": prop("ro.config.low_ram") == "true",
    }
    if facts["manufacturer"] and facts["model"]:
        facts["device_id"] = app_device_id(facts["manufacturer"], facts["model"])
    return facts


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("-s", "--serial")
    ap.add_argument("--out", help="save facts JSON here (e.g. experiments/devices/<device_id>.json)")
    a = ap.parse_args()
    f = collect(a.serial)
    did = f.get("device_id", "dev-UNKNOWN")
    soc = f["soc_model"] or f["board_platform"] or f["hardware"]
    print(json.dumps(f, indent=1))
    print("\n# docs/04-device-matrix.md row (fill Tier; check SoC marketing name manually):")
    print(f"| `{did}` | TODO | {f['manufacturer']} {f['model']} | {soc} | {f['ram_total_gb']} GB | "
          f"Android {f['android_release']} (API {f['sdk']}) | TODO owner | ready |")
    print("\n# benchmark-spec/devices.yaml entry (tier: entry|mid|high; linked_runtime from the fingerprint):")
    print(f"  {did}:\n    registry_id: {did}\n    tier: TODO\n"
          f"    linked_runtime: {{ flutter: TODO, android_native: TODO, source: \"Phase 2 fingerprint\" }}")
    if a.out:
        Path(a.out).parent.mkdir(parents=True, exist_ok=True)
        Path(a.out).write_text(json.dumps(f, indent=1) + "\n", encoding="utf-8")
        print(f"\nSaved {a.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
