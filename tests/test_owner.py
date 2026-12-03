"""Owner access: a verified owner email or UID bypasses the verdict paywall."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.environ.setdefault("CHECKMOTO_ENV", "local")
os.environ.setdefault("DATABASE_URL", "sqlite+aiosqlite:///./checkmoto.owner.db")
os.environ["CHECKMOTO_GEMINI_MOCK"] = "true"
os.environ["CHECKMOTO_PROMO_START"] = ""
os.environ["CHECKMOTO_OWNER_EMAILS"] = "owner@example.com"
os.environ["CHECKMOTO_OWNER_UIDS"] = "uid-owner"
_db = Path(os.environ["DATABASE_URL"].split("///", 1)[1])
if _db.exists():
    _db.unlink()

from fastapi.testclient import TestClient

from app.auth import AuthUser, current_user
from app.main import app

VIN = "1HGCM82633A004352"
state = {"user": AuthUser(uid="uid-owner", email=None, email_verified=True)}


def _as(user: AuthUser) -> None:
    state["user"] = user


def _grade(client: TestClient, vehicle_id: str, answers: list[dict]) -> dict:
    response = client.post(
        "/api/grade",
        json={
            "vehicle_id": vehicle_id,
            "condition_type": "tokunbo",
            "model_year": 2015,
            "asking_price_ngn": 6_500_000,
            "vin": VIN,
            "answers": answers,
        },
    )
    assert response.status_code == 200, response.text
    return response.json()


def _locked(body: dict) -> None:
    assert body["paid"] is False, body
    assert body["report"]["fair_offer_price_ngn"] == 0, body["report"]
    assert body["negotiation_script"] == "", body
    assert body.get("locked_fields") == ["fair_offer", "findings", "script", "download"], body


def _full(body: dict) -> None:
    assert body["paid"] is True, body
    assert body["locked_fields"] == [], body
    assert body["report"]["fair_offer_price_ngn"] > 0, body["report"]
    assert body["negotiation_script"], body


def main() -> None:
    app.dependency_overrides[current_user] = lambda: state["user"]
    with TestClient(app) as client:
        vehicles = client.get("/api/vehicles").json()
        camry = next(v for v in vehicles if v["model"] == "Camry")
        items = client.get(f"/api/vehicles/{camry['id']}/checklist?persona=beginner").json()["items"]
        wear = next(item for item in items if not item["is_dealbreaker"])
        answers = [
            {"item_id": item["id"], "status": "minor_wear" if item["id"] == wear["id"] else "pass"}
            for item in items
        ]

        # 1. A verified owner email is unlimited, even with no entitlement.
        _as(AuthUser(uid="owner-email-uid", email="OWNER@example.com", email_verified=True))
        me = client.get("/api/me").json()
        assert me["owner"] is True, me
        first = _grade(client, camry["id"], answers)
        _full(first)
        offer = first["report"]["fair_offer_price_ngn"]
        detail = client.get(f"/api/inspections/{first['inspection_id']}").json()
        _full(detail)
        assert detail["findings"], detail

        # 2. An owner UID works without an email.
        _as(AuthUser(uid="uid-owner", email=None, email_verified=False))
        assert client.get("/api/me").json()["owner"] is True
        second = _grade(client, camry["id"], answers)
        _full(second)
        rows = client.get("/api/inspections").json()
        assert all(row["paid"] is True for row in rows), rows

        # 3. An owner email is not enough if Firebase has not verified it.
        _as(AuthUser(uid="unverified-owner", email="owner@example.com", email_verified=False))
        locked = _grade(client, camry["id"], answers)
        _locked(locked)
        assert str(offer) not in json.dumps(locked), "offer leaked into a locked response"

        # 4. A stranger stays locked.
        _as(AuthUser(uid="stranger", email="stranger@example.com", email_verified=True))
        _locked(_grade(client, camry["id"], answers))

        # 5. Owner deletion still works.
        _as(AuthUser(uid="uid-owner", email=None, email_verified=True))
        assert client.delete(f"/api/inspections/{second['inspection_id']}").status_code == 200

    app.dependency_overrides.clear()
    print("owner tests passed: verified email, owner UID, unverified blocked, stranger blocked")


if __name__ == "__main__":
    main()
