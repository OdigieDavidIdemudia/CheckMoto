from __future__ import annotations

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.environ.setdefault("CHECKMOTO_ENV", "local")
os.environ.setdefault("DATABASE_URL", "sqlite+aiosqlite:///./checkmoto.test.db")
# Tests are deterministic even when the developer's .env points at live models.
os.environ["CHECKMOTO_GEMINI_MOCK"] = "true"

import asyncio
from unittest.mock import patch

from fastapi.testclient import TestClient

from app import vin as vin_service
from app.audio_analysis import KnockResult
from app.database import create_schema
from app.main import app
from app.seed import seed_database


def _fake_vin_decode(vin: str):
    # Keep the API test offline: pretend vPIC returned a 2015 Camry.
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


def _knock_wav(path: Path) -> Path:
    import math
    import struct
    import wave

    rate = 16_000
    seconds = 2.0
    samples = []
    for i in range(int(rate * seconds)):
        t = i / rate
        value = 0.28 * math.sin(2 * math.pi * 60 * t)
        if i % int(rate / 8) < int(rate * 0.02):
            value += 0.55 * math.sin(2 * math.pi * 3000 * (i % int(rate / 8)) / rate)
        samples.append(int(max(-1, min(1, value)) * 32767))
    with wave.open(str(path), "wb") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(rate)
        handle.writeframes(b"".join(struct.pack("<h", s) for s in samples))
    return path


def _clean_wav(path: Path) -> Path:
    import math
    import struct
    import wave

    rate = 16_000
    seconds = 2.0
    samples = []
    for i in range(int(rate * seconds)):
        t = i / rate
        value = 0.28 * math.sin(2 * math.pi * 60 * t) + 0.08 * math.sin(2 * math.pi * 120 * t)
        samples.append(int(max(-1, min(1, value)) * 32767))
    with wave.open(str(path), "wb") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(rate)
        handle.writeframes(b"".join(struct.pack("<h", s) for s in samples))
    return path


def _dashboard_jpg(path: Path) -> Path:
    from PIL import Image

    image = Image.new("RGB", (2000, 1200), (12, 25, 44))
    for x in range(200, 1800, 120):
        image.paste((16, 185, 129), (x, 400, x + 60, 460))
    image.save(path, format="JPEG")
    return path


def _answers(items: list[dict], overrides: dict[str, str] | None = None) -> list[dict]:
    overrides = overrides or {}
    return [{"item_id": item["id"], "status": overrides.get(item["id"], "pass")} for item in items]


def main() -> None:
    _bootstrap()
    with TestClient(app) as client:
        health = client.get("/healthz").json()
        assert health["vehicles"] == 25, health
        assert health["gemini_mock"] is True

        me = client.get("/api/me").json()
        assert me["onboarding_complete"] is False, me
        assert me["persona"] == "beginner", me

        done = client.put(
            "/api/me/onboarding",
            json={
                "persona": "enthusiast",
                "city": "Lagos",
                "processing_consent": True,
                "contribution_consent": True,
                "version": "2026-11-29",
            },
        )
        assert done.status_code == 200, done.text
        body = done.json()
        assert body["onboarding_complete"] is True
        assert body["persona"] == "enthusiast" and body["city"] == "Lagos"
        assert body["consents"]["processing"]["granted"] is True
        assert body["consents"]["contribution"]["granted"] is True

        withdrawn = client.post(
            "/api/me/consents",
            json={"scope": "contribution", "granted": False, "version": "2026-11-29"},
        )
        assert withdrawn.status_code == 200, withdrawn.text
        assert withdrawn.json()["consents"]["contribution"]["granted"] is False
        assert withdrawn.json()["consents"]["processing"]["granted"] is True

        updated = client.put("/api/me/profile", json={"persona": "everyday_driver"})
        assert updated.status_code == 200, updated.text
        assert updated.json()["persona"] == "everyday_driver"
        assert updated.json()["city"] == "Lagos"

        vehicles = client.get("/api/vehicles").json()
        assert len(vehicles) == 25
        camry = next(v for v in vehicles if v["model"] == "Camry")

        checklist = client.get(f"/api/vehicles/{camry['id']}/checklist?persona=beginner").json()
        assert len(checklist["items"]) == 18
        assert all(item["prompt"] for item in checklist["items"])
        assert all(item["item_key"] for item in checklist["items"])
        assert "engine_knock" in {item["item_key"] for item in checklist["items"]}
        assert next(i for i in checklist["items"] if i["category"] == "transmission")["repair_cost_ngn"] == 2_500_000

        enthusiast = client.get(f"/api/vehicles/{camry['id']}/checklist?persona=enthusiast").json()
        assert enthusiast["items"][0]["prompt"] != checklist["items"][0]["prompt"]

        beginner = client.get(f"/api/vehicles/{camry['id']}/checklist?persona=beginner").json()
        timing = next(item for item in beginner["items"] if item["item_key"] == "timing_chain")
        assert timing["prompt"].startswith("At cold start"), timing
        assert "without a rattling chain noise" in timing["prompt"], timing
        knock = next(item for item in beginner["items"] if item["item_key"] == "engine_knock")
        assert knock["prompt"].startswith("When the engine idles, does it sound steady"), knock

        short = client.get("/api/vin/SHORT")
        assert short.status_code == 200 and short.json()["valid"] is False, short.text

        vin = "1HGCM82633A004352"
        decoded = client.get(f"/api/vin/{vin}")
        assert decoded.status_code == 200, decoded.text
        assert decoded.json()["decoded"]["make"] == "Toyota"
        assert decoded.json()["cached"] is False
        cached = client.get(f"/api/vin/{vin}").json()
        assert cached["cached"] is True

        resolved = client.post("/api/vin/resolve", json={"vin": vin})
        assert resolved.status_code == 200, resolved.text
        resolved_body = resolved.json()
        assert resolved_body["adhoc"] is False, resolved_body
        assert resolved_body["vehicle"]["id"] == camry["id"], resolved_body["vehicle"]

        # Public preview: free facts only, never a grade or an offer, never downloadable.
        async def _fake_history(*_args, **_kwargs):
            return {
                "recalls": [],
                "recall_count": 0,
                "complaints": [],
                "complaint_count": 0,
                "source": "NHTSA (US records only)",
                "note": "No records found — this is not a clean bill of health.",
            }

        async def _fake_safety(*_args, **_kwargs):
            return {
                "overall": "5",
                "front": "5",
                "side": "5",
                "rollover": "4",
                "source": "NHTSA New Car Assessment Program (US)",
                "note": "US crash ratings.",
            }

        with (
            patch("app.main.history_service.lookup", new=_fake_history),
            patch("app.main.safety_service.lookup", new=_fake_safety),
        ):
            preview = client.get(f"/api/preview/{vin}")
        assert preview.status_code == 200, preview.text
        preview_body = preview.json()
        assert preview_body["preview"] is True
        assert preview_body["downloadable"] is False
        assert preview_body["label"] == "2015 Toyota Camry", preview_body
        assert preview_body["in_index"] is True, preview_body
        assert preview_body["prices"]["nigerian_used"] > 0, preview_body
        assert preview_body["history"]["note"].startswith("No records found"), preview_body
        assert preview_body["safety"]["overall"] == "5", preview_body
        assert preview_body["links"]["nicb"].startswith("https://www.nicb.org"), preview_body
        assert preview_body["locked"], preview_body
        assert not {"grade", "fair_offer", "repair_cost"} & set(preview_body), preview_body

        bad_preview = client.get("/api/preview/SHORT")
        assert bad_preview.status_code == 200, bad_preview.text
        assert bad_preview.json()["valid"] is False

        # NHTSA down: the preview still answers with what the VIN itself encodes.
        def _vpic_down(_vin):
            raise RuntimeError("NHTSA vPIC unavailable: getaddrinfo failed")

        with patch("app.vin.decode_vin", new=_vpic_down):
            down = client.get("/api/preview/WVWZZZ1KZ8W123457")
        assert down.status_code == 200, down.text
        down_body = down.json()
        assert down_body["offline_decode"] is True, down_body
        assert down_body["maker"]["make"] == "Volkswagen", down_body
        assert down_body["label"] == "2008 Volkswagen", down_body
        assert any("NHTSA" in w for w in down_body["warnings"]), down_body
        assert down_body["prices"] is None and down_body["history"] is None, down_body
        assert "getaddrinfo" not in down.text, "raw exception text must not reach buyers"

        no_vin = client.post(
            "/api/grade",
            json={
                "vehicle_id": camry["id"],
                "condition_type": "tokunbo",
                "asking_price_ngn": 6_500_000,
                "answers": _answers(checklist["items"]),
            },
        )
        assert no_vin.status_code == 422, no_vin.text

        reason_only = client.post(
            "/api/grade",
            json={
                "vehicle_id": camry["id"],
                "condition_type": "tokunbo",
                "asking_price_ngn": 6_500_000,
                "vin_unavailable_reason": "Plate is rusted through",
                "answers": _answers(checklist["items"]),
            },
        )
        assert reason_only.status_code == 422, reason_only.text

        clean = client.post(
            "/api/grade",
            json={
                "vehicle_id": camry["id"],
                "condition_type": "tokunbo",
                "model_year": 2015,
                "asking_price_ngn": 6_500_000,
                "vin": vin,
                "answers": _answers(checklist["items"]),
            },
        )
        assert clean.status_code == 200, clean.text
        clean_body = clean.json()
        assert clean_body["report"]["grade"] == "A", clean_body["report"]
        assert clean_body["report"]["composite_score"] == 94.0
        assert set(clean_body["verification"]["unverified"]) == {"engine_knock", "dashboard_lights"}
        assert clean_body["report"]["mechanical_score"] == 100.0
        assert clean_body["ai"]["ai_audio_penalty"] == 0.0
        assert clean_body["market_median_ngn"] < camry["ngn_price_tokunbo_median"]
        assert "₦" in clean_body["negotiation_script"]
        assert clean_body["vin_check"]["available"] is True
        assert clean_body["vin_check"]["mismatch"] is False, clean_body["vin_check"]

        # Same car asking well above the adjusted median must lose grade points.
        overpriced = client.post(
            "/api/grade",
            json={
                "vehicle_id": camry["id"],
                "condition_type": "tokunbo",
                "model_year": 2015,
                "asking_price_ngn": 8_000_000,
                "vin": vin,
                "answers": _answers(checklist["items"]),
            },
        )
        overpriced_body = overpriced.json()
        assert overpriced_body["report"]["price_modifier"] == -15.0, overpriced_body["report"]
        assert overpriced_body["report"]["composite_score"] < clean_body["report"]["composite_score"]

        dealbreaker_item = next(i for i in checklist["items"] if i["is_dealbreaker"])
        bad = client.post(
            "/api/grade",
            json={
                "vehicle_id": camry["id"],
                "condition_type": "nigerian_used",
                "asking_price_ngn": 8_000_000,
                "vin": vin,
                "answers": _answers(checklist["items"], {dealbreaker_item["id"]: "fail"}),
            },
        )
        assert bad.status_code == 200, bad.text
        bad_body = bad.json()
        assert bad_body["report"]["grade"] == "F"
        assert bad_body["report"]["composite_score"] <= 35
        assert bad_body["report"]["dealbreakers_triggered"]

        audio_file = _knock_wav(Path(__file__).resolve().parent / ".tmp_knock.wav")
        dashboard_file = _dashboard_jpg(Path(__file__).resolve().parent / ".tmp_dashboard.jpg")
        dashboard_running_file = _dashboard_jpg(Path(__file__).resolve().parent / ".tmp_dashboard_running.jpg")
        dashboard_item = next(i for i in checklist["items"] if i["item_key"] == "dashboard_lights")
        upload_answers = _answers(checklist["items"])
        for answer in upload_answers:
            if answer["item_id"] == dashboard_item["id"]:
                answer["source"] = "image"
        with (
            audio_file.open("rb") as handle,
            dashboard_file.open("rb") as photo,
            dashboard_running_file.open("rb") as running,
        ):
            with patch(
                "app.service.classify_knock",
                return_value=KnockResult("knock", 0.9, "Knock-like sound detected."),
            ):
                upload = client.post(
                    "/api/grade/upload",
                    data={
                        "vehicle_id": camry["id"],
                        "condition_type": "tokunbo",
                        "model_year": 2015,
                        "asking_price_ngn": 6_500_000,
                        "persona": "beginner",
                        "vin": vin,
                        "answers": __import__("json").dumps(upload_answers),
                    },
                    files={
                        "audio": ("engine.wav", handle, "audio/wav"),
                        "dashboard": ("dashboard.jpg", photo, "image/jpeg"),
                        "dashboard_running": ("dashboard_running.jpg", running, "image/jpeg"),
                    },
                )
        audio_file.unlink(missing_ok=True)
        dashboard_file.unlink(missing_ok=True)
        dashboard_running_file.unlink(missing_ok=True)
        assert upload.status_code == 200, upload.text
        upload_body = upload.json()
        assert upload_body["ai"]["audio_severity"] == "severe", upload_body["ai"]
        assert upload_body["ai"]["ai_audio_penalty"] == 20.0
        assert upload_body["ai"]["audio_metrics"]["knocks_per_second"] > 5
        assert upload_body["report"]["mechanical_score"] < 100
        assert upload_body["report"]["grade"] == "B+", upload_body["report"]
        # The clip is a knock, so the self-reported pass is not media-verified.
        assert upload_body["verification"]["unverified"] == ["engine_knock"]

        missing = client.post(
            "/api/grade",
            json={
                "vehicle_id": camry["id"],
                "condition_type": "tokunbo",
                "asking_price_ngn": 8_000_000,
                "answers": [],
            },
        )
        assert missing.status_code == 422, missing.text

        out_of_range = client.post(
            "/api/grade",
            json={
                "vehicle_id": camry["id"],
                "condition_type": "tokunbo",
                "model_year": 1999,
                "asking_price_ngn": 8_000_000,
                "answers": _answers(checklist["items"]),
            },
        )
        assert out_of_range.status_code == 422, out_of_range.text

        history = client.get("/api/inspections").json()
        assert len(history) == 4, history
        assert {"A", "B+", "F"} <= {row["final_grade"] for row in history}, history
        assert history[0]["make"] == "Toyota" and history[0]["model"] == "Camry", history[0]
        assert history[0]["headline"], history[0]

        search = client.get("/api/inspections?q=camry").json()
        assert len(search) == 4, search
        assert client.get("/api/inspections?q=lexus").json() == []

        upload_id = upload_body["inspection_id"]
        detail = client.get(f"/api/inspections/{upload_id}")
        assert detail.status_code == 200, detail.text
        detail_body = detail.json()
        assert detail_body["report"]["grade"] == upload_body["report"]["grade"]
        assert detail_body["report"]["headline"] == upload_body["report"]["headline"]
        assert detail_body["ai_summary"]
        assert isinstance(detail_body["findings"], list)

        # Media is deleted as soon as the verdict is saved; only the sealed hashes remain.
        for kind in ("audio", "dashboard", "dashboard_running"):
            gone = client.get(f"/api/inspections/{upload_id}/media/{kind}")
            assert gone.status_code == 404, (kind, gone.text)
        assert client.get(f"/api/inspections/{upload_id}/media/video").status_code == 404
        retained = client.get(f"/api/inspections/{upload_id}/verify").json()
        assert retained["ok"] is True and retained["media_retained"] is False, retained
        assert all(row.get("retained") is False for row in retained["media"]), retained

        from app.config import get_settings

        media_dir = get_settings().upload_dir
        before = len(list(media_dir.glob("*")))
        removed = client.delete(f"/api/inspections/{upload_id}")
        assert removed.status_code == 200, removed.text
        after = len(list(media_dir.glob("*")))
        assert after == before, f"no media should remain on disk after the verdict, {before} -> {after}"
        assert client.get(f"/api/inspections/{upload_id}").status_code == 404
        assert len(client.get("/api/inspections").json()) == 3

        # A dashboard the model cannot see must not count as media-verified.
        from app.ai import AIAssessment
        import app.service as service_module

        original_assess = service_module.assess

        async def blind_assess(audio_path, dashboard_path, failed, dashboard_running_path=None):
            return AIAssessment(
                audio_severity="none",
                dashboard_severity="none",
                dashboard_visible=False,
                notes="Cluster not visible in the photo.",
            )

        service_module.assess = blind_assess
        blind_photo = _dashboard_jpg(Path(__file__).resolve().parent / ".tmp_blind.jpg")
        blind_answers = _answers(checklist["items"])
        for answer in blind_answers:
            if answer["item_id"] == dashboard_item["id"]:
                answer["source"] = "image"
        try:
            with blind_photo.open("rb") as photo, blind_photo.open("rb") as item_photo:
                blind = client.post(
                    "/api/grade/upload",
                    data={
                        "vehicle_id": camry["id"],
                        "condition_type": "tokunbo",
                        "model_year": 2015,
                        "asking_price_ngn": 6_500_000,
                        "vin": vin,
                        "answers": __import__("json").dumps(blind_answers),
                        "item_media": __import__("json").dumps(
                            [{"item_id": dashboard_item["id"], "kind": "image"}]
                        ),
                    },
                    files={
                        "dashboard": ("dashboard.jpg", photo, "image/jpeg"),
                        "item_files": ("item.jpg", item_photo, "image/jpeg"),
                    },
                )
        finally:
            service_module.assess = original_assess
            blind_photo.unlink(missing_ok=True)
        assert blind.status_code == 200, blind.text
        assert "dashboard_lights" in blind.json()["verification"]["unverified"], blind.json()["verification"]
        blind_verify = client.get(f"/api/inspections/{blind.json()['inspection_id']}/verify").json()
        assert blind_verify["ok"] is True and blind_verify["media_retained"] is False, blind_verify
        assert any(row["kind"] == "dashboard" and row.get("retained") is False for row in blind_verify["media"]), blind_verify
        assert any(
            row["kind"] == f"item:{dashboard_item['id']}" and row.get("retained") is False
            for row in blind_verify["media"]
        ), blind_verify
        blind_detail = client.get(f"/api/inspections/{blind.json()['inspection_id']}").json()
        assert blind_detail["item_evidence"][0]["item_id"] == dashboard_item["id"], blind_detail["item_evidence"]
        assert (
            client.get(f"/api/inspections/{blind.json()['inspection_id']}/evidence/0").status_code == 404
        ), "item evidence should be deleted after the verdict"
        assert (
            client.get(f"/api/inspections/{blind.json()['inspection_id']}/evidence/9").status_code == 404
        ), "out-of-range evidence should 404"

        # Clean audio must not clear the engine_knock dealbreaker yet.
        engine_item = next(i for i in checklist["items"] if i["item_key"] == "engine_knock")
        clean_wav = _clean_wav(Path(__file__).resolve().parent / ".tmp_clean.wav")
        clean_answers = _answers(checklist["items"])
        for answer in clean_answers:
            if answer["item_id"] == engine_item["id"]:
                answer["source"] = "audio"
        try:
            with clean_wav.open("rb") as handle:
                clean_audio = client.post(
                    "/api/grade/upload",
                    data={
                        "vehicle_id": camry["id"],
                        "condition_type": "tokunbo",
                        "model_year": 2015,
                        "asking_price_ngn": 6_500_000,
                        "vin": vin,
                        "answers": __import__("json").dumps(clean_answers),
                    },
                    files={"audio": ("engine.wav", handle, "audio/wav")},
                )
        finally:
            clean_wav.unlink(missing_ok=True)
        assert clean_audio.status_code == 200, clean_audio.text
        clean_verification = clean_audio.json()["verification"]
        assert "engine_knock" in clean_verification["unverified"], clean_verification
        assert "advisory" in (clean_verification["note"] or ""), clean_verification

        # VIN plate photos are private, served only by the authenticated endpoint, and deleted.
        plate = _dashboard_jpg(Path(__file__).resolve().parent / ".tmp_plate.jpg")
        try:
            with plate.open("rb") as handle:
                vin_grade = client.post(
                    "/api/grade/upload",
                    data={
                        "vehicle_id": camry["id"],
                        "condition_type": "tokunbo",
                        "model_year": 2015,
                        "asking_price_ngn": 6_500_000,
                        "vin_reason": "Plate is unreadable",
                        "answers": __import__("json").dumps(_answers(checklist["items"])),
                    },
                    files={"vin_photo": ("plate.jpg", handle, "image/jpeg")},
                )
        finally:
            plate.unlink(missing_ok=True)
        assert vin_grade.status_code == 200, vin_grade.text
        vin_inspection = vin_grade.json()["inspection_id"]
        seal = vin_grade.json().get("integrity") or {}
        assert seal.get("version") == "app-integrity-v1" and len(seal.get("report_sha256", "")) == 64, seal
        vin_media = client.get(f"/api/inspections/{vin_inspection}/media/vin")
        assert vin_media.status_code == 404, vin_media.text
        assert client.get("/uploads/anything.jpg").status_code == 404

        # The VIN plate is deleted once the verdict is saved; the seal still covers its hash.
        verify = client.get(f"/api/inspections/{vin_inspection}/verify")
        assert verify.status_code == 200 and verify.json()["ok"] is True, verify.text
        assert verify.json()["media_retained"] is False, verify.json()
        assert verify.json()["media"][0]["kind"] == "vin", verify.json()
        assert verify.json()["media"][0]["retained"] is False, verify.json()

        async def _answers_json(inspection_id: str) -> dict:
            from app.database import Session
            from app.models import Inspection

            async with Session() as db:
                record = await db.get(Inspection, inspection_id)
                assert record is not None
                return dict(record.answers or {})

        async def _set_summary(inspection_id: str, summary: str) -> None:
            from app.database import Session
            from app.models import Inspection

            async with Session() as db:
                record = await db.get(Inspection, inspection_id)
                assert record is not None
                tampered = dict(record.answers or {})
                tampered["ai_summary"] = summary
                record.answers = tampered
                await db.commit()

        sealed_answers = asyncio.run(_answers_json(vin_inspection))
        assert not (get_settings().upload_dir / sealed_answers["vin_unavailable"]["photo_url"].removeprefix("/uploads/")).exists()

        asyncio.run(_set_summary(vin_inspection, "tampered summary"))
        tampered_report = client.get(f"/api/inspections/{vin_inspection}/verify").json()
        assert tampered_report["ok"] is False and tampered_report["report"]["ok"] is False, tampered_report

        before = len(list(get_settings().upload_dir.glob("*")))
        assert client.delete(f"/api/inspections/{vin_inspection}").status_code == 200
        after = len(list(get_settings().upload_dir.glob("*")))
        assert after == before, f"no VIN photo should be left to delete: {before} -> {after}"
        assert client.get(f"/api/inspections/{vin_inspection}/media/vin").status_code == 404

        # Processing consent is a server-side gate, not only a UI hint.
        off = client.post(
            "/api/me/consents",
            json={"scope": "processing", "granted": False, "version": "2026-11-29"},
        )
        assert off.status_code == 200 and off.json()["consents"]["processing"]["granted"] is False
        denied_wav = _knock_wav(Path(__file__).resolve().parent / ".tmp_denied.wav")
        with denied_wav.open("rb") as handle:
            denied_analysis = client.post(
                "/api/evidence/analyze",
                data={"bundle": "cold_start"},
                files={"files": ("engine.wav", handle, "audio/wav")},
            )
        assert denied_analysis.status_code == 403, denied_analysis.text
        with denied_wav.open("rb") as handle:
            denied_upload = client.post(
                "/api/grade/upload",
                data={
                    "vehicle_id": camry["id"],
                    "condition_type": "tokunbo",
                    "asking_price_ngn": 6_500_000,
                    "vin": vin,
                    "answers": __import__("json").dumps(_answers(checklist["items"])),
                },
                files={"audio": ("engine.wav", handle, "audio/wav")},
            )
        assert denied_upload.status_code == 403, denied_upload.text
        denied_wav.unlink(missing_ok=True)

        assert client.get("/api/vehicles/does-not-exist").status_code == 404

    print("API smoke test passed: health, vehicles, checklist, grade, dealbreaker, history, detail.")


if __name__ == "__main__":
    main()
