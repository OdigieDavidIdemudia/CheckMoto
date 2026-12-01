"""Parsing tests for the free NHTSA safety-rating lookup. No network."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app import safety


class FakeResponse:
    def __init__(self, payload: dict) -> None:
        self._payload = payload

    def json(self) -> dict:
        return self._payload


def test_fetch_parses_ratings() -> None:
    def getter(url: str) -> FakeResponse:
        if "modelyear" in url:
            return FakeResponse({"Results": [{"VehicleId": 14720}]})
        return FakeResponse(
            {
                "Results": [
                    {
                        "OverallRating": "5",
                        "OverallFrontCrashRating": "5",
                        "OverallSideCrashRating": "5",
                        "RolloverRating": "Not Rated",
                        "VehicleDescription": "2020 Toyota CAMRY 4 DR FWD",
                        "NHTSAElectronicStabilityControl": "Standard",
                    }
                ]
            }
        )

    result = safety._fetch("Toyota", "Camry", 2020, getter=getter)
    assert result is not None
    assert result["overall"] == "5"
    assert result["front"] == "5"
    assert result["side"] == "5"
    assert result["rollover"] is None
    assert result["esc"] == "Standard"
    assert result["vehicle"].startswith("2020 Toyota")


def test_fetch_returns_none_when_not_rated() -> None:
    def getter(_url: str) -> FakeResponse:
        return FakeResponse({"Results": []})

    assert safety._fetch("Toyota", "Camry", 2005, getter=getter) is None


if __name__ == "__main__":
    test_fetch_parses_ratings()
    test_fetch_returns_none_when_not_rated()
    print("safety tests passed")
