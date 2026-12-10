"""Protocol loading for Phase 1 (frozen, v0.x) and Phase 2 (adaptive, v1.x). See ADR-0011."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

from . import ADAPTIVE_PROTOCOL_PATH


def load_adaptive_protocol(path: Path = ADAPTIVE_PROTOCOL_PATH) -> dict[str, Any]:
    return yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {}


def unresolved_parameters(node: Any, prefix: str = "") -> list[str]:
    """Dotted paths of every `null` value: pre-registration parameters still marked TBD.

    Campaign tooling must refuse to run while this list is non-empty (protocol-adaptive.yaml header).
    """
    found: list[str] = []
    if isinstance(node, dict):
        for key, value in node.items():
            found += unresolved_parameters(value, f"{prefix}.{key}" if prefix else str(key))
    elif isinstance(node, list):
        for i, value in enumerate(node):
            found += unresolved_parameters(value, f"{prefix}[{i}]")
    elif node is None:
        found.append(prefix)
    return found


# Protocol paths a P2-RQ1 factorial run depends on (ADR-0019); mirrors `factorialScope` in the Flutter app.
FACTORIAL_SCOPE = ("models", "model_files", "inputs", "requirement.p95_bound_ms", "factors.drift", "factors.heat",
                   "factors.load", "rq1")


def unresolved_for(protocol: dict, mode: str) -> list[str]:
    """TBD paths that block a campaign run in ``mode``: ``factorial`` checks only FACTORIAL_SCOPE, other modes all."""
    found = unresolved_parameters(protocol)
    if mode != "factorial":
        return found
    return [p for p in found if any(p == s or p.startswith((f"{s}.", f"{s}[")) for s in FACTORIAL_SCOPE)]


def is_phase2(protocol_version: str) -> bool:
    """Phase 2 records use protocol major version >= 1; Phase 1 used 0.x. Never pool the two (ADR-0011)."""
    return int(str(protocol_version).split(".", 1)[0]) >= 1
