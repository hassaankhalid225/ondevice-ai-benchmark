"""P2-RQ1 analysis tests (benchkit.rq1). All records here are SYNTHETIC (CLAUDE.md rule 7): constructed
latencies with known effects, used only to check the arithmetic."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from benchkit import rq1

CELLS = ["steady", "drift", "heat", "load", "drift+heat", "drift+load", "heat+load"]


def _records(medians: dict[str, float], *, sessions: int = 5, n: int = 40, config: str = "cpu4_fp32_dart",
             model: str = "m", spread: float = 0.02, seed: int = 0, version: str = "2.0.0") -> list[dict]:
    """Synthetic records: per cell and session, n latencies around the given median (deterministic)."""
    rng = np.random.default_rng(seed)
    out = []
    for cell, med in medians.items():
        for s in range(1, sessions + 1):
            sess_med = med * (1 + rng.normal(0, spread / 4))
            for i in range(n):
                out.append({"synthetic": True, "protocol_version": version, "device_id": "dev-test", "model_id": model,
                            "config_id": config, "controller": "fixed", "scenario": cell, "session": s,
                            "phase": "measure", "status": "ok", "iteration": 20 + i,
                            "end_to_end_ms": sess_med * (1 + spread * (i - n / 2) / n)})
    return out


def _proto(bound: float | None = None) -> dict:
    return {"requirement": {"p95_bound_ms": None if bound is None else {"m": bound}},
            "analysis": {"bootstrap_resamples": 2000, "bootstrap_seed": 42}}


def test_interaction_contrast_zero_for_multiplicative_effects():
    s, a, b = np.full(5, 100.0), np.full(5, 120.0), np.full(5, 150.0)
    i, lo, hi = rq1.interaction_contrast(s, a, b, np.full(5, 180.0), resamples=500)
    assert i == pytest.approx(0.0, abs=1e-12) and lo == pytest.approx(0.0, abs=1e-12) and hi == pytest.approx(0.0, abs=1e-12)


def test_interaction_contrast_sign():
    s, a, b = np.full(4, 100.0), np.full(4, 120.0), np.full(4, 150.0)
    assert rq1.interaction_contrast(s, a, b, np.full(4, 250.0), resamples=200)[0] == pytest.approx(np.log(250 / 180))
    assert rq1.interaction_contrast(s, a, b, np.full(4, 150.0), resamples=200)[0] < 0  # one factor masks the other


def test_interaction_contrast_rejects_empty_or_nonpositive():
    with pytest.raises(ValueError):
        rq1.interaction_contrast(np.array([]), np.ones(2), np.ones(2), np.ones(2))
    with pytest.raises(ValueError):
        rq1.interaction_contrast(np.ones(2), np.zeros(2), np.ones(2), np.ones(2))


def test_relevant_interaction_found_when_only_the_pair_violates():
    meds = {"steady": 60, "drift": 70, "heat": 75, "load": 65, "drift+heat": 130, "drift+load": 76, "heat+load": 81}
    t = rq1.analyze_rq1(pd.DataFrame(_records(meds)), _proto(bound=100.0))
    inter = t["rq1_interactions"].set_index("pair")
    assert set(inter.index) == set(rq1.PAIRS)
    dh = inter.loc["drift+heat"]
    assert dh["relevant_interaction"] and dh["singles_clear"] and dh["kind"] == "super-additive"
    assert dh["I"] == pytest.approx(np.log(130 * 60 / (70 * 75)), abs=0.03)
    assert not inter.loc["drift+load"]["relevant_interaction"]
    cells = t["rq1_cells"].set_index("scenario")
    assert cells.loc["drift+heat", "violated"] and not cells.loc["heat", "violated"]
    assert cells.loc["drift+heat", "factors"] == "drift+heat" and cells.loc["steady", "factors"] == "none"


def test_no_bound_means_flags_are_unknown_not_false():
    meds = {c: 50.0 for c in CELLS}
    t = rq1.analyze_rq1(pd.DataFrame(_records(meds)), _proto(bound=None))
    assert t["rq1_cells"]["violated"].isna().all()
    assert t["rq1_interactions"]["relevant_interaction"].isna().all()
    assert (t["rq1_interactions"]["kind"] == "additive (CI includes 0)").all()


def test_exploratory_bound_override():
    meds = {c: 50.0 for c in CELLS}
    t = rq1.analyze_rq1(pd.DataFrame(_records(meds)), _proto(bound=None), bounds={"m": 10.0})
    assert t["rq1_cells"]["violated"].all()


def test_best_config_change_detected():
    fast_steady = {"steady": 40, "heat": 90}
    slow_steady = {"steady": 50, "heat": 60}
    recs = _records(fast_steady, config="cpu4_fp32_dart") + _records(slow_steady, config="gpu_fp32_dart", seed=1)
    best = rq1.analyze_rq1(pd.DataFrame(recs), _proto())["rq1_best_config"].set_index("scenario")
    assert best.loc["steady", "best_config"] == "cpu4_fp32_dart" and not best.loc["steady", "differs_from_steady"]
    assert best.loc["heat", "best_config"] == "gpu_fp32_dart" and best.loc["heat", "differs_from_steady"]


def test_session_stats_are_per_session_p95():
    recs = _records({"steady": 100.0}, sessions=3, n=100)
    sess = rq1.session_stats(pd.DataFrame(recs))
    assert len(sess) == 3 and (sess["n"] == 100).all()
    assert (sess["p95_ms"] > sess["median_ms"]).all()


def test_non_factorial_records_are_ignored():
    recs = _records({"steady": 100.0}, sessions=2)
    extra = [dict(r, controller="interaction_aware") for r in recs] + [dict(r, scenario="calibration") for r in recs] \
        + [dict(r, phase="warmup") for r in recs]
    assert len(rq1.factorial_records(pd.DataFrame(recs + extra))) == len(recs)


@pytest.mark.parametrize("versions", [("2.0.0", "2.1.0"), ("2.0.0-dev",)])
def test_mixed_or_dev_protocol_versions_are_refused(versions):
    recs = [r for i, v in enumerate(versions) for r in _records({"steady": 100.0}, sessions=1, version=v, seed=i)]
    with pytest.raises(ValueError):
        rq1.factorial_records(pd.DataFrame(recs))


def test_empty_input_gives_empty_tables():
    t = rq1.analyze_rq1(pd.DataFrame(), _proto(100.0))
    assert all(frame.empty for frame in t.values())


def test_bounds_from_protocol():
    assert rq1.bounds_from_protocol({"requirement": {"p95_bound_ms": {"a": 80, "b": None}}}) == {"a": 80.0}
    assert rq1.bounds_from_protocol({"requirement": {"p95_bound_ms": None}}) == {}


def test_per_device_bounds_apply_per_device():
    meds = {"steady": 60, "drift": 70, "heat": 75, "load": 65, "drift+heat": 130, "drift+load": 76, "heat+load": 81}
    a = _records(meds)
    b = [{**r, "device_id": "dev-other"} for r in _records({k: v * 2 for k, v in meds.items()}, seed=1)]
    proto = {"requirement": {"p95_bound_ms": {"m": {"dev-test": 100.0, "dev-other": 200.0}}},
             "analysis": {"bootstrap_resamples": 2000, "bootstrap_seed": 42}}
    t = rq1.analyze_rq1(pd.DataFrame(a + b), proto)
    cells = t["rq1_cells"].set_index(["device_id", "scenario"])
    assert cells.loc[("dev-test", "steady"), "bound_ms"] == 100.0
    assert cells.loc[("dev-other", "steady"), "bound_ms"] == 200.0
    inter = t["rq1_interactions"].set_index(["device_id", "pair"])
    # same relative headroom on both devices, so the same relevant interaction on both
    assert inter.loc[("dev-test", "drift+heat"), "relevant_interaction"]
    assert inter.loc[("dev-other", "drift+heat"), "relevant_interaction"]
    # a device without a bound gets unknown flags, not False
    proto["requirement"]["p95_bound_ms"] = {"m": {"dev-test": 100.0}}
    t2 = rq1.analyze_rq1(pd.DataFrame(a + b), proto)
    assert t2["rq1_cells"].set_index(["device_id", "scenario"]).loc[("dev-other", "steady"), "violated"] is None


def test_bound_for_and_nested_protocol_bounds():
    b = rq1.bounds_from_protocol({"requirement": {"p95_bound_ms": {"m": {"d1": 80, "d2": None}, "n": 50}}})
    assert b == {"m": {"d1": 80.0}, "n": 50.0}
    assert rq1.bound_for(b, "m", "d1") == 80.0
    assert rq1.bound_for(b, "m", "d2") is None
    assert rq1.bound_for(b, "n", "any") == 50.0
    assert rq1.bound_for(b, "x", "d1") is None and rq1.bound_for(None, "m", "d1") is None


def test_pilot_bounds_rule():
    recs = _records({"steady": 100.0, "heat": 300.0}, sessions=2, config="cpudef_fp32_dart", version="2.0.0-dev")
    recs += _records({"steady": 50.0}, sessions=1, config="cpu4_fp32_native", version="2.0.0-dev")  # not default
    df = pd.DataFrame(recs)
    t = rq1.pilot_bounds(df)
    assert len(t) == 1
    r = t.iloc[0]
    st = df[(df["scenario"] == "steady") & (df["config_id"] == "cpudef_fp32_dart")]
    top = st.groupby("session")["end_to_end_ms"].quantile(0.95).max()
    assert r["pilot_p95_ms"] == pytest.approx(top) and r["pilot_sessions"] == 2
    assert r["bound_ms"] % 5 == 0 and 1.5 * top <= r["bound_ms"] < 1.5 * top + 5
    assert rq1.bounds_yaml_map(t) == {"m": {"dev-test": r["bound_ms"]}}
    with pytest.raises(ValueError):
        rq1.pilot_bounds(pd.DataFrame(recs + [{**recs[0], "protocol_version": "1.0.0-dev"}]))
    assert rq1.pilot_bounds(pd.DataFrame()).empty


def test_pilot_bounds_selects_the_pilot_among_other_dev_runs():
    pilot = _records({"steady": 100.0}, sessions=1, config="cpudef_fp32_dart", version="2.0.0-dev")
    pilot = [{**r, "session": 90} for r in pilot]
    old = [{**r, "protocol_version": "1.0.0-dev", "session": 2}
           for r in _records({"steady": 900.0}, sessions=1, config="cpudef_fp32_dart")]
    other_model = [{**r, "model_id": "stub", "session": 90}
                   for r in _records({"steady": 900.0}, sessions=1, config="cpudef_fp32_dart", version="2.0.0-dev")]
    df = pd.DataFrame(pilot + old + other_model)
    t = rq1.pilot_bounds(df, session=90, models=["m"], protocol_version="2.0.0-dev")
    assert list(t["model_id"]) == ["m"] and t.iloc[0]["pilot_p95_ms"] < 200


def test_more_likely_secondary_measure():
    a, b = np.array([90.0, 95, 105, 98]), np.array([92.0, 99, 97, 96])  # shares above 100: 0.25 and 0
    ab = np.array([101.0, 99, 104, 110])  # 0.75
    d, lo, hi = rq1.more_likely(a, b, ab, 100.0, resamples=500)
    assert d == pytest.approx(0.5) and lo <= d <= hi
    with pytest.raises(ValueError):
        rq1.more_likely(np.array([]), b, ab, 100.0)


def test_more_likely_columns_present_and_unknown_without_bound():
    meds = {"steady": 60, "drift": 70, "heat": 75, "load": 65, "drift+heat": 130, "drift+load": 76, "heat+load": 81}
    with_b = rq1.analyze_rq1(pd.DataFrame(_records(meds)), _proto(bound=100.0))
    dh = with_b["rq1_interactions"].set_index("pair").loc["drift+heat"]
    assert dh["more_likely_diff"] == pytest.approx(1.0) and dh["more_likely_ci_low"] == pytest.approx(1.0)
    assert with_b["rq1_cells"].set_index("scenario").loc["drift+heat", "share_above_bound"] == 1.0
    no_b = rq1.analyze_rq1(pd.DataFrame(_records(meds)), _proto())
    assert no_b["rq1_interactions"]["more_likely_diff"].isna().all()
