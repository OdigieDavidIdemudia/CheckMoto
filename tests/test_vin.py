from __future__ import annotations

import asyncio
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app import vin as vin_service
from app.models import Vehicle

DB = Path(__file__).resolve().parent / f".tmp_vin_{os.getpid()}.db"
os.environ["CHECKMOTO_ENV"] = "local"
os.environ["DATABASE_URL"] = f"sqlite+aiosqlite:///{DB.as_posix()}"

GOOD_VIN = "1HGCM82633A004352"  # 2003 Honda Accord


class FakeResponse:
    def __init__(self, payload):
        self._payload = payload

    def json(self):
        return self._payload


def test_validation() -> None:
    valid, warnings = vin_service.validate_vin(GOOD_VIN)
    assert valid, warnings
    assert not [w for w in warnings if "Check digit" in w], warnings

    assert not vin_service.validate_vin("1HGCM82633A00435")[0]
    assert not vin_service.validate_vin("1HGCM82633A00435I")[0]
    assert vin_service.normalise(" 1hgcm82633a004352 ") == GOOD_VIN

    tampered = GOOD_VIN[:-1] + ("3" if GOOD_VIN[-1] != "3" else "4")
    valid, warnings = vin_service.validate_vin(tampered)
    assert valid
    assert any("Check digit" in w for w in warnings), warnings
    print("validation: ok")


def test_year() -> None:
    assert vin_service.model_year_from_vin(GOOD_VIN) == 2003
    assert vin_service.model_year_from_vin("1HGCM8263LA004352") == 2020
    assert vin_service.model_year_from_vin("1HGCM8263NA004352") == 2022
    print("year: ok")


def test_decode() -> None:
    payload = {
        "Results": [
            {
                "Make": "HONDA",
                "Model": "Accord",
                "ModelYear": "2003",
                "Trim": "EX",
                "DisplacementL": "2.4",
                "EngineCylinders": "4",
                "FuelTypePrimary": "Gasoline",
                "TransmissionStyle": "Automatic",
                "DriveType": "FWD",
                "BodyClass": "Sedan",
                "PlantCountry": "UNITED STATES",
                "VehicleType": "PASSENGER CAR",
                "ErrorText": "0 - VIN decoded clean.",
            }
        ]
    }
    result = vin_service.decode_vin(GOOD_VIN, getter=lambda url: FakeResponse(payload))
    assert result.valid
    assert result.decoded["make"] == "Honda"
    assert result.decoded["model"] == "Accord"
    assert result.decoded["year"] == 2003
    assert result.decoded["cylinders"] == "4"
    print("decode: ok")


def test_compare() -> None:
    payload = {"Results": [{"Make": "HONDA", "Model": "Accord", "ModelYear": "2003"}]}
    result = vin_service.decode_vin(GOOD_VIN, getter=lambda url: FakeResponse(payload))
    vehicle = Vehicle(make="Honda", model="Accord", year_start=2005, year_end=2022, brand_tier="japanese")
    match = vin_service.compare(result, vehicle, 2003)
    assert match["available"] and not match["mismatch"], match

    wrong = vin_service.compare(result, vehicle, 2015)
    assert wrong["mismatch"] and any("2003" in issue for issue in wrong["issues"]), wrong
    print("compare: ok")


def test_resolve() -> None:
    from app.database import Session, create_schema, engine
    from app.seed import seed_database

    ADHOC_VIN = "1HGCM82633A004353"  # same Accord shape, 2003 → outside catalogue range
    CAMRY_VIN = "4T1BF1FK5GU123456"
    # Live vPIC splits Lexus models: model "RX", trim "350" (checked 5 Dec 2026).
    LEXUS_VIN = "2T2BK1BA2AC012345"

    def fake(vin):
        if vin == ADHOC_VIN:
            return vin_service.VinResult(
                vin=vin, valid=True, decoded={"make": "Honda", "model": "Accord", "year": 2003}, warnings=[]
            )
        if vin == LEXUS_VIN:
            return vin_service.VinResult(
                vin=vin,
                valid=True,
                decoded={"make": "Lexus", "model": "RX", "trim": "350", "year": 2010},
                warnings=[],
            )
        return vin_service.VinResult(
            vin=vin, valid=True, decoded={"make": "Toyota", "model": "Camry", "year": 2015}, warnings=[]
        )

    original = vin_service.decode_vin
    vin_service.decode_vin = fake

    async def run() -> None:
        await create_schema()
        await seed_database()
        async with Session() as session:
            first, adhoc, _ = await vin_service.resolve_vehicle(session, ADHOC_VIN)
            assert adhoc, "2003 Accord is outside 2005–2022, so it must be ad-hoc"
            assert first.ngn_price_local_median == 0 and first.ngn_price_tokunbo_median == 0

            again, adhoc_again, _ = await vin_service.resolve_vehicle(session, ADHOC_VIN)
            assert adhoc_again and again.id == first.id, "ad-hoc cars must not duplicate"

            camry, adhoc_camry, _ = await vin_service.resolve_vehicle(session, CAMRY_VIN)
            assert not adhoc_camry and camry.model == "Camry"
            assert camry.ngn_price_local_median > 0

            lexus, adhoc_lexus, _ = await vin_service.resolve_vehicle(session, LEXUS_VIN)
            assert not adhoc_lexus and lexus.model == "RX 350", (lexus.model, adhoc_lexus)
            assert lexus.ngn_price_local_median > 0
        await engine.dispose()

    assert vin_service.model_candidates({"model": "RX", "trim": "350h F Sport"}) == ["rx", "rx350hfsport", "rx350h"]
    assert vin_service.model_candidates({"model": "C-Class", "trim": "C300"})[0] == "cclass"

    try:
        asyncio.run(run())
    finally:
        vin_service.decode_vin = original
    print("resolve: ok")


def test_cache() -> None:
    from app.database import Session, create_schema, engine

    calls = {"count": 0}
    payload = {"Results": [{"Make": "HONDA", "Model": "Accord", "ModelYear": "2003"}]}

    original = vin_service.decode_vin

    def fake_decode(vin):
        calls["count"] += 1
        return original(vin, getter=lambda url: FakeResponse(payload))

    vin_service.decode_vin = fake_decode

    async def run() -> None:
        await create_schema()
        async with Session() as session:
            first = await vin_service.lookup(session, GOOD_VIN)
            second = await vin_service.lookup(session, GOOD_VIN)
            assert calls["count"] == 1, calls
            assert first.cached is False and second.cached is True
        await engine.dispose()

    try:
        asyncio.run(run())
    finally:
        vin_service.decode_vin = original

    DB.unlink(missing_ok=True)
    for suffix in ("-wal", "-shm"):
        Path(str(DB) + suffix).unlink(missing_ok=True)
    print("cache: ok")


if __name__ == "__main__":
    test_validation()
    test_year()
    test_decode()
    test_compare()
    test_resolve()
    test_cache()
    print("VIN tests passed.")
