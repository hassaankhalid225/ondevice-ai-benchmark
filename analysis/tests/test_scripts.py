"""Helper-script logic that must match the apps exactly."""

import importlib.util
from pathlib import Path

_p = Path(__file__).resolve().parents[2] / "scripts" / "adb" / "register_device.py"
_spec = importlib.util.spec_from_file_location("register_device", _p)
reg = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(reg)


def test_device_id_matches_ids_found_in_phase1_records():
    # Build.MANUFACTURER / Build.MODEL strings → slugs observed in Phase 1 raw records (ADR-0009)
    assert reg.app_device_id("INFINIX MOBILITY LIMITED", "Infinix X650C") == "dev-infinix-mobility-limited-infinix-x650c"
    assert reg.app_device_id("INFINIX", "Infinix X6515") == "dev-infinix-x6515"
