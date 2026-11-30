from __future__ import annotations

"""Opt-in community VIN history.

Only inspections whose owner currently grants contribution consent are visible.
Everything identifying is stripped: no names, emails, photos, contact details or
free-text notes. A viewer sees the grade, score and date for the same VIN, which
is the useful signal ("this car was checked before, and it graded badly").

Withdrawing consent removes every inspection by that user from the results, even
ones graded earlier. That matches how the contribution consent is worded.
"""

from datetime import datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app import vin as vin_service
from app.models import ConsentEvent, Inspection, Vehicle


async def _contributors(session: AsyncSession) -> set[str]:
    rows = list(
        (
            await session.scalars(
                select(ConsentEvent)
                .where(ConsentEvent.scope == "contribution")
                .order_by(ConsentEvent.created_at.desc(), ConsentEvent.id.desc())
            )
        ).all()
    )
    latest: dict[str, bool] = {}
    for row in rows:
        latest.setdefault(row.firebase_uid, row.granted)
    return {uid for uid, granted in latest.items() if granted}


async def prior_inspections(session: AsyncSession, raw_vin: str, limit: int = 20) -> dict[str, Any]:
    vin = vin_service.normalise(raw_vin)
    valid, warnings = vin_service.validate_vin(vin)
    if not valid:
        return {
            "available": False,
            "vin": vin,
            "count": 0,
            "inspections": [],
            "note": warnings[0] if warnings else "Invalid VIN.",
        }

    contributors = await _contributors(session)
    rows = list(
        (
            await session.execute(
                select(Inspection, Vehicle)
                .join(Vehicle, Inspection.vehicle_id == Vehicle.id)
                .where(Inspection.vin == vin)
                .order_by(Inspection.created_at.desc())
                .limit(limit)
            )
        ).all()
    )

    visible = []
    for record, vehicle in rows:
        if record.firebase_uid not in contributors:
            continue
        data = record.answers or {}
        report = data.get("report") or {}
        visible.append(
            {
                "inspected_at": (
                    record.created_at.isoformat()
                    if isinstance(record.created_at, datetime)
                    else str(record.created_at)
                ),
                "grade": record.final_grade,
                "composite_score": record.composite_score,
                "model_year": data.get("model_year"),
                "vehicle_label": data.get("vehicle_label") or f"{vehicle.make} {vehicle.model}",
                "dealbreakers": bool(report.get("dealbreakers_triggered")),
            }
        )

    return {
        "available": True,
        "vin": vin,
        "count": len(visible),
        "inspections": visible,
        "note": (
            "Only prior CheckMoto inspections shared with the owner's contribution consent are shown. "
            "No names, photos, contact details or notes are included."
        ),
    }
