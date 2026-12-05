from __future__ import annotations

"""Opt-in community VIN history.

Only inspections whose owner currently grants contribution consent are visible.
Everything identifying is stripped: no names, emails, photos, contact details,
asking prices, offers or free-text notes. A buyer sees when the car was inspected,
the city, the grade, the mileage and what was found, before paying anything.

Withdrawing consent removes every inspection by that user from the results, even
ones graded earlier. Rewards already earned are kept.

A past inspection is never a substitute for a new one, and it never changes a grade.
"""

from datetime import datetime, timedelta, timezone
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app import vin as vin_service
from app.models import (
    ChecklistTemplate,
    CommunityReward,
    CommunityView,
    ConsentEvent,
    CreditBalance,
    Inspection,
    User,
    UserSettings,
    Vehicle,
)
from app.service import ITEM_LABELS

SHOWN_LIMIT = 5
MILEAGE_DROP_RATIO = 0.98  # a later reading more than 2% lower is flagged
FREQUENT_VINS = 5  # distinct VINs in FREQUENT_DAYS marks a frequent inspector
FREQUENT_DAYS = 30
HELPS_PER_CREDIT = 3
CREDITS_PER_MONTH = 3

NOTE = (
    "Only prior CheckMoto inspections shared with the owner's contribution consent are shown. "
    "A past inspection may be out of date; run your own. "
    "No names, photos, contact details or notes are included."
)
_SEVERITY = {"fail": 2, "minor_wear": 1}


def _utc(value: datetime) -> datetime:
    # SQLite returns naive datetimes; they were written as UTC.
    return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value.astimezone(timezone.utc)


def _month_start(value: datetime) -> str:
    """Month precision only, so an exact time cannot identify who inspected."""
    return value.strftime("%Y-%m-01")


def _month_label(value: datetime) -> str:
    return value.strftime("%b %Y")


def _humanise(item_key: str) -> str:
    return ITEM_LABELS.get(item_key, item_key.replace("_", " "))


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


async def _shared_rows(
    session: AsyncSession,
    vin: str,
    viewer_uid: str | None = None,
    before: datetime | None = None,
) -> list[tuple[Inspection, Vehicle]]:
    """Shared inspections for a VIN, oldest first. Consent is applied before any limit."""
    contributors = await _contributors(session)
    if not contributors:
        return []
    rows = list(
        (
            await session.execute(
                select(Inspection, Vehicle)
                .join(Vehicle, Inspection.vehicle_id == Vehicle.id)
                .where(Inspection.vin == vin)
                .order_by(Inspection.created_at.asc(), Inspection.id.asc())
            )
        ).all()
    )
    cutoff = _utc(before) if before is not None else None
    return [
        (record, vehicle)
        for record, vehicle in rows
        if record.firebase_uid in contributors
        and record.firebase_uid != viewer_uid
        and (cutoff is None or _utc(record.created_at) < cutoff)
    ]


async def _frequent_inspectors(session: AsyncSession, uids: set[str]) -> set[str]:
    if not uids:
        return set()
    since = datetime.now(timezone.utc) - timedelta(days=FREQUENT_DAYS)
    rows = (
        await session.execute(
            select(Inspection.firebase_uid, Inspection.vin, Inspection.created_at).where(
                Inspection.firebase_uid.in_(uids), Inspection.vin.is_not(None)
            )
        )
    ).all()
    vins: dict[str, set[str]] = {}
    for uid, vin, created_at in rows:
        if created_at is not None and _utc(created_at) >= since:
            vins.setdefault(uid, set()).add(vin)
    return {uid for uid, found in vins.items() if len(found) >= FREQUENT_VINS}


async def _cities(session: AsyncSession, uids: set[str]) -> dict[str, str | None]:
    if not uids:
        return {}
    rows = await session.execute(
        select(UserSettings.firebase_uid, UserSettings.city).where(UserSettings.firebase_uid.in_(uids))
    )
    return {uid: city for uid, city in rows.all()}


def _odometer_km(record: Inspection) -> int | None:
    reading = (record.answers or {}).get("odometer") or {}
    km = reading.get("km")
    return int(km) if isinstance(km, (int, float)) and km >= 0 else None


def _fmt_km(km: int) -> str:
    return f"{km:,} km"


def _mileage_flag(rows: list[tuple[int, datetime]]) -> dict[str, Any] | None:
    """`rows` are (km, when), oldest first. Flags the largest drop below an earlier reading."""
    peak: tuple[int, datetime] | None = None
    worst: dict[str, Any] | None = None
    for km, when in rows:
        if peak is not None and km < peak[0] * MILEAGE_DROP_RATIO:
            drop = peak[0] - km
            if worst is None or drop > worst["drop_km"]:
                worst = {"drop_km": drop, "from_km": peak[0], "from_at": peak[1], "to_km": km, "to_at": when}
        if peak is None or km > peak[0]:
            peak = (km, when)
    if worst is None:
        return None
    return {
        "type": "mileage_down",
        "from_km": worst["from_km"],
        "from_at": _month_start(worst["from_at"]),
        "to_km": worst["to_km"],
        "to_at": _month_start(worst["to_at"]),
        "message": (
            f"Mileage went down between inspections ({_fmt_km(worst['from_km'])} in "
            f"{_month_label(worst['from_at'])}, {_fmt_km(worst['to_km'])} in "
            f"{_month_label(worst['to_at'])}). Possible rollback."
        ),
    }


async def _item_keys(session: AsyncSession, rows: list[tuple[Inspection, Vehicle]]) -> dict[str, str]:
    """Map checklist template id -> stable item key, for the answers that matter."""
    ids = {
        answer.get("item_id")
        for record, _ in rows
        for answer in (record.answers or {}).get("items", [])
        if answer.get("status") in _SEVERITY or answer.get("status") == "pass"
    }
    ids.discard(None)
    if not ids:
        return {}
    found = await session.execute(
        select(ChecklistTemplate.id, ChecklistTemplate.item_key).where(ChecklistTemplate.id.in_(ids))
    )
    return {template_id: key for template_id, key in found.all() if key}


def _answers_by_key(record: Inspection, keys: dict[str, str]) -> dict[str, dict]:
    out: dict[str, dict] = {}
    for answer in (record.answers or {}).get("items", []):
        key = keys.get(answer.get("item_id"))
        if key:
            out[key] = answer
    return out


def _disagreement(rows: list[tuple[Inspection, Vehicle]], keys: dict[str, str]) -> list[str]:
    """Item keys that failed in one inspection and were later passed on the owner's word alone."""
    failed: set[str] = set()
    disagreed: list[str] = []
    for record, _ in rows:  # oldest first
        for key, answer in _answers_by_key(record, keys).items():
            status = answer.get("status")
            if status == "fail":
                failed.add(key)
            elif status == "pass" and key in failed and answer.get("source", "self") == "self":
                if key not in disagreed:
                    disagreed.append(key)
    return disagreed


def _past_findings(rows: list[tuple[Inspection, Vehicle]], keys: dict[str, str]) -> list[dict[str, Any]]:
    """One entry per checklist item: the worst past finding, newest when equal."""
    best: dict[str, dict[str, Any]] = {}
    for record, _ in rows:  # oldest first, so a later equal severity replaces an earlier one
        for key, answer in _answers_by_key(record, keys).items():
            status = answer.get("status")
            if status not in _SEVERITY:
                continue
            current = best.get(key)
            if current is None or _SEVERITY[status] >= _SEVERITY[current["status"]]:
                best[key] = {
                    "item_key": key,
                    "status": status,
                    "source": "audio" if answer.get("source") == "audio" else (
                        "photo" if answer.get("source") == "image" else "answer"
                    ),
                    "inspected_at": _month_start(_utc(record.created_at)),
                }
    return sorted(best.values(), key=lambda f: (-_SEVERITY[f["status"]], f["item_key"]))


def _invalid(vin: str, note: str) -> dict[str, Any]:
    return {"available": False, "vin": vin, "count": 0, "inspections": [], "flags": [], "findings": [], "note": note}


async def prior_inspections(
    session: AsyncSession,
    raw_vin: str,
    viewer_uid: str | None = None,
    public: bool = False,
    limit: int = SHOWN_LIMIT,
) -> dict[str, Any]:
    vin = vin_service.normalise(raw_vin)
    valid, warnings = vin_service.validate_vin(vin)
    if not valid:
        return _invalid(vin, warnings[0] if warnings else "Invalid VIN.")

    rows = await _shared_rows(session, vin, viewer_uid)  # oldest first
    keys = await _item_keys(session, rows)

    flags: list[dict[str, Any]] = []
    readings = [(km, _utc(record.created_at)) for record, _ in rows if (km := _odometer_km(record)) is not None]
    mileage = _mileage_flag(readings)
    if mileage:
        flags.append(mileage)
    conflicts = _disagreement(rows, keys)
    if conflicts and public:
        # The public preview says that they disagree, never on what.
        flags.append({"type": "disagree", "message": "Earlier inspections disagree on a check. Run your own."})
    elif conflicts:
        flags.append(
            {
                "type": "disagree",
                "items": conflicts,
                "message": "Earlier inspections disagree on: "
                + ", ".join(_humanise(key) for key in conflicts)
                + ". Check it yourself.",
            }
        )

    newest_first = list(reversed(rows))
    result: dict[str, Any] = {
        "available": True,
        "vin": vin,
        "count": len(rows),
        "flags": flags,
        "note": NOTE,
    }

    def _summary(record: Inspection, vehicle: Vehicle) -> dict[str, Any]:
        data = record.answers or {}
        return {
            "inspected_at": _month_start(_utc(record.created_at)),
            "grade": record.final_grade,
            "composite_score": record.composite_score,
            "odometer_km": _odometer_km(record),
            "model_year": data.get("model_year"),
            "vehicle_label": data.get("vehicle_label") or f"{vehicle.make} {vehicle.model}",
            "dealbreakers": bool((data.get("report") or {}).get("dealbreakers_triggered")),
        }

    if public:
        if newest_first:
            latest = _summary(*newest_first[0])
            # Public view shows only the grade and mileage; the score stays signed-in.
            result["latest"] = {k: latest[k] for k in ("inspected_at", "grade", "odometer_km")}
        result["inspections"] = []
        result["findings"] = []
        return result

    shown = newest_first[:limit]
    uids = {record.firebase_uid for record, _ in shown}
    cities = await _cities(session, uids)
    frequent = await _frequent_inspectors(session, uids)
    inspections = []
    for record, vehicle in shown:
        row = _summary(record, vehicle)
        row["city"] = cities.get(record.firebase_uid)
        row["frequent_inspector"] = record.firebase_uid in frequent
        inspections.append(row)
    result["inspections"] = inspections
    result["findings"] = _past_findings(rows, keys)
    return result


async def mileage_flag_for(session: AsyncSession, record: Inspection) -> dict[str, Any] | None:
    """Compare a buyer's own odometer reading with earlier shared readings for the same VIN."""
    km = _odometer_km(record)
    if km is None or not record.vin:
        return None
    prior = await _shared_rows(session, record.vin, record.firebase_uid, before=record.created_at)
    readings = [(value, _utc(item.created_at)) for item, _ in prior if (value := _odometer_km(item)) is not None]
    if not readings:
        return None
    peak_km, peak_at = max(readings, key=lambda reading: reading[0])
    if km >= peak_km * MILEAGE_DROP_RATIO:
        return None
    return {
        "type": "mileage_down",
        "from_km": peak_km,
        "from_at": _month_start(peak_at),
        "to_km": km,
        "to_at": _month_start(_utc(record.created_at)),
        "message": (
            f"Mileage went down since an earlier inspection ({_fmt_km(peak_km)} in "
            f"{_month_label(peak_at)}, now {_fmt_km(km)}). Possible rollback."
        ),
    }


# ---- Reward ---------------------------------------------------------------


async def helped_count(session: AsyncSession, uid: str) -> int:
    return int(
        await session.scalar(
            select(func.count()).select_from(CommunityView).where(CommunityView.contributor_uid == uid)
        )
        or 0
    )


async def credits_earned(session: AsyncSession, uid: str) -> int:
    return int(
        await session.scalar(
            select(func.coalesce(func.sum(CommunityReward.credits), 0)).where(
                CommunityReward.contributor_uid == uid
            )
        )
        or 0
    )


async def record_help(session: AsyncSession, viewer_uid: str, record: Inspection) -> int:
    """Count this saved inspection as a help for each contributor who shared the same VIN earlier.

    Returns the number of credits granted. A buyer helps a contributor at most once, and a
    buyer cannot help themselves.
    """
    if not record.vin:
        return 0
    vin, record_id = record.vin, record.id  # plain values: a rollback expires the ORM objects
    prior = await _shared_rows(session, vin, viewer_uid, before=record.created_at)
    # Reward only the newest window the buyer could actually have been shown, not every
    # older contributor hidden behind the five-row summary limit.
    newest_by_contributor: dict[str, str] = {}
    for source, _ in prior[-SHOWN_LIMIT:]:
        newest_by_contributor[source.firebase_uid] = source.id

    granted = 0
    for contributor_uid, source_id in newest_by_contributor.items():
        exists = await session.scalar(
            select(CommunityView.id).where(
                CommunityView.contributor_uid == contributor_uid, CommunityView.viewer_uid == viewer_uid
            )
        )
        if exists:
            continue
        session.add(
            CommunityView(
                source_inspection_id=source_id,
                contributor_uid=contributor_uid,
                viewer_uid=viewer_uid,
                viewer_inspection_id=record_id,
                vin=vin,
            )
        )
        try:
            await session.commit()
        except IntegrityError:
            await session.rollback()
            continue
        granted += await maybe_reward(session, contributor_uid)
    return granted


async def maybe_reward(session: AsyncSession, contributor_uid: str, now: datetime | None = None) -> int:
    """Grant one credit per completed set of three helped buyers, up to three a month.

    Idempotent: credits already granted are subtracted from what is due.
    """
    now = now or datetime.now(timezone.utc)
    # Serialises concurrent grants for one contributor on Postgres; a no-op on SQLite.
    await session.execute(select(User.firebase_uid).where(User.firebase_uid == contributor_uid).with_for_update())

    helped = await helped_count(session, contributor_uid)
    due = helped // HELPS_PER_CREDIT - await credits_earned(session, contributor_uid)
    if due <= 0:
        await session.commit()
        return 0

    month_start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    this_month = [
        row
        for row in (
            await session.scalars(
                select(CommunityReward).where(CommunityReward.contributor_uid == contributor_uid)
            )
        ).all()
        if _utc(row.created_at) >= month_start
    ]
    allowed = CREDITS_PER_MONTH - sum(row.credits for row in this_month)
    grant = min(due, allowed)
    if grant <= 0:
        await session.commit()
        return 0

    earned = await credits_earned(session, contributor_uid)
    for step in range(grant):
        session.add(
            CommunityReward(
                contributor_uid=contributor_uid,
                credits=1,
                helped_count_at_grant=(earned + step + 1) * HELPS_PER_CREDIT,
                created_at=now,
            )
        )
    balance = await session.get(CreditBalance, contributor_uid)
    if balance is None:
        balance = CreditBalance(firebase_uid=contributor_uid, credits=0)
        session.add(balance)
    balance.credits = (balance.credits or 0) + grant
    await session.commit()
    return grant


async def summary_for(session: AsyncSession, uid: str) -> dict[str, int]:
    await maybe_reward(session, uid)  # catches up credits held back by the monthly cap
    return {"helped": await helped_count(session, uid), "credits_earned": await credits_earned(session, uid)}
