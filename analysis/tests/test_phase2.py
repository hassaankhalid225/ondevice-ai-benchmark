"""Phase 2 analysis tests. ALL records here are SYNTHETIC (CLAUDE.md rule 7): constructed effects only."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from benchkit import phase2 as p2
from benchkit.io import load_raw
from benchkit.knowledge_base import build_knowledge_base
from benchkit.phase2_figures import make_all_phase2
from benchkit.validate import load_validator, validate_file

HDR = {
    "schema_version": "1.2", "protocol_version": "1.0.0", "synthetic": True, "timestamp_utc": "2027-01-10T10:00:00Z",
    "device_id": "dev-test-phone", "os": "android", "os_version": "14", "platform": "flutter",
    "app_version": "0.0.0-test", "build_mode": "release", "runtime": "litert", "runtime_version": "2.20.0",
    "model_id": "efficientdet_lite0", "model_sha256": "0" * 64, "precision": "fp32", "delegate": "cpu",
    "threads": 4, "status": "ok", "preprocess_path": "dart",
}


def _rec(**kw) -> dict:
    r = dict(HDR)
    r.update(kw)
    return r


def write_run(root: Path, controller: str, scenario: str, session: int, medians: list[float], *, seed: int,
              config_id: str = "cpu4_fp32_dart", inject_at: int | None = None, detect_at: list[int] = (),
              energy_mj: float | None = None, overhead: float = 0.05) -> Path:
    """One synthetic run file; ``medians[i]`` = true median of end_to_end_ms at iteration i."""
    rng = np.random.default_rng(seed)
    recs = []
    for i, med in enumerate(medians):
        e2e = float(med * np.exp(rng.normal(0, 0.03)))
        r = _rec(controller=controller, scenario=scenario, session=session, run_id=f"run-{controller}-{scenario}-{session}",
                 phase="measure", iteration=i, input_index=i % 50, config_id=config_id,
                 preprocess_ms=e2e * 0.3, inference_ms=e2e * 0.65, inference_native_ms=e2e * 0.6,
                 postprocess_ms=e2e * 0.05, end_to_end_ms=e2e, pss_mb=150.0 if controller == "default" else 120.0,
                 loop_overhead_ms=overhead, output_digest="det:1")
        if inject_at is not None:
            r["injection"] = {"type": "thread_default", "active": i >= inject_at, "at_iteration": inject_at, "detail": None}
        if i in detect_at:
            r["drift_detected_at"] = {"iteration": i, "stage": "kernel", "statistic": 3.0, "threshold": 2.0, "attribution": "unknown"}
        if i == 0:
            r["adaptation_event"] = {"from_config": None, "to_config": config_id, "reason": "initial", "switch_cost_ms": 50.0}
        recs.append(r)
    if energy_mj is not None:
        for k in range(5):
            recs.append(_rec(controller=controller, scenario=scenario, session=session,
                             run_id=f"run-{controller}-{scenario}-{session}", phase="energy", iteration=k,
                             input_index=0, config_id=config_id, energy_mj=energy_mj * len(medians) / 5,
                             energy_method="current_voltage"))
    path = root / "dev-test-phone" / f"20270110_flutter_efficientdet_lite0_{controller}_{scenario}_s{session:02d}.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(json.dumps(r) for r in recs) + "\n", encoding="utf-8")
    return path


@pytest.fixture
def phase2_raw(tmp_path: Path) -> Path:
    """Constructed: adaptive 2x faster than default, equal to best_static and oracle in steady;
    drift at 100 detected at 110 by adaptive; adaptive uses half the energy of default."""
    root = tmp_path / "phase2"
    n = 200
    for s in range(1, 6):
        write_run(root, "default", "steady", s, [200.0] * n, seed=10 + s, energy_mj=20.0)
        write_run(root, "best_static", "steady", s, [100.0] * n, seed=20 + s, energy_mj=10.0)
        write_run(root, "oracle", "steady", s, [100.0] * n, seed=30 + s, energy_mj=10.0)
        write_run(root, "adaptive", "steady", s, [100.0] * n, seed=40 + s, energy_mj=10.0, overhead=0.1)
        write_run(root, "adaptive", "drift_injected", s, [100.0] * 100 + [250.0] * 15 + [110.0] * 85, seed=50 + s,
                  inject_at=100, detect_at=[110])
        write_run(root, "oracle", "drift_injected", s, [100.0] * 100 + [105.0] * 100, seed=60 + s, inject_at=100)
    return root


def test_synthetic_phase2_files_validate_and_names_are_checked(phase2_raw: Path, tmp_path: Path):
    v = load_validator()
    reports = [validate_file(p, v, allow_synthetic=True) for p in sorted(phase2_raw.rglob("*.jsonl"))]
    assert all(r.ok for r in reports), [r.errors[:2] for r in reports if not r.ok]
    # wrong controller in file name is caught
    src = next(phase2_raw.rglob("*_adaptive_steady_s01.jsonl"))
    bad = tmp_path / "20270110_flutter_efficientdet_lite0_oracle_steady_s01.jsonl"
    bad.write_text(src.read_text(encoding="utf-8"), encoding="utf-8")
    assert any("controller" in e for e in validate_file(bad, v, allow_synthetic=True).errors)


def test_phase_separation_and_dev_records_refused(phase2_raw: Path):
    df = load_raw(phase2_raw)
    assert len(p2.select_phase2(df)) == len(df) and p2.select_phase1(df).empty
    dev = df.assign(protocol_version="1.0.0-dev")
    with pytest.raises(ValueError):
        p2.select_phase2(dev)
    assert p2.select_phase1(dev).empty


def test_controller_comparison_recovers_constructed_effects(phase2_raw: Path):
    df = p2.select_phase2(load_raw(phase2_raw))
    c = p2.compare_controllers(df, resamples=500)
    e2e = c[(c.metric == "end_to_end_ms") & (c.scenario == "steady")].set_index("baseline")
    assert e2e.loc["default", "ratio"] == pytest.approx(0.5, rel=0.05)
    assert bool(e2e.loc["default", "practical"])
    assert not bool(e2e.loc["best_static", "practical"])
    energy = c[(c.metric == "energy_per_inference_mj") & (c.scenario == "steady")].set_index("baseline")
    assert energy.loc["default", "ratio"] == pytest.approx(0.5, rel=0.01)
    assert set(c["family"]) == {"P2-RQ3"} and c["p_holm"].notna().all()


def test_drift_metrics(phase2_raw: Path):
    df = p2.select_phase2(load_raw(phase2_raw))
    d = p2.drift_metrics(df, recovery_tolerance=0.10)
    a = d[(d.controller == "adaptive") & (d.scenario == "drift_injected")]
    assert (a["injected_at"] == 100).all() and (a["detection_delay_inferences"] == 10).all()
    assert (a["false_alarms"] == 0).all()
    assert a["detection_delay_ms"].between(10 * 250 * 0.9, 10 * 250 * 1.1).all()
    # oracle post median ~105; adaptive back at ~110 from iteration 115, rolling window 20 → recovers by ~135
    assert a["recovery_inferences"].between(15, 40).all()
    steady = d[(d.controller == "adaptive") & (d.scenario == "steady")]
    assert (steady["false_alarms_per_1000"] == 0).all()


def test_overhead_metrics(phase2_raw: Path):
    o = p2.overhead_metrics(p2.select_phase2(load_raw(phase2_raw)))
    a = o[(o.controller == "adaptive") & (o.scenario == "steady")]
    assert a["loop_overhead_ms"].median() == pytest.approx(0.1)
    assert a["overhead_share_pct"].median() == pytest.approx(0.1, rel=0.1)
    assert (o["switches"] == 0).all()


def test_figures_and_tables_generated(phase2_raw: Path, tmp_path: Path):
    df = p2.select_phase2(load_raw(phase2_raw))
    out = make_all_phase2(p2.compare_controllers(df, resamples=200), p2.drift_metrics(df, recovery_tolerance=0.1),
                          p2.overhead_metrics(df), tmp_path / "fig", tmp_path / "tab")
    names = {p.name for p in out}
    assert {"rqa1-end-to-end-ratio.pdf", "rqa1-end-to-end.tex", "rqa2-drift.tex", "rqa3-overhead.tex"} <= names


def _calibration(root: Path, config_id: str, medians: float, *, precision: str, digests: list[str], scenario="calibration"):
    recs = []
    for s in (1, 2, 3):
        for i in range(60):
            recs.append(_rec(controller="fixed", scenario=scenario, session=s, run_id=f"cal-{config_id}-{scenario}-{s}",
                             phase="measure", iteration=i, input_index=i % 50, config_id=config_id, precision=precision,
                             preprocess_ms=1.0, inference_ms=1.0, inference_native_ms=1.0, postprocess_ms=0.1,
                             end_to_end_ms=medians, pss_mb=100.0, output_digest=digests[i % 50]))
    suffix = "calibration" if scenario == "calibration" else f"calibration-{scenario}"
    p = root / "dev-test-phone" / f"20270105_flutter_efficientdet_lite0_{config_id}_{suffix}_s01.jsonl"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text("\n".join(json.dumps(r) for r in recs) + "\n", encoding="utf-8")


def test_campaign_config_best_static_oracle_and_accuracy_guard(tmp_path: Path):
    root = tmp_path / "cal"
    same = [f"det:{i % 3}" for i in range(50)]
    _calibration(root, "cpu4_fp32_dart", 100.0, precision="fp32", digests=same)
    _calibration(root, "cpu4_fp32_native", 60.0, precision="fp32", digests=same)
    _calibration(root, "cpu1_fp32_native", 90.0, precision="fp32", digests=same)
    _calibration(root, "cpu4_int8_native", 40.0, precision="int8", digests=["det:9"] * 50)  # fails accuracy guard
    _calibration(root, "gpu_fp32_native", 70.0, precision="fp32", digests=same, scenario="background_load")
    df = p2.select_phase2(load_raw(root))
    proto = {"config_space": {"constraints": {"memory_cap_mib": 400, "accuracy_guard_min_agreement_pct": 90}},
             "scenarios": {"drift_injected": {"injections": {"thread_default": {"at_iteration": 100}}}}}
    cfg = p2.campaign_config(df, proto, {"dev-test-phone": {"tier": "entry"}})
    key = "dev-test-phone|efficientdet_lite0"
    assert cfg["int8_agreement_pct"][key] == 0.0
    assert cfg["best_static"][key] == "cpu4_fp32_native"  # int8 excluded by the guard
    # after thread drift, cpu4 behaves like cpu1 (90 ms) and cpu1 like cpu4 (60 ms): oracle picks cpu1
    assert cfg["oracle"][f"{key}|drift_injected"][1] == {"from_iteration": 100, "config_id": "cpu1_fp32_native"}
    assert cfg["device_class"] == {"dev-test-phone": "entry"}


def test_knowledge_base_from_phase1_fixture(synthetic_raw: Path):
    df = load_raw(synthetic_raw)
    kb = build_knowledge_base(df, {"dev-test-phone": {"tier": "entry", "linked_runtime": {"flutter": "x", "android_native": "x"}}})
    ids = {e["config_id"]: e for e in kb["entries"]}
    assert {"cpu1_fp32_dart"} <= set(ids)  # mobilenetv3 cpu flutter → cpu1 approximation
    assert ids["cpu1_fp32_dart"]["approximate"] is True and ids["cpu1_fp32_dart"]["device_class"] == "entry"
    assert all(e["sources"] for e in kb["entries"])
    # composed native path is faster here because the constructed native preprocessing is 2x faster
    assert ids["cpu1_fp32_native"]["end_to_end_ms"] < ids["cpu1_fp32_dart"]["end_to_end_ms"]
    assert kb["provenance"]["n_source_files"] == 6
    with pytest.raises(ValueError):
        build_knowledge_base(df.assign(protocol_version="1.0.0"), {})


def test_campaign_config_empty_without_data():
    cfg = p2.campaign_config(pd.DataFrame(), {}, {"dev-a": {"tier": "entry"}})
    assert cfg["best_static"] == {} and cfg["oracle"] == {}


def test_knowledge_base_uses_audited_runtime_not_record_labels(synthetic_raw: Path):
    """Composed native-kernel priors only where the audited linked runtimes match (ADR-0009 lesson)."""
    df = load_raw(synthetic_raw)  # synthetic: both platforms label runtime_version "0.0.0"
    same = build_knowledge_base(df, {"dev-test-phone": {"linked_runtime": {"flutter": "a", "android_native": "a"}}})
    diff = build_knowledge_base(df, {"dev-test-phone": {"linked_runtime": {"flutter": "a", "android_native": "b"}}})
    assert any(e["basis"] == "phase1_composed_native_kernel" for e in same["entries"])
    assert not any(e["basis"] == "phase1_composed_native_kernel" for e in diff["entries"])
    assert diff["fingerprints"][0]["litert_version"] == "a"


def test_knowledge_base_prefers_observed_bundled_fingerprint(synthetic_raw: Path):
    """The start-up check must compare with what the library reports, not the audit label (dev test 2026-12-02)."""
    df = load_raw(synthetic_raw)
    kb = build_knowledge_base(df, {"dev-test-phone": {"linked_runtime": {"flutter": "2.20.0", "android_native": "x"}}},
                              bundled={"tflite_version": "2.20.0-dev0+selfbuilt", "lib_sha256": "ab" * 32, "source": "s"})
    fp = kb["fingerprints"][0]
    assert fp["litert_version"] == "2.20.0-dev0+selfbuilt" and fp["declared_litert"] == "2.20.0"
    assert fp["lib_sha256"] == "ab" * 32


def test_phase1_macros_render(synthetic_raw: Path):
    from benchkit.compare import compare_all
    from benchkit.paper_macros import phase1_macros, render
    from benchkit.summarize import summarize

    df = load_raw(synthetic_raw)
    m = phase1_macros(summarize(df), compare_all(df, resamples=200), n_raw=len(df), n_kept=len(df),
                      n_files=6, n_sessions=3, n_devices=1)
    tex = render(m)
    assert r"\newcommand{\PonePreprocRatioMax}" in tex and "GENERATED" in tex
    assert float(m["PonePreprocRatioMax"]) == pytest.approx(2.0, rel=0.2)  # constructed 2x preprocessing
