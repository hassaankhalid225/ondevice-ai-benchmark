"""Phase 2 analysis (protocol-adaptive v1.x, schema 1.2; ADR-0011..0014).

Same statistical standards as Phase 1 (ADR-0005, ADR-0007): one median per session as the unit,
Mann–Whitney U, Holm within RQ family, Cliff's δ, bootstrap median-ratio CI, TOST equivalence.
Phase 1 (0.x) and Phase 2 (1.x) records are never pooled.
"""

from __future__ import annotations

import json
from dataclasses import asdict
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

from . import ADAPTIVE_PROTOCOL_PATH, PHASE2_MODEL_MANIFEST_PATH
from .protocol import is_phase2
from .stats import compare_samples, holm

BASELINES = ["default", "best_static", "single_source", "oracle"]  # P2-RQ3 (ADR-0018)
TREATED = ("interaction_aware", "adaptive")  # 1.2 data used the id `adaptive` for the same controller
CONTROLLER_METRICS = {"end_to_end_ms": "P2-RQ3", "pss_mb": "P2-RQ3", "energy_per_inference_mj": "P2-RQ3"}
RUN_KEYS = ["device_id", "model_id", "controller", "scenario", "session", "run_id"]


# ---------------------------------------------------------------------------- loading
def select_phase2(df: pd.DataFrame) -> pd.DataFrame:
    """Keep only Phase 2 records; refuse development records (`-dev` protocol versions)."""
    if df.empty or "protocol_version" not in df.columns:
        return df.iloc[0:0]
    pv = df["protocol_version"].astype(str)
    if pv.str.contains("-dev").any():
        raise ValueError("development records (protocol_version *-dev) found: never analyse them")
    return df[pv.map(is_phase2)].copy()


def select_phase1(df: pd.DataFrame) -> pd.DataFrame:
    """Keep only Phase 1 (0.x) records, so Phase 1 outputs never include Phase 2 data."""
    if df.empty or "protocol_version" not in df.columns:
        return df
    return df[~df["protocol_version"].astype(str).map(lambda v: "-dev" in v or is_phase2(v.split("-")[0]))].copy()


def _measure(df: pd.DataFrame) -> pd.DataFrame:
    if df.empty or "phase" not in df.columns:
        return df.iloc[0:0]
    return df[(df["phase"] == "measure") & (df["status"] == "ok")]


# ---------------------------------------------------------------------------- protocol export
APP_MODEL_DIR = "assets/models-phase2"  # asset folder of the staged Phase 2 model files (stage_phase2_assets.py)


def model_files(manifest_path: Path = PHASE2_MODEL_MANIFEST_PATH) -> dict[str, dict[str, dict]]:
    """``{model_id: {precision: {"file": asset path, "sha256": hash or None}}}`` from models/manifest-phase2.yaml.

    A ``None`` hash (not yet copied from the author's export lock) is a TBD value: the app's campaign guard
    refuses runs that need it, dev runs log the measured hash instead (ADR-0019). A variant with
    ``status: deferred`` is left out: the app then has no such precision for that model (ADR-0022)."""
    doc = yaml.safe_load(Path(manifest_path).read_text(encoding="utf-8")) or {}
    out: dict[str, dict[str, dict]] = {}
    for m in doc.get("models") or []:
        out[m["id"]] = {
            prec: {"file": f"{APP_MODEL_DIR}/{v['file']}", "sha256": v.get("sha256")}
            for prec, v in (m.get("variants") or {}).items()
            if v.get("status") != "deferred"
        }
    return out


def export_protocol(path: Path = ADAPTIVE_PROTOCOL_PATH, manifest_path: Path = PHASE2_MODEL_MANIFEST_PATH) -> dict:
    """protocol-adaptive.yaml as a JSON-serialisable dict (bundled into the app as protocol.json), plus
    ``model_files`` (file and expected SHA-256 of every Phase 2 model variant, from the model manifest)."""
    proto = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    proto["model_files"] = model_files(manifest_path)
    return proto


# ---------------------------------------------------------------------------- campaign config
def _cfg_parts(cid: str) -> tuple[str, str, str]:
    head, prec, path = cid.split("_")
    return head, prec, path


def int8_agreement(cal: pd.DataFrame) -> dict[str, float]:
    """% of inputs whose modal int8 output_digest equals the modal fp32 digest, per device|model,
    pooled over configurations (accuracy guard, ADR-0012)."""
    out: dict[str, float] = {}
    m = _measure(cal)
    if m.empty:
        return out
    for (dev, model), g in m.groupby(["device_id", "model_id"]):
        modes = g.groupby(["precision", "input_index"])["output_digest"].agg(lambda s: s.mode().iloc[0])
        if "fp32" not in modes.index.get_level_values(0) or "int8" not in modes.index.get_level_values(0):
            continue
        f, i = modes["fp32"], modes["int8"]
        common = f.index.intersection(i.index)
        if len(common):
            out[f"{dev}|{model}"] = round(100.0 * float((f[common] == i[common]).mean()), 2)
    return out


def calibration_table(cal: pd.DataFrame) -> pd.DataFrame:
    """Median of session medians of end_to_end_ms and pss_mb per device × model × scenario × config_id."""
    m = _measure(cal)
    if m.empty:
        return pd.DataFrame(columns=["device_id", "model_id", "scenario", "config_id", "end_to_end_ms", "pss_mb"])
    cols = [c for c in ("end_to_end_ms", "pss_mb") if c in m.columns]
    sess = m.groupby(["device_id", "model_id", "scenario", "config_id", "session"])[cols].median().reset_index()
    return sess.groupby(["device_id", "model_id", "scenario", "config_id"])[cols].median().reset_index()


def campaign_config(df: pd.DataFrame, protocol: dict, devices: dict[str, dict]) -> dict:
    """best_static, oracle schedules and int8 agreement from Phase 2 calibration records
    (controller == 'fixed'). Empty maps when there is no calibration data yet."""
    cal = df[df["controller"] == "fixed"] if "controller" in df.columns else df.iloc[0:0]
    constraints = protocol.get("config_space", {}).get("constraints", {})
    cap = constraints.get("memory_cap_mib")
    guard = constraints.get("accuracy_guard_min_agreement_pct")
    agree = int8_agreement(cal)
    table = calibration_table(cal)
    scen = protocol.get("scenarios", {})

    def best(dev: str, model: str, scenario: str, mapping=lambda cid: cid) -> str | None:
        t = table[(table.device_id == dev) & (table.model_id == model) & (table.scenario == scenario)]
        if t.empty:
            return None
        lookup = t.set_index("config_id")
        cands = []
        for cid in lookup.index:
            _, prec, _ = _cfg_parts(cid)
            if prec == "int8" and (guard is None or agree.get(f"{dev}|{model}", 0.0) < guard):
                continue
            eff = mapping(cid)
            if eff not in lookup.index:
                continue
            if cap is not None and "pss_mb" in lookup and lookup.loc[eff, "pss_mb"] > cap:
                continue
            cands.append((float(lookup.loc[eff, "end_to_end_ms"]), cid))
        return min(cands)[1] if cands else None

    best_static, oracle = {}, {}
    for dev, model in table[["device_id", "model_id"]].drop_duplicates().itertuples(index=False):
        b = best(dev, model, "calibration")
        if b is None:
            continue
        best_static[f"{dev}|{model}"] = b
        oracle[f"{dev}|{model}|steady"] = [{"from_iteration": 0, "config_id": b}]
        bg = best(dev, model, "background_load")
        w = (scen.get("background_load") or {}).get("window") or {}
        if bg and w.get("start_iteration") is not None and w.get("end_iteration") is not None:
            oracle[f"{dev}|{model}|background_load"] = [
                {"from_iteration": 0, "config_id": b},
                {"from_iteration": w["start_iteration"], "config_id": bg},
                {"from_iteration": w["end_iteration"], "config_id": b}]
        th = best(dev, model, "thermal")
        if th:
            oracle[f"{dev}|{model}|thermal"] = [{"from_iteration": 0, "config_id": th}]
        at = (((scen.get("drift_injected") or {}).get("injections") or {}).get("thread_default") or {}).get("at_iteration")
        if at is not None:
            def drifted(cid: str) -> str:
                head, prec, path = _cfg_parts(cid)
                if head.startswith("cpu") and head != "cpudef":
                    return f"cpu{4 if head == 'cpu1' else 1}_{prec}_{path}"
                return cid
            post = best(dev, model, "calibration", mapping=drifted)
            if post:
                oracle[f"{dev}|{model}|drift_injected"] = [{"from_iteration": 0, "config_id": b},
                                                           {"from_iteration": at, "config_id": post}]
    return {
        "device_class": {d: v.get("tier") for d, v in devices.items()},
        "best_static": best_static,
        "oracle": oracle,
        "int8_agreement_pct": agree,
        "source": "benchkit campaign-config from Phase 2 calibration records (controller=fixed)",
    }


# ---------------------------------------------------------------------------- run-level values
def energy_per_inference(df: pd.DataFrame) -> pd.DataFrame:
    """Per run: Σ energy_mj of `energy` records / number of measure inferences. Idle baseline is
    NOT subtracted here (reported separately; ADR-0014)."""
    if "energy_mj" not in df.columns:
        return pd.DataFrame(columns=[*RUN_KEYS, "energy_per_inference_mj"])
    e = _unplugged(df[(df["phase"] == "energy") & df["energy_mj"].notna()]).groupby(RUN_KEYS)["energy_mj"].sum()
    n = _measure(df).groupby(RUN_KEYS).size()
    out = (e / n).dropna().rename("energy_per_inference_mj").reset_index()
    return out


IDLE_KEYS = ["device_id", "model_id", "config_id", "session", "run_id"]


def _unplugged(df: pd.DataFrame) -> pd.DataFrame:
    """Drop energy samples taken while charging (ADR-0014: energy only unplugged). Runs are started
    over USB and then unplugged, so their first samples can be charging."""
    if "is_charging" not in df.columns:
        return df
    return df[df["is_charging"].ne(True)]


def idle_baseline(df: pd.DataFrame) -> pd.DataFrame:
    """Per idle-baseline run (``phase == 'idle'``, ADR-0014): mean power in mW = Σ energy_mj / Σ s.

    Reported next to energy per inference; it is never subtracted inside the comparisons.
    """
    cols = [*IDLE_KEYS, "idle_power_mw", "idle_seconds", "n_samples"]
    need = {"phase", "energy_mj", "energy_sample_interval_ms", *IDLE_KEYS}
    if df.empty or not need.issubset(df.columns):
        return pd.DataFrame(columns=cols)
    idle = _unplugged(df[(df["phase"] == "idle") & df["energy_mj"].notna() & df["energy_sample_interval_ms"].notna()])
    if idle.empty:
        return pd.DataFrame(columns=cols)
    g = idle.groupby(IDLE_KEYS)
    out = pd.DataFrame({
        "energy_mj": g["energy_mj"].sum(),
        "idle_seconds": g["energy_sample_interval_ms"].sum() / 1000.0,
        "n_samples": g.size(),
    }).reset_index()
    out = out[out["idle_seconds"] > 0]
    out["idle_power_mw"] = out["energy_mj"] / out["idle_seconds"]
    return out[cols]


def session_values(df: pd.DataFrame, metric: str, *, window: str = "all") -> pd.DataFrame:
    """One value per run (= session) for ``metric``: median over measure records
    (``window='last_half'`` uses the second half of each run), or energy per inference."""
    if metric == "energy_per_inference_mj":
        return energy_per_inference(df)
    m = _measure(df)
    if m.empty or metric not in m.columns:
        return pd.DataFrame(columns=[*RUN_KEYS, metric])
    if window == "last_half":
        mx = m.groupby("run_id")["iteration"].transform("max")
        m = m[m["iteration"] >= mx / 2]
    return m.groupby(RUN_KEYS)[metric].median().reset_index()


# ---------------------------------------------------------------------------- RQ-A1
def compare_controllers(df: pd.DataFrame, *, alpha: float = 0.05, min_abs_delta: float = 0.33,
                        ratio_band: tuple[float, float] = (0.95, 1.05), resamples: int = 10_000,
                        seed: int = 42, window: str = "all") -> pd.DataFrame:
    """Interaction-aware loop vs each baseline per device × model × cell × metric, on session values.
    ratio = treated / baseline (< 1 = the loop is better for latency/memory/energy). The treated controller is
    ``interaction_aware`` (schema 1.3) or ``adaptive`` (its 1.2 id); one protocol version per analysis."""
    rows = []
    for metric, family in CONTROLLER_METRICS.items():
        sv = session_values(df, metric, window=window)
        if sv.empty:
            continue
        for (dev, model, scen), g in sv.groupby(["device_id", "model_id", "scenario"]):
            x = g.loc[g.controller.isin(TREATED), metric].to_numpy(dtype=float)
            for base in BASELINES:
                y = g.loc[g.controller == base, metric].to_numpy(dtype=float)
                if x.size < 2 or y.size < 2:
                    continue
                c = compare_samples(x, y, resamples=resamples, seed=seed, equivalence_band=ratio_band)
                rows.append({"device_id": dev, "model_id": model, "scenario": scen, "metric": metric,
                             "family": family, "baseline": base, "window": window, **asdict(c)})
    out = pd.DataFrame(rows)
    if out.empty:
        return out
    out["p_holm"] = np.nan
    for idx in out.groupby("family").groups.values():
        out.loc[idx, "p_holm"] = holm(out.loc[idx, "p"].to_numpy())
    out["significant"] = out["p_holm"] < alpha
    out["practical"] = (out["delta"].abs() >= min_abs_delta) & (
        (out["ratio_lo"] > ratio_band[1]) | (out["ratio_hi"] < ratio_band[0]))
    out["equivalent"] = (out["tost_p"] < alpha) & (out["ratio_lo"] >= ratio_band[0]) & (out["ratio_hi"] <= ratio_band[1])
    return out


# ---------------------------------------------------------------------------- RQ-A2
def _obj(v) -> dict | None:
    if isinstance(v, dict):
        return v
    if isinstance(v, str) and v.startswith("{"):
        return json.loads(v)
    return None


def drift_metrics(df: pd.DataFrame, *, recovery_tolerance: float, rolling: int = 20) -> pd.DataFrame:
    """Per run: injection iteration, first detection at/after it, detection delay (inferences, ms),
    false alarms (detections before injection; all detections in steady runs) per 1,000 inferences,
    and recovery: first iteration after detection where the rolling median end_to_end_ms is within
    (1 + recovery_tolerance) × the oracle's post-injection median (same device, model, scenario)."""
    m = _measure(df).sort_values("iteration")
    if m.empty:
        return pd.DataFrame()
    rows = []
    oracle_post: dict[tuple, float] = {}
    for (dev, model, scen), g in m[m.controller == "oracle"].groupby(["device_id", "model_id", "scenario"]):
        at = _injection_at(g)
        post = g[g.iteration >= (at or 0)]["end_to_end_ms"]
        if not post.empty:
            oracle_post[(dev, model, scen)] = float(post.median())
    for keys, g in m.groupby(RUN_KEYS):
        rec = dict(zip(RUN_KEYS, keys))
        if rec["scenario"] not in ("steady", "drift_injected"):
            continue
        at = _injection_at(g) if rec["scenario"] == "drift_injected" else None
        dets = sorted((_obj(v) or {}).get("iteration") for v in g.get("drift_detected_at", pd.Series(dtype=object)).dropna())
        dets = [d for d in dets if d is not None]
        n = len(g)
        before = [d for d in dets if at is None or d < at]
        first = next((d for d in dets if at is not None and d >= at), None)
        e2e = g.set_index("iteration")["end_to_end_ms"]
        delay_inf = delay_ms = np.nan
        if first is not None:
            delay_inf = first - at
            delay_ms = float(e2e.loc[at:first - 1].sum()) if first > at else 0.0
        row = rec | {"inferences": n, "injected_at": at, "detected_at": first,
                     "false_alarms": len(before), "false_alarms_per_1000": 1000.0 * len(before) / n if n else np.nan,
                     "detection_delay_inferences": delay_inf, "detection_delay_ms": delay_ms,
                     "recovery_tolerance": recovery_tolerance}
        target = oracle_post.get((rec["device_id"], rec["model_id"], rec["scenario"]))
        rec_iter = np.nan
        if first is not None and target is not None:
            roll = e2e.loc[first:].rolling(rolling, min_periods=rolling).median()
            ok = roll[roll <= (1 + recovery_tolerance) * target]
            if not ok.empty:
                rec_iter = int(ok.index[0]) - at
        row["recovery_inferences"] = rec_iter
        rows.append(row)
    return pd.DataFrame(rows)


def _injection_at(g: pd.DataFrame) -> int | None:
    if "injection" not in g.columns:
        return None
    for v in g["injection"].dropna():
        o = _obj(v)
        if o and o.get("at_iteration") is not None:
            return int(o["at_iteration"])
    return None


# ---------------------------------------------------------------------------- RQ-A3
def overhead_metrics(df: pd.DataFrame) -> pd.DataFrame:
    """Per run: median loop_overhead_ms, median end_to_end_ms, median per-inference overhead share (%),
    number of executed switches and their median cost (ms)."""
    m = _measure(df)
    if m.empty or "loop_overhead_ms" not in m.columns:
        return pd.DataFrame()
    rows = []
    for keys, g in m.groupby(RUN_KEYS):
        ev = [o for o in (_obj(v) for v in g.get("adaptation_event", pd.Series(dtype=object)).dropna()) if o]
        costs = [o.get("switch_cost_ms") for o in ev if o.get("reason") != "initial" and o.get("switch_cost_ms") is not None]
        rows.append(dict(zip(RUN_KEYS, keys)) | {
            "loop_overhead_ms": float(g["loop_overhead_ms"].median()),
            "end_to_end_ms": float(g["end_to_end_ms"].median()),
            "overhead_share_pct": float((100 * g["loop_overhead_ms"] / g["end_to_end_ms"]).median()),
            "switches": len([o for o in ev if o.get("reason") != "initial"]),
            "switch_cost_ms_median": float(np.median(costs)) if costs else np.nan,
        })
    return pd.DataFrame(rows)


def summarize_phase2(df: pd.DataFrame) -> pd.DataFrame:
    """Median and IQR of session values per device × model × controller × scenario × metric."""
    rows = []
    for metric in [*CONTROLLER_METRICS, "loop_overhead_ms"]:
        sv = session_values(df, metric)
        if sv.empty:
            continue
        for keys, g in sv.groupby(["device_id", "model_id", "controller", "scenario"]):
            v = g[metric].to_numpy(dtype=float)
            q1, med, q3 = np.percentile(v, [25, 50, 75])
            rows.append(dict(zip(["device_id", "model_id", "controller", "scenario"], keys))
                        | {"metric": metric, "n_sessions": int(v.size), "median": med, "iqr": q3 - q1})
    return pd.DataFrame(rows)
