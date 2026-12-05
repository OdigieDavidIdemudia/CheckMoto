from __future__ import annotations

"""Offline World Manufacturer Identifier (WMI) lookup: VIN characters 1-3.

Used only when NHTSA vPIC cannot be reached or does not recognise the VIN, so the
buyer still sees what the VIN itself says (brand and country of manufacture) instead
of an error. It never supplies a model: a WMI identifies a maker, not a car.

The table is deliberately small: brands common in the Nigerian used-car market, with
codes from ISO 3779 assignments as published by the makers and NHTSA. A miss returns
the region only. Extend it by adding verified codes, never guessed ones.
"""

from typing import Any

# WMI -> (brand, country of manufacture)
WMI: dict[str, tuple[str, str]] = {
    # Toyota and Lexus
    "JTD": ("Toyota", "Japan"),
    "JTE": ("Toyota", "Japan"),
    "JTK": ("Toyota", "Japan"),
    "JTM": ("Toyota", "Japan"),
    "JTN": ("Toyota", "Japan"),
    "JT2": ("Toyota", "Japan"),
    "JT3": ("Toyota", "Japan"),
    "JT4": ("Toyota", "Japan"),
    "JTH": ("Lexus", "Japan"),
    "JTJ": ("Lexus", "Japan"),
    "JT6": ("Lexus", "Japan"),
    "JT8": ("Lexus", "Japan"),
    "4T1": ("Toyota", "United States"),
    "4T3": ("Toyota", "United States"),
    "4T4": ("Toyota", "United States"),
    "5TB": ("Toyota", "United States"),
    "5TD": ("Toyota", "United States"),
    "5TE": ("Toyota", "United States"),
    "5TF": ("Toyota", "United States"),
    "5TN": ("Toyota", "United States"),
    "2T1": ("Toyota", "Canada"),
    "2T3": ("Toyota", "Canada"),
    "2T2": ("Lexus", "Canada"),
    "58A": ("Lexus", "United States"),
    "3TM": ("Toyota", "Mexico"),
    # Honda and Acura
    "JHM": ("Honda", "Japan"),
    "JHL": ("Honda", "Japan"),
    "1HG": ("Honda", "United States"),
    "5FN": ("Honda", "United States"),
    "5J6": ("Honda", "United States"),
    "19X": ("Honda", "United States"),
    "2HG": ("Honda", "Canada"),
    "2HK": ("Honda", "Canada"),
    "3HG": ("Honda", "Mexico"),
    "JH4": ("Acura", "Japan"),
    "19U": ("Acura", "United States"),
    "5J8": ("Acura", "United States"),
    # Hyundai and Kia
    "KMH": ("Hyundai", "South Korea"),
    "KM8": ("Hyundai", "South Korea"),
    "5NP": ("Hyundai", "United States"),
    "5NM": ("Hyundai", "United States"),
    "KNA": ("Kia", "South Korea"),
    "KND": ("Kia", "South Korea"),
    "5XY": ("Kia", "United States"),
    "5XX": ("Kia", "United States"),
    # Nissan and Infiniti
    "JN1": ("Nissan", "Japan"),
    "JN8": ("Nissan", "Japan"),
    "1N4": ("Nissan", "United States"),
    "1N6": ("Nissan", "United States"),
    "5N1": ("Nissan", "United States"),
    "3N1": ("Nissan", "Mexico"),
    "JNK": ("Infiniti", "Japan"),
    "JNR": ("Infiniti", "Japan"),
    "5N3": ("Infiniti", "United States"),
    # Mercedes-Benz
    "WDB": ("Mercedes-Benz", "Germany"),
    "WDC": ("Mercedes-Benz", "Germany"),
    "WDD": ("Mercedes-Benz", "Germany"),
    "W1K": ("Mercedes-Benz", "Germany"),
    "W1N": ("Mercedes-Benz", "Germany"),
    "4JG": ("Mercedes-Benz", "United States"),
    "55S": ("Mercedes-Benz", "United States"),
    # Ford
    "1FA": ("Ford", "United States"),
    "1FM": ("Ford", "United States"),
    "1FT": ("Ford", "United States"),
    "2FM": ("Ford", "Canada"),
    "3FA": ("Ford", "Mexico"),
    # Volkswagen, Audi, BMW and other European makes
    "WVW": ("Volkswagen", "Germany"),
    "WVG": ("Volkswagen", "Germany"),
    "1VW": ("Volkswagen", "United States"),
    "3VW": ("Volkswagen", "Mexico"),
    "WAU": ("Audi", "Germany"),
    "WBA": ("BMW", "Germany"),
    "WBS": ("BMW", "Germany"),
    "WBX": ("BMW", "Germany"),
    "5UX": ("BMW", "United States"),
    "SAL": ("Land Rover", "United Kingdom"),
    "SAJ": ("Jaguar", "United Kingdom"),
    "VF1": ("Renault", "France"),
    "VF3": ("Peugeot", "France"),
    "YV1": ("Volvo", "Sweden"),
    "YV4": ("Volvo", "Sweden"),
    # Other Japanese makes
    "JM1": ("Mazda", "Japan"),
    "JM3": ("Mazda", "Japan"),
    "JA3": ("Mitsubishi", "Japan"),
    "JA4": ("Mitsubishi", "Japan"),
    "JMB": ("Mitsubishi", "Japan"),
    "JF1": ("Subaru", "Japan"),
    "JF2": ("Subaru", "Japan"),
    "4S3": ("Subaru", "United States"),
    "4S4": ("Subaru", "United States"),
    "JS2": ("Suzuki", "Japan"),
    "JS3": ("Suzuki", "Japan"),
    # Chevrolet
    "1G1": ("Chevrolet", "United States"),
    "1GN": ("Chevrolet", "United States"),
    "2G1": ("Chevrolet", "Canada"),
}

# ISO 3779 first character -> region of manufacture.
REGION_BY_FIRST: dict[str, str] = {
    **{c: "Africa" for c in "ABCDEFGH"},
    **{c: "Asia" for c in "JKLMNPR"},
    **{c: "Europe" for c in "STUVWXYZ"},
    **{c: "North America" for c in "12345"},
    **{c: "Oceania" for c in "67"},
    **{c: "South America" for c in "89"},
}

# Common country codes by the first one or two characters, for the "country" hint
# when the full WMI is not in the table.
COUNTRY_BY_PREFIX: dict[str, str] = {
    "1": "United States",
    "4": "United States",
    "5": "United States",
    "2": "Canada",
    "3": "Mexico",
    "J": "Japan",
    "KL": "South Korea",
    "KM": "South Korea",
    "KN": "South Korea",
    "W": "Germany",
    "S": "United Kingdom",
    "VF": "France",
    "YV": "Sweden",
    "ZA": "Italy",
    "ZF": "Italy",
    "L": "China",
}


def lookup(vin: str) -> dict[str, Any]:
    """Return brand, country and region encoded in a VIN's first three characters.

    Keys are None when unknown. Never raises.
    """
    vin = (vin or "").strip().upper()
    if len(vin) < 3:
        return {"make": None, "country": None, "region": None, "wmi": None}
    wmi = vin[:3]
    region = REGION_BY_FIRST.get(vin[0])
    hit = WMI.get(wmi)
    if hit:
        return {"make": hit[0], "country": hit[1], "region": region, "wmi": wmi}
    country = COUNTRY_BY_PREFIX.get(vin[:2]) or COUNTRY_BY_PREFIX.get(vin[0])
    return {"make": None, "country": country, "region": region, "wmi": wmi}
