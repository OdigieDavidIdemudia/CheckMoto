"""Enforces the design discovery gate for every project profile.

A profile without the discovery record, or a "confirmed" profile with open
questions, fails. This is how standard.json 0_discovery is enforced in CI, not
just in prose.
"""

from __future__ import annotations

import json
from pathlib import Path

PROJECTS = Path(__file__).resolve().parents[1] / "design" / "projects"
REQUIRED_TOP = {"project", "discovery", "theme", "brand", "voice", "content", "overrides"}
THEMES = {
    "beauty_fashion",
    "security_infrastructure",
    "productivity_tools",
    "finance_legal_insurance",
    "commerce_marketplace",
    "health_care_education",
    "culture_hospitality_events",
    "industrial_automotive_logistics",
}
EMOTIONAL_JOBS = {"reassure", "excite", "explain", "get out of the way"}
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


def test_theme_is_recorded() -> None:
    for path in profiles():
        theme = json.loads(path.read_text(encoding="utf-8"))["theme"]
        assert theme["primary"] in THEMES, f"{path.name}: theme {theme['primary']!r}"
        assert theme["tone"].strip(), f"{path.name}: theme tone"
        assert theme["emotionalJob"] in EMOTIONAL_JOBS, f"{path.name}: emotional job"
        assert theme["avoid"], f"{path.name}: theme avoid list"


if __name__ == "__main__":
    test_every_profile_has_required_sections()
    test_discovery_record_is_complete()
    test_surfaces_have_a_valid_register()
    test_brand_choices_have_reasons()
    test_theme_is_recorded()
    print("design profile tests passed")
