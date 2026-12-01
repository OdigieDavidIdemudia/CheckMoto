from __future__ import annotations

"""Free NHTSA crash ratings for the public VIN preview.

US New Car Assessment Program data only. Not every year or trim is rated, and a
missing rating is not a safety claim. Cached for a day because the data is static.
"""

import asyncio
import time
from typing import Any
from urllib.parse import quote

import httpx

BASE = "https://api.nhtsa.gov/SafetyRatings"
USER_AGENT = "CheckMoto/1.0 (https://checkmoto.web.app)"
CACHE_SECONDS = 86_400
_cache: dict[str, tuple[float, dict[str, Any] | None]] = {}

Getter = Any


def _get(url: str) -> Any:
    return httpx.get(url, timeout=8.0, headers={"User-Agent": USER_AGENT})


def _fetch(make: str, model: str, year: int, getter: Getter | None = None) -> dict[str, Any] | None:
    fetch = getter or _get
    variants_url = (
        f"{BASE}/modelyear/{year}/make/{quote(make)}/model/{quote(model)}?format=json"
    )
    variants = (fetch(variants_url).json() or {}).get("Results") or []
    if not variants:
        return None

    vehicle_id = variants[0].get("VehicleId")
    if not vehicle_id:
        return None

    rows = (fetch(f"{BASE}/VehicleId/{vehicle_id}?format=json").json() or {}).get("Results") or []
    if not rows:
        return None
    row = rows[0]

    def stars(key: str) -> str | None:
        value = str(row.get(key) or "").strip()
        return value if value.isdigit() else None

    result = {
        "vehicle": row.get("VehicleDescription"),
        "overall": stars("OverallRating"),
        "front": stars("OverallFrontCrashRating"),
        "side": stars("OverallSideCrashRating"),
        "rollover": stars("RolloverRating"),
        "side_pole": stars("SidePoleCrashRating"),
        "esc": row.get("NHTSAElectronicStabilityControl") or None,
        "forward_collision": row.get("NHTSAForwardCollisionWarning") or None,
        "lane_departure": row.get("NHTSALaneDepartureWarning") or None,
        "source": "NHTSA New Car Assessment Program (US)",
        "note": "US crash ratings. Not every year or trim is rated; a missing rating is not a safety claim.",
    }
    if not any(result[key] for key in ("overall", "front", "side", "rollover")):
        return None
    return result


async def lookup(make: str, model: str, year: int) -> dict[str, Any] | None:
    key = f"{make}|{model}|{year}".strip().lower()
    now = time.time()
    cached = _cache.get(key)
    if cached and now - cached[0] < CACHE_SECONDS:
        return cached[1]

    try:
        data = await asyncio.to_thread(_fetch, make, model, year)
    except Exception:  # noqa: BLE001 - a slow rating source must not break the preview
        data = None

    if len(_cache) > 500:
        _cache.clear()
    # Cache successes for a day. Cache misses briefly so a transient failure is retried.
    _cache[key] = (now, data)
    if data is None:
        _cache[key] = (now - CACHE_SECONDS + 300, data)
    return data
