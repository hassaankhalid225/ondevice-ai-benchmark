"""P2-RQ2 (diagnosis): attribution accuracy and detection delay of the analyze step (ADR-0018 item 5, ADR-0020).

Evaluation runs of a diagnosing controller (``interaction_aware``) in factor cells carry, per record:

* ``injections``: ground truth, one entry per factor of the cell, with ``active`` set from the iteration at which
  the factor was actually applied (drift on a GPU build is recorded but never applied);
* ``drift_detected_at`` (Page-Hinkley alarm or start-up fingerprint) and ``envelope_violation``: the analysis
  events, each with the attributed set ``uncertainty_attribution`` (labels U1, U3_thermal, U3_load, U4, U5).

An event at iteration t is **correct** when its attributed set, restricted to the injectable sources
{U1, U3_thermal, U3_load}, equals the set of factors applied at or before t (drift → U1, heat → U3_thermal,
load → U3_load). U4 and U5 are the fallback labels and never count as a source. In a run where no factor was
applied (``steady``), a correct event attributes no injectable source.

Per run: first-event correctness (the first event at or after the earliest onset; a run with an applied factor and
no such event is a miss and counts as incorrect; a run with no applied factor and no event is correct), the share of
correct events, false alarms (events before the earliest onset, all events where no factor was applied), and the
detection delay from the earliest onset to the first event at or after it (iterations and ms of ``end_to_end_ms``).
Per factor, the attribution delay runs from that factor's onset to the first event whose set contains its label.

Accuracy is aggregated per device × model × controller × cell and macro-averaged over cells (the protocol's
``analyze.accuracy_metric``). All functions are pure; records come from ``benchkit.io``.
"""

from __future__ import annotations

import json

import numpy as np
import pandas as pd

INJECTION_FACTOR = {"thread_default": "drift", "runtime_version": "drift", "thermal": "heat",
                    "background_load": "load"}
FACTOR_LABEL = {"drift": "U1", "heat": "U3_thermal", "load": "U3_load"}
LABEL_ORDER = ["U1", "U3_thermal", "U3_load", "U4", "U5"]
SOURCE_LABELS = frozenset(FACTOR_LABEL.values())
DIAGNOSING = ("interaction_aware",)
RUN_KEYS = ["device_id", "model_id", "controller", "scenario", "session", "run_id"]


def _obj(v) -> dict | list | None:
    if isinstance(v, (dict, list)):
        return v
    if isinstance(v, str) and v[:1] in "{[":
        return json.loads(v)
    return None


def _label_set(labels) -> str:
    return "+".join(x for x in LABEL_ORDER if x in set(labels)) or "none"


def factor_onsets(g: pd.DataFrame) -> dict[str, int]:
    """``{factor: first iteration at which its injection was active}``, only for factors that were applied."""
    onsets: dict[str, int] = {}
    cols = [c for c in ("injections", "injection") if c in g.columns]
    for it, *vals in g[["iteration", *cols]].itertuples(index=False):
        entries: list = []
        for v in vals:
            o = _obj(v)
            entries.extend(o if isinstance(o, list) else [o] if isinstance(o, dict) else [])
        for e in entries:
            f = INJECTION_FACTOR.get((e or {}).get("type"))
            if f and e.get("active") and (f not in onsets or int(it) < onsets[f]):
                onsets[f] = int(it)
    return onsets


def analysis_events(g: pd.DataFrame) -> list[dict]:
    """One event per record with a drift alarm, fingerprint mismatch or envelope violation.

    ``sources`` is the attributed label list (None for a controller without attribution, e.g. single_source)."""
    events = []
    for r in g.sort_values("iteration").to_dict("records"):
        drift = _obj(r.get("drift_detected_at"))
        env = _obj(r.get("envelope_violation"))
        if not isinstance(drift, dict) and not isinstance(env, dict):
            continue
        kinds, sources = [], None
        if isinstance(drift, dict):
            kinds.append("fingerprint" if drift.get("stage") == "fingerprint" else "drift")
            sources = drift.get("uncertainty_attribution")
        if isinstance(env, dict):
            kinds.append("envelope_kb" if env.get("kb_check") else "envelope")
            if sources is None:
                sources = env.get("uncertainty_attribution")
        events.append({"iteration": int(r["iteration"]), "kind": "+".join(kinds),
                       "sources": None if sources is None else list(sources)})
    return events


def _expected(onsets: dict[str, int], t: int) -> frozenset[str]:
    return frozenset(FACTOR_LABEL[f] for f, at in onsets.items() if at <= t)


def _restricted(sources: list[str] | None) -> frozenset[str] | None:
    return None if sources is None else frozenset(sources) & SOURCE_LABELS


def attribution_runs(df: pd.DataFrame, *, controllers: tuple[str, ...] = DIAGNOSING) -> pd.DataFrame:
    """One row per evaluation run of a diagnosing controller (see the module docstring)."""
    need = {"controller", "scenario", "iteration", "phase", "status"}
    if df.empty or not need <= set(df.columns):
        return pd.DataFrame()
    m = df[df["controller"].isin(controllers) & (df["phase"] == "measure") & (df["status"] == "ok")]
    rows = []
    for keys, g in m.groupby(RUN_KEYS, sort=True):
        g = g.sort_values("iteration")
        onsets = factor_onsets(g)
        events = analysis_events(g)
        scored = [e for e in events if e["sources"] is not None]
        start = min(onsets.values()) if onsets else None
        correct = [e for e in scored if _restricted(e["sources"]) == _expected(onsets, e["iteration"])]
        after = [e for e in events if start is not None and e["iteration"] >= start]
        false_alarms = [e for e in events if start is None or e["iteration"] < start]
        first = after[0] if after else None
        if start is None:  # nothing applied: correct when silent or when no injectable source is blamed
            first_ok = all(_restricted(e["sources"]) == frozenset() for e in scored[:1])
        else:
            first_ok = (first is not None and first["sources"] is not None
                        and _restricted(first["sources"]) == _expected(onsets, first["iteration"]))
        e2e = g.set_index("iteration")["end_to_end_ms"] if "end_to_end_ms" in g.columns else pd.Series(dtype=float)
        delay_it = delay_ms = np.nan
        if first is not None:
            delay_it = first["iteration"] - start
            delay_ms = float(e2e.loc[start:first["iteration"] - 1].sum()) if delay_it > 0 else 0.0
        n = len(g)
        row = dict(zip(RUN_KEYS, keys)) | {
            "applied": "+".join(f for f in FACTOR_LABEL if f in onsets) or "none",
            "onset": start, "inferences": n, "events": len(events), "events_scored": len(scored),
            "events_correct": len(correct),
            "event_accuracy": len(correct) / len(scored) if scored else np.nan,
            "first_event_iteration": None if first is None else first["iteration"],
            "first_event_kind": None if first is None else first["kind"],
            "first_event_set": None if first is None or first["sources"] is None else _label_set(first["sources"]),
            "first_event_expected": _label_set(_expected(onsets, first["iteration"] if first else (start or 0))),
            "first_event_correct": bool(first_ok), "missed": bool(start is not None and first is None),
            "false_alarms": len(false_alarms),
            "false_alarms_per_1000": 1000.0 * len(false_alarms) / n if n else np.nan,
            "detection_delay_iterations": delay_it, "detection_delay_ms": delay_ms,
        }
        for f, label in FACTOR_LABEL.items():
            hit = None
            if f in onsets:
                hit = next((e["iteration"] for e in scored
                            if e["iteration"] >= onsets[f] and label in e["sources"]), None)
            row[f"attribution_delay_{f}"] = np.nan if hit is None else hit - onsets[f]
        rows.append(row)
    return pd.DataFrame(rows)


def attribution_accuracy(runs: pd.DataFrame) -> pd.DataFrame:
    """Per device × model × controller × cell, plus a ``macro`` row per device × model × controller whose
    accuracies are the unweighted means over the cells (protocol ``analyze.accuracy_metric``)."""
    if runs.empty:
        return pd.DataFrame()
    keys = ["device_id", "model_id", "controller"]
    rows = []
    for k, g in runs.groupby(keys + ["scenario"], sort=True):
        scored = int(g["events_scored"].sum())
        rows.append(dict(zip(keys + ["scenario"], k)) | {
            "runs": len(g),
            "first_event_accuracy": float(g["first_event_correct"].mean()),
            "event_accuracy": float(g["events_correct"].sum() / scored) if scored else np.nan,
            "miss_rate": float(g["missed"].mean()),
            "false_alarms_per_1000": float(g["false_alarms_per_1000"].median()),
            "detection_delay_iterations_median": float(g["detection_delay_iterations"].median()),
            "detection_delay_ms_median": float(g["detection_delay_ms"].median()),
        })
    cells = pd.DataFrame(rows)
    macro = (cells.groupby(keys, as_index=False)
             .agg(runs=("runs", "sum"), cells=("scenario", "size"),
                  first_event_accuracy=("first_event_accuracy", "mean"),
                  event_accuracy=("event_accuracy", "mean"), miss_rate=("miss_rate", "mean")))
    macro["scenario"] = "macro"
    return pd.concat([cells, macro], ignore_index=True)


def analyze_rq2(df: pd.DataFrame, protocol: dict | None = None) -> dict[str, pd.DataFrame]:
    """All P2-RQ2 tables. Development records and mixed protocol versions are refused (CLAUDE.md rule 6)."""
    if not df.empty and "protocol_version" in df.columns:
        versions = sorted(df["protocol_version"].dropna().astype(str).unique())
        if any("-dev" in v for v in versions):
            raise ValueError("development records (protocol_version *-dev) found: never analyse them")
        if len(versions) > 1:
            raise ValueError(f"records of several protocol versions {versions}: never pooled (CLAUDE.md rule 6)")
    runs = attribution_runs(df)
    return {"rq2_runs": runs, "rq2_accuracy": attribution_accuracy(runs)}
