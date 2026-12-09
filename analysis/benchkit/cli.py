"""Command-line entry point: ``python -m benchkit <command>``."""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

import pandas as pd
import yaml

from . import (
    APP_ASSETS_DIR,
    EXCLUSIONS_PATH,
    FIGURES_DIR,
    PHASE2_FIGURES_DIR,
    PHASE2_PROCESSED_DIR,
    PHASE2_RAW_DIR,
    PHASE2_TABLES_DIR,
    PROCESSED_DIR,
    PROTOCOL_PATH,
    RAW_DIR,
    TABLES_DIR,
)
from . import phase2 as p2
from .compare import compare_all
from .figures import make_all
from .io import apply_exclusions, load_exclusions, load_raw
from .knowledge_base import build_knowledge_base, load_bundled_runtime, load_devices
from .paper_macros import phase1_macros, render
from .phase2_figures import make_all_phase2
from .protocol import load_adaptive_protocol, unresolved_for, unresolved_parameters
from .runner import get_connected_devices, inspect_device, install_apks, preflight_check, run_session
from .summarize import summarize
from .validate import validate_tree


def _load(raw: Path) -> pd.DataFrame:
    df = load_raw(raw)
    if df.empty:
        print(f"No data found under {raw}. Collect data first (skill: run-experiment).")
        sys.exit(0)
    if "synthetic" in df.columns and df["synthetic"].fillna(False).astype(bool).any() and raw.resolve() == RAW_DIR.resolve():
        sys.exit("Refusing to analyse: synthetic records found in data/raw (see CLAUDE.md rule 7).")
    kept, excluded = apply_exclusions(df, load_exclusions(EXCLUSIONS_PATH))
    print(f"Loaded {len(df):,} records; excluded {len(excluded):,} (data/exclusions.yaml).")
    phase1 = p2.select_phase1(kept)
    if len(phase1) != len(kept):
        print(f"Skipped {len(kept) - len(phase1):,} Phase 2 records (never pooled with Phase 1, ADR-0011).")
    return phase1


def _load_phase2(raw: Path) -> pd.DataFrame:
    df = load_raw(raw)
    if df.empty:
        return df
    if "synthetic" in df.columns and df["synthetic"].fillna(False).astype(bool).any() and \
            raw.resolve().is_relative_to(RAW_DIR.resolve()):
        sys.exit("Refusing to analyse: synthetic records found in data/raw (see CLAUDE.md rule 7).")
    kept, excluded = apply_exclusions(df, load_exclusions(EXCLUSIONS_PATH))
    out = p2.select_phase2(kept)
    print(f"Loaded {len(out):,} Phase 2 records; excluded {len(excluded):,} (data/exclusions.yaml).")
    return out


def _write_json(obj: dict, *paths: Path) -> None:
    import json

    text = json.dumps(obj, indent=1, ensure_ascii=False) + "\n"
    for p in paths:
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8", newline="\n")
        print(f"Wrote {p}")


def cmd_export_protocol(args: argparse.Namespace) -> int:
    proto = p2.export_protocol()
    tbd = unresolved_parameters(proto)
    if tbd:
        rq1_tbd = unresolved_for(proto, "factorial")
        print(f"Note: {len(tbd)} unresolved (TBD) parameters; the app refuses campaign runs that use them "
              f"(P2-RQ1 factorial runs: {len(rq1_tbd)}{': ' + ', '.join(rq1_tbd) if rq1_tbd else ''}).")
    _write_json(proto, Path(args.out))
    return 0


def cmd_knowledge_base(args: argparse.Namespace) -> int:
    kb = build_knowledge_base(_load(Path(args.root)), load_devices(), load_bundled_runtime())
    print(f"{len(kb['entries'])} entries, {len(kb['switch_costs'])} switch costs, "
          f"{kb['provenance']['n_source_files']} source files.")
    _write_json(kb, Path(args.out), *([Path(args.app_copy)] if args.app_copy else []))
    return 0


def cmd_campaign_config(args: argparse.Namespace) -> int:
    root = Path(args.root)
    df = _load_phase2(root) if root.exists() else pd.DataFrame()
    cfg = p2.campaign_config(df, load_adaptive_protocol(), load_devices())
    print(f"best_static: {len(cfg['best_static'])}, oracle schedules: {len(cfg['oracle'])}")
    _write_json(cfg, Path(args.out), *([Path(args.app_copy)] if args.app_copy else []))
    return 0


def cmd_export_models(args: argparse.Namespace) -> int:
    import json

    from . import phase2_models as pm

    manifest = pm.load_manifest(Path(args.manifest))
    lock = json.loads(Path(args.lock).read_text(encoding="utf-8")) if args.lock else None
    catalog, notes = pm.build_models_json(manifest, lock)
    for n in notes:
        print(f"Note: {n}")
    if args.sync:
        inputs_manifest = None
        if pm.INPUTS_MANIFEST.exists():
            inputs_manifest = yaml.safe_load(pm.INPUTS_MANIFEST.read_text(encoding="utf-8"))
        else:
            print(f"Note: {pm.INPUTS_MANIFEST} not found; input SHA-256 not checked")
        copied = pm.sync_assets(manifest, Path(args.model_dir), Path(args.input_dir), inputs_manifest=inputs_manifest)
        print(f"Copied {len(copied)} files into {pm.APP}")
    _write_json(catalog, Path(args.out))
    return 0


def cmd_phase1_macros(args: argparse.Namespace) -> int:
    raw = load_raw(Path(args.root))
    raw = p2.select_phase1(raw)
    kept, _ = apply_exclusions(raw, load_exclusions(EXCLUSIONS_PATH))
    sessions = int(kept.groupby("device_id")["session"].nunique().sum())
    macros = phase1_macros(pd.read_csv(args.summary), pd.read_csv(args.comparisons), n_raw=len(raw),
                           n_kept=len(kept), n_files=int(raw["source_file"].nunique()), n_sessions=sessions,
                           n_devices=int(kept["device_id"].nunique()))
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(render(macros), encoding="utf-8", newline="\n")
    print(f"Wrote {len(macros)} macros to {out}")
    return 0


def cmd_phase2_analyze(args: argparse.Namespace) -> int:
    proto = load_adaptive_protocol()
    a = proto.get("analysis", {})
    pe = a.get("practical_effect", {})
    df = _load_phase2(Path(args.root)) if Path(args.root).exists() else pd.DataFrame()
    if df.empty:
        print(f"No Phase 2 data under {args.root}. Collect data first (EXP-003).")
        return 0
    out = Path(args.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    comps = p2.compare_controllers(df, alpha=a.get("alpha", 0.05), min_abs_delta=pe.get("min_abs_cliffs_delta", 0.33),
                                   ratio_band=tuple(pe.get("median_ratio_band", (0.95, 1.05))),
                                   resamples=a.get("bootstrap_resamples", 10_000), seed=a.get("bootstrap_seed", 42))
    drift = p2.drift_metrics(df, recovery_tolerance=args.recovery_tolerance)
    over = p2.overhead_metrics(df)
    for name, frame in (("summary", p2.summarize_phase2(df)), ("controller_comparisons", comps),
                        ("drift_metrics", drift), ("overhead_metrics", over),
                        ("idle_baseline", p2.idle_baseline(df))):
        frame.to_csv(out / f"{name}.csv", index=False)
        print(f"Wrote {len(frame)} rows → {out / f'{name}.csv'}")
    for p in make_all_phase2(comps, drift, over, Path(args.figures), Path(args.tables)):
        print(f"Wrote {p}")
    return 0


def cmd_rq1_analyze(args: argparse.Namespace) -> int:
    from . import rq1

    proto = load_adaptive_protocol()
    root = Path(args.root)
    df = _load_phase2(root) if root.exists() else pd.DataFrame()
    if df.empty:
        print(f"No Phase 2 data under {root}. Collect P2-RQ1 factorial runs first (EXP-003).")
        return 0
    bounds = None
    if args.bound:
        bounds = {}
        for b in args.bound:
            key, ms = b.split("=", 1)
            model, _, device = key.partition("@")
            if device:
                prev = bounds.get(model)
                bounds[model] = {**(prev if isinstance(prev, dict) else {}), device: float(ms)}
            else:
                bounds[model] = float(ms)
        print(f"[WARN] exploratory bounds {bounds} override the protocol: not pre-registered, never for the paper")
    tables = rq1.analyze_rq1(df, proto, bounds=bounds)
    out = Path(args.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    for name, frame in tables.items():
        frame.to_csv(out / f"{name}.csv", index=False)
        print(f"Wrote {len(frame)} rows → {out / f'{name}.csv'}")
    return 0


def cmd_rq1_pilot_bounds(args: argparse.Namespace) -> int:
    """ADR-0019: requirement bound per device × model from the pilot session (a dev run, not analysed otherwise)."""
    from . import rq1

    df = load_raw(Path(args.root))
    if df.empty:
        print(f"No pilot records under {args.root}.")
        return 0
    proto = load_adaptive_protocol()
    session = args.session if args.session is not None else int((proto.get("rq1") or {}).get("pilot_session", 90))
    version = f"{proto['version']}-dev"
    models = [m for m in proto.get("models") or [] if m]
    table = rq1.pilot_bounds(df, multiplier=args.multiplier, session=session, models=models or None,
                             protocol_version=version)
    print(f"Pilot: session {session}, protocol_version {version}, models {models}")
    if table.empty:
        print("No steady-cell records of a cpudef_* configuration (controller fixed) in the pilot.")
        return 0
    print(table.to_string(index=False))
    print("\nPaste into benchmark-spec/protocol-adaptive.yaml (requirement.p95_bound_ms), with the date and ADR:")
    print(yaml.safe_dump({"p95_bound_ms": rq1.bounds_yaml_map(table)}, sort_keys=True))
    out = Path(args.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    table.to_csv(out / "rq1_pilot_bounds.csv", index=False)
    print(f"Wrote {out / 'rq1_pilot_bounds.csv'}")
    return 0


def cmd_phase2_run(args: argparse.Namespace) -> int:
    from .runner_phase2 import run_phase2_session

    n_bad = run_phase2_session(
        args.device, args.session, mode=args.mode, models=args.models, serial=args.serial,
        controllers=args.controllers, scenarios=args.scenarios, config_ids=args.config_ids,
        install=args.install, dev=args.dev, cooldown_s=args.cooldown, dry_run=args.dry_run,
    )
    return 1 if n_bad else 0


def cmd_phase2_pull(args: argparse.Namespace) -> int:
    from .runner_phase2 import pull, validate_paths

    rep = pull(args.device, args.serial, dev=args.dev)
    bad = validate_paths(rep.new)
    return 1 if (bad or rep.conflicts) else 0


def _analysis_cfg() -> dict:
    return (yaml.safe_load(PROTOCOL_PATH.read_text(encoding="utf-8")) or {}).get("analysis", {})


def cmd_validate(args: argparse.Namespace) -> int:
    reports = validate_tree(Path(args.root), allow_synthetic=args.allow_synthetic)
    if not reports:
        print(f"No .jsonl files under {args.root} (nothing to validate).")
        return 0
    bad = [r for r in reports if not r.ok]
    for r in reports:
        print(f"{'OK  ' if r.ok else 'FAIL'} {r.path} ({r.n_records} records)")
        for e in r.errors:
            print(f"      - {e}")
    print(f"\n{len(reports) - len(bad)}/{len(reports)} files valid.")
    return 1 if bad else 0


def cmd_summarize(args: argparse.Namespace) -> int:
    out = summarize(_load(Path(args.root)))
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    out.to_csv(args.out, index=False)
    print(f"Wrote {len(out)} rows → {args.out}")
    return 0


def cmd_compare(args: argparse.Namespace) -> int:
    a = _analysis_cfg()
    pe = a.get("practical_effect", {})
    out = compare_all(_load(Path(args.root)), alpha=a.get("alpha", 0.05),
                      min_abs_delta=pe.get("min_abs_cliffs_delta", 0.33),
                      ratio_band=tuple(pe.get("median_ratio_band", (0.95, 1.05))),
                      resamples=a.get("bootstrap_resamples", 10_000), seed=a.get("bootstrap_seed", 42))
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    out.to_csv(args.out, index=False)
    print(f"Wrote {len(out)} comparisons → {args.out}")
    return 0


def cmd_figures(args: argparse.Namespace) -> int:
    summary = pd.read_csv(args.summary)
    comps = pd.read_csv(args.comparisons)
    for p in make_all(summary, comps, Path(args.figures), Path(args.tables)):
        print(f"Wrote {p}")
    return 0


def cmd_devices(args: argparse.Namespace) -> int:
    devices = get_connected_devices()
    if not devices:
        print("No ADB devices connected.")
        return 0
    print(f"Connected devices ({len(devices)}):")
    for d in devices:
        print(f"  - Serial: {d['serial']} ({d['state']}) | {d['info']}")
        try:
            info = inspect_device(d['serial'])
            print(f"    Suggested ID: {info['device_id']}")
            print(f"    Hardware: SoC={info['soc']}, RAM={info['ram']}, OS={info['os']}")
            print(f"    Markdown Row: | `{info['device_id']}` | <tier> | {info['model']} | {info['soc']} | {info['ram']} | {info['os']} | Hassaan | ready |")
        except (RuntimeError, subprocess.SubprocessError, KeyError, OSError) as e:
            print(f"    Inspection failed: {e}")
    return 0


def cmd_install(args: argparse.Namespace) -> int:
    install_apks(serial=args.serial)
    return 0


def cmd_check(args: argparse.Namespace) -> int:
    ok = preflight_check(serial=args.serial)
    return 0 if ok else 1


def cmd_run(args: argparse.Namespace) -> int:
    run_session(
        session=args.session,
        device_id=args.device,
        serial=args.serial,
        threads=args.threads,
        cpu_only=args.cpu_only,
        loader=args.loader,
        arm=args.arm,
        platform_filter=args.platform,
    )
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="benchkit", description=__doc__)
    sub = p.add_subparsers(dest="cmd", required=True)

    v = sub.add_parser("validate", help="schema-check raw JSONL files")
    v.add_argument("root", nargs="?", default=str(RAW_DIR))
    v.add_argument("--allow-synthetic", action="store_true", help="only for test fixtures")
    v.set_defaults(func=cmd_validate)

    s = sub.add_parser("summarize", help="robust per-config summaries")
    s.add_argument("root", nargs="?", default=str(RAW_DIR))
    s.add_argument("--out", default=str(PROCESSED_DIR / "summary.csv"))
    s.set_defaults(func=cmd_summarize)

    c = sub.add_parser("compare", help="Flutter vs native statistical comparisons")
    c.add_argument("root", nargs="?", default=str(RAW_DIR))
    c.add_argument("--out", default=str(PROCESSED_DIR / "comparisons.csv"))
    c.set_defaults(func=cmd_compare)

    f = sub.add_parser("figures", help="paper figures + LaTeX tables")
    f.add_argument("--summary", default=str(PROCESSED_DIR / "summary.csv"))
    f.add_argument("--comparisons", default=str(PROCESSED_DIR / "comparisons.csv"))
    f.add_argument("--figures", default=str(FIGURES_DIR))
    f.add_argument("--tables", default=str(TABLES_DIR))
    f.set_defaults(func=cmd_figures)

    dev = sub.add_parser("devices", help="list and inspect connected ADB devices")
    dev.set_defaults(func=cmd_devices)

    chk = sub.add_parser("check", help="pre-flight device environment check")
    chk.add_argument("--serial", "-s", default=None, help="device serial")
    chk.set_defaults(func=cmd_check)

    inst = sub.add_parser("install", help="deploy release APKs to connected device")
    inst.add_argument("--serial", "-s", default=None, help="device serial")
    inst.set_defaults(func=cmd_install)

    r = sub.add_parser("run", help="orchestrate automated experiment session on device")
    r.add_argument("--device", "-d", required=True, help="registered device_id (e.g. dev-infinix-x650c)")
    r.add_argument("--session", "-k", type=int, default=1, help="session index (1..8)")
    r.add_argument("--serial", "-s", default=None, help="device serial")
    r.add_argument("--threads", "-t", type=int, default=4, help="explicit CPU/XNNPACK thread count (e.g. 1 or 4)")
    r.add_argument("--cpu-only", action="store_true", help="run only CPU delegate (6 model x precision configs)")
    r.add_argument("--loader", choices=["asset", "file"], default="asset", help="Flutter model loader mode (asset=fromBuffer calloc, file=fromFile mmap)")
    r.add_argument("--arm", default=None, help="optional EXP-002 arm subdirectory (e.g. matched_1t, matched_4t, mmap_4t)")
    r.add_argument("--platform", choices=["both", "flutter", "native"], default="both", help="restrict execution to one platform (e.g. flutter for loader control)")
    r.set_defaults(func=cmd_run)

    # ---------------------------------------------------------------- Phase 2 (ADR-0011..0014)
    ep = sub.add_parser("export-protocol", help="Phase 2: protocol-adaptive.yaml → app asset protocol.json")
    ep.add_argument("--out", default=str(APP_ASSETS_DIR / "adaptive" / "protocol.json"))
    ep.set_defaults(func=cmd_export_protocol)

    kb = sub.add_parser("knowledge-base", help="Phase 2: knowledge base (priors) from Phase 1 raw data")
    kb.add_argument("root", nargs="?", default=str(RAW_DIR))
    kb.add_argument("--out", default=str(PHASE2_PROCESSED_DIR / "knowledge_base.json"))
    kb.add_argument("--app-copy", default=str(APP_ASSETS_DIR / "kb" / "knowledge_base.json"))
    kb.set_defaults(func=cmd_knowledge_base)

    cc = sub.add_parser("campaign-config", help="Phase 2: best_static / oracle / int8 agreement from calibration runs")
    cc.add_argument("root", nargs="?", default=str(PHASE2_RAW_DIR / "exp003"))
    cc.add_argument("--out", default=str(PHASE2_PROCESSED_DIR / "campaign.json"))
    cc.add_argument("--app-copy", default=str(APP_ASSETS_DIR / "adaptive" / "campaign.json"))
    cc.set_defaults(func=cmd_campaign_config)

    pm = sub.add_parser("phase1-macros", help="Phase 2 paper: LaTeX macros with Phase 1 headline numbers")
    pm.add_argument("root", nargs="?", default=str(RAW_DIR))
    pm.add_argument("--summary", default=str(PROCESSED_DIR / "summary.csv"))
    pm.add_argument("--comparisons", default=str(PROCESSED_DIR / "comparisons.csv"))
    pm.add_argument("--out", default=str(PHASE2_TABLES_DIR / "phase1-macros.tex"))
    pm.set_defaults(func=cmd_phase1_macros)

    pa = sub.add_parser("phase2-analyze", help="Phase 2: controller comparisons, drift and overhead metrics, figures")
    pa.add_argument("root", nargs="?", default=str(PHASE2_RAW_DIR / "exp003"))
    pa.add_argument("--out-dir", default=str(PHASE2_PROCESSED_DIR))
    pa.add_argument("--figures", default=str(PHASE2_FIGURES_DIR))
    pa.add_argument("--tables", default=str(PHASE2_TABLES_DIR))
    pa.add_argument("--recovery-tolerance", type=float, required=True,
                    help="pre-registered tolerance (fraction) for recovery vs oracle, H-A2 (TBD by author)")
    pa.set_defaults(func=cmd_phase2_analyze)

    rq = sub.add_parser("rq1-analyze", help="Phase 2 P2-RQ1: factor-cell summaries, pairwise interactions, best-config change")
    rq.add_argument("root", nargs="?", default=str(PHASE2_RAW_DIR / "exp003"))
    rq.add_argument("--out-dir", default=str(PHASE2_PROCESSED_DIR))
    rq.add_argument("--bound", action="append", metavar="MODEL[@DEVICE]=MS",
                    help="exploratory p95 bound override (repeatable); default: requirement.p95_bound_ms")
    rq.set_defaults(func=cmd_rq1_analyze)

    em = sub.add_parser("export-models",
                        help="Phase 2: models/manifest-phase2.yaml -> app models.json (+ --sync copies model/input files)")
    em.add_argument("--manifest", default="models/manifest-phase2.yaml")
    em.add_argument("--lock", default=None, help="export-lock.json to check against the manifest")
    em.add_argument("--out", default="apps/flutter_bench/assets/adaptive/models.json")
    em.add_argument("--sync", action="store_true", help="copy model files and the 50 COCO inputs into the app assets")
    em.add_argument("--model-dir", default="models/phase2")
    em.add_argument("--input-dir", default="assets/inputs-phase2/vision")
    em.set_defaults(func=cmd_export_models)

    pb = sub.add_parser("rq1-pilot-bounds",
                        help="Phase 2 P2-RQ1: requirement bound per device x model from the pilot (ADR-0019 rule)")
    pb.add_argument("root", nargs="?", default=str(PHASE2_RAW_DIR / "dev"))
    pb.add_argument("--multiplier", type=float, default=1.5, help="pre-registered 1.5 (ADR-0019)")
    pb.add_argument("--session", type=int, default=None, help="pilot session (default: rq1.pilot_session)")
    pb.add_argument("--out-dir", default=str(PHASE2_PROCESSED_DIR))
    pb.set_defaults(func=cmd_rq1_pilot_bounds)

    pr = sub.add_parser("phase2-run", help="Phase 2: orchestrate one EXP-003 session over ADB (latency runs, plugged in)")
    pr.add_argument("--device", "-d", required=True, help="registered device_id (docs/04-device-matrix.md)")
    pr.add_argument("--session", "-k", type=int, required=True)
    pr.add_argument("--mode", choices=["run", "calibration", "factorial"], default="run",
                    help="factorial = P2-RQ1 fixed configs x factor cells (ADR-0018)")
    pr.add_argument("--models", nargs="+", required=True, help="model ids, e.g. efficientdet_lite0")
    pr.add_argument("--controllers", nargs="+", default=None, help="default: evaluation.controllers")
    pr.add_argument("--scenarios", nargs="+", default=None,
                    help="factor cells; default: evaluation.cells (run), rq1.cells (factorial) or calibration.cells")
    pr.add_argument("--config-ids", nargs="+", default=None, help="calibration / factorial: config ids")
    pr.add_argument("--serial", "-s", default=None)
    pr.add_argument("--install", action="store_true", help="install app-release-adaptive.apk first")
    pr.add_argument("--dev", action="store_true", help="dev run (<version>-dev, TBDs allowed); files go to data/raw/phase2/dev/")
    pr.add_argument("--cooldown", type=float, default=None, help="seconds between cells (default: protocol)")
    pr.add_argument("--dry-run", action="store_true", help="print and log the cell order only")
    pr.set_defaults(func=cmd_phase2_run)

    pp = sub.add_parser("phase2-pull", help="Phase 2: pull results_phase2/ (e.g. after manual energy/idle runs), append-only")
    pp.add_argument("--device", "-d", required=True)
    pp.add_argument("--serial", "-s", default=None)
    pp.add_argument("--dev", action="store_true")
    pp.set_defaults(func=cmd_phase2_pull)

    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return args.func(args)
