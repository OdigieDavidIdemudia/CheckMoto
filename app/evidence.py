from __future__ import annotations

"""Per-item evidence: capture bundles and suggestion analysis.

One capture answers several checklist items:

    cold_start  audio 15s   engine_knock, timing_chain, engine_mounts
    engine_bay  2 photos    oil_leaks, engine_oil
    cluster     1 photo     dashboard_lights
    interior    2 photos    flood_damage, seat_belts
    wheels      2 photos    tyres_brakes, cv_boots

Audio is analysed locally (deterministic). Photos go to Gemini when configured;
in mock mode they return low-confidence "pass" suggestions so the UI can be
exercised without a key. Suggestions are advisory: the user applies them, and the
applied answer carries `source` and `confidence` so the verdict can distinguish
self-report from media verification.
"""

from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Literal

from app.audio_analysis import analyze_audio
from app.config import get_settings

SuggestionSource = Literal["audio", "image", "self"]

BUNDLES: dict[str, dict[str, Any]] = {
    "cold_start": {
        "kind": "audio",
        "seconds": 15,
        "title": "Cold start",
        "hint": "Start the engine, stand near the bonnet, record 15 seconds.",
        "items": ["engine_knock", "timing_chain", "engine_mounts"],
    },
    "engine_bay": {
        "kind": "image",
        "photos": 2,
        "title": "Engine bay",
        "hint": "Photograph the oil cap/dipstick, then the valve cover and sump area.",
        "items": ["engine_oil", "oil_leaks"],
        "guidance": (
            "Oil should look amber or brown, not milky, creamy or black sludge. A leak is fresh wet oil, "
            "not old dust. If the dipstick or sump is not visible, return unsure."
        ),
    },
    "cluster": {
        "kind": "image",
        "photos": 2,
        "title": "Dashboard cluster",
        "hint": "Two photos: keys to ON with the engine off and all lamps lit, then the dash after the engine starts.",
        "items": ["dashboard_lights"],
        "guidance": (
            "Photo 1 is the key-on bulb check with the engine off: lamps being lit is EXPECTED and is not a fault. "
            "Photo 2 is after the engine starts. Pass when the bulb check is intact and no fault lamp remains lit "
            "after start. Fault lamps are check-engine, ABS, airbag, oil pressure, battery and coolant. "
            "Ignore low fuel, parking brake, seatbelt and headlight indicators. "
            "If the ignition state cannot be told from the photos, return unsure."
        ),
    },
    "interior": {
        "kind": "image",
        "photos": 2,
        "title": "Interior and flood",
        "hint": "Photograph under both front seats and the spare-wheel well.",
        "items": ["flood_damage", "seat_belts"],
        "guidance": (
            "Flood evidence is silt, mud lines, fresh rust on seat rails or wiring, and musty staining. "
            "Normal dust is not flood damage. If the floor or belts are not visible, return unsure."
        ),
    },
    "wheels": {
        "kind": "image",
        "photos": 2,
        "title": "Tyres and wheels",
        "hint": "Close-up of tread depth and one front CV boot.",
        "items": ["tyres_brakes", "cv_boots"],
        "guidance": (
            "Pass tread when depth is at least 3 mm with no cords or cracks. Pass a CV boot when it is intact "
            "with no split or flung grease. If the tread or boot is not visible, return unsure."
        ),
    },
}


@dataclass
class Suggestion:
    item_key: str
    status: str
    source: str
    confidence: float
    rationale: str

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


def _band(score: float) -> str:
    if score >= 70:
        return "fail"
    if score >= 40:
        return "minor_wear"
    # A low score is "no knock pattern found", not proof that the engine is healthy.
    # Audio cannot clear a dealbreaker until the model is validated on field recordings.
    return "unsure"


def analyze_audio_bundle(path: Path) -> list[Suggestion]:
    analysis = analyze_audio(path)
    score = analysis.knock_score
    confidence = min(0.92, round(0.35 + score / 160, 2))
    knock_status = _band(score)
    knock_note = analysis.notes[0] if analysis.notes else f"Knock score {score:.0f}/100."
    if knock_status == "unsure":
        knock_note = "No knock pattern detected. Audio alone cannot clear this item."
    timing_status = _band(score * 0.8)
    timing_note = (
        "No timing-chain rattle detected. Audio alone cannot clear this item."
        if timing_status == "unsure"
        else "Cold-start rattle analysis shares the engine clip."
    )
    suggestions = [
        Suggestion("engine_knock", knock_status, "audio", confidence, knock_note),
        Suggestion(
            "timing_chain",
            timing_status,
            "audio",
            round(confidence * 0.9, 2),
            timing_note,
        ),
    ]
    if analysis.rumble_ratio > 0.85 and analysis.crest_factor > 5:
        suggestions.append(
            Suggestion(
                "engine_mounts",
                "minor_wear",
                "audio",
                round(confidence * 0.7, 2),
                "Low-frequency shake and peaky waveform.",
            )
        )
    else:
        suggestions.append(
            Suggestion("engine_mounts", "pass", "audio", round(confidence * 0.6, 2), "No unusual shake pattern.")
        )
    return suggestions


BUNDLE_SCHEMA = {
    "type": "OBJECT",
    "properties": {
        "items": {
            "type": "ARRAY",
            "items": {
                "type": "OBJECT",
                "properties": {
                    "item_key": {"type": "STRING"},
                    "status": {"type": "STRING", "enum": ["pass", "minor_wear", "fail", "unsure"]},
                    "confidence": {"type": "NUMBER"},
                    "rationale": {"type": "STRING"},
                },
                "required": ["item_key", "status", "confidence", "rationale"],
            },
        }
    },
    "required": ["items"],
}


async def analyze_photo_bundle(bundle: str, paths: list[Path]) -> list[Suggestion]:
    settings = get_settings()
    definition = BUNDLES[bundle]
    item_keys = definition["items"]

    if settings.gemini_mock or not settings.gemini_api_keys or not paths:
        return [
            Suggestion(key, "unsure", "image", 0.3, "Mock vision: no cloud analysis configured.")
            for key in item_keys
        ]

    import asyncio
    import base64

    from app.gemini_client import generate_json

    parts: list[dict[str, Any]] = [
        {
            "text": (
                f"Inspect these photos for the {definition['title']} bundle. "
                f"Return a status for each of: {', '.join(item_keys)}. "
                "Use pass for healthy, minor_wear for early wear, fail for a real fault, unsure if the photo is unusable.\n\n"
                f"{definition.get('guidance', '')}"
            )
        }
    ]
    for path in paths:
        mime = "image/png" if path.suffix.lower() == ".png" else "image/jpeg"
        parts.append(
            {"inlineData": {"mimeType": mime, "data": base64.b64encode(path.read_bytes()).decode("ascii")}}
        )

    def call() -> dict:
        return generate_json(
            "Assess the attached inspection photos.",
            system="You are a used-car inspector. Only report what is visible. Do not invent defects.",
            parts=parts,
            schema=BUNDLE_SCHEMA,
            temperature=0.1,
            max_tokens=1200,
        )

    try:
        data = await asyncio.to_thread(call)
        suggestions = []
        for row in data.get("items", []):
            if row.get("item_key") in item_keys:
                suggestions.append(
                    Suggestion(
                        row["item_key"],
                        row.get("status", "unsure"),
                        "image",
                        float(row.get("confidence") or 0.5),
                        str(row.get("rationale") or "")[:300],
                    )
                )
        return suggestions or [
            Suggestion(key, "unsure", "image", 0.2, "The model returned no usable result.") for key in item_keys
        ]
    except Exception as exc:  # noqa: BLE001 - analysis is advisory
        return [
            Suggestion(key, "unsure", "image", 0.0, f"Analysis unavailable: {exc}") for key in item_keys
        ]
