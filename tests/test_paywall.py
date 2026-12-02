"""Verdict paywall: the server redacts unpaid verdicts. Mock payments, offline."""

from __future__ import annotations

import json
import os
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.environ.setdefault("CHECKMOTO_ENV", "local")
os.environ.setdefault("DATABASE_URL", "sqlite+aiosqlite:///./checkmoto.paywall.db")
os.environ["CHECKMOTO_GEMINI_MOCK"] = "true"
os.environ["CHECKMOTO_PAYMENTS_MOCK"] = "1"
os.environ["CHECKMOTO_PROMO_START"] = (datetime.now(timezone.utc) - timedelta(hours=1)).isoformat()
os.environ["CHECKMOTO_PROMO_CAP"] = "100"
_db = Path(os.environ["DATABASE_URL"].split("///", 1)[1])
if _db.exists():
    _db.unlink()

from fastapi.testclient import TestClient

from app.auth import AuthUser, current_user
from app.main import LOCKED_FIELDS, app

VIN = "1HGCM82633A004352"
UID = "paywall-buyer"


def _grade(client: TestClient, vehicle_id: str, answers: list[dict], **extra) -> dict:
    response = client.post(
        "/api/grade",
        json={
            "vehicle_id": vehicle_id,
            "condition_type": "tokunbo",
            "model_year": 2015,
            "asking_price_ngn": 6_500_000,
            "vin": VIN,
            "answers": answers,
            **extra,
        },
    )
    assert response.status_code == 200, response.text
    return response.json()


def _assert_locked(body: dict, offer: int) -> None:
    assert body["paid"] is False, body
    assert body["locked_fields"] == LOCKED_FIELDS, body
    assert body["report"]["fair_offer_price_ngn"] == 0, body["report"]
    assert body["report"]["price_variance_pct"] == 0, body["report"]
    assert body["report"]["price_label"] == "Unlock to see the fair offer", body["report"]
    assert body["negotiation_script"] == "", body
    assert not body.get("market_median_ngn"), body
    assert body.get("findings", []) == [], body
    # The real offer must not appear anywhere in the response, in any format.
    text = json.dumps(body, ensure_ascii=False)
    for needle in (str(offer), f"{offer:,}", f"₦{offer:,}"):
        assert needle not in text, f"offer {needle} leaked: {text[:400]}"


def _assert_full(body: dict) -> None:
    assert body["paid"] is True, body
    assert body["locked_fields"] == [], body
    assert body["report"]["fair_offer_price_ngn"] > 0, body["report"]
    assert body["negotiation_script"], body


def main() -> None:
    app.dependency_overrides[current_user] = lambda: AuthUser(uid=UID, email="buyer@checkmoto.ng")
    with TestClient(app) as client:
        vehicles = client.get("/api/vehicles").json()
        camry = next(v for v in vehicles if v["model"] == "Camry")
        items = client.get(f"/api/vehicles/{camry['id']}/checklist?persona=beginner").json()["items"]
        wear = next(item for item in items if not item["is_dealbreaker"])
        answers = [
            {"item_id": item["id"], "status": "minor_wear" if item["id"] == wear["id"] else "pass"}
            for item in items
        ]

        # 1. Promo first verdict: full.
        first = _grade(client, camry["id"], answers)
        _assert_full(first)
        assert first["launch_offer"] is True, first
        offer = first["report"]["fair_offer_price_ngn"]
        first_detail = client.get(f"/api/inspections/{first['inspection_id']}").json()
        _assert_full(first_detail)
        assert first_detail["findings"], first_detail

        # 2. Second verdict: redacted, even if the client claims it is paid.
        second = _grade(client, camry["id"], answers, paid=True, locked_fields=[])
        _assert_locked(second, offer)
        assert second["report"]["grade"] and second["report"]["total_repair_cost_ngn"] > 0, second
        assert second["ai_summary"], second

        # 3. Direct detail and list access are redacted too.
        second_id = second["inspection_id"]
        detail = client.get(f"/api/inspections/{second_id}").json()
        _assert_locked(detail, offer)
        assert detail["inspection"]["fair_offer_price_ngn"] == 0 and detail["inspection"]["paid"] is False
        rows = {row["id"]: row for row in client.get("/api/inspections").json()}
        assert rows[second_id]["fair_offer_price_ngn"] == 0 and rows[second_id]["paid"] is False, rows[second_id]
        assert rows[second_id]["price_label"] == "Unlock to see the fair offer", rows[second_id]
        assert rows[first["inspection_id"]]["fair_offer_price_ngn"] == offer, rows[first["inspection_id"]]
        assert str(offer) not in json.dumps(rows[second_id])

        # 4. Unlock without credits is refused; a pack adds credits but unlocks nothing.
        assert client.post(f"/api/inspections/{second_id}/unlock").status_code == 402
        pack = client.post("/api/payments/initialize", json={"package": "five"}).json()
        assert "?payment=" in pack["authorization_url"], pack
        verified = client.get(f"/api/payments/verify/{pack['reference']}").json()
        assert verified["paid"] is True and verified["credits"] == 5 and verified["inspection_id"] is None, verified
        _assert_locked(client.get(f"/api/inspections/{second_id}").json(), offer)

        # Spending a credit unlocks, once.
        unlocked = client.post(f"/api/inspections/{second_id}/unlock").json()
        assert unlocked == {"paid": True, "credits": 4}, unlocked
        _assert_full(client.get(f"/api/inspections/{second_id}").json())
        again = client.post(f"/api/inspections/{second_id}/unlock").json()
        assert again == {"paid": True, "credits": 4}, again

        # 5. Single payment unlocks exactly one inspection; a repeat verify does not double-credit.
        third = _grade(client, camry["id"], answers)
        fourth = _grade(client, camry["id"], answers)
        _assert_locked(third, offer)
        single = client.post(
            "/api/payments/initialize", json={"package": "single", "inspection_id": third["inspection_id"]}
        ).json()
        done = client.get(f"/api/payments/verify/{single['reference']}").json()
        assert done["paid"] and done["entitled"] and done["inspection_id"] == third["inspection_id"], done
        assert done["credits"] == 4, done
        assert client.get(f"/api/payments/verify/{single['reference']}").json()["credits"] == 4
        _assert_full(client.get(f"/api/inspections/{third['inspection_id']}").json())
        _assert_locked(client.get(f"/api/inspections/{fourth['inspection_id']}").json(), offer)

        # Reopening a paid verdict never charges again.
        assert client.get("/api/payments/me").json()["credits"] == 4

        # 6. Delete after payment still works.
        deleted = client.delete(f"/api/inspections/{third['inspection_id']}")
        assert deleted.status_code == 200, deleted.text
        assert client.get(f"/api/inspections/{third['inspection_id']}").status_code == 404

    app.dependency_overrides.clear()
    print(
        "paywall tests passed: first=full second=locked->credit unlocked "
        f"third=single unlocked fourth=locked credits=4 offer_hidden={offer}"
    )


if __name__ == "__main__":
    main()
