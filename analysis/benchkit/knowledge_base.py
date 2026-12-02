"""Knowledge base for the Phase 2 adaptive app (ADR-0012), built from Phase 1 raw data.

Every expected value is a median of session medians computed from raw records (after
`data/exclusions.yaml`), and every entry lists the raw files it came from, so it traces back to
`data/raw/` (CLAUDE.md rule 3). Phase 1 data is used only as a *prior* (ADR-0011); it is never
reported as Phase 2 results.

Entries (`basis`):
- ``phase1_flutter_measured``: the Flutter configuration measured in Phase 1. Phase 1 Flutter CPU used
  `XNNPackDelegate()` defaults with a 4-thread option and ran effectively single-threaded (ADR-0009),
  so it is mapped to ``cpu1_*`` as an approximation (flagged ``approximate: true``).
- ``phase1_composed``: native pre-processing path = Flutter end-to-end − Flutter preprocess + native
  app preprocess (same device, model, precision). A composition, not a measurement.
- ``phase1_composed_native_kernel``: ``cpu4_*`` = Flutter preprocess + native-app 4-thread kernel time
  + Flutter boundary overhead + Flutter postprocess; only where the native app linked the same LiteRT
  build as Flutter according to the binary audits in `benchmark-spec/devices.yaml` (`linked_runtime`).
  Phase 1 record `runtime_version` labels are not trusted (ADR-0009: Hot 8 Flutter records say 2.16.1,
  the APK links 2.20.0).
"""

from __future__ import annotations

import hashlib
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import yaml

from . import REPO_ROOT, __version__

STAGES = ["preprocess_ms", "inference_ms", "inference_native_ms", "postprocess_ms", "end_to_end_ms"]
VISION = {"mobilenetv3_large", "efficientdet_lite0"}
DEVICES_PATH = REPO_ROOT / "benchmark-spec" / "devices.yaml"


def load_devices(path: Path = DEVICES_PATH) -> dict[str, dict]:
    return (yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {}).get("devices") or {}


def load_bundled_runtime(path: Path = DEVICES_PATH) -> dict | None:
    """Observed fingerprint of the LiteRT library bundled in the Flutter APK (same on every device)."""
    return (yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {}).get("flutter_bundled_runtime")


def _rel(p: str) -> str:
    try:
        return Path(p).resolve().relative_to(REPO_ROOT).as_posix()
    except ValueError:
        return Path(p).as_posix()


def _file_sha(p: str) -> str:
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def stage_table(df: pd.DataFrame) -> pd.DataFrame:
    """Median of session medians per (device, platform, model, precision, delegate) for every stage,
    plus runtime version, session count and source files. Uses measure/ok records only."""
    m = df[(df["phase"] == "measure") & (df["status"] == "ok")]
    keys = ["device_id", "platform", "model_id", "precision", "delegate"]
    if m.empty:
        return pd.DataFrame(columns=[*keys, *STAGES, "runtime_version", "n_sessions", "sources"])
    sess = m.groupby([*keys, "session"], dropna=False)[STAGES].median().reset_index()
    med = sess.groupby(keys, dropna=False)[STAGES].median()
    meta = m.groupby(keys, dropna=False).agg(
        runtime_version=("runtime_version", lambda s: "|".join(sorted(set(map(str, s))))),
        n_sessions=("session", "nunique"),
        sources=("source_file", lambda s: sorted({_rel(x) for x in s})),
    )
    return med.join(meta).reset_index()


def _load_ms(df: pd.DataFrame) -> pd.DataFrame:
    if "model_load_ms" not in df.columns:
        w = df.iloc[0:0]
    else:
        w = df[(df["phase"] == "warmup") & (df["status"] == "ok") & df["model_load_ms"].notna()]
    if w.empty:
        return pd.DataFrame(columns=["device_id", "platform", "model_id", "precision", "delegate", "model_load_ms", "sources"])
    g = w.groupby(["device_id", "platform", "model_id", "precision", "delegate"], dropna=False)
    return g.agg(model_load_ms=("model_load_ms", "median"),
                 sources=("source_file", lambda s: sorted({_rel(x) for x in s}))).reset_index()


def build_knowledge_base(df: pd.DataFrame, devices: dict[str, dict] | None = None,
                         bundled: dict | None = None) -> dict:
    """Build the knowledge-base dict (kb_schema "1", read by `knowledge_base.dart`) from Phase 1 records.

    ``df`` must contain only Phase 1 records (protocol 0.x) after exclusions. ``bundled`` is the observed
    fingerprint of the Flutter APK's LiteRT library (``tflite_version`` as returned by ``TfLiteVersion()``,
    ``lib_sha256``). When given, the app's start-up check compares against it instead of the audited
    version label, which differs in spelling ("2.20.0" vs "2.20.0-dev0+selfbuilt", dev test 2026-12-02).
    """
    if devices is None:
        devices = load_devices()
        bundled = load_bundled_runtime() if bundled is None else bundled
    if not df.empty and any(str(v).split(".")[0] != "0" for v in df["protocol_version"].unique()):
        raise ValueError("knowledge base is built from Phase 1 (protocol 0.x) records only (ADR-0011)")
    st = stage_table(df)
    entries: list[dict] = []

    def tier(dev: str) -> str | None:
        return (devices.get(dev) or {}).get("tier")

    def linked(dev: str, platform: str) -> str | None:
        return ((devices.get(dev) or {}).get("linked_runtime") or {}).get(platform)

    def entry(row, config_id: str, e2e: float, basis: str, sources: list[str], **extra) -> dict:
        return {"device_id": row.device_id, "device_class": tier(row.device_id), "model_id": row.model_id,
                "precision": row.precision, "config_id": config_id, "end_to_end_ms": round(float(e2e), 3),
                "basis": basis, "n_sessions": int(row.n_sessions),
                "linked_runtime": linked(row.device_id, "flutter"), "record_runtime_version": row.runtime_version,
                "sources": sources, **extra}

    flutter = st[st["platform"] == "flutter"]
    native = st[st["platform"] == "android_native"]
    for row in flutter.itertuples(index=False):
        if row.delegate not in ("cpu", "gpu"):
            continue
        head = "cpu1" if row.delegate == "cpu" else "gpu"
        approx = row.delegate == "cpu"
        entries.append(entry(row, f"{head}_{row.precision}_dart", row.end_to_end_ms, "phase1_flutter_measured",
                             list(row.sources), approximate=approx,
                             note=("Phase 1 Flutter CPU = XNNPackDelegate() defaults, ~single-thread (ADR-0009)"
                                   if approx else None)))
        nat = native[(native.device_id == row.device_id) & (native.model_id == row.model_id)
                     & (native.precision == row.precision)]
        if row.model_id in VISION and not nat.empty:
            pre_native = float(nat["preprocess_ms"].median())
            e2e = row.end_to_end_ms - row.preprocess_ms + pre_native
            entries.append(entry(row, f"{head}_{row.precision}_native", e2e, "phase1_composed",
                                 sorted(set(row.sources) | {s for ss in nat["sources"] for s in ss}),
                                 approximate=True,
                                 components={"flutter_e2e": round(row.end_to_end_ms, 3),
                                             "flutter_preprocess": round(row.preprocess_ms, 3),
                                             "native_preprocess": round(pre_native, 3)}))
        if row.delegate == "cpu":
            fl_rt, na_rt = linked(row.device_id, "flutter"), linked(row.device_id, "android_native")
            nk = nat[nat.delegate == "cpu"]
            if fl_rt is not None and fl_rt == na_rt and not nk.empty:
                k = nk.iloc[0]
                boundary = row.inference_ms - row.inference_native_ms
                base = row.preprocess_ms + boundary + row.postprocess_ms
                srcs = sorted(set(row.sources) | set(k["sources"]))
                comp = {"flutter_preprocess": round(row.preprocess_ms, 3), "flutter_boundary": round(boundary, 3),
                        "native_kernel_4t": round(float(k["inference_native_ms"]), 3),
                        "flutter_postprocess": round(row.postprocess_ms, 3)}
                entries.append(entry(row, f"cpu4_{row.precision}_dart", base + k["inference_native_ms"],
                                     "phase1_composed_native_kernel", srcs, approximate=True, components=comp))
                if row.model_id in VISION:
                    pre_native = float(nat["preprocess_ms"].median())
                    entries.append(entry(row, f"cpu4_{row.precision}_native",
                                         base - row.preprocess_ms + pre_native + k["inference_native_ms"],
                                         "phase1_composed_native_kernel", srcs, approximate=True,
                                         components=comp | {"native_preprocess": round(pre_native, 3)}))

    loads = _load_ms(df)
    switch_costs = []
    for row in loads[loads["platform"] == "flutter"].itertuples(index=False):
        if row.delegate not in ("cpu", "gpu"):
            continue
        head = "cpu1" if row.delegate == "cpu" else "gpu"
        for path in (["dart", "native"] if row.model_id in VISION else ["dart"]):
            switch_costs.append({"device_id": row.device_id, "model_id": row.model_id,
                                 "config_id": f"{head}_{row.precision}_{path}",
                                 "model_load_ms": round(float(row.model_load_ms), 3), "sources": list(row.sources)})

    fingerprints = []
    for dev, g in df[df["platform"] == "flutter"].groupby("device_id"):
        fingerprints.append({"device_id": dev, "platform": "flutter",
                             "litert_version": (bundled or {}).get("tflite_version") or linked(dev, "flutter"),
                             "lib_sha256": (bundled or {}).get("lib_sha256"),
                             "declared_litert": linked(dev, "flutter"),
                             "bundled_source": (bundled or {}).get("source"),
                             "record_runtime_versions": sorted(set(map(str, g["runtime_version"]))),
                             "threads_observed": None,
                             "source": ((devices.get(dev) or {}).get("linked_runtime") or {}).get("source"),
                             "note": "Phase 1 record runtime_version is a label, not a measurement (ADR-0009)"})

    all_sources = sorted({_rel(p) for p in df["source_file"].unique()}) if not df.empty else []
    digest = hashlib.sha256()
    for rel in all_sources:
        digest.update(f"{rel}:{_file_sha(str(REPO_ROOT / rel))}\n".encode())
    return {
        "kb_schema": "1",
        "generated_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "generator": f"benchkit {__version__} knowledge-base",
        "provenance": {"protocol_versions": sorted(set(map(str, df["protocol_version"].unique()))) if not df.empty else [],
                       "n_source_files": len(all_sources), "sources_sha256": digest.hexdigest(),
                       "use": "prior only (ADR-0011/0012); not Phase 2 results"},
        "entries": entries,
        "switch_costs": switch_costs,
        "fingerprints": fingerprints,
    }
