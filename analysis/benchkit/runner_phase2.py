"""Phase 2 (EXP-003) orchestration over ADB: install, launch, wait, pull, validate.

Runs the adaptive-mode Flutter app (``lib/main_adaptive.dart``) once per cell, following
``benchmark-spec/protocol-adaptive.yaml`` and ``experiments/EXP-003-adaptive.md``:

* ``run`` mode: every controller × scenario cell of one session, in a seeded shuffled order
  (``evaluation.order_seed_base + session``) with a cool-down between cells.
* ``calibration`` mode: every requested ``config_id`` × calibration cell.
* ``factorial`` mode (P2-RQ1, ADR-0018, ADR-0019): every ``config_id`` (``rq1.configs`` per model, or
  ``--config-ids``) × factor cell (``rq1.cells``), fixed configuration, no loop. Model × cell blocks in a seeded
  shuffled order (``rq1.order_seed_base + session``), configurations shuffled inside each block, and blocks with
  heat after all other blocks (thermal carry-over). Before every non-heat run the battery must be at or below
  ``rq1.start_gate.max_battery_temp_c``; heat runs skip the cool-down (their preheat sets the state).

Energy runs and the idle baseline are NOT orchestrated: they need the USB cable unplugged and no
wireless ADB (ADR-0014). Launch them by hand (EXP-003 §4), then use ``pull`` to collect the files.

Raw data are append-only (CLAUDE.md rule 2): a pulled file never overwrites a file already in
``data/raw``. Identical files are skipped; a different file with the same name is kept aside in
``.conflicts/`` and reported.

Dev runs (``--dev``) stamp ``protocol_version`` ``<version>-dev`` and go to ``data/raw/phase2/dev/``,
so they can never be pooled with the campaign (CLAUDE.md rule 6).
"""

from __future__ import annotations

import filecmp
import queue
import random
import shutil
import subprocess
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path

from . import PHASE2_RAW_DIR, REPO_ROOT
from .protocol import load_adaptive_protocol
from .runner import FLUTTER_ACT, FLUTTER_PKG, find_adb, preflight_check, run_adb
from .validate import LEGACY_SCENARIO_FACTORS, is_phase2_name, load_validator, scenario_factor_set, validate_file

ADAPTIVE_APK = REPO_ROOT / "apps" / "flutter_bench" / "build" / "app" / "outputs" / "flutter-apk" / "app-release-adaptive.apk"
DEVICE_RESULTS_DIR = f"/sdcard/Android/data/{FLUTTER_PKG}/files/results_phase2"
ORDER_LOG_DIR = REPO_ROOT / "experiments" / "logs"


@dataclass(frozen=True)
class Cell:
    """One app launch."""

    mode: str  # run | calibration | factorial
    model: str
    controller: str  # run: default|best_static|single_source|interaction_aware|oracle; calibration/factorial: fixed
    scenario: str  # factor cell (steady|drift|heat|load|drift+heat|...); calibration: calibration|heat|load
    config_id: str | None = None

    @property
    def label(self) -> str:
        what = self.config_id if self.mode in ("calibration", "factorial") else self.controller
        return f"{self.model}:{what}/{self.scenario}"


@dataclass
class PullReport:
    new: list[Path] = field(default_factory=list)
    identical: list[str] = field(default_factory=list)
    conflicts: list[Path] = field(default_factory=list)


def dest_dir(device_id: str, *, dev: bool, root: Path = PHASE2_RAW_DIR) -> Path:
    """Campaign files go to ``phase2/exp003/<device>``; dev files to ``phase2/dev/<device>``."""
    return root / ("dev" if dev else "exp003") / device_id


def evaluation_cells(models: list[str], controllers: list[str], scenarios: list[str], session: int,
                     seed_base: int) -> list[Cell]:
    """All controller × scenario cells for one session, shuffled with ``seed_base + session``.

    The protocol's extra clause "scenario blocks alternate first controller across sessions" is not
    implemented: its meaning is ambiguous next to a full shuffle (author to confirm, EXP-003).
    """
    cells = [Cell("run", m, c, s) for m in models for c in controllers for s in scenarios]
    random.Random(seed_base + session).shuffle(cells)
    return cells


def calibration_cells(models: list[str], config_ids: list[str], scenarios: list[str], session: int,
                      seed_base: int) -> list[Cell]:
    """config_id × calibration scenario cells (``steady`` is launched as scenario ``calibration``)."""
    cells = [Cell("calibration", m, "fixed", "calibration" if s == "steady" else s, cid)
             for m in models for cid in config_ids for s in scenarios]
    random.Random(seed_base + session).shuffle(cells)
    return cells


def is_heat(cell: Cell) -> bool:
    return "heat" in (scenario_factor_set(cell.scenario) or set())


def factorial_cells(models: list[str], config_ids: list[str] | dict[str, list[str]], cells: list[str],
                    session: int, seed_base: int, *, heat_last: bool = True) -> list[Cell]:
    """P2-RQ1 launches for one session (ADR-0019): model × cell blocks shuffled with ``seed_base + session``,
    configurations shuffled inside each block with the same generator, heat blocks last if ``heat_last``.

    ``config_ids`` is one list for every model or ``rq1.configs`` ({model_id: [config_id, ...]}).
    """
    bad = [c for c in cells if scenario_factor_set(c) is None or c in LEGACY_SCENARIO_FACTORS and c != "steady"]
    if bad:
        raise ValueError(f"not factor cells: {bad} (protocol-adaptive.yaml cells)")
    per_model = config_ids if isinstance(config_ids, dict) else {m: list(config_ids) for m in models}
    missing = [m for m in models if not per_model.get(m)]
    if missing:
        raise ValueError(f"no config_ids for {missing} (protocol rq1.configs or --config-ids)")
    rng = random.Random(seed_base + session)
    blocks = [(m, c) for m in models for c in cells]
    rng.shuffle(blocks)
    if heat_last:
        heat = [b for b in blocks if "heat" in scenario_factor_set(b[1])]
        blocks = [b for b in blocks if b not in heat] + heat
    out: list[Cell] = []
    for m, c in blocks:
        cids = list(per_model[m])
        rng.shuffle(cids)
        out += [Cell("factorial", m, "fixed", c, cid) for cid in cids]
    return out


def battery_temp_c(serial: str | None) -> float | None:
    """Battery temperature from ``dumpsys battery`` (tenths of a degree C), or None if unreadable."""
    try:
        out = run_adb(["shell", "dumpsys", "battery"], device_serial=serial, check=False).stdout or ""
    except Exception:  # noqa: BLE001 (gate is best effort; the app records battery_temp_c itself)
        return None
    for line in out.splitlines():
        key, _, val = line.strip().partition(":")
        if key.strip() == "temperature" and val.strip().lstrip("-").isdigit():
            return int(val.strip()) / 10
    return None


def wait_until_cool(serial: str | None, max_temp_c: float, *, poll_s: float = 30, max_wait_s: float = 1800,
                    read=battery_temp_c, sleep=time.sleep) -> tuple[float | None, float]:
    """Wait until the battery is at or below ``max_temp_c``; returns (last temperature, seconds waited)."""
    waited = 0.0
    t = read(serial)
    while t is not None and t > max_temp_c and waited < max_wait_s:
        print(f"[GATE] battery {t:.1f} C > {max_temp_c:.1f} C; waiting {poll_s:.0f} s")
        sleep(poll_s)
        waited += poll_s
        t = read(serial)
    if t is not None and t > max_temp_c:
        print(f"[WARN] battery still {t:.1f} C after {waited:.0f} s; starting anyway (note it in EXP-003)")
    return t, waited


def protocol_cells(proto: dict, which: str) -> list[str]:
    """Resolve ``required`` / ``all`` (required + optional) / an explicit list from the protocol's ``cells``."""
    cells = proto.get("cells", {})
    if which == "required":
        return list(cells.get("required", []))
    if which == "all":
        return list(cells.get("required", [])) + list(cells.get("optional", []))
    raise ValueError(f"unknown cell set {which!r}")


def launch_args(cell: Cell, session: int, *, dev: bool) -> list[str]:
    """``adb shell am start`` arguments for one cell (extras read by ``main_adaptive.dart``)."""
    args = ["shell", "am", "start", "-W", "-n", FLUTTER_ACT,
            "--es", "mode", cell.mode, "--es", "model", cell.model,
            "--es", "controller", cell.controller, "--es", "scenario", cell.scenario,
            "--ei", "session", str(session), "--ez", "autorun", "true"]
    if cell.config_id:
        args += ["--es", "config_id", cell.config_id]
    if dev:
        args += ["--ez", "dev", "true"]
    return args


def classify_log_line(line: str) -> str | None:
    """Map one ``BENCH`` logcat line to an end state (``done``/``error``) or None."""
    if "[DONE]" in line:
        return "done"
    if "[ERROR]" in line:
        return "error"
    return None


def wait_for_end(serial: str | None, *, idle_timeout_s: float = 900.0, poll_s: float = 5.0) -> str:
    """Stream ``BENCH`` logcat until the app logs [DONE]/[ERROR] (``done``/``error``), its process
    disappears (``exited``), or no line arrives for ``idle_timeout_s`` (``timeout``).

    The idle baseline in a run is long and silent, but it is never orchestrated (module docstring),
    so a long silence here means a hang.
    """
    cmd = [find_adb()] + (["-s", serial] if serial else []) + ["logcat", "-s", "BENCH:I"]
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True,
                            encoding="utf-8", errors="replace")
    lines: queue.Queue[str] = queue.Queue()

    def _reader() -> None:
        if proc.stdout is None:
            return
        try:
            for ln in proc.stdout:
                lines.put(ln)
        except (OSError, ValueError):
            return

    threading.Thread(target=_reader, daemon=True).start()
    last = time.time()
    try:
        while True:
            try:
                line = lines.get(timeout=poll_s)
            except queue.Empty:
                if not run_adb(["shell", "pidof", FLUTTER_PKG], device_serial=serial, check=False).stdout.strip():
                    return "exited"
                if time.time() - last > idle_timeout_s:
                    return "timeout"
                continue
            print("   ", line.rstrip())
            last = time.time()
            state = classify_log_line(line)
            if state:
                return state
    finally:
        proc.kill()


def place_pulled(staging: Path, dest: Path) -> PullReport:
    """Move Phase 2 JSONL files from ``staging`` into ``dest`` without ever overwriting raw data."""
    report = PullReport()
    dest.mkdir(parents=True, exist_ok=True)
    files = sorted(p for p in staging.rglob("*.jsonl") if is_phase2_name(p.name))
    for f in files:
        target = dest / f.name
        if not target.exists():
            shutil.move(str(f), target)
            report.new.append(target)
        elif filecmp.cmp(f, target, shallow=False):
            report.identical.append(f.name)
        else:
            conflict_dir = dest / ".conflicts"
            conflict_dir.mkdir(exist_ok=True)
            kept = conflict_dir / f"{f.name}.{int(time.time())}"
            shutil.move(str(f), kept)
            report.conflicts.append(kept)
    return report


def pull(device_id: str, serial: str | None, *, dev: bool) -> PullReport:
    """Pull ``results_phase2/`` from the device into the raw tree (append-only)."""
    dest = dest_dir(device_id, dev=dev)
    staging = dest.parent / f".staging_{device_id}"
    shutil.rmtree(staging, ignore_errors=True)
    staging.mkdir(parents=True)
    try:
        run_adb(["pull", f"{DEVICE_RESULTS_DIR}/.", str(staging.resolve())], device_serial=serial, check=False)
        report = place_pulled(staging, dest)
    finally:
        shutil.rmtree(staging, ignore_errors=True)
    print(f"[PULL] {len(report.new)} new, {len(report.identical)} already present, "
          f"{len(report.conflicts)} conflicts -> {dest}")
    for c in report.conflicts:
        print(f"[PULL][CONFLICT] same name, different content; kept aside: {c}")
    return report


def validate_paths(paths: list[Path]) -> int:
    """Validate the given files; return the number of invalid ones."""
    validator = load_validator()
    bad = 0
    for p in paths:
        r = validate_file(p, validator)
        print(f"[{'OK' if r.ok else 'FAIL'}] {p.name} ({r.n_records} records)")
        if not r.ok:
            bad += 1
            for e in r.errors[:5]:
                print(f"       {e}")
    return bad


def heat_idle_timeout_s(proto: dict, *, margin_s: float = 300.0, floor_s: float = 900.0) -> float:
    """Idle timeout for a heat cell: the preheat cap plus a margin (dev test 2026-12-12: the old fixed 900 s equalled
    the 900 s cap, so the runner gave up on silent preheats and force-stopped them). APKs since ADR-0022 also log a
    ``[PREHEAT]`` line every 60 s, so this only matters for a hung preheat."""
    heat = ((proto.get("factors") or {}).get("heat") or {})
    return max(floor_s, float(heat.get("preheat_max_seconds") or 900) + margin_s)


def is_powered(battery_dump: str) -> bool:
    """True if ``dumpsys battery`` reports an AC, USB or wireless power source."""
    return any(f"{src} powered: true" in battery_dump for src in ("AC", "USB", "Wireless"))


def check_powered(serial: str | None, *, required: bool) -> bool:
    """Protocol ``rq1/evaluation.device_charging: true``: latency runs are plugged in. A campaign session refuses to
    start unplugged; a dev session only warns (dev test 2026-12-12 ran unplugged and the phone slept)."""
    dump = run_adb(["shell", "dumpsys", "battery"], device_serial=serial, check=False).stdout
    powered = is_powered(dump)
    if not powered:
        msg = "Phone is not charging; the protocol requires latency runs plugged in (device_charging: true)."
        if required:
            raise RuntimeError(msg + " Plug in the charger (wireless ADB still works), then rerun.")
        print(f"[WARN] {msg} Dev run continues; note it in the EXP-003 log.")
    return powered


class KeepAwake:
    """Session-scoped screen settings, restored afterwards: stay awake while plugged in and a long screen timeout,
    so the phone does not lock between cells (the app itself keeps the screen on only while it is in front)."""

    def __init__(self, serial: str | None, *, timeout_ms: int = 2 * 3600 * 1000) -> None:
        self.serial, self.timeout_ms = serial, timeout_ms
        self.saved: dict[str, str] = {}

    def _get(self, ns: str, key: str) -> str:
        return run_adb(["shell", "settings", "get", ns, key], device_serial=self.serial, check=False).stdout.strip()

    def __enter__(self) -> None:
        self.saved = {"system/screen_off_timeout": self._get("system", "screen_off_timeout"),
                      "global/stay_on_while_plugged_in": self._get("global", "stay_on_while_plugged_in")}
        run_adb(["shell", "settings", "put", "system", "screen_off_timeout", str(self.timeout_ms)],
                device_serial=self.serial, check=False)
        run_adb(["shell", "svc", "power", "stayon", "true"], device_serial=self.serial, check=False)

    def __exit__(self, *exc: object) -> None:
        for key, value in self.saved.items():
            if value and value != "null":
                ns, name = key.split("/")
                run_adb(["shell", "settings", "put", ns, name, value], device_serial=self.serial, check=False)


def screen_state(power_dump: str, window_dump: str) -> tuple[bool, bool]:
    """(awake, locked) from ``dumpsys power`` and ``dumpsys window`` output."""
    awake = "mWakefulness=Awake" in power_dump
    locked = "isStatusBarKeyguard=true" in window_dump or "mShowingLockscreen=true" in window_dump
    return awake, locked


def ensure_awake_unlocked(serial: str | None) -> None:
    """Wake the screen and fail fast if the lock screen is up.

    Dev test 2026-12-02: with the screen off and a PIN lock, the activity never resumed and a cell
    waited silently. The harness cannot enter a PIN, so the operator must unlock (and should enable
    "stay awake while charging", ``adb shell svc power stayon usb``).
    """
    run_adb(["shell", "input", "keyevent", "KEYCODE_WAKEUP"], device_serial=serial, check=False)
    run_adb(["shell", "wm", "dismiss-keyguard"], device_serial=serial, check=False)
    time.sleep(1)
    power = run_adb(["shell", "dumpsys", "power"], device_serial=serial, check=False).stdout
    window = run_adb(["shell", "dumpsys", "window"], device_serial=serial, check=False).stdout
    awake, locked = screen_state(power, window)
    if not awake or locked:
        raise RuntimeError("Phone screen is off or locked. Unlock it, keep it awake on USB "
                           "(adb shell svc power stayon usb), then rerun the session.")


def install_adaptive(serial: str | None) -> None:
    if not ADAPTIVE_APK.is_file():
        raise FileNotFoundError(f"{ADAPTIVE_APK} not found. Build it: flutter build apk --release -t lib/main_adaptive.dart, "
                                "then copy app-release.apk to app-release-adaptive.apk (apps/flutter_bench/README.md).")
    print(f"Installing {ADAPTIVE_APK.name} ...")
    run_adb(["install", "-r", "-g", str(ADAPTIVE_APK.resolve())], device_serial=serial)


def write_order_log(device_id: str, session: int, mode: str, cells: list[Cell], *, dev: bool) -> Path:
    ORDER_LOG_DIR.mkdir(parents=True, exist_ok=True)
    tag = "dev" if dev else "EXP-003"
    path = ORDER_LOG_DIR / f"{tag}_{device_id}_{mode}_s{session:02d}_order.txt"
    if path.exists():  # a rerun keeps the earlier order log (dev test 2026-12-12 overwrote it)
        path = path.with_name(f"{path.stem}_{time.strftime('%Y%m%dT%H%M%S')}{path.suffix}")
    path.write_text("".join(f"{i + 1}\t{c.label}\n" for i, c in enumerate(cells)), encoding="utf-8")
    return path


def run_phase2_session(device_id: str, session: int, *, mode: str, models: list[str], serial: str | None = None,
                       controllers: list[str] | None = None, scenarios: list[str] | None = None,
                       config_ids: list[str] | None = None, install: bool = False, dev: bool = False,
                       cooldown_s: float | None = None, dry_run: bool = False) -> int:
    """Run all cells of one session; return the number of failed or invalid cells."""
    proto = load_adaptive_protocol()
    ev = proto.get("evaluation", {})
    seed_base = int(ev.get("order_seed_base", 20270101))
    cooldown = float(ev.get("cooldown_seconds", 60) if cooldown_s is None else cooldown_s)
    gate: dict = {}
    if mode == "run":
        ev_cells = ev.get("cells", "required")
        cells = evaluation_cells(models, controllers or list(ev["controllers"]),
                                 scenarios or (protocol_cells(proto, ev_cells) if isinstance(ev_cells, str) else list(ev_cells)),
                                 session, seed_base)
    elif mode == "factorial":
        r1 = proto.get("rq1", {})
        cfgs = config_ids or r1.get("configs")
        if not cfgs:
            raise ValueError("factorial needs rq1.configs in the protocol or --config-ids")
        r1_cells = r1.get("cells", "required")
        cells = factorial_cells(models, cfgs,
                                scenarios or (protocol_cells(proto, r1_cells) if isinstance(r1_cells, str) else list(r1_cells)),
                                session, int(r1.get("order_seed_base", seed_base)),
                                heat_last=bool(r1.get("heat_cells_last", True)))
        cooldown = float(r1.get("cooldown_seconds", 60) if cooldown_s is None else cooldown_s)
        gate = r1.get("start_gate") or {}
    elif mode == "calibration":
        if not config_ids:
            raise ValueError("calibration needs --config-ids")
        cal = proto.get("calibration", {})
        cells = calibration_cells(models, config_ids, scenarios or list(cal.get("cells") or cal["scenarios"]),
                                  session, seed_base)
    else:
        raise ValueError(f"unknown mode {mode!r}")

    order_log = "not written (dry run)" if dry_run else write_order_log(device_id, session, mode, cells, dev=dev)
    print(f"Session {session} on {device_id}: {len(cells)} cells ({mode}{', DEV' if dev else ''}); order -> {order_log}")
    for i, c in enumerate(cells, 1):
        print(f"  {i:3d}. {c.label}")
    if dry_run:
        return 0

    preflight_check(serial)
    if install:
        install_adaptive(serial)
    charging_required = bool((proto.get("rq1" if mode == "factorial" else "evaluation") or {}).get("device_charging"))
    with KeepAwake(serial):
        return _run_cells(cells, proto, device_id, session, serial, mode=mode, dev=dev, gate=gate,
                          cooldown=cooldown, charging_required=charging_required)


def _run_cells(cells: list[Cell], proto: dict, device_id: str, session: int, serial: str | None, *, mode: str,
               dev: bool, gate: dict, cooldown: float, charging_required: bool) -> int:
    failed = 0
    new_files: list[Path] = []
    for i, cell in enumerate(cells, 1):
        print(f"\n[{i}/{len(cells)}] {cell.label}")
        if gate.get("max_battery_temp_c") is not None and not is_heat(cell):
            t, waited = wait_until_cool(serial, float(gate["max_battery_temp_c"]),
                                        poll_s=float(gate.get("poll_seconds", 30)),
                                        max_wait_s=float(gate.get("max_wait_seconds", 1800)))
            print(f"[GATE] battery {t if t is not None else 'n/a'} C after {waited:.0f} s")
        ensure_awake_unlocked(serial)
        check_powered(serial, required=charging_required and not dev)
        run_adb(["shell", "am", "force-stop", FLUTTER_PKG], device_serial=serial, check=False)
        run_adb(["logcat", "-c"], device_serial=serial, check=False)
        run_adb(launch_args(cell, session, dev=dev), device_serial=serial)
        state = wait_for_end(serial, idle_timeout_s=heat_idle_timeout_s(proto) if is_heat(cell) else 900.0)
        if state != "done":
            failed += 1
            print(f"[WARN] {cell.label} ended with state={state}; note it in the EXP-003 log.")
        rep = pull(device_id, serial, dev=dev)
        new_files += rep.new
        failed += len(rep.conflicts)
        heat_next = mode == "factorial" and i < len(cells) and is_heat(cells[i])
        if i < len(cells) and cooldown > 0 and not heat_next:
            print(f"[COOL] {cooldown:.0f} s")
            time.sleep(cooldown)
    run_adb(["shell", "am", "force-stop", FLUTTER_PKG], device_serial=serial, check=False)
    print("\n--- Validating new files ---")
    bad = validate_paths(new_files)
    print(f"Session {session}: {len(cells) - failed} of {len(cells)} cells ended cleanly; "
          f"{len(new_files) - bad} of {len(new_files)} new files valid.")
    return failed + bad
