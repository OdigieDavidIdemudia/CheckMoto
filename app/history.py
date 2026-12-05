from __future__ import annotations

"""Free vehicle history: NHTSA recalls and complaints by make/model/year.

No key, US-centric. Cached for 30 days because recall lists change slowly. An empty
result is reported as "no records found", never as "clean": NHTSA has no Nigerian
service, accident or repair records. A failed source is reported as unavailable and is
never cached, so an outage is not mistaken for a clean record.
"""

import asyncio
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from typing import Any, Callable
from urllib.parse import quote

import httpx
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Vehicle, VehicleHistory

# api.nhtsa.dot.gov no longer resolves; api.nhtsa.gov is the live host.
RECALLS_URL = "https://api.nhtsa.gov/recalls/recallsByVehicle"
COMPLAINTS_URL = "https://api.nhtsa.gov/complaints/complaintsByVehicle"
CACHE_DAYS = 30
# Bumped when the cached shape or source changes; old rows are ignored, not migrated.
CACHE_VERSION = "v2"
EMPTY_NOTE = "No records found — this is not a clean bill of health."
UNAVAILABLE_NOTE = "The US recall check is unavailable right now. Try again later."
PARTIAL_NOTE = "Part of the US record check is unavailable right now; the counts may be incomplete."

Getter = Callable[[str], Any]


def _get(url: str) -> Any:
    return httpx.get(url, timeout=12.0)


def cache_key(make: str, model: str, year: int) -> str:
    return f"{CACHE_VERSION}|{make.strip().lower()}|{model.strip().lower()}|{year}"


def _load(fetch: Getter, url: str) -> tuple[dict, bool]:
    """Return (payload, ok). A non-2xx status or bad JSON is a failure, not an empty list."""
    try:
        response = fetch(url)
        status = getattr(response, "status_code", 200)
        if status >= 400:
            return {}, False
        payload = response.json()
        return (payload if isinstance(payload, dict) else {}), isinstance(payload, dict)
    except Exception:  # noqa: BLE001 - a failed source must not break the inspection
        return {}, False


def _fetch(make: str, model: str, year: int, getter: Getter | None = None) -> dict[str, Any]:
    fetch = getter or _get
    query = f"make={quote(make)}&model={quote(model)}&modelYear={year}"
    # Both sources in parallel: each can take several seconds.
    with ThreadPoolExecutor(max_workers=2) as pool:
        recall_job = pool.submit(_load, fetch, f"{RECALLS_URL}?{query}")
        complaint_job = pool.submit(_load, fetch, f"{COMPLAINTS_URL}?{query}")
        recall_payload, recalls_ok = recall_job.result()
        complaint_payload, complaints_ok = complaint_job.result()

    recalls = []
    for row in recall_payload.get("results") or []:
        recalls.append(
            {
                "campaign": row.get("NHTSACampaignNumber"),
                "component": row.get("Component"),
                "summary": row.get("Summary"),
                "remedy": row.get("Remedy"),
                "report_date": row.get("ReportReceivedDate"),
            }
        )

    complaints = []
    for row in complaint_payload.get("results") or []:
        complaints.append(
            {
                "component": row.get("components"),
                "summary": row.get("summary"),
                "date": row.get("dateComplaintFiled"),
            }
        )

    return {
        "year": year,
        "recalls": recalls[:10],
        "recall_count": len(recalls),
        "complaints": complaints[:10],
        "complaint_count": len(complaints),
        "source": "NHTSA (US records only)",
        "available": recalls_ok or complaints_ok,
        "complete": recalls_ok and complaints_ok,
    }


def _note(data: dict[str, Any]) -> str | None:
    if not data.get("available", True):
        return UNAVAILABLE_NOTE
    if not data.get("complete", True):
        return PARTIAL_NOTE
    return EMPTY_NOTE if not data.get("recall_count") and not data.get("complaint_count") else None


def history_year(vehicle: Vehicle, year: int | None) -> int:
    """Use the car's own year, clamped to the catalogue range; fall back to the newest."""
    if year is None:
        return vehicle.year_end
    return max(vehicle.year_start, min(vehicle.year_end, int(year)))


async def lookup(session: AsyncSession, vehicle: Vehicle, year: int | None = None) -> dict[str, Any]:
    year = history_year(vehicle, year)
    key = cache_key(vehicle.make, vehicle.model, year)
    row = await session.get(VehicleHistory, key)
    now = datetime.now(timezone.utc)
    if row and isinstance(row.fetched_at, datetime):
        # SQLite returns naive datetimes; treat them as UTC.
        fetched = row.fetched_at if row.fetched_at.tzinfo else row.fetched_at.replace(tzinfo=timezone.utc)
        if now - fetched < timedelta(days=CACHE_DAYS):
            cached_data = row.data or {}
            return {
                **cached_data,
                "cached": True,
                "fetched_at": fetched.isoformat(),
                "note": _note(cached_data),
            }

    data = await asyncio.to_thread(_fetch, vehicle.make, vehicle.model, year)
    if data["complete"]:
        # Only a full answer is cached; a failure must be retried next time.
        if row is None:
            row = VehicleHistory(key=key, data=data, fetched_at=now)
            session.add(row)
        else:
            row.data = data
            row.fetched_at = now
        await session.commit()

    return {**data, "cached": False, "fetched_at": now.isoformat(), "note": _note(data)}
