from __future__ import annotations

"""Free vehicle history: NHTSA recalls and complaints by make/model/year.

No key, US-centric. Cached for 30 days because recall lists change slowly. An empty
result is reported as "no records found", never as "clean": NHTSA has no Nigerian
service, accident or repair records.
"""

import asyncio
from datetime import datetime, timedelta, timezone
from typing import Any, Callable
from urllib.parse import quote

import httpx
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Vehicle, VehicleHistory

RECALLS_URL = "https://api.nhtsa.dot.gov/recalls/recallsByVehicle"
COMPLAINTS_URL = "https://api.nhtsa.dot.gov/complaints/complaintsByVehicle"
CACHE_DAYS = 30
EMPTY_NOTE = "No records found — this is not a clean bill of health."

Getter = Callable[[str], Any]


def _get(url: str) -> Any:
    return httpx.get(url, timeout=12.0)


def cache_key(make: str, model: str, year: int) -> str:
    return f"{make.strip().lower()}|{model.strip().lower()}|{year}"


def _fetch(make: str, model: str, year: int, getter: Getter | None = None) -> dict[str, Any]:
    fetch = getter or _get
    query = f"make={quote(make)}&model={quote(model)}&modelYear={year}"
    try:
        recall_payload = fetch(f"{RECALLS_URL}?{query}").json()
    except Exception:  # noqa: BLE001 - a failed source must not break the inspection
        recall_payload = {}
    try:
        complaint_payload = fetch(f"{COMPLAINTS_URL}?{query}").json()
    except Exception:  # noqa: BLE001
        complaint_payload = {}

    recalls = []
    for row in (recall_payload or {}).get("results") or []:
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
    for row in (complaint_payload or {}).get("results") or []:
        complaints.append(
            {
                "component": row.get("components"),
                "summary": row.get("summary"),
                "date": row.get("dateComplaintFiled"),
            }
        )

    return {
        "recalls": recalls[:10],
        "recall_count": len(recalls),
        "complaints": complaints[:10],
        "complaint_count": len(complaints),
        "source": "NHTSA (US records only)",
    }


def _note(data: dict[str, Any]) -> str | None:
    return EMPTY_NOTE if not data.get("recall_count") and not data.get("complaint_count") else None


async def lookup(session: AsyncSession, vehicle: Vehicle) -> dict[str, Any]:
    year = vehicle.year_end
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
    if row is None:
        row = VehicleHistory(key=key, data=data, fetched_at=now)
        session.add(row)
    else:
        row.data = data
        row.fetched_at = now
    await session.commit()

    return {**data, "cached": False, "fetched_at": now.isoformat(), "note": _note(data)}
