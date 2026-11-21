"""Phase 2 figures and LaTeX tables for `paper-phase2/` (elsarticle). Generated only, never hand-edited."""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from .figures import _short_device, _short_model, _style

ELS_COL_IN = 3.54   # Elsevier single column (90 mm)
ELS_DBL_IN = 7.48   # Elsevier double column (190 mm)
BASELINE_MARKERS = {"default": ("o", "#D55E00"), "best_static": ("s", "#0072B2"), "oracle": ("^", "#009E73")}
METRIC_LABELS = {
    "end_to_end_ms": "End-to-end latency ratio (adaptive / baseline)",
    "pss_mb": "PSS ratio (adaptive / baseline)",
    "energy_per_inference_mj": "Energy per inference ratio (adaptive / baseline)",
}


def _tex(s: object) -> str:
    return str(s).replace("_", r"\_")


def controller_forest(comps: pd.DataFrame, metric: str, out: Path) -> Path | None:
    """Median ratio adaptive / baseline with 95% bootstrap CI per device × model × scenario."""
    d = comps[comps["metric"] == metric].copy()
    if d.empty:
        return None
    _style()
    d = d.sort_values(["device_id", "model_id", "scenario", "baseline"]).reset_index(drop=True)
    groups = d[["device_id", "model_id", "scenario"]].drop_duplicates().reset_index(drop=True)
    fig, ax = plt.subplots(figsize=(ELS_COL_IN, max(1.6, 0.3 * len(groups) + 1.0)))
    offsets = {b: o for b, o in zip(BASELINE_MARKERS, (-0.2, 0.0, 0.2))}
    for gi, g in groups.iterrows():
        y = len(groups) - 1 - gi
        sub = d[(d.device_id == g.device_id) & (d.model_id == g.model_id) & (d.scenario == g.scenario)]
        for r in sub.itertuples():
            mk, col = BASELINE_MARKERS[r.baseline]
            ax.errorbar([r.ratio], [y + offsets[r.baseline]],
                        xerr=[[max(0.0, r.ratio - r.ratio_lo)], [max(0.0, r.ratio_hi - r.ratio)]],
                        fmt=mk, color=col, ms=3.5, elinewidth=1, capsize=2,
                        mfc=col if r.practical else "white", label=r.baseline.replace("_", "-"))
    handles, labels = ax.get_legend_handles_labels()
    uniq = dict(zip(labels, handles))
    ax.legend(uniq.values(), uniq.keys(), frameon=False, ncols=3, fontsize=6.5, loc="lower left", bbox_to_anchor=(0, 1.01))
    ax.axvline(1.0, color="black", lw=0.8)
    ax.axvspan(0.95, 1.05, color="#E0E0E0", zorder=0, lw=0)
    ax.set_yticks(np.arange(len(groups))[::-1],
                  [f"{_short_device(g.device_id)} · {_short_model(g.model_id)} · {g.scenario}" for g in groups.itertuples()])
    ax.set_xlabel(METRIC_LABELS.get(metric, metric))
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out)
    plt.close(fig)
    return out


def controller_table(comps: pd.DataFrame, metric: str, out: Path) -> Path | None:
    d = comps[comps["metric"] == metric]
    if d.empty:
        return None
    lines = [r"\begin{tabular}{lllllrrl}", r"\toprule",
             r"Device & Model & Scenario & Baseline & Adaptive & Baseline & Ratio [95\% CI] & $\delta$ / $p_{\mathrm{Holm}}$ \\",
             r"\midrule"]
    for r in d.sort_values(["device_id", "model_id", "scenario", "baseline"]).itertuples():
        p = "$<$0.001" if r.p_holm < 0.001 else f"{r.p_holm:.3f}"
        lines.append(f"{_tex(_short_device(r.device_id))} & {_tex(_short_model(r.model_id))} & {_tex(r.scenario)} & "
                     f"{_tex(r.baseline)} & {r.median_x:.2f} & {r.median_y:.2f} & "
                     f"{r.ratio:.2f} [{r.ratio_lo:.2f}, {r.ratio_hi:.2f}] & {r.delta:+.2f} / {p} \\\\")
    lines += [r"\bottomrule", r"\end{tabular}"]
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return out


def drift_table(drift: pd.DataFrame, out: Path) -> Path | None:
    """Detection delay, false alarms and recovery: median [min, max] over sessions per device × model × controller."""
    d = drift[drift["scenario"] == "drift_injected"] if not drift.empty else drift
    if d.empty:
        return None

    def span(s: pd.Series) -> str:
        s = s.dropna()
        return "--" if s.empty else f"{s.median():.0f} [{s.min():.0f}, {s.max():.0f}]"

    lines = [r"\begin{tabular}{lllrrrr}", r"\toprule",
             r"Device & Model & Controller & Detected & Delay (inf.) & Delay (ms) & Recovery (inf.) \\", r"\midrule"]
    for (dev, model, ctrl), g in d.groupby(["device_id", "model_id", "controller"]):
        lines.append(f"{_tex(_short_device(dev))} & {_tex(_short_model(model))} & {_tex(ctrl)} & "
                     f"{int(g['detected_at'].notna().sum())}/{len(g)} & {span(g['detection_delay_inferences'])} & "
                     f"{span(g['detection_delay_ms'])} & {span(g['recovery_inferences'])} \\\\")
    lines += [r"\bottomrule", r"\end{tabular}"]
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return out


def overhead_table(over: pd.DataFrame, out: Path) -> Path | None:
    if over.empty:
        return None
    lines = [r"\begin{tabular}{lllrrr}", r"\toprule",
             r"Device & Model & Controller & Loop (ms) & Share (\%) & Switches \\", r"\midrule"]
    for (dev, model, ctrl), g in over.groupby(["device_id", "model_id", "controller"]):
        lines.append(f"{_tex(_short_device(dev))} & {_tex(_short_model(model))} & {_tex(ctrl)} & "
                     f"{g['loop_overhead_ms'].median():.3f} & {g['overhead_share_pct'].median():.2f} & "
                     f"{g['switches'].median():.0f} \\\\")
    lines += [r"\bottomrule", r"\end{tabular}"]
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return out


def make_all_phase2(comps: pd.DataFrame, drift: pd.DataFrame, over: pd.DataFrame,
                    figures_dir: Path, tables_dir: Path) -> list[Path]:
    made: list[Path | None] = []
    for metric in METRIC_LABELS:
        key = metric.removesuffix("_ms").replace("_", "-")
        if not comps.empty:
            made.append(controller_forest(comps, metric, figures_dir / f"rqa1-{key}-ratio.pdf"))
            made.append(controller_table(comps, metric, tables_dir / f"rqa1-{key}.tex"))
    made.append(drift_table(drift, tables_dir / "rqa2-drift.tex"))
    made.append(overhead_table(over, tables_dir / "rqa3-overhead.tex"))
    return [p for p in made if p is not None]
