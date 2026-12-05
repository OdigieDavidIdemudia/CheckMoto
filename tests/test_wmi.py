"""Offline maker lookup (VIN characters 1-3). No network."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app import wmi


def main() -> None:
    # Live vPIC agreed with these on 5 Dec 2026.
    assert wmi.lookup("4T1BF1FK5FU123456")["make"] == "Toyota"
    assert wmi.lookup("2T2BK1BA2AC012345") == {"make": "Lexus", "country": "Canada", "region": "North America", "wmi": "2T2"}
    assert wmi.lookup("55SWF4JB3GU099875")["make"] == "Mercedes-Benz"
    vw = wmi.lookup("WVWZZZ1KZ8W123456")
    assert vw["make"] == "Volkswagen" and vw["country"] == "Germany" and vw["region"] == "Europe", vw

    # Unknown maker: region and country hint only, never a guessed brand.
    unknown = wmi.lookup("LZZZZZZZZZZZZZZZZ")
    assert unknown["make"] is None and unknown["region"] == "Asia" and unknown["country"] == "China", unknown
    assert wmi.lookup("")["make"] is None
    assert wmi.lookup("ab")["wmi"] is None

    # Every entry is a 3-character WMI with a brand and a country.
    for code, (brand, country) in wmi.WMI.items():
        assert len(code) == 3 and code.isalnum() and code.upper() == code, code
        assert brand and country, code
    print(f"wmi tests passed: {len(wmi.WMI)} codes")


if __name__ == "__main__":
    main()
