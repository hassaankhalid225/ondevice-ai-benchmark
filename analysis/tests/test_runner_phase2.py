"""Phase 2 orchestration and idle-baseline tests. No device needed; all records are SYNTHETIC (rule 7)."""

from __future__ import annotations

import json

import pandas as pd
import pytest

from benchkit import phase2 as p2
from benchkit import runner_phase2 as rp
from benchkit.validate import is_phase2_name, load_validator, validate_file

IDLE_NAME = "20270110_flutter_efficientdet_lite0_cpudef_fp32_dart_idle_s01.jsonl"


def _idle_rec(i: int, **kw) -> dict:
    r = {
        "schema_version": "1.2", "protocol_version": "1.0.0", "synthetic": True, "run_id": "synthetic-idle-run-0001",
        "timestamp_utc": "2027-01-10T10:00:00Z", "device_id": "dev-test-phone", "os": "android", "os_version": "14",
        "platform": "flutter", "app_version": "0.0.0-test", "build_mode": "release", "runtime": "litert",
        "runtime_version": "2.20.0", "model_id": "efficientdet_lite0", "model_sha256": "0" * 64, "precision": "fp32",
        "delegate": "cpu", "threads": -1, "session": 1, "phase": "idle", "iteration": i, "input_index": 0,
        "status": "ok", "controller": "fixed", "scenario": "steady", "config_id": "cpudef_fp32_dart",
        "preprocess_path": "dart", "energy_mj": 500.0, "energy_sample_interval_ms": 1000.0,
        "energy_method": "current_voltage",
    }
    r.update(kw)
    return r


def test_evaluation_order_is_seeded_and_complete():
    a = rp.evaluation_cells(["m"], ["default", "adaptive"], ["steady", "thermal"], session=3, seed_base=20270101)
    b = rp.evaluation_cells(["m"], ["default", "adaptive"], ["steady", "thermal"], session=3, seed_base=20270101)
    c = rp.evaluation_cells(["m"], ["default", "adaptive"], ["steady", "thermal"], session=4, seed_base=20270101)
    assert a == b
    assert sorted(x.label for x in a) == sorted(x.label for x in c)
    assert len(a) == 4 and len(set(a)) == 4


def test_calibration_cells_map_steady_to_calibration_scenario():
    cells = rp.calibration_cells(["m"], ["cpu4_fp32_dart"], ["steady", "thermal"], session=1, seed_base=1)
    assert {c.scenario for c in cells} == {"calibration", "thermal"}
    assert all(c.controller == "fixed" and c.config_id == "cpu4_fp32_dart" for c in cells)


def test_launch_args_carry_extras_read_by_the_app():
    cell = rp.Cell("calibration", "efficientdet_lite0", "fixed", "calibration", "gpu_int8_native")
    args = rp.launch_args(cell, 2, dev=True)
    pairs = {args[i + 1]: args[i + 2] for i in range(len(args) - 2) if args[i] in ("--es", "--ei", "--ez")}
    assert pairs == {"mode": "calibration", "model": "efficientdet_lite0", "controller": "fixed",
                     "scenario": "calibration", "session": "2", "autorun": "true",
                     "config_id": "gpu_int8_native", "dev": "true"}
    assert "dev" not in rp.launch_args(cell, 2, dev=False)


def test_log_states():
    assert rp.classify_log_line("I BENCH: [DONE] /sdcard/x.jsonl") == "done"
    assert rp.classify_log_line("I BENCH: [ERROR] StateError") == "error"
    assert rp.classify_log_line("I BENCH: [DRIFT] kernel at 300") is None


def test_dev_runs_never_land_in_the_campaign_tree(tmp_path):
    assert rp.dest_dir("d", dev=True, root=tmp_path) == tmp_path / "dev" / "d"
    assert rp.dest_dir("d", dev=False, root=tmp_path) == tmp_path / "exp003" / "d"


def test_pull_never_overwrites_raw_files(tmp_path):
    staging, dest = tmp_path / "staging", tmp_path / "dest"
    (staging / "results_phase2").mkdir(parents=True)
    dest.mkdir()
    same, changed, fresh = (f"20270110_flutter_m_adaptive_{s}_s01.jsonl" for s in ("steady", "thermal", "drift_injected"))
    (dest / same).write_text("a\n")
    (dest / changed).write_text("original\n")
    (staging / "results_phase2" / same).write_text("a\n")
    (staging / "results_phase2" / changed).write_text("different\n")
    (staging / "results_phase2" / fresh).write_text("new\n")
    (staging / "results_phase2" / "notes.txt").write_text("ignored\n")
    rep = rp.place_pulled(staging, dest)
    assert [p.name for p in rep.new] == [fresh]
    assert rep.identical == [same]
    assert len(rep.conflicts) == 1 and rep.conflicts[0].parent.name == ".conflicts"
    assert (dest / changed).read_text() == "original\n"  # raw file untouched
    assert not (dest / "notes.txt").exists()


def test_idle_filename_and_records_validate(tmp_path):
    assert is_phase2_name(IDLE_NAME)
    f = tmp_path / IDLE_NAME
    f.write_text("".join(json.dumps(_idle_rec(i)) + "\n" for i in range(3)), encoding="utf-8")
    rep = validate_file(f, load_validator(), allow_synthetic=True)
    assert rep.ok, rep.errors


def test_idle_file_with_wrong_config_is_rejected(tmp_path):
    f = tmp_path / IDLE_NAME
    f.write_text(json.dumps(_idle_rec(0, config_id="cpu4_fp32_dart")) + "\n", encoding="utf-8")
    rep = validate_file(f, load_validator(), allow_synthetic=True)
    assert any("config_id" in e for e in rep.errors)


def test_idle_baseline_power():
    df = pd.DataFrame([_idle_rec(i) for i in range(10)])
    out = p2.idle_baseline(df)
    assert len(out) == 1
    row = out.iloc[0]
    assert row.idle_power_mw == 500.0  # 5000 mJ over 10 s
    assert row.idle_seconds == 10.0 and row.n_samples == 10


def test_idle_baseline_drops_charging_samples():
    recs = [_idle_rec(i, is_charging=i < 3, energy_mj=9999.0 if i < 3 else 500.0) for i in range(10)]
    row = p2.idle_baseline(pd.DataFrame(recs)).iloc[0]
    assert row.n_samples == 7 and row.idle_power_mw == 500.0


def test_idle_baseline_ignores_run_energy_and_empty_input():
    df = pd.DataFrame([_idle_rec(0, phase="energy")])
    assert p2.idle_baseline(df).empty
    assert p2.idle_baseline(pd.DataFrame()).empty


def test_screen_state_detects_locked_and_asleep():
    assert rp.screen_state("  mWakefulness=Awake\n", "isStatusBarKeyguard=false") == (True, False)
    assert rp.screen_state("  mWakefulness=Asleep\n", "isStatusBarKeyguard=true") == (False, True)
    assert rp.screen_state("  mWakefulness=Awake\n", "    isStatusBarKeyguard=true") == (True, True)


def test_factorial_cells_are_seeded_complete_and_fixed():
    cells = ["steady", "drift", "heat", "load", "drift+heat", "drift+load", "heat+load"]
    a = rp.factorial_cells(["m"], ["cpu4_fp32_dart", "gpu_fp32_dart"], cells, 1, 20270201)
    b = rp.factorial_cells(["m"], ["cpu4_fp32_dart", "gpu_fp32_dart"], cells, 1, 20270201)
    c = rp.factorial_cells(["m"], ["cpu4_fp32_dart", "gpu_fp32_dart"], cells, 2, 20270201)
    assert a == b and a != c and len(a) == 14
    assert {x.scenario for x in a} == set(cells) and {x.controller for x in a} == {"fixed"}
    assert all(x.mode == "factorial" and x.config_id for x in a)
    assert "--es" in rp.launch_args(a[0], 1, dev=False) and "factorial" in rp.launch_args(a[0], 1, dev=False)


@pytest.mark.parametrize("bad", ["thermal", "load+drift", "calibration"])
def test_factorial_cells_reject_non_cells(bad):
    with pytest.raises(ValueError):
        rp.factorial_cells(["m"], ["cpu4_fp32_dart"], ["steady", bad], 1, 1)


def test_protocol_cells_resolve_from_the_adaptive_protocol():
    from benchkit.protocol import load_adaptive_protocol
    proto = load_adaptive_protocol()
    assert rp.protocol_cells(proto, "required") == ["steady", "drift", "heat", "load", "drift+heat", "drift+load", "heat+load"]
    assert rp.protocol_cells(proto, "all")[-1] == "drift+heat+load"


def test_factorial_blocks_heat_last_and_per_model_configs():
    cells = ["steady", "drift", "heat", "load", "drift+heat", "drift+load", "heat+load"]
    cfgs = {"a": ["cpudef_fp32_dart", "cpu4_fp32_native"], "b": ["cpudef_int8_dart", "gpu_int8_native", "cpu1_int8_native"]}
    out = rp.factorial_cells(["a", "b"], cfgs, cells, 3, 20270201)
    assert len(out) == 7 * 2 + 7 * 3
    heat = [rp.is_heat(c) for c in out]
    first_heat = heat.index(True)
    assert not any(heat[:first_heat]) and all(heat[first_heat:])           # heat blocks after all others
    blocks = [(c.model, c.scenario) for c in out]
    for i in range(1, len(blocks)):                                          # contiguous model x cell blocks
        if blocks[i] != blocks[i - 1]:
            assert blocks[i] not in blocks[:i]
    assert {c.config_id for c in out if c.model == "b"} == set(cfgs["b"])
    mixed = rp.factorial_cells(["a", "b"], cfgs, cells, 3, 20270201, heat_last=False)
    assert sorted(map(repr, mixed)) == sorted(map(repr, out))
    with pytest.raises(ValueError):
        rp.factorial_cells(["a", "c"], cfgs, cells, 1, 1)                   # no configs for model c


def test_wait_until_cool_polls_until_at_or_below_limit():
    temps = iter([33.0, 31.5, 30.0])
    slept = []
    t, waited = rp.wait_until_cool("s", 30.0, poll_s=30, read=lambda _s: next(temps), sleep=slept.append)
    assert t == 30.0 and waited == 60 and slept == [30, 30]
    t, waited = rp.wait_until_cool("s", 30.0, poll_s=30, max_wait_s=60, read=lambda _s: 40.0, sleep=lambda _x: None)
    assert t == 40.0 and waited == 60                                        # gives up, starts anyway
    assert rp.wait_until_cool("s", 30.0, read=lambda _s: None, sleep=lambda _x: None) == (None, 0.0)


def test_battery_temp_parses_dumpsys(monkeypatch):
    class R:
        stdout = "Current Battery Service state:\n  level: 77\n  temperature: 285\n  technology: Li-poly\n"
    monkeypatch.setattr(rp, "run_adb", lambda *a, **k: R())
    assert rp.battery_temp_c("s") == 28.5


def test_heat_cells_wait_longer_than_the_preheat_cap():
    """Dev test 2026-12-12: the 900 s idle timeout equalled the 900 s preheat cap and killed heat cells."""
    assert rp.heat_idle_timeout_s({"factors": {"heat": {"preheat_max_seconds": 900}}}) == 1200
    assert rp.heat_idle_timeout_s({"factors": {"heat": {"preheat_max_seconds": 300}}}) == 900  # floor
    assert rp.heat_idle_timeout_s({}) == 1200
    proto_cap = rp.load_adaptive_protocol()["factors"]["heat"]["preheat_max_seconds"]
    assert rp.heat_idle_timeout_s(rp.load_adaptive_protocol()) > proto_cap


def test_is_powered_reads_dumpsys_battery():
    unplugged = "Current Battery Service state:\n  AC powered: false\n  USB powered: false\n  Wireless powered: false\n"
    assert not rp.is_powered(unplugged)
    assert rp.is_powered(unplugged.replace("AC powered: false", "AC powered: true"))
    assert rp.is_powered(unplugged.replace("USB powered: false", "USB powered: true"))


def test_check_powered_refuses_campaign_but_not_dev(monkeypatch):
    class R:
        stdout = "  AC powered: false\n  USB powered: false\n  Wireless powered: false\n"

    monkeypatch.setattr(rp, "run_adb", lambda *a, **k: R())
    assert rp.check_powered(None, required=False) is False
    with pytest.raises(RuntimeError, match="not charging"):
        rp.check_powered(None, required=True)
