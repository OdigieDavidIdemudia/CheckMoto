from __future__ import annotations

"""Paystack payments and verdict credits.

Prices are server-side only. The client sends a package id, never an amount.
Amounts are stored and sent to Paystack in kobo.
"""

import hashlib
import hmac
import uuid
from datetime import datetime, timezone
from typing import Any

import httpx
from sqlalchemy import func, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import Settings, get_settings
from app.models import CreditBalance, Inspection, Payment, ReportEntitlement, User

PACKAGES: dict[str, dict[str, int]] = {
    "single": {"verdicts": 1, "amount_kobo": 200_000},
    "five": {"verdicts": 5, "amount_kobo": 700_000},
    # ₦12,000 (₦1,200 per verdict) so the bigger pack is never worse value than the 5-pack.
    "ten": {"verdicts": 10, "amount_kobo": 1_200_000},
}


class PaymentError(Exception):
    pass


def package_list() -> list[dict[str, Any]]:
    return [
        {
            "id": key,
            "verdicts": value["verdicts"],
            "amount_kobo": value["amount_kobo"],
            "amount_ngn": value["amount_kobo"] // 100,
            "per_verdict_ngn": value["amount_kobo"] // 100 // value["verdicts"],
        }
        for key, value in PACKAGES.items()
    ]


def _reference() -> str:
    return f"cm_{uuid.uuid4().hex}"


async def _paystack_post(path: str, payload: dict[str, Any], settings: Settings) -> dict[str, Any]:
    if not settings.paystack_secret_key:
        raise PaymentError("Payments are not configured yet.")
    async with httpx.AsyncClient(timeout=20.0) as client:
        response = await client.post(
            f"{settings.paystack_base_url}{path}",
            json=payload,
            headers={"Authorization": f"Bearer {settings.paystack_secret_key}"},
        )
    try:
        body = response.json()
    except ValueError as exc:
        raise PaymentError("Paystack returned an unreadable response.") from exc
    if response.status_code >= 400 or not body.get("status"):
        raise PaymentError(body.get("message") or "Paystack rejected the request.")
    return body["data"]


async def _paystack_get(path: str, settings: Settings) -> dict[str, Any]:
    if not settings.paystack_secret_key:
        raise PaymentError("Payments are not configured yet.")
    async with httpx.AsyncClient(timeout=20.0) as client:
        response = await client.get(
            f"{settings.paystack_base_url}{path}",
            headers={"Authorization": f"Bearer {settings.paystack_secret_key}"},
        )
    try:
        body = response.json()
    except ValueError as exc:
        raise PaymentError("Paystack returned an unreadable response.") from exc
    if response.status_code >= 400 or not body.get("status"):
        raise PaymentError(body.get("message") or "Paystack rejected the request.")
    return body["data"]


async def initialize(
    session: AsyncSession,
    user: User,
    package: str,
    inspection_id: str | None,
) -> dict[str, Any]:
    definition = PACKAGES.get(package)
    if definition is None:
        raise PaymentError("Unknown package.")

    settings = get_settings()
    if not settings.payments_mock and not settings.paystack_secret_key:
        raise PaymentError("Payments are not configured yet.")
    if not user.email:
        raise PaymentError("Add an email to your account before paying.")

    reference = _reference()
    payment = Payment(
        firebase_uid=user.firebase_uid,
        inspection_id=inspection_id,
        package=package,
        verdicts=definition["verdicts"],
        amount_kobo=definition["amount_kobo"],
        reference=reference,
        status="pending",
    )
    session.add(payment)
    await session.commit()

    if settings.payments_mock:
        return {
            "reference": reference,
            "mock": True,
            "authorization_url": f"{settings.frontend_url}/?payment={reference}",
        }

    data = await _paystack_post(
        "/transaction/initialize",
        {
            "email": user.email,
            "amount": definition["amount_kobo"],
            "currency": "NGN",
            "reference": reference,
            "callback_url": f"{settings.frontend_url}/?payment={reference}",
            "metadata": {
                "firebase_uid": user.firebase_uid,
                "inspection_id": inspection_id,
                "package": package,
            },
        },
        settings,
    )
    return {
        "reference": reference,
        "mock": False,
        "authorization_url": data.get("authorization_url"),
        "access_code": data.get("access_code"),
    }


async def _lock(session: AsyncSession, key: str) -> None:
    """Serialise money mutations on PostgreSQL; SQLite tests remain single-writer."""
    if get_settings().database_url.startswith("postgresql"):
        await session.execute(text("SELECT pg_advisory_xact_lock(hashtext(:key))"), {"key": key})


async def credit_balance(session: AsyncSession, uid: str) -> int:
    row = await session.get(CreditBalance, uid)
    return row.credits if row else 0


async def has_entitlement(session: AsyncSession, uid: str, inspection_id: str) -> bool:
    row = await session.get(ReportEntitlement, inspection_id)
    return bool(row and row.firebase_uid == uid)


async def spend_credit(
    session: AsyncSession,
    uid: str,
    inspection_id: str,
    payment_id: str | None = None,
) -> bool:
    """Spend exactly one credit and create the entitlement in one transaction."""
    await _lock(session, f"credit:{uid}")
    existing = await session.get(ReportEntitlement, inspection_id)
    if existing:
        return existing.firebase_uid == uid
    balance = await session.get(CreditBalance, uid, with_for_update=True)
    if not balance or balance.credits < 1:
        return False
    balance.credits -= 1
    session.add(
        ReportEntitlement(
            inspection_id=inspection_id,
            firebase_uid=uid,
            payment_id=payment_id,
        )
    )
    try:
        await session.commit()
    except IntegrityError:
        # Another request may have created this inspection's entitlement first. Never
        # leave a failed debit in the session; return the idempotent result instead.
        await session.rollback()
        existing = await session.get(ReportEntitlement, inspection_id)
        return bool(existing and existing.firebase_uid == uid)
    return True


async def _mark_paid(session: AsyncSession, payment: Payment, data: dict[str, Any]) -> None:
    """Settle one Paystack payment atomically and repair an older partial settlement."""
    await _lock(session, f"payment:{payment.id}")
    payment = await session.scalar(
        select(Payment)
        .where(Payment.id == payment.id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    if payment is None:
        raise PaymentError("Payment not found.")
    await _lock(session, f"credit:{payment.firebase_uid}")

    newly_paid = payment.status != "paid"
    balance = await session.get(CreditBalance, payment.firebase_uid, with_for_update=True)
    if newly_paid:
        payment.status = "paid"
        payment.channel = data.get("channel")
        payment.paid_at = datetime.now(timezone.utc)
        payment.raw = data
        if balance is None:
            balance = CreditBalance(firebase_uid=payment.firebase_uid, credits=0)
            session.add(balance)
        balance.credits += payment.verdicts

    # A single-verdict checkout is entitled as part of settlement. For a historical
    # partial settlement, complete the purchased report without charging a second time.
    if payment.inspection_id:
        entitlement = await session.get(ReportEntitlement, payment.inspection_id)
        if entitlement is None:
            session.add(
                ReportEntitlement(
                    inspection_id=payment.inspection_id,
                    firebase_uid=payment.firebase_uid,
                    payment_id=payment.id,
                )
            )
            if newly_paid:
                # PACKAGES always has at least one verdict. Spend the one attached to
                # this checkout in the same transaction that granted it.
                assert balance is not None
                balance.credits -= 1

    try:
        await session.commit()
    except IntegrityError:
        await session.rollback()
        raise PaymentError("Payment is being confirmed. Please try again in a moment.")


async def verify(session: AsyncSession, reference: str, uid: str | None = None) -> dict[str, Any]:
    payment = await session.scalar(select(Payment).where(Payment.reference == reference))
    if payment is None or (uid is not None and payment.firebase_uid != uid):
        raise PaymentError("Payment not found.")

    settings = get_settings()
    if payment.status != "paid":
        if settings.payments_mock and settings.environment != "production":
            await _mark_paid(
                session,
                payment,
                {
                    "status": "success",
                    "reference": reference,
                    "amount": payment.amount_kobo,
                    "currency": "NGN",
                    "channel": "mock",
                },
            )
        else:
            data = await _paystack_get(f"/transaction/verify/{reference}", settings)
            if data.get("status") != "success":
                raise PaymentError("That payment was not successful.")
            if int(data.get("amount") or 0) != payment.amount_kobo:
                raise PaymentError("The paid amount does not match the price.")
            if (data.get("currency") or "").upper() != "NGN":
                raise PaymentError("The payment currency is not NGN.")
            await _mark_paid(session, payment, data)
        await session.refresh(payment)

    return {
        "reference": reference,
        "paid": payment.status == "paid",
        "credits": await credit_balance(session, payment.firebase_uid),
        "inspection_id": payment.inspection_id,
        "entitled": bool(
            payment.inspection_id
            and await has_entitlement(session, payment.firebase_uid, payment.inspection_id)
        ),
    }


def valid_signature(raw_body: bytes, signature: str | None, secret: str | None) -> bool:
    if not signature or not secret:
        return False
    expected = hmac.new(secret.encode("utf-8"), raw_body, hashlib.sha512).hexdigest()
    return hmac.compare_digest(expected, signature)


async def handle_webhook(session: AsyncSession, payload: dict[str, Any]) -> bool:
    if payload.get("event") != "charge.success":
        return False
    data = payload.get("data") or {}
    reference = data.get("reference")
    if not reference or data.get("status") != "success":
        return False
    payment = await session.scalar(select(Payment).where(Payment.reference == reference))
    if payment is None:
        return False
    if int(data.get("amount") or 0) != payment.amount_kobo:
        return False
    if (data.get("currency") or "").upper() != "NGN":
        return False
    await _mark_paid(session, payment, data)
    return True


async def admin_stats(session: AsyncSession) -> dict[str, Any]:
    users = await session.scalar(select(func.count(User.firebase_uid)))
    inspections = await session.scalar(select(func.count()).select_from(Inspection))
    paid_verdicts = await session.scalar(select(func.count()).select_from(ReportEntitlement))
    payments_paid = await session.scalar(
        select(func.count()).select_from(Payment).where(Payment.status == "paid")
    )
    revenue_kobo = await session.scalar(
        select(func.coalesce(func.sum(Payment.amount_kobo), 0)).where(Payment.status == "paid")
    )
    credits = await session.scalar(select(func.coalesce(func.sum(CreditBalance.credits), 0)))
    recent = (
        await session.scalars(
            select(Payment).where(Payment.status == "paid").order_by(Payment.paid_at.desc()).limit(10)
        )
    ).all()
    return {
        "users": int(users or 0),
        "inspections": int(inspections or 0),
        "paid_verdicts": int(paid_verdicts or 0),
        "payments": int(payments_paid or 0),
        "revenue_ngn": int(revenue_kobo or 0) // 100,
        "credits_outstanding": int(credits or 0),
        "recent": [
            {
                "reference": row.reference,
                "package": row.package,
                "verdicts": row.verdicts,
                "amount_ngn": row.amount_kobo // 100,
                "paid_at": row.paid_at.isoformat() if row.paid_at else None,
            }
            for row in recent
        ],
    }
