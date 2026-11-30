from __future__ import annotations

import asyncio
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app import history

DB = Path(__file__).resolve().parent / f".tmp_hist_{os.getpid()}.db"
os.environ["CHECKMOTO_ENV"] = "local"
os.environ["DATABASE_URL"] = f"sqlite+aiosqlite:///{DB.as_posix()}"


class FakeResponse:
    def __init__(self, payload):
        self._payload = payload

    def json(self):
        return self._payload


def test_fetch_and_empty() -> None:
    calls: list[str] = []

    def getter(url: str):
        calls.append(url)
        if "recalls" in url:
            return FakeResponse(
                {
                    "results": [
                        {
                            "NHTSACampaignNumber": "23V-123",
                            "Component": "POWER TRAIN",
                            "Summary": "Transmission may slip.",
                            "Remedy": "Reprogram control module.",
                            "ReportReceivedDate": "01/02/2023",
                        }
                    ]
                }
            )
        return FakeResponse({"results": [{"components": "ENGINE", "summary": "Stall at idle", "dateComplaintFiled": "03/04/2022"}]})

    data = history._fetch("Toyota", "Camry", 2015, getter=getter)
    assert data["recall_count"] == 1 and data["complaint_count"] == 1
    assert data["recalls"][0]["component"] == "POWER TRAIN"
    assert len(calls) == 2

    empty = history._fetch("Toyota", "Camry", 2015, getter=lambda url: FakeResponse({"results": []}))
    assert empty["recall_count"] == 0 and empty["complaint_count"] == 0
    print("fetch: ok")


def test_cache() -> None:
    from app.database import Session, create_schema, engine
    from app.models import Vehicle

    calls = {"count": 0}
    original = history._fetch

    def fake_fetch(make, model, year, getter=None):
        calls["count"] += 1
        return {"recalls": [], "recall_count": 0, "complaints": [], "complaint_count": 0, "source": "test"}

    history._fetch = fake_fetch

    async def run() -> None:
        await create_schema()
        vehicle = Vehicle(
            make="Toyota",
            model="Camry",
            year_start=2005,
            year_end=2022,
            brand_tier="japanese",
            ngn_price_local_median=5_000_000,
            ngn_price_tokunbo_median=9_000_000,
        )
        async with Session() as session:
            session.add(vehicle)
            await session.commit()
            await session.refresh(vehicle)

            first = await history.lookup(session, vehicle)
            second = await history.lookup(session, vehicle)
            assert calls["count"] == 1, calls
            assert first["cached"] is False and second["cached"] is True
            assert first["note"] == history.EMPTY_NOTE
            assert second["note"] == history.EMPTY_NOTE, second
        await engine.dispose()

    try:
        asyncio.run(run())
    finally:
        history._fetch = original

    DB.unlink(missing_ok=True)
    for suffix in ("-wal", "-shm"):
        Path(str(DB) + suffix).unlink(missing_ok=True)
    print("cache: ok")


if __name__ == "__main__":
    test_fetch_and_empty()
    test_cache()
    print("History tests passed.")
