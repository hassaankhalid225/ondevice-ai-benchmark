"""P2-RQ2 analysis tests (benchkit.rq2). All records here are SYNTHETIC (CLAUDE.md rule 7): constructed
event traces with known ground truth, used only to check the scoring rules of ADR-0020."""

from __future__ import annotations

import json

import numpy as np
import pandas as pd
import pytest

from benchkit import rq2

INJ_TYPE = {"drift": "thread_default", "heat": "thermal", "load": "background_load"}


def _run(cell: str, events: dict[int, list[str] | None], *, onsets: dict[str, int | None] | None = None,
         n: int = 100, session: int = 1, controller: str = "interaction_aware", envelope_at: set[int] = frozenset(),
         version: str = "2.0.0") -> list[dict]:
    """One synthetic run: ``events`` maps iteration -> attributed labels (drift alarm, or envelope violation for
    iterations in ``envelope_at``); ``onsets`` maps factor -> applied iteration (None = recorded, never applied)."""
    factors = [] if cell == "steady" else cell.split("+")
    onsets = onsets or {f: 0 for f in factors}
    out = []
    for i in range(n):
        inj = [{"type": INJ_TYPE[f], "active": onsets.get(f) is not None and i >= onsets[f],
                "at_iteration": onsets.get(f), "detail": None} for f in factors]
        rec = {"synthetic": True, "protocol_version": version, "device_id": "dev-test", "model_id": "m",
               "controller": controller, "scenario": cell, "session": session, "run_id": f"{cell}-{session}",
               "phase": "measure", "status": "ok", "iteration": i, "end_to_end_ms": 10.0,
               "injections": json.dumps(inj), "drift_detected_at": None, "envelope_violation": None}
        if i in events:
            if i in envelope_at:
                rec["envelope_violation"] = {"stage": "end_to_end", "residual_log_ratio": 0.5,
                                             "width_log_ratio": 0.2, "kb_check": False,
                                             "uncertainty_attribution": events[i]}
            else:
                rec["drift_detected_at"] = {"iteration": i, "stage": "end_to_end", "statistic": 1.0,
                                            "threshold": 0.5, "attribution": "unknown",
                                            "uncertainty_attribution": events[i]}
        out.append(rec)
    return out


def _runs(*recs: list[dict]) -> pd.DataFrame:
    return rq2.attribution_runs(pd.DataFrame([r for rs in recs for r in rs]))


def test_correct_single_factor_attribution_and_delay():
    r = _runs(_run("drift", {55: ["U1"]}, onsets={"drift": 50})).iloc[0]
    assert r["first_event_correct"] and r["event_accuracy"] == 1.0 and not r["missed"]
    assert r["detection_delay_iterations"] == 5 and r["detection_delay_ms"] == pytest.approx(50.0)
    assert r["attribution_delay_drift"] == 5 and np.isnan(r["attribution_delay_heat"])
    assert r["first_event_set"] == "U1" and r["first_event_expected"] == "U1"


def test_fallback_labels_do_not_count_as_sources():
    # U4 alongside the right source is still correct; U4 alone in a drift cell is wrong
    assert _runs(_run("drift", {60: ["U1", "U4"]}, onsets={"drift": 50})).iloc[0]["first_event_correct"]
    assert not _runs(_run("drift", {60: ["U4"]}, onsets={"drift": 50})).iloc[0]["first_event_correct"]


def test_pair_needs_the_full_set():
    ok = _runs(_run("drift+load", {60: ["U1", "U3_load"]}, onsets={"drift": 50, "load": 50})).iloc[0]
    half = _runs(_run("drift+load", {60: ["U1"]}, onsets={"drift": 50, "load": 50})).iloc[0]
    assert ok["first_event_correct"] and not half["first_event_correct"]
    assert ok["attribution_delay_load"] == 10 and np.isnan(half["attribution_delay_load"])


def test_expected_set_follows_the_onsets_inside_a_run():
    # heat preheated (onset 0), drift at 50: the kb-check event at 19 sees heat only, the later one both
    r = _runs(_run("drift+heat", {19: ["U3_thermal"], 52: ["U1", "U3_thermal"]}, envelope_at={19},
                   onsets={"heat": 0, "drift": 50})).iloc[0]
    assert r["first_event_correct"] and r["event_accuracy"] == 1.0 and r["first_event_kind"] == "envelope"
    assert r["detection_delay_iterations"] == 19 and r["attribution_delay_drift"] == 2


def test_missed_detection_and_false_alarm():
    r = _runs(_run("load", {10: ["U3_load"]}, onsets={"load": 50})).iloc[0]
    assert r["missed"] and not r["first_event_correct"] and r["false_alarms"] == 1
    assert r["false_alarms_per_1000"] == pytest.approx(10.0)
    assert r["event_accuracy"] == 0.0  # the early event blamed load before it was applied


def test_steady_is_correct_when_silent_or_blaming_no_source():
    silent = _runs(_run("steady", {})).iloc[0]
    u5 = _runs(_run("steady", {30: ["U5"]})).iloc[0]
    wrong = _runs(_run("steady", {30: ["U3_thermal"]})).iloc[0]
    assert silent["first_event_correct"] and np.isnan(silent["event_accuracy"])
    assert u5["first_event_correct"] and u5["false_alarms"] == 1 and u5["first_event_expected"] == "none"
    assert not wrong["first_event_correct"]


def test_drift_never_applied_is_scored_like_steady():
    # drift recorded on a GPU build: no onset, so a U1 attribution is a false source
    r = _runs(_run("drift", {40: ["U1"]}, onsets={"drift": None})).iloc[0]
    assert r["applied"] == "none" and not r["first_event_correct"]


def test_controllers_without_attribution_are_excluded():
    assert _runs(_run("drift", {55: None}, controller="single_source")).empty


def test_accuracy_macro_averages_over_cells():
    df = pd.DataFrame(_run("drift", {55: ["U1"]}, onsets={"drift": 50}, session=1)
                      + _run("drift", {55: ["U4"]}, onsets={"drift": 50}, session=2)
                      + _run("steady", {}, session=1) + _run("steady", {}, session=2))
    acc = rq2.analyze_rq2(df)["rq2_accuracy"].set_index("scenario")
    assert acc.loc["drift", "first_event_accuracy"] == 0.5 and acc.loc["steady", "first_event_accuracy"] == 1.0
    assert acc.loc["macro", "first_event_accuracy"] == pytest.approx(0.75) and acc.loc["macro", "cells"] == 2


@pytest.mark.parametrize("versions", [["2.0.0-dev"], ["2.0.0", "2.1.0"]])
def test_dev_or_mixed_versions_are_refused(versions):
    recs = [r for k, v in enumerate(versions) for r in _run("steady", {}, session=k + 1, version=v)]
    with pytest.raises(ValueError):
        rq2.analyze_rq2(pd.DataFrame(recs))


def test_empty_input():
    t = rq2.analyze_rq2(pd.DataFrame())
    assert t["rq2_runs"].empty and t["rq2_accuracy"].empty
