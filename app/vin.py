from __future__ import annotations

"""VIN validation and NHTSA vPIC decoding, cached forever.

A VIN never changes, so a successful decode is stored and reused. vPIC is free and
keyless:

    GET https://vpic.nhtsa.dot.gov/api/vehicles/DecodeVinValues/{VIN}?format=json

The check digit is only enforced for North American VINs (first character 1-5 or the
9th character is a digit/X); many JDM and European imports do not comply. A failed
decode is information, not an error: treat it as "the listing could not be verified".
"""

import asyncio
import re
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Any, Callable

import httpx
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import BrandTier, PriceSource, Vehicle, VinDecode

BASE = "https://vpic.nhtsa.dot.gov/api/vehicles/DecodeVinValues"
VIN_PATTERN = re.compile(r"^[A-HJ-NPR-Z0-9]{17}$")
TRANSLITERATION = {
    **{str(d): d for d in range(10)},
    **dict(zip("ABCDEFGH", range(1, 9))),
    **dict(zip("JKLMN", range(1, 6))),
    **dict(zip("PRSTUVWXYZ", [7, 9, 2, 3, 4, 5, 6, 7, 8, 9])),
}
WEIGHTS = [8, 7, 6, 5, 4, 3, 2, 10, 0, 9, 8, 7, 6, 5, 4, 3, 2]
LETTER_YEARS = "ABCDEFGHJKLMNPRSTVWXY"
DIGIT_YEARS = "123456789"

Getter = Callable[[str], Any]


@dataclass
class VinResult:
    vin: str
    valid: bool
    warnings: list[str] = field(default_factory=list)
    decoded: dict[str, Any] = field(default_factory=dict)
    cached: bool = False
    decoded_at: str | None = None

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


def normalise(vin: str) -> str:
    return re.sub(r"\s+", "", (vin or "")).upper()


def check_digit_ok(vin: str) -> bool:
    total = 0
    for index, char in enumerate(vin):
        value = TRANSLITERATION.get(char)
        if value is None:
            return False
        total += value * WEIGHTS[index]
    remainder = total % 11
    expected = "X" if remainder == 10 else str(remainder)
    return vin[8] == expected


def model_year_from_vin(vin: str) -> int | None:
    char = vin[9]
    candidates: list[int] = []
    if char in LETTER_YEARS:
        index = LETTER_YEARS.index(char)
        # Letter codes repeat; prefer the cycle that falls in the app's scope.
        candidates = [1980 + index, 2010 + index]
    elif char in DIGIT_YEARS:
        # 1 → 2001 … 9 → 2009 (and 1981–1989 in the previous cycle).
        candidates = [1980 + int(char), 2000 + int(char)]
    else:
        return None
    in_scope = [year for year in candidates if 2000 <= year <= 2027]
    return in_scope[0] if in_scope else max(candidates)


def validate_vin(vin: str) -> tuple[bool, list[str]]:
    warnings: list[str] = []
    if not VIN_PATTERN.match(vin):
        return False, ["A VIN is 17 characters and cannot contain I, O or Q."]
    north_american = vin[0].isdigit() and vin[0] in "12345"
    if north_american or vin[8] in "0123456789X":
        if not check_digit_ok(vin):
            warnings.append("Check digit does not validate; the VIN may be mistyped or altered.")
    if model_year_from_vin(vin) is None:
        warnings.append("Model year code is not recognised.")
    return True, warnings


def _format_displacement(value: Any) -> str | None:
    """vPIC returns long floats like 2.998832712; show one decimal."""
    try:
        return f"{float(value):.1f}"
    except (TypeError, ValueError):
        return None


def _normalise_decoded(data: dict[str, Any]) -> dict[str, Any]:
    """Apply display formatting to both fresh and cached decodes."""
    cleaned = dict(data or {})
    if "displacement_l" in cleaned:
        cleaned["displacement_l"] = _format_displacement(cleaned["displacement_l"])
    return cleaned


def _get(url: str) -> Any:
    return httpx.get(url, timeout=12.0)


def decode_vin(vin: str, getter: Getter | None = None) -> VinResult:
    valid, warnings = validate_vin(vin)
    if not valid:
        return VinResult(vin=vin, valid=False, warnings=warnings)

    fetch = getter or _get
    try:
        response = fetch(f"{BASE}/{vin}?format=json")
        payload = response.json()
    except Exception as exc:  # noqa: BLE001 - network failure is not a VIN failure
        raise RuntimeError(f"NHTSA vPIC unavailable: {exc}") from exc

    rows = (payload or {}).get("Results") or []
    row = rows[0] if rows else {}
    decoded = {
        "make": (row.get("Make") or "").strip().title() or None,
        "model": (row.get("Model") or "").strip() or None,
        "year": int(row["ModelYear"]) if str(row.get("ModelYear") or "").isdigit() else None,
        "trim": (row.get("Trim") or "").strip() or None,
        "series": (row.get("Series") or "").strip() or None,
        "displacement_l": _format_displacement(row.get("DisplacementL")),
        "cylinders": (row.get("EngineCylinders") or "").strip() or None,
        "fuel": (row.get("FuelTypePrimary") or "").strip() or None,
        "transmission": (row.get("TransmissionStyle") or "").strip() or None,
        "drive": (row.get("DriveType") or "").strip() or None,
        "body_class": (row.get("BodyClass") or "").strip() or None,
        "plant_country": (row.get("PlantCountry") or "").strip() or None,
        "vehicle_type": (row.get("VehicleType") or "").strip() or None,
        "errors": (row.get("ErrorText") or "").strip() or None,
    }

    if not decoded["make"] and not decoded["model"]:
        warnings.append("vPIC could not identify this VIN. It may be non-US or mistyped.")
    elif not decoded["year"]:
        warnings.append("vPIC returned no model year.")

    return VinResult(vin=vin, valid=True, warnings=warnings, decoded=decoded)


def _current_warnings(vin: str, cached_warnings: list[str]) -> list[str]:
    """Local validation is recomputed on every read, so a fixed rule fixes old cache rows.

    Only messages produced by validate_vin are replaced; vPIC warnings are kept.
    """
    _, local = validate_vin(vin)
    local_prefixes = ("Check digit does not validate", "Model year code is not recognised")
    kept = [w for w in cached_warnings if not w.startswith(local_prefixes)]
    return local + kept


async def lookup(session: AsyncSession, raw_vin: str) -> VinResult:
    vin = normalise(raw_vin)
    valid, warnings = validate_vin(vin)
    if not valid:
        return VinResult(vin=vin, valid=False, warnings=warnings)

    cached = await session.get(VinDecode, vin)
    if cached:
        return VinResult(
            vin=vin,
            valid=True,
            warnings=_current_warnings(vin, list(cached.warnings or [])),
            decoded=_normalise_decoded(cached.data or {}),
            cached=True,
            decoded_at=cached.decoded_at.isoformat() if isinstance(cached.decoded_at, datetime) else None,
        )

    result = await asyncio.to_thread(decode_vin, vin)
    if result.decoded:
        session.add(
            VinDecode(
                vin=vin,
                data=result.decoded,
                warnings=result.warnings,
                decoded_at=datetime.now(timezone.utc),
            )
        )
        await session.commit()
    return result


async def cached(session: AsyncSession, raw_vin: str) -> VinResult | None:
    """Cache-only lookup, safe to call while grading (no network)."""
    vin = normalise(raw_vin)
    valid, warnings = validate_vin(vin)
    if not valid:
        return VinResult(vin=vin, valid=False, warnings=warnings)
    row = await session.get(VinDecode, vin)
    if not row:
        return None
    return VinResult(
        vin=vin,
        valid=True,
        warnings=_current_warnings(vin, list(row.warnings or [])),
        decoded=_normalise_decoded(row.data or {}),
        cached=True,
        decoded_at=row.decoded_at.isoformat() if isinstance(row.decoded_at, datetime) else None,
    )


def compare(result: VinResult, vehicle: Vehicle, model_year: int) -> dict[str, Any]:
    """Advisory comparison of a decoded VIN against the selected car."""
    decoded = result.decoded or {}
    issues: list[str] = []
    if not decoded:
        return {"available": False, "issues": [], "decoded": {}}

    if decoded.get("year") and abs(int(decoded["year"]) - model_year) > 1:
        issues.append(f"VIN says {decoded['year']} but the inspection is for {model_year}.")
    if decoded.get("make") and decoded["make"].lower() not in vehicle.make.lower():
        issues.append(f"VIN says {decoded['make']} but you selected {vehicle.make}.")
    if decoded.get("model") and vehicle.model.lower() not in decoded["model"].lower() and decoded["model"].lower() not in vehicle.model.lower():
        issues.append(f"VIN says {decoded['model']} but you selected {vehicle.model}.")

    return {
        "available": True,
        "mismatch": bool(issues),
        "issues": issues,
        "decoded": decoded,
        "warnings": result.warnings,
    }


GERMAN_MAKES = {"mercedes-benz", "bmw", "audi", "porsche", "volkswagen", "vw", "mini"}
KOREAN_MAKES = {"hyundai", "kia", "ssangyong", "genesis"}
JAPANESE_MAKES = {
    "toyota",
    "honda",
    "lexus",
    "nissan",
    "mitsubishi",
    "subaru",
    "suzuki",
    "mazda",
    "infiniti",
    "acura",
}


def brand_tier_for(make: str) -> BrandTier:
    name = (make or "").strip().lower()
    if name in GERMAN_MAKES:
        return BrandTier.german_luxury
    if name in KOREAN_MAKES:
        return BrandTier.korean
    if name in JAPANESE_MAKES:
        return BrandTier.japanese
    return BrandTier.american


def _norm_name(value: str | None) -> str:
    return re.sub(r"[^a-z0-9]", "", (value or "").lower())


def model_candidates(decoded: dict[str, Any]) -> list[str]:
    """Names vPIC may use for a catalogue model.

    vPIC splits some models: Lexus "RX 350" decodes as model "RX" with trim "350", and a
    "Land Cruiser Prado" may carry "Prado" in the series. Compare without spaces or dashes.
    """
    model = (decoded.get("model") or "").strip()
    if not model:
        return []
    names = [model]
    for extra in (decoded.get("trim"), decoded.get("series")):
        extra = (extra or "").strip()
        if extra:
            names.append(f"{model} {extra}")
            # "350h" / "350 F Sport": the leading token is the model number.
            names.append(f"{model} {extra.split()[0]}")
    seen: list[str] = []
    for name in names:
        key = _norm_name(name)
        if key and key not in seen:
            seen.append(key)
    return seen


async def find_catalogue_vehicle(
    session: AsyncSession, make: str, decoded: dict[str, Any], year: int
) -> Vehicle | None:
    """Return the vehicle whose make, model name and year range match the decode.

    Prefers a priced catalogue row over an ad-hoc one, and the most specific name
    (e.g. "RX 350" over a hypothetical "RX").
    """
    candidates = model_candidates(decoded)
    if not make or not candidates:
        return None
    rows = list(
        (
            await session.scalars(
                select(Vehicle).where(
                    func.lower(Vehicle.make) == make.lower(),
                    Vehicle.year_start <= int(year),
                    Vehicle.year_end >= int(year),
                )
            )
        ).all()
    )
    best: tuple[int, int, Vehicle] | None = None
    for row in rows:
        key = _norm_name(row.model)
        if key not in candidates:
            continue
        priced = 0 if (row.optimal_specs or {}).get("adhoc") else 1
        rank = (priced, len(key))
        if best is None or rank > best[:2]:
            best = (*rank, row)
    return best[2] if best else None


async def resolve_vehicle(session: AsyncSession, raw_vin: str) -> tuple[Vehicle, bool, VinResult]:
    """Decode and return the catalogue car, or create an ad-hoc one (no price).

    Returns (vehicle, adhoc, result). Ad-hoc rows have zero medians, so the catalogue
    list excludes them and grading runs without a price modifier.
    """
    result = await lookup(session, raw_vin)
    if not result.valid:
        raise ValueError(result.warnings[0] if result.warnings else "Invalid VIN")

    decoded = result.decoded or {}
    make = (decoded.get("make") or "").strip()
    model = (decoded.get("model") or "").strip()
    year = decoded.get("year")
    if not (make and model and year):
        raise ValueError("This VIN did not decode to a usable make, model and year.")

    vehicle = await find_catalogue_vehicle(session, make, decoded, int(year))
    if vehicle:
        # Ad-hoc rows also fall inside their own year range, so trust the marker.
        return vehicle, bool((vehicle.optimal_specs or {}).get("adhoc")), result

    adhoc = await session.scalar(
        select(Vehicle)
        .where(
            func.lower(Vehicle.make) == make.lower(),
            func.lower(Vehicle.model) == model.lower(),
            Vehicle.year_start == int(year),
            Vehicle.year_end == int(year),
            Vehicle.ngn_price_local_median == 0,
        )
        .order_by(Vehicle.id)
    )
    if adhoc:
        return adhoc, True, result

    adhoc = Vehicle(
        make=make.title(),
        model=model,
        year_start=int(year),
        year_end=int(year),
        brand_tier=brand_tier_for(make),
        optimal_specs={"adhoc": True, "decoded": decoded},
        known_weak_points={},
        ngn_price_local_median=0,
        ngn_price_tokunbo_median=0,
        price_source=PriceSource.estimate,
    )
    session.add(adhoc)
    await session.commit()
    await session.refresh(adhoc)
    return adhoc, True, result
