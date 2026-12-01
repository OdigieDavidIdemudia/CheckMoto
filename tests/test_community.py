from __future__ import annotations

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.environ.setdefault("CHECKMOTO_ENV", "local")
os.environ.setdefault("DATABASE_URL", "sqlite+aiosqlite:///./checkmoto.community.db")
# The assertions count inspections, so every run starts from an empty database.
_db_file = Path(os.environ["DATABASE_URL"].split("///", 1)[1])
if _db_file.exists():
    _db_file.unlink()

import asyncio

from fastapi.testclient import TestClient

from app import vin as vin_service
from app.database import create_schema
from app.main import app
from app.seed import seed_database

VIN = "1HGCM82633A004352"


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


def main() -> None:
    _bootstrap()
    with TestClient(app) as client:
        granted = client.put(
            "/api/me/onboarding",
            json={
                "persona": "beginner",
                "city": "Lagos",
                "processing_consent": True,
                "contribution_consent": True,
                "version": "2026-11-29",
            },
        )
        assert granted.status_code == 200, granted.text

        resolved = client.post("/api/vin/resolve", json={"vin": VIN}).json()
        vehicle = resolved["vehicle"]
        checklist = client.get(f"/api/vehicles/{vehicle['id']}/checklist?persona=beginner").json()
        answers = [{"item_id": item["id"], "status": "pass"} for item in checklist["items"]]

        graded = client.post(
            "/api/grade",
            json={
                "vehicle_id": vehicle["id"],
                "condition_type": "tokunbo",
                "model_year": 2015,
                "asking_price_ngn": 6_500_000,
                "vin": VIN,
                "answers": answers,
            },
        )
        assert graded.status_code == 200, graded.text
        assert graded.json()["report"]["grade"] == "A"

        community = client.get(f"/api/vin/{VIN}/community")
        assert community.status_code == 200, community.text
        body = community.json()
        assert body["available"] is True
        assert body["count"] == 1, body
        row = body["inspections"][0]
        assert row["grade"] == "A" and row["composite_score"] == 94.0, row
        assert row["vehicle_label"] == "2015 Toyota Camry", row
        # Redaction: nothing identifying or free-text crosses the boundary.
        serialised = str(body)
        assert "@" not in serialised
        assert "prompt" not in body and "audio" not in body and "notes" not in body
        assert "firebase_uid" not in body and "email" not in body

        withdrawn = client.post(
            "/api/me/consents",
            json={"scope": "contribution", "granted": False, "version": "2026-11-29"},
        )
        assert withdrawn.status_code == 200, withdrawn.text
        hidden = client.get(f"/api/vin/{VIN}/community").json()
        assert hidden["count"] == 0, hidden
        assert hidden["inspections"] == []

        invalid = client.get("/api/vin/SHORT/community").json()
        assert invalid["available"] is False and invalid["count"] == 0, invalid

    print("Community history test passed: opt-in, redaction, withdrawal.")


if __name__ == "__main__":
    main()
