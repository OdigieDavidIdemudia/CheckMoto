"""Read-only admin queries and the admin audit trail.

The admin dashboard deliberately exposes product records, not media or buyer notes.
Destructive money actions stay in the Paystack dashboard.
"""

from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone
from typing import Any

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app import community as community_service
from app import payments as payment_service
from app.config import get_settings
from app.models import (
    AdminAudit,
    CommunityReward,
    CommunityView,
    ConsentEvent,
    CreditBalance,
    Inspection,
    Payment,
    PromoGrant,
    ReportEntitlement,
    User,
    UserSettings,
    Vehicle,
)

logger = logging.getLogger("checkmoto.admin")


def _iso(value: datetime | None) -> str | None:
    return value.isoformat() if value else None


def _money(kobo: int | None) -> int:
    return int(kobo or 0) // 100


def _user_row(
    record: User,
    settings_row: UserSettings | None,
    inspections: int,
    paid_verdicts: int,
    paid_ngn: int,
    credits: int,
) -> dict[str, Any]:
    return {
        "uid": record.firebase_uid,
        "email": record.email,
        "persona": record.persona.value if hasattr(record.persona, "value") else str(record.persona),
        "created_at": _iso(record.created_at),
        "city": settings_row.city if settings_row else None,
        "onboarding_complete": bool(settings_row.onboarding_complete) if settings_row else False,
        "inspections": inspections,
        "paid_verdicts": paid_verdicts,
        "paid_ngn": paid_ngn,
        "credits": credits,
    }


def _payment_row(payment: Payment, email: str | None) -> dict[str, Any]:
    return {
        "reference": payment.reference,
        "email": email,
        "package": payment.package,
        "verdicts": payment.verdicts,
        "amount_ngn": _money(payment.amount_kobo),
        "status": payment.status,
        "created_at": _iso(payment.created_at),
        "paid_at": _iso(payment.paid_at),
    }


async def summary(session: AsyncSession) -> dict[str, Any]:
    base = await payment_service.admin_stats(session)
    now = datetime.now(timezone.utc)
    users_30d = await session.scalar(
        select(func.count()).select_from(User).where(User.created_at >= now - timedelta(days=30))
    )
    onboarded = await session.scalar(
        select(func.count()).select_from(UserSettings).where(UserSettings.onboarding_complete.is_(True))
    )
    community_views = await session.scalar(select(func.count()).select_from(CommunityView))
    community_rewards = await session.scalar(
        select(func.coalesce(func.sum(CommunityReward.credits), 0))
    )
    granted = await session.scalar(select(func.count()).select_from(PromoGrant))
    settings = get_settings()
    promo = {
        "cap": settings.promo_cap,
        "granted": int(granted or 0),
        "remaining": max(settings.promo_cap - int(granted or 0), 0),
    }
    return {
        **base,
        "users_30d": int(users_30d or 0),
        "onboarded": int(onboarded or 0),
        "community_views": int(community_views or 0),
        "community_rewards": int(community_rewards or 0),
        "promo": promo,
        "generated_at": now.isoformat(),
    }


async def users(session: AsyncSession, search: str = "", limit: int = 50, offset: int = 0) -> dict[str, Any]:
    search = (search or "").strip()
    filters = []
    if search:
        pattern = f"%{search.lower()}%"
        filters.append(
            or_(
                func.lower(User.email).like(pattern),
                func.lower(User.firebase_uid).like(pattern),
            )
        )
    total = await session.scalar(select(func.count()).select_from(User).where(*filters))
    rows = list(
        (
            await session.scalars(
                select(User).where(*filters).order_by(User.created_at.desc()).limit(limit).offset(offset)
            )
        ).all()
    )
    uids = [row.firebase_uid for row in rows]
    if not uids:
        return {"users": [], "total": int(total or 0)}

    settings_rows = {
        row.firebase_uid: row
        for row in (
            await session.scalars(select(UserSettings).where(UserSettings.firebase_uid.in_(uids)))
        ).all()
    }
    inspection_counts = {
        uid: int(count or 0)
        for uid, count in (
            await session.execute(
                select(Inspection.firebase_uid, func.count())
                .where(Inspection.firebase_uid.in_(uids))
                .group_by(Inspection.firebase_uid)
            )
        ).all()
    }
    paid_counts = {
        uid: int(count or 0)
        for uid, count in (
            await session.execute(
                select(ReportEntitlement.firebase_uid, func.count())
                .where(ReportEntitlement.firebase_uid.in_(uids))
                .group_by(ReportEntitlement.firebase_uid)
            )
        ).all()
    }
    paid_amounts = {
        uid: int(amount or 0)
        for uid, amount in (
            await session.execute(
                select(Payment.firebase_uid, func.coalesce(func.sum(Payment.amount_kobo), 0))
                .where(Payment.firebase_uid.in_(uids), Payment.status == "paid")
                .group_by(Payment.firebase_uid)
            )
        ).all()
    }
    credit_rows = {
        row.firebase_uid: row.credits
        for row in (
            await session.scalars(select(CreditBalance).where(CreditBalance.firebase_uid.in_(uids)))
        ).all()
    }
    return {
        "users": [
            _user_row(
                row,
                settings_rows.get(row.firebase_uid),
                inspection_counts.get(row.firebase_uid, 0),
                paid_counts.get(row.firebase_uid, 0),
                _money(paid_amounts.get(row.firebase_uid, 0)),
                int(credit_rows.get(row.firebase_uid, 0) or 0),
            )
            for row in rows
        ],
        "total": int(total or 0),
    }


async def user_detail(session: AsyncSession, uid: str) -> dict[str, Any] | None:
    record = await session.get(User, uid)
    if record is None:
        return None
    settings_row = await session.get(UserSettings, uid)
    consents: dict[str, dict[str, Any]] = {}
    for event in (
        await session.scalars(
            select(ConsentEvent)
            .where(ConsentEvent.firebase_uid == uid)
            .order_by(ConsentEvent.created_at.desc(), ConsentEvent.id.desc())
        )
    ).all():
        if event.scope not in consents:
            consents[event.scope] = {
                "granted": event.granted,
                "version": event.version,
                "updated_at": _iso(event.created_at),
            }

    inspection_rows = list(
        (
            await session.execute(
                select(Inspection, Vehicle)
                .join(Vehicle, Inspection.vehicle_id == Vehicle.id)
                .where(Inspection.firebase_uid == uid)
                .order_by(Inspection.created_at.desc())
                .limit(50)
            )
        ).all()
    )
    inspection_ids = [row[0].id for row in inspection_rows]
    paid_ids = set(
        (
            await session.scalars(
                select(ReportEntitlement.inspection_id).where(
                    ReportEntitlement.inspection_id.in_(inspection_ids)
                )
            )
        ).all()
    ) if inspection_ids else set()

    inspections = [
        {
            "id": inspection.id,
            "vin": inspection.vin,
            "created_at": _iso(inspection.created_at),
            "vehicle_label": f"{vehicle.make} {vehicle.model}",
            "model_year": (inspection.answers or {}).get("model_year"),
            "grade": inspection.final_grade,
            "score": inspection.composite_score,
            "repair_cost_ngn": inspection.total_repair_cost_ngn,
            "paid": inspection.id in paid_ids,
        }
        for inspection, vehicle in inspection_rows
    ]
    payments = [
        _payment_row(row, record.email)
        for row in (
            await session.scalars(
                select(Payment)
                .where(Payment.firebase_uid == uid)
                .order_by(Payment.created_at.desc())
                .limit(50)
            )
        ).all()
    ]
    paid_kobo = await session.scalar(
        select(func.coalesce(func.sum(Payment.amount_kobo), 0)).where(
            Payment.firebase_uid == uid, Payment.status == "paid"
        )
    )
    credits = await session.get(CreditBalance, uid)
    audit = [
        {
            "action": row.action,
            "detail": row.detail,
            "created_at": _iso(row.created_at),
        }
        for row in (
            await session.scalars(
                select(AdminAudit)
                .where(AdminAudit.target_uid == uid)
                .order_by(AdminAudit.created_at.desc())
                .limit(50)
            )
        ).all()
    ]
    return {
        "user": _user_row(
            record,
            settings_row,
            len(inspections),
            len(paid_ids),
            _money(paid_kobo),
            int(credits.credits if credits else 0),
        ),
        "consents": consents,
        "community": {
            "helped": await community_service.helped_count(session, uid),
            "credits_earned": await community_service.credits_earned(session, uid),
        },
        "inspections": inspections,
        "payments": payments,
        "audit": audit,
    }


async def payments(session: AsyncSession, limit: int = 100, offset: int = 0) -> dict[str, Any]:
    total = await session.scalar(select(func.count()).select_from(Payment))
    rows = (
        await session.execute(
            select(Payment, User.email)
            .join(User, Payment.firebase_uid == User.firebase_uid, isouter=True)
            .order_by(Payment.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
    ).all()
    return {"payments": [_payment_row(payment, email) for payment, email in rows], "total": int(total or 0)}


async def inspections(session: AsyncSession, limit: int = 100, offset: int = 0) -> dict[str, Any]:
    total = await session.scalar(select(func.count()).select_from(Inspection))
    rows = (
        await session.execute(
            select(Inspection, User.email, Vehicle)
            .join(User, Inspection.firebase_uid == User.firebase_uid, isouter=True)
            .join(Vehicle, Inspection.vehicle_id == Vehicle.id)
            .order_by(Inspection.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
    ).all()
    ids = [row[0].id for row in rows]
    paid_ids = set(
        (
            await session.scalars(
                select(ReportEntitlement.inspection_id).where(ReportEntitlement.inspection_id.in_(ids))
            )
        ).all()
    ) if ids else set()
    return {
        "inspections": [
            {
                "id": inspection.id,
                "vin": inspection.vin,
                "email": email,
                "created_at": _iso(inspection.created_at),
                "vehicle_label": f"{vehicle.make} {vehicle.model}",
                "model_year": (inspection.answers or {}).get("model_year"),
                "grade": inspection.final_grade,
                "score": inspection.composite_score,
                "repair_cost_ngn": inspection.total_repair_cost_ngn,
                "paid": inspection.id in paid_ids,
            }
            for inspection, email, vehicle in rows
        ],
        "total": int(total or 0),
    }


async def community_overview(session: AsyncSession, limit: int = 100) -> dict[str, Any]:
    helped = await session.scalar(select(func.count()).select_from(CommunityView))
    rewards = await session.scalar(select(func.coalesce(func.sum(CommunityReward.credits), 0)))
    rows = (
        await session.execute(
            select(CommunityReward, User.email)
            .join(User, CommunityReward.contributor_uid == User.firebase_uid, isouter=True)
            .order_by(CommunityReward.created_at.desc())
            .limit(limit)
        )
    ).all()
    return {
        "helped": int(helped or 0),
        "credits_earned": int(rewards or 0),
        "rewards": [
            {
                "email": email,
                "credits": reward.credits,
                "created_at": _iso(reward.created_at),
            }
            for reward, email in rows
        ],
    }


async def audit(session: AsyncSession, limit: int = 100) -> dict[str, Any]:
    rows = (
        await session.scalars(select(AdminAudit).order_by(AdminAudit.created_at.desc()).limit(limit))
    ).all()
    return {
        "audit": [
            {
                "admin_email": row.admin_email,
                "admin_uid": row.admin_uid,
                "action": row.action,
                "target_uid": row.target_uid,
                "detail": row.detail,
                "created_at": _iso(row.created_at),
            }
            for row in rows
        ]
    }


async def log(
    session: AsyncSession,
    *,
    admin_uid: str,
    admin_email: str | None,
    action: str,
    target_uid: str | None = None,
    detail: dict[str, Any] | None = None,
) -> None:
    session.add(
        AdminAudit(
            admin_uid=admin_uid,
            admin_email=admin_email,
            action=action,
            target_uid=target_uid,
            detail=detail or {},
        )
    )
    try:
        await session.commit()
    except Exception:  # noqa: BLE001 - an audit failure must not break the admin view
        await session.rollback()
        logger.exception("admin audit write failed")
