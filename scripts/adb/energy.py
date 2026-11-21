"""Battery fuel-gauge helpers for Phase 2 energy runs (ADR-0014).

Subcommands
  probe   Characterise the fuel gauge: which power_supply exposes current_now / voltage_now /
          charge_counter, whether values are non-zero and change, effective update interval,
          resolution and sign. Samples ON the device (shell loop) to avoid adb latency.
          Over USB the phone is charging, so the probe characterises the counter, not discharge.
  start   Start an on-device background sampler (survives USB disconnect) writing CSV to /sdcard.
  stop    Stop it.
  pull    Pull the CSV (independent cross-check of the app's own energy records).

Usage
  python scripts/adb/energy.py probe [-s SERIAL] [--seconds 120] [--interval 0.1] [--out file.json]
  python scripts/adb/energy.py start [-s SERIAL] [--interval 1]
  python scripts/adb/energy.py stop  [-s SERIAL]
  python scripts/adb/energy.py pull  [-s SERIAL] --out data/raw/phase2/<campaign>/<device_id>/energy_sidecar/<name>.csv
"""

from __future__ import annotations

import argparse
import itertools
import json
import statistics
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "analysis"))
from benchkit.runner import find_adb  # same adb lookup as `benchkit run`

REMOTE_CSV = "/sdcard/bench_energy_sidecar.csv"
REMOTE_PID = "/sdcard/bench_energy_sidecar.pid"
FIELDS = ("current_now", "voltage_now", "charge_counter")


def adb(serial: str | None, *args: str, timeout: int = 60) -> str:
    cmd = [find_adb(), *(["-s", serial] if serial else []), *args]
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, check=False).stdout
    except (OSError, subprocess.SubprocessError, FileNotFoundError) as e:
        sys.exit(f"adb failed: {e}")


def find_supply(serial: str | None) -> str | None:
    for name in adb(serial, "shell", "ls", "/sys/class/power_supply").split():
        base = f"/sys/class/power_supply/{name}"
        if adb(serial, "shell", "cat", f"{base}/current_now").strip().lstrip("-").isdigit():
            return base
    return None


def _loop_script(base: str, n: int | None, interval: float) -> str:
    reads = " ".join(f"$(cat {base}/{f} 2>/dev/null || echo NA)" for f in FIELDS)
    head = f"i=0; while [ $i -lt {n} ]; do i=$((i+1)); " if n else "while true; do "
    return f"{head}echo \"$(cat /proc/uptime | cut -d' ' -f1) {reads}\"; sleep {interval}; done"


def _parse(text: str) -> list[tuple[float, list[float | None]]]:
    rows = []
    for ln in text.splitlines():
        parts = ln.split()
        if len(parts) != 1 + len(FIELDS):
            continue
        try:
            t = float(parts[0])
        except ValueError:
            continue
        vals = [float(p) if p.lstrip("-").isdigit() else None for p in parts[1:]]
        rows.append((t, vals))
    return rows


def cmd_probe(a: argparse.Namespace) -> int:
    base = find_supply(a.serial)
    if base is None:
        print("No power_supply with a readable current_now (sysfs). Energy must use the app's BatteryManager path.")
        return 1
    n = int(a.seconds / a.interval)
    rows = _parse(adb(a.serial, "shell", _loop_script(base, n, a.interval), timeout=int(a.seconds * 3) + 30))
    report: dict = {"power_supply": base, "samples": len(rows), "requested_interval_s": a.interval,
                    "charging_during_probe": "status: 2" in adb(a.serial, "shell", "dumpsys", "battery")
                    or "AC powered: true" in adb(a.serial, "shell", "dumpsys", "battery")}
    for k, field in enumerate(FIELDS):
        series = [(t, v[k]) for t, v in rows if v[k] is not None]
        if not series:
            report[field] = {"available": False}
            continue
        vals = [v for _, v in series]
        changes = [series[i][0] for i in range(1, len(series)) if series[i][1] != series[i - 1][1]]
        gaps = [b - c for c, b in itertools.pairwise(changes)]
        diffs = sorted({abs(b - c) for c, b in itertools.pairwise(vals) if b != c})
        report[field] = {
            "available": any(v != 0 for v in vals),
            "changes": len(changes),
            "update_interval_s_median": round(statistics.median(gaps), 3) if gaps else None,
            "resolution_min_step": diffs[0] if diffs else None,
            "min": min(vals), "max": max(vals),
            "sign_while_probing": "negative" if statistics.median(vals) < 0 else "positive",
        }
    print(json.dumps(report, indent=1))
    if a.out:
        Path(a.out).parent.mkdir(parents=True, exist_ok=True)
        Path(a.out).write_text(json.dumps(report, indent=1) + "\n", encoding="utf-8")
    return 0


def cmd_start(a: argparse.Namespace) -> int:
    base = find_supply(a.serial)
    if base is None:
        sys.exit("No readable current_now in sysfs; use the app's energy records only.")
    script = f"echo uptime_s {' '.join(FIELDS)} > {REMOTE_CSV}; ({_loop_script(base, None, a.interval)}) >> {REMOTE_CSV}"
    adb(a.serial, "shell", f"nohup sh -c '{script}' > /dev/null 2>&1 & echo $! > {REMOTE_PID}")
    print(f"Sampler started ({base}, every {a.interval}s) → {REMOTE_CSV}. USB may now be disconnected.")
    return 0


def cmd_stop(a: argparse.Namespace) -> int:
    adb(a.serial, "shell", f"kill $(cat {REMOTE_PID}) 2>/dev/null; rm -f {REMOTE_PID}")
    print("Sampler stopped.")
    return 0


def cmd_pull(a: argparse.Namespace) -> int:
    out = Path(a.out)
    if out.exists():
        sys.exit(f"{out} exists: data/raw is append-only, choose a new name.")
    out.parent.mkdir(parents=True, exist_ok=True)
    adb(a.serial, "pull", REMOTE_CSV, str(out))
    print(f"Pulled → {out}")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name, fn in (("probe", cmd_probe), ("start", cmd_start), ("stop", cmd_stop), ("pull", cmd_pull)):
        p = sub.add_parser(name)
        p.add_argument("-s", "--serial")
        p.set_defaults(func=fn)
        if name == "probe":
            p.add_argument("--seconds", type=float, default=120)
            p.add_argument("--interval", type=float, default=0.1)
            p.add_argument("--out")
        if name == "start":
            p.add_argument("--interval", type=float, default=1.0)
        if name == "pull":
            p.add_argument("--out", required=True)
    a = ap.parse_args()
    return a.func(a)


if __name__ == "__main__":
    raise SystemExit(main())
