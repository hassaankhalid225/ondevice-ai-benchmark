"""P2-RQ1 (phenomenon): effects of uncertainty factors, alone and in pairs, on fixed configurations.

Design (ADR-0018 item 3, protocol-adaptive.yaml 2.0.0 ``factors``/``cells``/``rq1``): fixed configurations
(``controller == "fixed"``) measured in factor cells ``steady``, ``drift``, ``heat``, ``load`` and the pairs
``drift+heat``, ``drift+load``, ``heat+load``. The unit of analysis is the session (ADR-0007).

Outputs, per device × model × configuration:

* ``cell_summary``: per cell, the median of session medians and of session p95s of ``end_to_end_ms``, the
  bootstrap 95 % CI of the session-p95 statistic, and whether the cell violates the requirement bound
  (CI lower limit above the bound, ADR-0018 item 4).
* ``interactions``: per pair (A, B), the interaction contrast on log medians
  ``I = log m(AB) - log m(A) - log m(B) + log m(steady)`` with a bootstrap CI (sessions resampled within each
  of the four cells, which are independent), and the "relevant interaction" flag: the pair cell violates the
  bound while neither single-factor cell does. A stricter flag, ``singles_clear``, also requires the CI upper
  limit of both single cells to be at or below the bound (the single cells clearly meet it).
  Secondary (ADR-0020, the second clause of the TAAS 2026 relevance definition, "or makes such crossing
  substantially more likely"): ``more_likely_diff``, the share of pair-cell sessions whose p95 is above the bound
  minus the larger single-cell share, with a bootstrap CI. It is reported, never used to label a pair relevant.
  ``I`` near 0 means the effects combine multiplicatively (no super- or sub-additivity on the log scale); it does
  not mean "no interaction": an additive combination can still cross the bound.
* ``best_config``: per device × model × cell, the configuration with the lowest median, and whether it differs
  from the one in ``steady`` (H-P2.1a).

* ``pilot_bounds``: the pre-registered rule for the requirement bound (ADR-0019): per device × model,
  ``multiplier`` × the p95 of ``end_to_end_ms`` in the steady cell of the default configuration (``cpudef_*``)
  of the pilot session, rounded up to a multiple of 5 ms. The pilot is a dev run and is never analysed otherwise.

Bounds are ``{model_id: ms}`` (one bound for every device) or ``{model_id: {device_id: ms}}`` (ADR-0019).

All functions are pure and work on a DataFrame of raw records (``benchkit.io``). Records of more than one
protocol version are refused (CLAUDE.md rule 6).
"""

from __future__ import annotations

import math
from itertools import combinations

import numpy as np
import pandas as pd

from .validate import scenario_factor_set

Bounds = dict[str, float | dict[str, float]]

FACTORS = ("drift", "heat", "load")
PAIRS = [f"{a}+{b}" for a, b in combinations(FACTORS, 2)]  # drift+heat, drift+load, heat+load
GROUP = ["device_id", "model_id", "config_id"]
_EMPTY_SESS = ["device_id", "model_id", "config_id", "scenario", "session", "median_ms", "p95_ms", "n"]


def factorial_records(df: pd.DataFrame) -> pd.DataFrame:
    """Measured, ok records of fixed-configuration runs in factor cells (not calibration, not idle)."""
    need = {"controller", "scenario", "phase", "status", "end_to_end_ms", "config_id"}
    if df.empty or not need <= set(df.columns):
        return df.iloc[0:0]
    if "protocol_version" in df.columns:
        versions = sorted(df["protocol_version"].dropna().astype(str).unique())
        if any("-dev" in v for v in versions):
            raise ValueError("development records (protocol_version *-dev) found: never analyse them")
        if len(versions) > 1:
            raise ValueError(f"records of several protocol versions {versions}: never pooled (CLAUDE.md rule 6)")
    cells = df["scenario"].astype(str).map(lambda s: s != "calibration" and scenario_factor_set(s) is not None)
    m = df[(df["controller"] == "fixed") & cells & (df["phase"] == "measure") & (df["status"] == "ok")]
    return m[m["end_to_end_ms"].notna()]


def session_stats(df: pd.DataFrame) -> pd.DataFrame:
    """Median, p95 and count of ``end_to_end_ms`` per device × model × config × cell × session."""
    m = factorial_records(df)
    if m.empty:
        return pd.DataFrame(columns=_EMPTY_SESS)
    g = m.groupby(GROUP + ["scenario", "session"])["end_to_end_ms"]
    out = pd.DataFrame({"median_ms": g.median(), "p95_ms": g.quantile(0.95), "n": g.size()}).reset_index()
    return out[_EMPTY_SESS]


def _boot_median(x: np.ndarray, rng: np.random.Generator, resamples: int) -> np.ndarray:
    return np.median(x[rng.integers(0, x.size, size=(resamples, x.size))], axis=1)


def _ci(samples: np.ndarray) -> tuple[float, float]:
    lo, hi = np.percentile(samples, [2.5, 97.5])
    return float(lo), float(hi)


def bound_for(bounds: Bounds | None, model: str, device: str) -> float | None:
    """Device-specific bound first, then a model-wide one; None while TBD."""
    b = (bounds or {}).get(model)
    if isinstance(b, dict):
        v = b.get(device)
        return None if v is None else float(v)
    return None if b is None else float(b)


def cell_summary(sess: pd.DataFrame, bounds: Bounds | None = None, *, resamples: int = 10_000,
                 seed: int = 42) -> pd.DataFrame:
    """Per device × model × config × cell: medians, session-p95 statistic with bootstrap CI, violation flag.

    ``violated`` is None when the model has no bound (TBD); otherwise True iff the CI lower limit of the
    median session p95 is above the bound.
    """
    rows = []
    for (dev, model, cfg, cell), g in sess.groupby(GROUP + ["scenario"], sort=True):
        p95 = g["p95_ms"].to_numpy(float)
        rng = np.random.default_rng(seed)
        lo, hi = _ci(_boot_median(p95, rng, resamples))
        bound = bound_for(bounds, model, dev)
        rows.append({
            "device_id": dev, "model_id": model, "config_id": cfg, "scenario": cell,
            "factors": "+".join(f for f in FACTORS if f in scenario_factor_set(cell)) or "none",
            "sessions": len(g), "median_ms": float(np.median(g["median_ms"])), "p95_ms": float(np.median(p95)),
            "p95_ci_low": lo, "p95_ci_high": hi, "bound_ms": bound,
            "violated": None if bound is None else bool(lo > bound),
            "clearly_meets": None if bound is None else bool(hi <= bound),
            "share_above_bound": None if bound is None else float(np.mean(p95 > bound)),
        })
    return pd.DataFrame(rows)


def interaction_contrast(steady: np.ndarray, a: np.ndarray, b: np.ndarray, ab: np.ndarray, *,
                         resamples: int = 10_000, seed: int = 42) -> tuple[float, float, float]:
    """``I = log m(AB) - log m(A) - log m(B) + log m(steady)`` on session medians, with a percentile bootstrap
    95 % CI (sessions resampled independently in each cell). I > 0: the pair costs more than the two single
    effects combined (multiplicatively); I < 0: sub-additive (one factor masks the other)."""
    for x in (steady, a, b, ab):
        if x.size == 0 or np.any(x <= 0):
            raise ValueError("each cell needs >= 1 session with positive medians")
    point = float(np.log(np.median(ab)) - np.log(np.median(a)) - np.log(np.median(b)) + np.log(np.median(steady)))
    rng = np.random.default_rng(seed)
    boot = (np.log(_boot_median(ab, rng, resamples)) - np.log(_boot_median(a, rng, resamples))
            - np.log(_boot_median(b, rng, resamples)) + np.log(_boot_median(steady, rng, resamples)))
    lo, hi = _ci(boot)
    return point, lo, hi


def more_likely(a_p95: np.ndarray, b_p95: np.ndarray, ab_p95: np.ndarray, bound: float, *,
                resamples: int = 10_000, seed: int = 42) -> tuple[float, float, float]:
    """Secondary relevance measure (ADR-0020): share of pair-cell sessions with p95 above ``bound`` minus the
    larger of the two single-cell shares, with a percentile bootstrap 95 % CI (sessions resampled independently
    in each cell). Positive: the pair makes crossing the bound more likely than either factor alone."""
    for x in (a_p95, b_p95, ab_p95):
        if x.size == 0:
            raise ValueError("each cell needs >= 1 session")
    point = float(np.mean(ab_p95 > bound) - max(np.mean(a_p95 > bound), np.mean(b_p95 > bound)))
    rng = np.random.default_rng(seed)

    def boot_share(x: np.ndarray) -> np.ndarray:
        return np.mean(x[rng.integers(0, x.size, size=(resamples, x.size))] > bound, axis=1)

    boot = boot_share(ab_p95) - np.maximum(boot_share(a_p95), boot_share(b_p95))
    lo, hi = _ci(boot)
    return point, lo, hi


def interactions(sess: pd.DataFrame, summary: pd.DataFrame, *, resamples: int = 10_000,
                 seed: int = 42) -> pd.DataFrame:
    """One row per device × model × config × pair for which steady, both singles and the pair were measured."""
    viol = {tuple(r[k] for k in GROUP + ["scenario"]): r for r in summary.to_dict("records")}
    rows = []
    for key, g in sess.groupby(GROUP, sort=True):
        by_cell = {c: x["median_ms"].to_numpy(float) for c, x in g.groupby("scenario")}
        p95_cell = {c: x["p95_ms"].to_numpy(float) for c, x in g.groupby("scenario")}
        for pair in PAIRS:
            a, b = pair.split("+")
            if not all(c in by_cell for c in ("steady", a, b, pair)):
                continue
            i, lo, hi = interaction_contrast(by_cell["steady"], by_cell[a], by_cell[b], by_cell[pair],
                                             resamples=resamples, seed=seed)
            sa, sb, sab = (viol[(*key, c)] for c in (a, b, pair))
            known = sab["violated"] is not None
            ml = (more_likely(p95_cell[a], p95_cell[b], p95_cell[pair], float(sab["bound_ms"]),
                              resamples=resamples, seed=seed) if known else (None, None, None))
            rows.append({
                **dict(zip(GROUP, key)), "pair": pair, "I": i, "I_ci_low": lo, "I_ci_high": hi,
                "I_ratio": float(np.exp(i)),
                "kind": "super-additive" if lo > 0 else "sub-additive" if hi < 0 else "additive (CI includes 0)",
                "pair_violated": sab["violated"], "a_violated": sa["violated"], "b_violated": sb["violated"],
                "relevant_interaction": (bool(sab["violated"] and not sa["violated"] and not sb["violated"])
                                         if known else None),
                "singles_clear": bool(sa["clearly_meets"] and sb["clearly_meets"]) if known else None,
                "more_likely_diff": ml[0], "more_likely_ci_low": ml[1], "more_likely_ci_high": ml[2],
            })
    return pd.DataFrame(rows)


def best_config(summary: pd.DataFrame) -> pd.DataFrame:
    """Per device × model × cell: lowest-median configuration and whether it differs from steady's."""
    if summary.empty:
        return pd.DataFrame(columns=["device_id", "model_id", "scenario", "best_config", "best_median_ms",
                                     "steady_best_config", "differs_from_steady"])
    best = (summary.sort_values(["median_ms", "config_id"])
            .groupby(["device_id", "model_id", "scenario"], as_index=False).first()
            [["device_id", "model_id", "scenario", "config_id", "median_ms"]]
            .rename(columns={"config_id": "best_config", "median_ms": "best_median_ms"}))
    steady = best[best["scenario"] == "steady"][["device_id", "model_id", "best_config"]].rename(
        columns={"best_config": "steady_best_config"})
    out = best.merge(steady, on=["device_id", "model_id"], how="left")
    out["differs_from_steady"] = out.apply(
        lambda r: None if pd.isna(r["steady_best_config"]) else r["best_config"] != r["steady_best_config"], axis=1)
    return out


def bounds_from_protocol(protocol: dict) -> Bounds:
    """``requirement.p95_bound_ms`` as {model_id: ms} or {model_id: {device_id: ms}}; empty while TBD."""
    b = (protocol.get("requirement") or {}).get("p95_bound_ms")
    if not isinstance(b, dict):
        return {}
    out: Bounds = {}
    for k, v in b.items():
        if isinstance(v, dict):
            out[str(k)] = {str(d): float(x) for d, x in v.items() if x is not None}
        elif v is not None:
            out[str(k)] = float(v)
    return out


def pilot_bounds(df: pd.DataFrame, *, multiplier: float = 1.5, round_to_ms: float = 5.0,
                 default_prefix: str = "cpudef_", session: int | None = None, models: list[str] | None = None,
                 protocol_version: str | None = None) -> pd.DataFrame:
    """Requirement bound per device × model from pilot runs (ADR-0019 rule).

    Uses measured, ok records of ``controller == "fixed"`` in the ``steady`` cell whose ``config_id`` starts with
    ``default_prefix``. Per device × model: the p95 of ``end_to_end_ms`` per session, the largest over sessions
    (conservative if the pilot had more than one), × ``multiplier``, rounded up to a multiple of ``round_to_ms``.
    Accepts dev records (the pilot is a dev run), but only of one protocol version. ``session``, ``models`` and
    ``protocol_version`` select the pilot among other dev runs in the same folder.
    """
    cols = ["device_id", "model_id", "config_id", "pilot_sessions", "pilot_p95_ms", "multiplier", "bound_ms"]
    need = {"controller", "scenario", "phase", "status", "end_to_end_ms", "config_id", "device_id", "model_id",
            "session"}
    if df.empty or not need <= set(df.columns):
        return pd.DataFrame(columns=cols)
    if session is not None:
        df = df[df["session"] == session]
    if models is not None:
        df = df[df["model_id"].isin(models)]
    if protocol_version is not None and "protocol_version" in df.columns:
        df = df[df["protocol_version"].astype(str) == protocol_version]
    if "protocol_version" in df.columns and df["protocol_version"].dropna().astype(str).nunique() > 1:
        raise ValueError("pilot records of several protocol versions: use one pilot of the current protocol")
    m = df[(df["controller"] == "fixed") & (df["scenario"] == "steady") & (df["phase"] == "measure")
           & (df["status"] == "ok") & df["config_id"].astype(str).str.startswith(default_prefix)
           & df["end_to_end_ms"].notna()]
    rows = []
    for (dev, model, cfg), g in m.groupby(["device_id", "model_id", "config_id"], sort=True):
        p95 = g.groupby("session")["end_to_end_ms"].quantile(0.95)
        top = float(p95.max())
        rows.append({"device_id": dev, "model_id": model, "config_id": cfg, "pilot_sessions": int(p95.size),
                     "pilot_p95_ms": top, "multiplier": multiplier,
                     "bound_ms": float(math.ceil(multiplier * top / round_to_ms) * round_to_ms)})
    return pd.DataFrame(rows, columns=cols)


def bounds_yaml_map(pilot: pd.DataFrame) -> dict[str, dict[str, float]]:
    """``pilot_bounds`` rows as the ``requirement.p95_bound_ms`` mapping {model_id: {device_id: ms}}."""
    out: dict[str, dict[str, float]] = {}
    for r in pilot.to_dict("records"):
        out.setdefault(r["model_id"], {})[r["device_id"]] = r["bound_ms"]
    return out


def analyze_rq1(df: pd.DataFrame, protocol: dict, *, bounds: Bounds | None = None
                ) -> dict[str, pd.DataFrame]:
    """All P2-RQ1 tables. ``bounds`` overrides the protocol (exploratory use only, never in the paper)."""
    a = protocol.get("analysis", {})
    resamples, seed = int(a.get("bootstrap_resamples", 10_000)), int(a.get("bootstrap_seed", 42))
    sess = session_stats(df)
    summ = cell_summary(sess, bounds if bounds is not None else bounds_from_protocol(protocol),
                        resamples=resamples, seed=seed)
    return {
        "rq1_sessions": sess,
        "rq1_cells": summ,
        "rq1_interactions": interactions(sess, summ, resamples=resamples, seed=seed) if not summ.empty
        else pd.DataFrame(),
        "rq1_best_config": best_config(summ),
    }
