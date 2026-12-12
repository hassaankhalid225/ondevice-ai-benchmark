"""Schema 1.3 (protocol-adaptive 2.0.0, ADR-0018) tests. Records built here are SYNTHETIC (CLAUDE.md rule 7)."""

from __future__ import annotations

import json

import pytest

from benchkit.validate import (
    PHASE2_CAL_RE,
    PHASE2_FACT_RE,
    PHASE2_RUN_RE,
    is_phase2_name,
    load_validator,
    scenario_factor_set,
    validate_file,
)

CELLS = ["steady", "drift", "heat", "load", "drift+heat", "drift+load", "heat+load", "drift+heat+load"]


def _v13(**kw) -> dict:
    rec = {
        "schema_version": "1.3", "protocol_version": "2.0.0", "synthetic": True,
        "run_id": "00000000-0000-0000-0000-000000000002", "timestamp_utc": "2027-02-10T10:00:00Z",
        "device_id": "dev-test-phone", "os": "android", "os_version": "14", "platform": "flutter",
        "app_version": "0.0.0-test", "build_mode": "release", "runtime": "litert", "runtime_version": "2.20.0",
        "model_id": "test_model", "model_sha256": "0" * 64, "precision": "fp32", "delegate": "cpu",
        "threads": 4, "session": 1, "phase": "measure", "iteration": 20, "input_index": 20, "status": "ok",
        "preprocess_ms": 20.0, "inference_ms": 90.0, "inference_native_ms": 88.0, "postprocess_ms": 0.1,
        "end_to_end_ms": 110.2, "controller": "fixed", "scenario": "drift+heat", "config_id": "cpu4_fp32_dart",
        "preprocess_path": "dart", "scenario_factors": {"drift": True, "heat": True, "load": False},
        "requirement_bound_ms": 100.0, "requirement_violated": True,
    }
    rec.update(kw)
    return rec


def _errors(rec: dict) -> list[str]:
    return [e.message for e in load_validator().iter_errors(rec)]


def test_minimal_v13_record_is_valid():
    assert _errors(_v13()) == []


def test_full_v13_record_is_valid():
    rec = _v13(
        controller="interaction_aware", scenario="heat+load",
        scenario_factors={"drift": False, "heat": True, "load": True},
        injections=[{"type": "thermal", "active": True, "at_iteration": 0, "detail": "preheat"},
                    {"type": "background_load", "active": True, "at_iteration": 0, "detail": "2 threads"}],
        injection=None,
        adaptation_event={"from_config": "cpu4_fp32_dart", "to_config": "gpu_fp32_dart", "reason": "thermal",
                          "switch_cost_ms": 40.0, "uncertainty_attribution": ["U3_thermal", "U3_load"]},
        drift_detected_at={"iteration": 30, "stage": "kernel", "statistic": 3.0, "threshold": 2.5,
                           "attribution": "thermal", "uncertainty_attribution": ["U3_thermal"]},
        envelope_violation={"stage": "kernel", "residual_log_ratio": 0.4, "width_log_ratio": 0.2},
    )
    assert _errors(rec) == []


def test_v13_bound_may_be_null_while_tbd():
    assert _errors(_v13(requirement_bound_ms=None, requirement_violated=None)) == []


@pytest.mark.parametrize("missing", ["scenario_factors", "requirement_bound_ms", "controller", "config_id"])
def test_v13_requires_factor_fields(missing):
    rec = _v13()
    del rec[missing]
    assert any(missing in m for m in _errors(rec))


@pytest.mark.parametrize("field,value", [
    ("scenario", "load+drift"),
    ("scenario", "drift+drift"),
    ("scenario", "cold"),
    ("scenario_factors", {"drift": True, "heat": True}),
    ("scenario_factors", {"drift": True, "heat": True, "load": False, "noise": True}),
    ("requirement_bound_ms", 0),
    ("injections", [{"type": "cosmic_ray", "active": True}]),
    ("injections", [None]),
    ("adaptation_event", {"from_config": None, "to_config": "gpu_fp32_dart", "reason": "initial",
                          "uncertainty_attribution": ["U9"]}),
    ("envelope_violation", {"stage": "decode"}),
])
def test_v13_rejects_bad_values(field, value):
    assert _errors(_v13(**{field: value})), f"{field}={value!r} should be rejected"


@pytest.mark.parametrize("cell", CELLS)
def test_every_cell_is_a_valid_scenario(cell):
    f = scenario_factor_set(cell)
    sf = {k: k in f for k in ("drift", "heat", "load")}
    assert _errors(_v13(scenario=cell, scenario_factors=sf)) == []


def test_scenario_factor_set_maps_legacy_names():
    assert scenario_factor_set("thermal") == {"heat"}
    assert scenario_factor_set("drift_injected") == {"drift"}
    assert scenario_factor_set("calibration") == frozenset()
    assert scenario_factor_set("heat+load") == {"heat", "load"}
    assert scenario_factor_set("load+heat") is None


def test_filenames_for_factorial_calibration_and_runs():
    fact = PHASE2_FACT_RE.match("20270210_flutter_test_model_cpu4_fp32_dart_factorial-drift+heat_s01.jsonl")
    assert fact and fact["scenario"] == "drift+heat" and fact["config_id"] == "cpu4_fp32_dart" and fact["model"] == "test_model"
    assert PHASE2_CAL_RE.match("20270210_flutter_test_model_gpu_fp32_dart_calibration-heat_s02.jsonl")["scenario"] == "heat"
    run = PHASE2_RUN_RE.match("20270210_flutter_test_model_interaction_aware_heat+load_s03.jsonl")
    assert run and run["controller"] == "interaction_aware" and run["scenario"] == "heat+load"
    assert PHASE2_RUN_RE.match("20270210_flutter_test_model_single_source_steady_s01.jsonl")["controller"] == "single_source"
    assert not is_phase2_name("20270210_flutter_test_model_cpu4_fp32_dart_factorial-load+drift_s01.jsonl")


def _write(tmp_path, name: str, recs: list[dict]):
    p = tmp_path / name
    p.write_text("".join(json.dumps(r) + "\n" for r in recs), encoding="utf-8")
    return p


def test_validate_file_factorial_ok(tmp_path):
    p = _write(tmp_path, "20270210_flutter_test_model_cpu4_fp32_dart_factorial-drift+heat_s01.jsonl", [_v13()])
    rep = validate_file(p, load_validator(), allow_synthetic=True)
    assert rep.ok, rep.errors


@pytest.mark.parametrize("override,needle", [
    ({"scenario_factors": {"drift": True, "heat": False, "load": False}}, "disagree with scenario"),
    ({"requirement_violated": False}, "requirement_violated"),
    ({"config_id": "cpu1_fp32_dart", "threads": 1}, "config_id"),
    ({"controller": "default"}, "controller"),
])
def test_validate_file_catches_inconsistencies(tmp_path, override, needle):
    p = _write(tmp_path, "20270210_flutter_test_model_cpu4_fp32_dart_factorial-drift+heat_s01.jsonl", [_v13(**override)])
    rep = validate_file(p, load_validator(), allow_synthetic=True)
    assert any(needle in e for e in rep.errors), rep.errors


def test_factorial_runs_check_only_rq1_parameters():
    from benchkit.protocol import unresolved_for

    proto = {"models": ["a", None], "requirement": {"p95_bound_ms": None, "bound_rule": "x"},
             "factors": {"heat": {"target_battery_temp_c": None}, "onset": {"rq2_rq3": {"at_iteration": None}}},
             "rq1": {"measure_iterations": 200}, "planner": {"algorithm": None}}
    assert unresolved_for(proto, "factorial") == ["models[1]", "requirement.p95_bound_ms",
                                                  "factors.heat.target_battery_temp_c"]
    assert "planner.algorithm" in unresolved_for(proto, "run")
    assert "factors.onset.rq2_rq3.at_iteration" in unresolved_for(proto, "calibration")


def test_export_protocol_carries_model_files_and_guard_scope() -> None:
    """protocol.json gets model_files from models/manifest-phase2.yaml; a null hash blocks factorial campaigns."""
    from benchkit.phase2 import export_protocol
    from benchkit.protocol import unresolved_for

    proto = export_protocol()
    files = proto["model_files"]
    assert set(files) == {"mobilenetv3_large_imagenet", "efficientdet_lite0_coco"}
    det = files["efficientdet_lite0_coco"]["int8"]
    assert det == {"file": "assets/models-phase2/efficientdet_lite0_coco_int8.tflite",
                   "sha256": "2e04c53bfeac0ac2a30c057c7e2a777594ce39baaac35a92f74fb1e8c4fc4e0b"}
    # int8 classifier is `status: deferred` (ADR-0022): not offered, so never a TBD for the guard
    assert set(files["mobilenetv3_large_imagenet"]) == {"fp32"}
    tbd = unresolved_for(proto, "factorial")
    assert not any("mobilenetv3_large_imagenet.int8" in t for t in tbd)
    if files["mobilenetv3_large_imagenet"]["fp32"]["sha256"] is None:
        assert "model_files.mobilenetv3_large_imagenet.fp32.sha256" in tbd
