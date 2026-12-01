"""Enforces the design discovery gate for every project profile.

A profile without the discovery record, or a "confirmed" profile with open
questions, fails. This is how standard.json 0_discovery is enforced in CI, not
just in prose.
"""

from __future__ import annotations

import json
from pathlib import Path

PROJECTS = Path(__file__).resolve().parents[1] / "design" / "projects"
REQUIRED_TOP = {"project", "discovery", "brand", "voice", "content", "overrides"}
REQUIRED_DISCOVERY = {
    "date",
    "confirmedBy",
    "status",
    "brief",
    "audience",
    "surfaces",
    "brandAssets",
    "proof",
    "constraints",
    "legal",
    "outOfScope",
    "open",
}
REGISTERS = {"R1", "R2", "R3", "R4", "N/A"}


def profiles() -> list[Path]:
    return sorted(p for p in PROJECTS.glob("*.json") if not p.name.startswith("_"))


def test_every_profile_has_required_sections() -> None:
    assert profiles(), "no project profiles found"
    for path in profiles():
        data = json.loads(path.read_text(encoding="utf-8"))
        missing = REQUIRED_TOP - set(data)
        assert not missing, f"{path.name}: missing {sorted(missing)}"


def test_discovery_record_is_complete() -> None:
    for path in profiles():
        discovery = json.loads(path.read_text(encoding="utf-8"))["discovery"]
        missing = REQUIRED_DISCOVERY - set(discovery)
        assert not missing, f"{path.name}: discovery missing {sorted(missing)}"
        for field in ("date", "confirmedBy", "brief", "audience", "proof"):
            assert str(discovery[field]).strip(), f"{path.name}: empty {field}"
        assert discovery["status"] in {"confirmed", "retrospective", "draft"}
        if discovery["status"] == "confirmed":
            assert discovery["open"] == [], (
                f"{path.name}: confirmed discovery still has open questions"
            )


def test_surfaces_have_a_valid_register() -> None:
    for path in profiles():
        data = json.loads(path.read_text(encoding="utf-8"))
        for surface in data["discovery"]["surfaces"]:
            assert surface.get("register") in REGISTERS, (
                f"{path.name}: {surface.get('name')} has register {surface.get('register')!r}"
            )


def test_brand_choices_have_reasons() -> None:
    for path in profiles():
        brand = json.loads(path.read_text(encoding="utf-8"))["brand"]
        assert brand["palette"]["rationale"].strip(), f"{path.name}: palette rationale"
        assert brand["typography"]["rationale"].strip(), f"{path.name}: type rationale"
        assert brand["separation"] in {"border", "shadow", "background contrast"}


if __name__ == "__main__":
    test_every_profile_has_required_sections()
    test_discovery_record_is_complete()
    test_surfaces_have_a_valid_register()
    test_brand_choices_have_reasons()
    print("design profile tests passed")
