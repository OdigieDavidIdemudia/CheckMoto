from __future__ import annotations

import asyncio
import base64
import os
from pathlib import Path
from typing import Literal

from pydantic import BaseModel

from app.audio_analysis import decode_audio, to_wav_bytes
from app.config import get_settings
from app.gemini_client import GeminiError, generate_json

Severity = Literal["none", "minor", "moderate", "severe"]


class AIAssessment(BaseModel):
    audio_severity: Severity = "none"
    dashboard_severity: Severity = "none"
    dashboard_visible: bool = True
    audio_audible: bool | None = None
    critical_fault: str | None = None
    notes: str | None = None


SYSTEM_PROMPT = (
    "You are a used-car inspection analyst for the Nigerian market. "
    "Grade the engine audio and dashboard photo on a four-band severity scale: "
    "none, minor, moderate, severe. "
    "Set critical_fault only for fraud or catastrophic damage: milky oil or head-gasket "
    "breach, blue/thick white exhaust smoke, transmission slip or no engagement, flood "
    "rust, VIN or engine mismatch. "
    "Return JSON only, matching the requested schema. Do not invent faults not present."
)

PROMPT = (
    "Inspect the attached engine audio and dashboard photo for this used car. "
    "Listen for rhythmic knocking, lifter tick, belt squeal, exhaust leaks, or misfire. "
    "Check the cluster for warning lamps that should be lit at key-on, and for lamps that "
    "look taped over or missing. Return audio_severity, dashboard_severity, dashboard_visible, "
    "audio_audible, critical_fault and a short notes string. Set dashboard_visible to false when the photo "
    "does not clearly show the cluster and its warning lamps; do not claim a cluster passed "
    "if you cannot see it. Set audio_audible to false when no usable audio is attached. "
    "A key-on bulb check with every lamp lit is normal. A dashboard fault is a lamp that "
    "remains lit after the engine starts: check-engine, ABS, airbag, oil pressure, battery or "
    "coolant. Ignore low fuel, parking brake, seatbelt and headlight indicators. "
    "If two dashboard images are attached, the first is key-on with the engine off and the "
    "second is after the engine starts. If only one is attached, do not claim the post-start "
    "lamps were checked; set dashboard_visible to false unless it clearly shows the running state."
)

# Gemini's REST schema dialect uses upper-case types and enums.
AI_SCHEMA: dict = {
    "type": "OBJECT",
    "properties": {
        "audio_severity": {"type": "STRING", "enum": ["none", "minor", "moderate", "severe"]},
        "dashboard_severity": {"type": "STRING", "enum": ["none", "minor", "moderate", "severe"]},
        "dashboard_visible": {"type": "BOOLEAN"},
        "audio_audible": {"type": "BOOLEAN", "nullable": True},
        "critical_fault": {"type": "STRING", "nullable": True},
        "notes": {"type": "STRING", "nullable": True},
    },
    "required": ["audio_severity", "dashboard_severity", "dashboard_visible"],
}

MIME_BY_SUFFIX = {
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
    ".webp": "image/webp",
}


def _mock_assessment(has_audio: bool, has_dashboard: bool, failed_dealbreakers: list[str]) -> AIAssessment:
    """Deterministic local stand-in for Gemini.

    Severity can be forced with CHECKMOTO_MOCK_AUDIO_SEVERITY / CHECKMOTO_MOCK_DASHBOARD_SEVERITY.
    A failed checklist dealbreaker is escalated to a critical fault.
    """
    audio = os.getenv("CHECKMOTO_MOCK_AUDIO_SEVERITY") or "none"
    dashboard = os.getenv("CHECKMOTO_MOCK_DASHBOARD_SEVERITY") or "none"
    if failed_dealbreakers:
        return AIAssessment(
            audio_severity="severe",
            dashboard_severity="none",
            dashboard_visible=has_dashboard,
            audio_audible=has_audio,
            critical_fault=failed_dealbreakers[0],
            notes="Mock AI: a failed checklist dealbreaker was escalated.",
        )
    return AIAssessment(
        audio_severity=audio,
        dashboard_severity=dashboard,
        dashboard_visible=has_dashboard,
        audio_audible=has_audio,
        notes="Mock AI: local development response.",
    )


def _media_parts(
    audio_path: Path | None,
    dashboard_path: Path | None,
    dashboard_running_path: Path | None = None,
) -> list[dict]:
    parts: list[dict] = []
    if audio_path and audio_path.exists():
        try:
            wav = to_wav_bytes(decode_audio(audio_path))
            parts.append(
                {
                    "inlineData": {
                        "mimeType": "audio/wav",
                        "data": base64.b64encode(wav).decode("ascii"),
                    }
                }
            )
        except Exception:  # noqa: BLE001 - unreadable audio should not fail the audit
            pass
    for image_path in (dashboard_path, dashboard_running_path):
        if not image_path or not image_path.exists():
            continue
        suffix = image_path.suffix.lower()
        mime = MIME_BY_SUFFIX.get(suffix, "image/jpeg")
        parts.append(
            {
                "inlineData": {
                    "mimeType": mime,
                    "data": base64.b64encode(image_path.read_bytes()).decode("ascii"),
                }
            }
        )
    return parts


async def assess(
    audio_path: Path | None,
    dashboard_path: Path | None,
    failed_dealbreakers: list[str],
    dashboard_running_path: Path | None = None,
) -> AIAssessment:
    settings = get_settings()
    if settings.gemini_mock or not settings.gemini_api_keys:
        return _mock_assessment(
            bool(audio_path),
            bool(dashboard_path or dashboard_running_path),
            failed_dealbreakers,
        )

    parts = _media_parts(audio_path, dashboard_path, dashboard_running_path)

    def _call() -> dict:
        return generate_json(
            PROMPT,
            system=SYSTEM_PROMPT,
            parts=parts,
            schema=AI_SCHEMA,
            models=[settings.gemini_model, *settings.gemini_model_fallbacks],
            keys=settings.gemini_api_keys,
            temperature=0.2,
            max_tokens=1200,
        )

    try:
        data = await asyncio.to_thread(_call)
        assessment = AIAssessment.model_validate(data)
        if (dashboard_path or dashboard_running_path) and "dashboard_visible" not in data:
            # A response that does not say the cluster was visible cannot verify it.
            assessment.dashboard_visible = False
        return assessment
    except Exception as exc:  # noqa: BLE001 - cloud failure must not fail the audit
        return AIAssessment(notes=f"Cloud analysis unavailable: {exc}", dashboard_visible=False)
