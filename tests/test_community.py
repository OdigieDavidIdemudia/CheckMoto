from __future__ import annotations

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.environ.setdefault("CHECKMOTO_ENV", "local")
os.environ["CHECKMOTO_GEMINI_MOCK"] = "true"  # never call the live model from a test
os.environ.setdefault("DATABASE_URL", "sqlite+aiosqlite:///./checkmoto.community.db")
# The assertions count inspections, so every run starts from an empty database.
_db_file = Path(os.environ["DATABASE_URL"].split("///", 1)[1])
if _db_file.exists():
    _db_file.unlink()

import asyncio
import faulthandler
from datetime import datetime, timedelta, timezone

# A hang is a failure: print where it is stuck and stop.
faulthandler.dump_traceback_later(100, exit=True)
from unittest.mock import patch

from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app import community as community_service
from app import vin as vin_service
from app.auth import AuthUser, current_user
from app.database import create_schema
from app.main import app
from app.models import CommunityReward, CommunityView, CreditBalance, Inspection
from app.seed import seed_database

VIN = "1HGCM82633A004352"
VERSION = "2026-11-29"

A, B, C, D = "contributor-a", "buyer-b", "contributor-c", "buyer-d"
state = {"uid": A}


def _fake_vin_decode(vin: str):
    return vin_service.VinResult(
        vin=vin,
        valid=True,
        decoded={"make": "Toyota", "model": "Camry", "year": 2015, "trim": "LE"},
        warnings=[],
    )


vin_service.decode_vin = _fake_vin_decode


def _bootstrap() -> None:
    asyncio.run(create_schema())
    asyncio.run(seed_database())


def _as(uid: str) -> None:
    state["uid"] = uid


def _db(coro_fn):
    """Run a coroutine against the test database on its own engine and event loop.

    The app's pooled connections belong to the TestClient's loop, so they are not reused here.
    """

    async def run():
        engine = create_async_engine(os.environ["DATABASE_URL"], poolclass=NullPool)
        try:
            async with async_sessionmaker(engine, expire_on_commit=False)() as session:
                return await coro_fn(session)
        finally:
            await engine.dispose()

    return asyncio.run(run())


def _onboard(client: TestClient, city: str) -> None:
    done = client.put(
        "/api/me/onboarding",
        json={
            "persona": "beginner",
            "city": city,
            "processing_consent": True,
            "contribution_consent": True,
            "version": VERSION,
        },
    )
    assert done.status_code == 200, done.text


def _inspect(client, vehicle, checklist, odometer=None, unit="km", fail_first=False, vin=VIN):
    answers = [{"item_id": item["id"], "status": "pass"} for item in checklist["items"]]
    if fail_first:
        answers[0]["status"] = "fail"
    body = {
        "vehicle_id": vehicle["id"],
        "condition_type": "tokunbo",
        "model_year": 2015,
        "asking_price_ngn": 6_500_000,
        "vin": vin,
        "answers": answers,
    }
    if odometer is not None:
        body["odometer_value"] = odometer
        body["odometer_unit"] = unit
    return client.post("/api/grade", json=body)


def _no_leaks(body: dict) -> None:
    keys: set[str] = set()

    def walk(value) -> None:
        if isinstance(value, dict):
            for key, inner in value.items():
                keys.add(str(key))
                walk(inner)
        elif isinstance(value, list):
            for inner in value:
                walk(inner)

    walk(body)
    banned = {
        "asking_price_ngn", "fair_offer_price_ngn", "negotiation_script", "ai_summary", "audio_url",
        "dashboard_photo_url", "vin_photo_url", "firebase_uid", "uid", "email", "notes", "answers", "id",
    }
    assert not (keys & banned), (keys & banned, body)
    assert "@" not in str(body), body


def main() -> None:
    _bootstrap()
    app.dependency_overrides[current_user] = lambda: AuthUser(uid=state["uid"], email=f"{state['uid']}@example.com")

    # Pure rules: equal, higher and small drops never flag; a drop over 2% does.
    now = datetime(2026, 3, 1, tzinfo=timezone.utc)
    later = now + timedelta(days=60)
    assert community_service._mileage_flag([(61_000, now), (61_000, later)]) is None
    assert community_service._mileage_flag([(61_000, now), (70_000, later)]) is None
    assert community_service._mileage_flag([(61_000, now), (60_000, later)]) is None  # 1.6% drop
    assert community_service._mileage_flag([(61_000, now), (59_000, later)])["type"] == "mileage_down"

    with TestClient(app) as client:
        vehicle = client.post("/api/vin/resolve", json={"vin": VIN}).json()["vehicle"]
        checklist = client.get(f"/api/vehicles/{vehicle['id']}/checklist?persona=beginner").json()
        first_key = checklist["items"][0]["item_key"]

        # Odometer is validated: over 2,000,000 km, miles converted, bad unit rejected.
        _as(A)
        _onboard(client, "Lagos")
        assert _inspect(client, vehicle, checklist, odometer=2_000_001).status_code == 422
        assert _inspect(client, vehicle, checklist, odometer=1_300_000, unit="mi").status_code == 422
        assert _inspect(client, vehicle, checklist, odometer=-5).status_code == 422
        assert _inspect(client, vehicle, checklist, odometer=1000, unit="furlong").status_code == 422
        assert _db(lambda s: s.scalar(select(func.count()).select_from(Inspection))) == 0

        # A (shared, Lagos) inspects at 61,000 km and fails the first check.
        first = _inspect(client, vehicle, checklist, odometer=61_000, fail_first=True)
        assert first.status_code == 200, first.text
        stored = _db(lambda s: s.scalar(select(Inspection).where(Inspection.firebase_uid == A)))
        assert stored.answers["odometer"] == {"value": 61_000, "unit": "km", "km": 61_000}, stored.answers
        # The odometer is inside the sealed report.
        assert stored.answers["integrity"]["report_sha256"]

        # The owner never sees their own inspection as history.
        own = client.get(f"/api/vin/{VIN}/community").json()
        assert own["count"] == 0 and own["inspections"] == [], own

        # B has not shared. B sees A's summary for free, with city, mileage and the finding.
        _as(B)
        seen = client.get(f"/api/vin/{VIN}/community").json()
        assert seen["available"] is True and seen["count"] == 1, seen
        row = seen["inspections"][0]
        assert row["city"] == "Lagos" and row["odometer_km"] == 61_000, row
        assert row["inspected_at"].endswith("-01"), row  # month precision only
        assert row["frequent_inspector"] is False
        assert seen["findings"] == [
            {
                "item_key": first_key,
                "status": "fail",
                "source": "answer",
                "inspected_at": row["inspected_at"],
            }
        ], seen
        assert seen["flags"] == [], seen
        _no_leaks(seen)

        # B saves their own inspection. The past fail does not change B's grade.
        b_first = _inspect(client, vehicle, checklist, odometer=61_500)
        assert b_first.status_code == 200, b_first.text
        assert b_first.json()["report"]["grade"] == "A", b_first.json()["report"]
        assert b_first.json()["mileage_flag"] is None  # higher than before
        assert _db(lambda s: community_service.helped_count(s, A)) == 1

        # The same buyer saving again counts once.
        assert _inspect(client, vehicle, checklist, odometer=61_600).status_code == 200
        assert _db(lambda s: community_service.helped_count(s, A)) == 1

        # B did not share, so B never appears for anyone else.
        _as(C)
        _onboard(client, "Abuja")
        for_c = client.get(f"/api/vin/{VIN}/community").json()
        assert for_c["count"] == 1, for_c

        # C shares: 30,000 miles (48,280 km) and passes the check A failed, on their word alone.
        c_inspection = _inspect(client, vehicle, checklist, odometer=30_000, unit="mi")
        assert c_inspection.status_code == 200, c_inspection.text
        assert c_inspection.json()["mileage_flag"]["type"] == "mileage_down", c_inspection.json()
        assert "61,000 km" in c_inspection.json()["mileage_flag"]["message"]
        assert "now 48,280 km" in c_inspection.json()["mileage_flag"]["message"]
        stored_c = _db(lambda s: s.scalar(select(Inspection).where(Inspection.firebase_uid == C)))
        assert stored_c.answers["odometer"]["km"] == 48_280, stored_c.answers
        # The same flag is returned when the saved verdict is opened again.
        reopened = client.get(f"/api/inspections/{c_inspection.json()['inspection_id']}").json()
        assert reopened["mileage_flag"]["type"] == "mileage_down", reopened

        # D sees both shared rows, newest first, both flags, and never B's.
        _as(D)
        both = client.get(f"/api/vin/{VIN}/community").json()
        assert both["count"] == 2, both
        assert [r["city"] for r in both["inspections"]] == ["Abuja", "Lagos"], both
        kinds = {flag["type"]: flag for flag in both["flags"]}
        assert set(kinds) == {"mileage_down", "disagree"}, both["flags"]
        assert kinds["mileage_down"]["from_km"] == 61_000 and kinds["mileage_down"]["to_km"] == 48_280, kinds
        assert "Possible rollback" in kinds["mileage_down"]["message"]
        assert kinds["disagree"]["items"] == [first_key], kinds
        _no_leaks(both)

        # Public view: count, latest date, grade and mileage; no findings, no item names.
        public = _db(lambda s: community_service.prior_inspections(s, VIN, public=True))
        assert public["count"] == 2 and public["inspections"] == [] and public["findings"] == [], public
        assert public["latest"]["grade"] == "A" and public["latest"]["odometer_km"] == 48_280, public
        assert not any("items" in flag for flag in public["flags"]), public
        assert first_key not in str(public), public
        _no_leaks(public)

        patched_history = {
            "recalls": [], "recall_count": 0, "complaints": [], "complaint_count": 0,
            "source": "NHTSA (US records only)", "note": "No records found.",
        }

        async def _history(*_a, **_k):
            return patched_history

        async def _safety(*_a, **_k):
            return None

        with (
            patch("app.main.history_service.lookup", new=_history),
            patch("app.main.safety_service.lookup", new=_safety),
        ):
            preview = client.get(f"/api/preview/{VIN}").json()
        assert preview["community"]["count"] == 2 and preview["community"]["inspections"] == [], preview["community"]
        _no_leaks(preview["community"])

        # D saves: the third distinct buyer to help A earns A exactly one credit.
        assert _db(lambda s: community_service.helped_count(s, A)) == 2
        assert _db(lambda s: community_service.credits_earned(s, A)) == 0
        assert _inspect(client, vehicle, checklist, odometer=50_000).status_code == 200
        assert _db(lambda s: community_service.helped_count(s, A)) == 3
        assert _db(lambda s: community_service.credits_earned(s, A)) == 1
        assert _db(lambda s: s.get(CreditBalance, A)).credits == 1
        # C helped by D, B and... only D and none before: C has been seen by D alone.
        assert _db(lambda s: community_service.helped_count(s, C)) == 1
        # Saving again changes nothing (idempotent).
        assert _inspect(client, vehicle, checklist, odometer=50_100).status_code == 200
        assert _db(lambda s: community_service.credits_earned(s, A)) == 1

        # A cannot help themselves, and viewing alone never counts.
        _as(A)
        assert _inspect(client, vehicle, checklist, odometer=62_000).status_code == 200
        assert _db(lambda s: community_service.helped_count(s, A)) == 3
        assert client.get("/api/me/community").json() == {"helped": 3, "credits_earned": 1}

        # Frequent inspector: 5 different VINs in 30 days labels the row, never the person.
        async def _more_vins(session):
            template = await session.scalar(select(Inspection).where(Inspection.firebase_uid == A))
            for index in range(4):
                session.add(
                    Inspection(
                        firebase_uid=A,
                        vehicle_id=template.vehicle_id,
                        vin=f"TESTVIN{index:010d}"[:17],
                        condition_type=template.condition_type,
                        asking_price_ngn=1,
                        answers={},
                        mechanical_score=1,
                        price_modifier=0,
                        composite_score=1,
                        final_grade="F",
                        total_repair_cost_ngn=0,
                        fair_offer_price_ngn=0,
                    )
                )
            await session.commit()

        _db(_more_vins)
        _as(D)
        labelled = client.get(f"/api/vin/{VIN}/community").json()
        by_city = {r["city"]: r for r in labelled["inspections"]}
        assert by_city["Lagos"]["frequent_inspector"] is True, labelled
        assert by_city["Abuja"]["frequent_inspector"] is False, labelled

        # Monthly cap: 15 more helped buyers are due 5 credits, but only 3 a month are paid.
        async def _fake_helps(session):
            source = await session.scalar(select(Inspection).where(Inspection.firebase_uid == A))
            for index in range(15):
                session.add(
                    CommunityView(
                        source_inspection_id=source.id,
                        contributor_uid=A,
                        viewer_uid=f"fake-viewer-{index}",
                        viewer_inspection_id=source.id,
                        vin=VIN,
                    )
                )
            await session.commit()

        _db(_fake_helps)
        month = datetime.now(timezone.utc)
        assert _db(lambda s: community_service.maybe_reward(s, A, month)) == 2  # 1 earned already
        assert _db(lambda s: community_service.credits_earned(s, A)) == 3
        assert _db(lambda s: community_service.maybe_reward(s, A, month)) == 0  # idempotent, capped
        next_month = (month.replace(day=1) + timedelta(days=32)).replace(day=1)
        assert _db(lambda s: community_service.maybe_reward(s, A, next_month)) == 3
        assert _db(lambda s: community_service.credits_earned(s, A)) == 6  # 18 helps / 3
        assert _db(lambda s: s.get(CreditBalance, A)).credits == 6
        assert _db(lambda s: s.scalar(select(func.count()).select_from(CommunityReward))) == 6

        # Withdrawal hides rows at once. Credits already earned stay.
        _as(A)
        assert client.post("/api/me/consents", json={"scope": "contribution", "granted": False, "version": VERSION}).status_code == 200
        _as(D)
        after_a = client.get(f"/api/vin/{VIN}/community").json()
        assert after_a["count"] == 1 and after_a["inspections"][0]["city"] == "Abuja", after_a
        # With A hidden there is nothing left to disagree with.
        assert after_a["flags"] == [], after_a
        _as(C)
        assert client.post("/api/me/consents", json={"scope": "contribution", "granted": False, "version": VERSION}).status_code == 200
        _as(D)
        hidden = client.get(f"/api/vin/{VIN}/community").json()
        assert hidden["count"] == 0 and hidden["inspections"] == [], hidden
        assert _db(lambda s: community_service.credits_earned(s, A)) == 6

        invalid = client.get("/api/vin/SHORT/community").json()
        assert invalid["available"] is False and invalid["count"] == 0, invalid

    app.dependency_overrides.clear()
    print(
        "Community history test passed: odometer, redaction, flags, public view, "
        "rewards (idempotent, capped), consent withdrawal."
    )


if __name__ == "__main__":
    main()
