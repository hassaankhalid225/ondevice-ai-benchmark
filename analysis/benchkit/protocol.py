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


def is_phase2(protocol_version: str) -> bool:
    """Phase 2 records use protocol major version >= 1; Phase 1 used 0.x. Never pool the two (ADR-0011)."""
    return int(str(protocol_version).split(".", 1)[0]) >= 1
