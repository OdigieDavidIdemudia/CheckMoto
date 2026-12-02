"""Launch promo: first verdict free for new accounts, capped, idempotent. Offline."""

from __future__ import annotations

import asyncio
import os
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.environ.setdefault("CHECKMOTO_ENV", "local")
os.environ.setdefault("DATABASE_URL", "sqlite+aiosqlite:///./checkmoto.promo.db")
os.environ["CHECKMOTO_GEMINI_MOCK"] = "true"
PROMO_START = datetime.now(timezone.utc) - timedelta(hours=1)
os.environ["CHECKMOTO_PROMO_START"] = PROMO_START.isoformat()
os.environ["CHECKMOTO_PROMO_CAP"] = "100"
_db = Path(os.environ["DATABASE_URL"].split("///", 1)[1])
if _db.exists():
    _db.unlink()

from fastapi.testclient import TestClient
from sqlalchemy import func, select

from app.auth import AuthUser, current_user
from app.database import Session
from app.main import _maybe_grant_free_verdict, app
from app.models import Inspection, PromoGrant, ReportEntitlement, User

VIN = "1HGCM82633A004352"


def _as(uid: str) -> None:
    app.dependency_overrides[current_user] = lambda: AuthUser(uid=uid, email=f"{uid}@example.com")


def _grade(client: TestClient, vehicle_id: str, items: list[dict]) -> dict:
    response = client.post(
        "/api/grade",
        json={
            "vehicle_id": vehicle_id,
            "condition_type": "tokunbo",
            "model_year": 2015,
            "asking_price_ngn": 6_500_000,
            "vin": VIN,
            "answers": [{"item_id": item["id"], "status": "pass"} for item in items],
        },
    )
    assert response.status_code == 200, response.text
    return response.json()


async def _count(model) -> int:
    async with Session() as session:
        return int(await session.scalar(select(func.count()).select_from(model)) or 0)


async def _add_old_user(uid: str) -> None:
    async with Session() as session:
        session.add(User(firebase_uid=uid, email=f"{uid}@example.com", created_at=PROMO_START - timedelta(days=1)))
        await session.commit()


async def _regrant(uid: str, inspection_id: str) -> bool:
    async with Session() as session:
        return await _maybe_grant_free_verdict(session, uid, inspection_id)


async def _fill_to(cap: int, template_id: str) -> None:
    """Create real users, inspections and grants until the cap is reached."""
    async with Session() as session:
        template = await session.get(Inspection, template_id)
        assert template is not None
        have = int(await session.scalar(select(func.count()).select_from(PromoGrant)) or 0)
        for n in range(cap - have):
            uid = f"filler-{n}"
            session.add(User(firebase_uid=uid, email=f"{uid}@example.com"))
            row = Inspection(
                firebase_uid=uid,
                vehicle_id=template.vehicle_id,
                vin=template.vin,
                condition_type=template.condition_type,
                asking_price_ngn=template.asking_price_ngn,
                answers=template.answers,
                mechanical_score=template.mechanical_score,
                price_modifier=template.price_modifier,
                composite_score=template.composite_score,
                final_grade=template.final_grade,
                total_repair_cost_ngn=template.total_repair_cost_ngn,
                fair_offer_price_ngn=template.fair_offer_price_ngn,
            )
            session.add(row)
            await session.flush()
            session.add(PromoGrant(firebase_uid=uid, inspection_id=row.id, source="launch_free"))
            session.add(ReportEntitlement(inspection_id=row.id, firebase_uid=uid, payment_id=None))
        await session.commit()


def main() -> None:
    with TestClient(app) as client:
        promo = client.get("/api/promo")
        assert promo.status_code == 200, promo.text
        assert promo.json() == {"active": True, "cap": 100, "granted": 0, "remaining": 100}, promo.json()
        assert "public" in promo.headers["cache-control"] and "max-age=60" in promo.headers["cache-control"]
        assert not {"uid", "firebase_uid", "email"} & set(promo.json())

        vehicles = client.get("/api/vehicles").json()
        camry = next(v for v in vehicles if v["model"] == "Camry")
        items = client.get(f"/api/vehicles/{camry['id']}/checklist?persona=beginner").json()["items"]

        # 1. New account after the start: first saved inspection is a free, complete verdict.
        _as("new-a")
        first = _grade(client, camry["id"], items)
        assert first["paid"] is True and first["launch_offer"] is True, first
        assert first["report"]["fair_offer_price_ngn"] > 0 and first["negotiation_script"], first
        reopened = client.get(f"/api/inspections/{first['inspection_id']}").json()
        assert reopened["paid"] is True and reopened["launch_offer"] is True, reopened
        assert asyncio.run(_count(PromoGrant)) == 1

        # 2. Second inspection by the same account: no second free verdict.
        second = _grade(client, camry["id"], items)
        assert second["paid"] is False and second["launch_offer"] is False, second
        assert asyncio.run(_count(PromoGrant)) == 1

        # 3. Idempotent: re-running the grant for the same inspection never grants twice.
        assert asyncio.run(_regrant("new-a", first["inspection_id"])) is False
        assert asyncio.run(_regrant("new-a", second["inspection_id"])) is False
        again = client.get(f"/api/inspections/{first['inspection_id']}").json()
        assert again["paid"] is True and again["launch_offer"] is True, again
        assert asyncio.run(_count(PromoGrant)) == 1
        assert asyncio.run(_count(ReportEntitlement)) == 1

        # 4. Account created before the start: nothing.
        asyncio.run(_add_old_user("old-user"))
        _as("old-user")
        old = _grade(client, camry["id"], items)
        assert old["paid"] is False and old["launch_offer"] is False, old
        assert asyncio.run(_count(PromoGrant)) == 1

        # 5. Cap: with 100 real grants in place, grant 101 is refused.
        asyncio.run(_fill_to(100, first["inspection_id"]))
        assert asyncio.run(_count(PromoGrant)) == 100
        _as("new-b")
        late = _grade(client, camry["id"], items)
        assert late["paid"] is False and late["launch_offer"] is False, late
        assert asyncio.run(_count(PromoGrant)) == 100

        final = client.get("/api/promo").json()
        assert final == {"active": False, "cap": 100, "granted": 100, "remaining": 0}, final

        # 6. Deleting the free inspection releases its entitlement and detaches the grant.
        _as("new-a")
        deleted = client.delete(f"/api/inspections/{first['inspection_id']}")
        assert deleted.status_code == 200, deleted.text
        async def _delete_state():
            async with Session() as session:
                grant = await session.get(PromoGrant, "new-a")
                entitlement = await session.get(ReportEntitlement, first["inspection_id"])
                return (grant.inspection_id if grant else "missing"), entitlement is None
        grant_ref, entitlement_gone = asyncio.run(_delete_state())
        assert grant_ref is None and entitlement_gone is True, (grant_ref, entitlement_gone)
        assert asyncio.run(_count(PromoGrant)) == 100

    app.dependency_overrides.clear()
    print(f"promo tests passed: granted={final['granted']} remaining={final['remaining']} active={final['active']}")


if __name__ == "__main__":
    main()
