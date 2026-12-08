"""Schema 1.2 (Phase 2) tests. Records built here are SYNTHETIC (CLAUDE.md rule 7)."""

from __future__ import annotations

import os
import re
from pathlib import Path

import pytest
import yaml

from benchkit import PROTOCOL_PATH, RAW_DIR, SCHEMA_PATH
from benchkit.io import iter_jsonl_files
from benchkit.protocol import is_phase2, load_adaptive_protocol, unresolved_parameters
from benchkit.validate import load_validator, validate_file


def _v12(**kw) -> dict:
    rec = {
        "schema_version": "1.2", "protocol_version": "1.0.0", "synthetic": True,
        "run_id": "00000000-0000-0000-0000-000000000001", "timestamp_utc": "2027-01-10T10:00:00Z",
        "device_id": "dev-test-phone", "os": "android", "os_version": "14", "platform": "flutter",
        "app_version": "0.0.0-test", "build_mode": "release", "runtime": "litert", "runtime_version": "2.20.0",
        "model_id": "efficientdet_lite0", "model_sha256": "0" * 64, "precision": "fp32", "delegate": "cpu",
        "threads": 4, "session": 1, "phase": "measure", "iteration": 0, "input_index": 0, "status": "ok",
        "preprocess_ms": 20.0, "inference_ms": 90.0, "inference_native_ms": 88.0, "postprocess_ms": 0.1,
        "end_to_end_ms": 110.2, "controller": "adaptive", "scenario": "steady", "config_id": "cpu4_fp32_native",
        "preprocess_path": "native",
    }
    rec.update(kw)
    return rec


def _errors(rec: dict) -> list[str]:
    return [e.message for e in load_validator().iter_errors(rec)]


def test_minimal_v12_record_is_valid():
    assert _errors(_v12()) == []


def test_full_v12_record_with_all_new_fields_is_valid():
    rec = _v12(
        decode_ms=12.0, loop_overhead_ms=0.05, kb_expected_ms=105.0, bg_cpu_pct=30.0,
        adaptation_event={"from_config": "cpu4_fp32_dart", "to_config": "cpu4_fp32_native",
                          "reason": "exploit", "switch_cost_ms": 0.0},
        drift_detected_at={"iteration": 412, "stage": "kernel", "statistic": 3.1, "threshold": 2.5,
                           "attribution": "unknown"},
        injection={"type": "thread_default", "active": True, "at_iteration": 400, "detail": "4 -> 1"},
        runtime_fingerprint={"litert_version": "2.20.0", "lib_sha256": "a" * 64, "plugin_version": "0.12.1",
                             "threads_configured": 4, "threads_observed": 1, "cpu_wall_ratio": 0.98},
        energy_mj=1234.5, charge_uah_delta=-80.0, current_ua=-350000.0, voltage_mv=3900.0,
        energy_method="current_voltage", energy_sample_interval_ms=1000.0, thermal_status="light",
    )
    assert _errors(rec) == []


@pytest.mark.parametrize("missing", ["controller", "scenario", "config_id", "preprocess_path"])
def test_v12_requires_phase2_fields(missing):
    rec = _v12()
    del rec[missing]
    assert any(missing in m for m in _errors(rec))


@pytest.mark.parametrize("field,value", [
    ("config_id", "cpu3_fp32_dart"),
    ("config_id", "gpu_fp16_native"),
    ("controller", "random"),
    ("scenario", "network"),
    ("preprocess_path", "gpu"),
    ("threads", 0),
    ("schema_version", "1.4"),
    ("adaptation_event", {"from_config": None, "to_config": "gpu_fp32_dart", "reason": "whim"}),
    ("adaptation_event", {"to_config": "gpu_fp32_dart", "reason": "explore"}),
    ("runtime_fingerprint", {"litert_version": "2.20.0", "lib_sha256": "xyz"}),
    ("runtime_fingerprint", {"litert_version": "2.20.0", "extra": 1}),
    ("injection", {"type": "cosmic_ray", "active": True}),
    ("energy_method", "guess"),
])
def test_v12_rejects_bad_values(field, value):
    assert _errors(_v12(**{field: value})), f"{field}={value!r} should be rejected"


def test_default_controller_may_use_runtime_default_threads():
    assert _errors(_v12(controller="default", config_id="cpudef_fp32_dart", preprocess_path="dart", threads=-1)) == []


def test_v11_record_needs_no_phase2_fields():
    rec = _v12(schema_version="1.1", protocol_version="0.3.0")
    for k in ("controller", "scenario", "config_id", "preprocess_path"):
        del rec[k]
    assert _errors(rec) == []


def _phase1_files() -> list[Path]:
    files = [p for p in iter_jsonl_files(RAW_DIR) if "phase2" not in p.parts]
    if os.environ.get("BENCHKIT_FULL_COMPAT"):
        return files
    # stratified sample: first file per (directory, platform, delegate); full run: BENCHKIT_FULL_COMPAT=1
    seen, sample = set(), []
    for p in sorted(files):
        m = re.match(r"^\d{8}_(flutter|android_native)_.*_(cpu|gpu|nnapi)_s\d{2}\.jsonl$", p.name)
        key = (p.parent, m.groups() if m else p.name)
        if key not in seen:
            seen.add(key)
            sample.append(p)
    return sample


def test_phase1_raw_data_still_validates_under_schema_1_2():
    files = _phase1_files()
    if not files:
        pytest.skip("no Phase 1 raw data in this checkout")
    validator = load_validator()
    bad = [r for r in (validate_file(p, validator) for p in files) if not r.ok]
    assert not bad, f"{len(bad)} Phase 1 files no longer validate, e.g. {bad[0].path}: {bad[0].errors[:3]}"


def test_phase1_protocol_is_frozen_at_0_3_0():
    assert yaml.safe_load(PROTOCOL_PATH.read_text(encoding="utf-8"))["version"] == "0.3.0"


def test_adaptive_protocol_matches_schema():
    import json

    proto = load_adaptive_protocol()
    schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))["properties"]
    assert proto["version"].startswith("2.") and is_phase2(proto["version"]) and not is_phase2("0.3.0")
    assert proto["config_space"]["config_id_pattern"] == schema["config_id"]["pattern"]
    # schema keeps the 1.0.0 id `adaptive` (= interaction_aware) so 1.2 records stay valid
    assert set(schema["controller"]["enum"]) - set(proto["controllers"]) == {"adaptive"}
    legacy, cell = schema["scenario"]["anyOf"]
    cells = proto["cells"]["required"] + proto["cells"]["optional"]
    assert all(re.fullmatch(cell["pattern"].strip("^$"), c) or c in legacy["enum"] for c in cells)
    assert proto["cells"]["naming_pattern"].replace("(?:", "(") == "^(steady|" + cell["pattern"][2:]
    assert re.match(schema["config_id"]["pattern"], proto["controllers"]["default"]["config_id"])


def test_unresolved_parameters_finds_nulls():
    tbd = unresolved_parameters({"a": None, "b": {"c": None, "d": 1}, "e": [None, 2]})
    assert tbd == ["a", "b.c", "e[0]"]


def test_frozen_protocol_has_no_unresolved_parameters():
    proto = load_adaptive_protocol()
    tbd = unresolved_parameters(proto)
    if proto.get("status") == "frozen":
        assert not tbd, f"protocol marked frozen but parameters are unresolved: {tbd}"
    else:
        assert tbd, "draft protocol with no TBDs left: set status to frozen (ADR)"
