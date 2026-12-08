"""Account deletion: data is removed, payment records are kept detached."""

from __future__ import annotations

import asyncio
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.environ.setdefault("CHECKMOTO_ENV", "local")
os.environ["DATABASE_URL"] = "sqlite+aiosqlite:///./checkmoto.account.db"
os.environ["CHECKMOTO_GEMINI_MOCK"] = "true"
os.environ["CHECKMOTO_ADMIN_UIDS"] = "dev-user"
os.environ["CHECKMOTO_UPLOAD_DIR"] = str(Path(".tmp_account_uploads").resolve())

from fastapi.testclient import TestClient
from sqlalchemy import select

from app.database import Session
from app.main import app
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

DB = Path(os.environ["DATABASE_URL"].split("///", 1)[1])
MEDIA = Path(os.environ["CHECKMOTO_UPLOAD_DIR"]) / "account-test-audio.m4a"


def _clean() -> None:
    for path in (DB, MEDIA):
        if path.exists():
            path.unlink()
    MEDIA.parent.mkdir(parents=True, exist_ok=True)
    MEDIA.write_bytes(b"fake audio")


async def _seed() -> None:
    async with Session() as session:
        vehicle = await session.scalar(select(Vehicle))
        assert vehicle is not None

        other = User(firebase_uid="other-user", email="other@example.com")
        session.add(other)
        await session.flush()

        inspection = Inspection(
            firebase_uid="dev-user",
            vehicle_id=vehicle.id,
            vin="4T1BF1FK5FU123456",
            condition_type="tokunbo",
            asking_price_ngn=7_900_000,
            answers={"media_retained": False},
            audio_url="/uploads/account-test-audio.m4a",
            mechanical_score=90,
            price_modifier=1,
            composite_score=90,
            final_grade="A",
            total_repair_cost_ngn=0,
            fair_offer_price_ngn=7_400_000,
        )
        other_inspection = Inspection(
            firebase_uid="other-user",
            vehicle_id=vehicle.id,
            vin="1HGCM82633A004352",
            condition_type="tokunbo",
            asking_price_ngn=5_000_000,
            answers={},
            mechanical_score=80,
            price_modifier=1,
            composite_score=80,
            final_grade="B",
            total_repair_cost_ngn=0,
            fair_offer_price_ngn=5_000_000,
        )
        session.add_all([inspection, other_inspection])
        await session.flush()

        settings_row = await session.get(UserSettings, "dev-user")
        if settings_row is None:
            settings_row = UserSettings(firebase_uid="dev-user")
            session.add(settings_row)
        settings_row.city = "Lagos"
        settings_row.onboarding_complete = True

        session.add_all(
            [
                ConsentEvent(firebase_uid="dev-user", scope="processing", granted=True, version="test"),
                CreditBalance(firebase_uid="dev-user", credits=3),
                Payment(
                    firebase_uid="dev-user",
                    inspection_id=inspection.id,
                    package="single",
                    verdicts=1,
                    amount_kobo=200_000,
                    reference="acct-delete-test",
                    status="paid",
                    raw={"customer": {"email": "buyer@checkmoto.ng"}, "reference": "acct-delete-test"},
                ),
                ReportEntitlement(
                    inspection_id=inspection.id,
                    firebase_uid="dev-user",
                ),
                PromoGrant(firebase_uid="dev-user", inspection_id=inspection.id),
                CommunityReward(contributor_uid="dev-user", credits=1, helped_count_at_grant=3),
                CommunityView(
                    source_inspection_id=inspection.id,
                    contributor_uid="dev-user",
                    viewer_uid="other-user",
                    viewer_inspection_id=other_inspection.id,
                    vin="4T1BF1FK5FU123456",
                ),
            ]
        )
        await session.commit()


async def _counts() -> dict[str, int]:
    async with Session() as session:
        return {
            "users": len((await session.scalars(select(User))).all()),
            "settings": len((await session.scalars(select(UserSettings))).all()),
            "consent": len((await session.scalars(select(ConsentEvent))).all()),
            "credits": len((await session.scalars(select(CreditBalance))).all()),
            "inspections": len((await session.scalars(select(Inspection))).all()),
            "entitlements": len((await session.scalars(select(ReportEntitlement))).all()),
            "rewards": len((await session.scalars(select(CommunityReward))).all()),
            "views": len((await session.scalars(select(CommunityView))).all()),
            "payments": len((await session.scalars(select(Payment))).all()),
            "grants": len((await session.scalars(select(PromoGrant))).all()),
            "audit": len((await session.scalars(select(AdminAudit))).all()),
        }


def main() -> None:
    _clean()
    with TestClient(app) as client:
        assert client.get("/api/me").status_code == 200
        asyncio.run(_seed())

        wrong = client.request("DELETE", "/api/account", json={"confirm": "no"})
        assert wrong.status_code == 422, wrong.text
        assert MEDIA.exists(), "a rejected confirmation must not touch media"

        deleted = client.request("DELETE", "/api/account", json={"confirm": "DELETE"})
        assert deleted.status_code == 200, deleted.text
        assert deleted.json()["deleted"] is True

        counts = asyncio.run(_counts())
        # dev-user is gone; the other buyer remains. A tombstone user holds the payments.
        assert counts["users"] == 2, counts
        assert counts["settings"] == 0, counts
        assert counts["consent"] == 0, counts
        assert counts["credits"] == 0, counts
        assert counts["entitlements"] == 0, counts
        assert counts["rewards"] == 0, counts
        assert counts["views"] == 0, counts
        assert counts["inspections"] == 1, counts
        assert counts["payments"] == 1, counts
        assert counts["grants"] == 1, counts
        assert counts["audit"] == 1, counts
        assert not MEDIA.exists(), "media must be deleted"

    async def _payments() -> list[Payment]:
        async with Session() as session:
            return list((await session.scalars(select(Payment))).all())

    async def _users() -> list[User]:
        async with Session() as session:
            return list((await session.scalars(select(User))).all())

    async def _grants() -> list[PromoGrant]:
        async with Session() as session:
            return list((await session.scalars(select(PromoGrant))).all())

    payments = asyncio.run(_payments())
    assert payments[0].firebase_uid.startswith("deleted-"), payments[0].firebase_uid
    assert payments[0].raw == {}, "the Paystack payload must be stripped"
    assert payments[0].inspection_id is None
    assert "buyer@checkmoto.ng" not in str(payments[0].__dict__)

    users = asyncio.run(_users())
    tombstone = next(row for row in users if row.firebase_uid.startswith("deleted-"))
    assert tombstone.email is None

    grants = asyncio.run(_grants())
    assert grants[0].firebase_uid.startswith("deleted-"), grants[0].firebase_uid

    print("account deletion tests passed")


if __name__ == "__main__":
    main()
