"""Schema + convention validation for raw result files."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path

from jsonschema import Draft202012Validator

from . import SCHEMA_PATH
from .io import iter_jsonl_files

FILENAME_RE = re.compile(
    r"^(?P<date>\d{8})_(?P<platform>flutter|android_native|ios_native)_"
    r"(?P<model>[a-z0-9_]+?)_(?P<precision>fp32|fp16|int8)_"
    r"(?P<delegate>cpu|gpu|nnapi|coreml)_s(?P<session>\d{2})\.jsonl$"
)
# Phase 2 (harness-contract §7.4): controller runs and calibration sweep runs.
PHASE2_RUN_RE = re.compile(
    r"^(?P<date>\d{8})_flutter_(?P<model>[a-z0-9_]+?)_(?P<controller>default|best_static|adaptive|oracle)_"
    r"(?P<scenario>steady|drift_injected|background_load|thermal)_s(?P<session>\d{2})\.jsonl$"
)
PHASE2_CAL_RE = re.compile(
    r"^(?P<date>\d{8})_flutter_(?P<model>[a-z0-9_]+?)_(?P<config_id>(?:cpu[124]|cpudef|gpu|nnapi)_(?:fp32|int8)_(?:dart|native))_"
    r"calibration(?:-(?P<scenario>background_load|thermal))?_s(?P<session>\d{2})\.jsonl$"
)
# Idle-app energy baseline (ADR-0014): model loaded in one fixed config, no inference.
PHASE2_IDLE_RE = re.compile(
    r"^(?P<date>\d{8})_flutter_(?P<model>[a-z0-9_]+?)_(?P<config_id>(?:cpu[124]|cpudef|gpu|nnapi)_(?:fp32|int8)_(?:dart|native))_"
    r"idle_s(?P<session>\d{2})\.jsonl$"
)


def is_phase2_name(name: str) -> bool:
    return any(r.match(name) for r in (PHASE2_RUN_RE, PHASE2_CAL_RE, PHASE2_IDLE_RE))


def _check_phase2_name(name: str, rec: dict, lineno: int, errors: list[str]) -> None:
    run, cal, idle = PHASE2_RUN_RE.match(name), PHASE2_CAL_RE.match(name), PHASE2_IDLE_RE.match(name)
    if not run and not cal and not idle:
        errors.append(f"line {lineno}: Phase 2 filename does not match harness-contract §7.4")
        return
    if run:
        expected = {"controller": run.group("controller"), "scenario": run.group("scenario"), "model_id": run.group("model")}
    elif cal:
        expected = {"controller": "fixed", "scenario": cal.group("scenario") or "calibration", "model_id": cal.group("model")}
    else:
        expected = {"controller": "fixed", "scenario": "steady", "model_id": idle.group("model"),
                    "config_id": idle.group("config_id"), "phase": "idle"}
    m = run or cal or idle
    for key, val in expected.items():
        if rec.get(key) != val:
            errors.append(f"line {lineno}: {key}={rec.get(key)!r} disagrees with filename")
    if rec.get("session") != int(m.group("session")):
        errors.append(f"line {lineno}: session disagrees with filename")


@dataclass
class FileReport:
    path: Path
    n_records: int = 0
    errors: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.errors


def load_validator(schema_path: Path = SCHEMA_PATH) -> Draft202012Validator:
    schema = json.loads(Path(schema_path).read_text(encoding="utf-8"))
    return Draft202012Validator(schema)


def validate_file(path: Path, validator: Draft202012Validator, *, allow_synthetic: bool = False,
                  max_errors: int = 20) -> FileReport:
    """Validate one JSONL file: filename convention, JSON syntax, schema, consistency, synthetic flag."""
    report = FileReport(path=Path(path))
    m = FILENAME_RE.match(report.path.name)
    phase2_name = is_phase2_name(report.path.name)
    if not m and not phase2_name:
        report.errors.append("filename does not match <YYYYMMDD>_<platform>_<model>_<precision>_<delegate>_sNN.jsonl"
                             " (Phase 1) or harness-contract §7.4 (Phase 2)")

    with open(path, encoding="utf-8") as fh:
        for lineno, line in enumerate(fh, start=1):
            if len(report.errors) >= max_errors:
                report.errors.append("... (truncated)")
                break
            if not line.strip():
                continue
            try:
                rec = json.loads(line)
            except json.JSONDecodeError as exc:
                report.errors.append(f"line {lineno}: invalid JSON ({exc.msg})")
                continue
            report.n_records += 1
            for err in validator.iter_errors(rec):
                loc = "/".join(str(p) for p in err.absolute_path) or "<record>"
                report.errors.append(f"line {lineno}: {loc}: {err.message}")
            if rec.get("synthetic") and not allow_synthetic:
                report.errors.append(f"line {lineno}: synthetic record found outside test fixtures")
            if rec.get("schema_version") == "1.2":
                if phase2_name:
                    _check_phase2_name(report.path.name, rec, lineno, report.errors)
                else:
                    report.errors.append(f"line {lineno}: schema 1.2 record in a Phase 1 filename")
            elif m:
                for key, group in (("platform", "platform"), ("precision", "precision"), ("delegate", "delegate")):
                    if rec.get(key) is not None and rec.get(key) != m.group(group):
                        report.errors.append(f"line {lineno}: {key}={rec.get(key)!r} disagrees with filename")
                if rec.get("session") is not None and rec.get("session") != int(m.group("session")):
                    report.errors.append(f"line {lineno}: session disagrees with filename")
    if report.n_records == 0 and not report.errors:
        report.errors.append("file has no records")
    return report


def validate_tree(root: Path, *, allow_synthetic: bool = False) -> list[FileReport]:
    validator = load_validator()
    return [validate_file(p, validator, allow_synthetic=allow_synthetic) for p in iter_jsonl_files(root)]
