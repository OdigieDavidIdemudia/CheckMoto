from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai import AIAssessment, assess
from app.audio_analysis import AudioAnalysis, analyze_audio, classify_knock
from app.grading_engine import ChecklistItemResult, CorrelationReport, evaluate_vehicle_audit
from app.photo_prep import prepare_photo
from app.models import ChecklistTemplate, ConditionType, Persona, Vehicle
from app.negotiation import build_script
from app.seed_data import CATEGORY_ORDER, TIER_REPAIR_MULTIPLIER, YEAR_FLOOR, YEAR_GROWTH_PER_YEAR

PRICE_BASIS_YEAR = 2022


SEVERITY_RANK = {"none": 0, "minor": 1, "moderate": 2, "severe": 3}

# Plain names for buyer-facing text. Internal keys stay in the data.
# Keep in sync with web/lib/labels.ts (tests/test_labels.py checks this).
ITEM_LABELS = {
    "engine_oil": "engine oil",
    "engine_knock": "engine knock",
    "transmission_engagement": "gear engagement",
    "transmission_fluid": "gearbox fluid",
    "flood_damage": "flood damage",
    "seat_belts": "seat belts",
    "dashboard_lights": "dashboard warning lights",
    "cabin_electronics": "cabin electronics",
    "exterior_lights": "exterior lights",
    "steering": "steering",
    "suspension_bounce": "suspension",
    "front_end_noise": "front-end noise",
    "tyres_brakes": "tyres and brakes",
    "timing_chain": "timing chain",
    "oil_leaks": "oil leaks",
    "engine_mounts": "engine mounts",
    "ac_cooling": "air conditioning",
    "cv_boots": "CV boots",
}

# Audio cannot clear engine_knock until the Ofure model has been validated on real
# phone recordings from actual cars. Flip this only after that field validation,
# not because the lab test set scores well.
AUDIO_VERIFICATION_ENABLED = False


@dataclass
class PreparedGrade:
    report: CorrelationReport
    ai: AIAssessment
    ai_summary: str
    negotiation_script: str
    market_median_ngn: int
    vehicle_label: str
    audio: AudioAnalysis | None = None
    verification: dict | None = None


def vehicle_label(vehicle: Vehicle, model_year: int) -> str:
    return f"{model_year} {vehicle.make} {vehicle.model}"


def year_factor(model_year: int, vehicle: Vehicle) -> float:
    basis = int((vehicle.optimal_specs or {}).get("price_basis_year", PRICE_BASIS_YEAR))
    return max(YEAR_FLOOR, 1.0 - YEAR_GROWTH_PER_YEAR * max(0, basis - model_year))


def market_median(vehicle: Vehicle, condition: ConditionType, model_year: int) -> int:
    base = vehicle.ngn_price_tokunbo_median if condition == ConditionType.tokunbo else vehicle.ngn_price_local_median
    return int(round(base * year_factor(model_year, vehicle), -3))


def tier_multiplier(vehicle: Vehicle) -> float:
    return TIER_REPAIR_MULTIPLIER.get(vehicle.brand_tier.value, 1.0)


def repair_cost_for(vehicle: Vehicle, template: ChecklistTemplate) -> int:
    return int(round(template.base_repair_cost_ngn * tier_multiplier(vehicle), -3))


def prompt_for(persona: Persona, template: ChecklistTemplate) -> str:
    if persona == Persona.beginner:
        return template.beginner_prompt
    if persona == Persona.enthusiast:
        return template.enthusiast_prompt
    return template.everyday_prompt


async def load_vehicle(session: AsyncSession, vehicle_id: str) -> Vehicle | None:
    return await session.get(Vehicle, vehicle_id)


async def load_templates(session: AsyncSession, vehicle: Vehicle) -> list[ChecklistTemplate]:
    """All universal templates in display order.

    Order is deterministic so the checklist looks the same on every device:
    category order, then heaviest weight first, then prompt text.
    """
    rows = list((await session.scalars(select(ChecklistTemplate))).all())
    rows.sort(
        key=lambda row: (
            CATEGORY_ORDER.get(row.category.value, 99),
            -row.weight,
            row.beginner_prompt,
        )
    )
    return rows


def resolve_model_year(vehicle: Vehicle, model_year: int | None) -> int:
    year = model_year or vehicle.year_end
    if year < vehicle.year_start or year > vehicle.year_end:
        raise ValueError(
            f"Model year {year} is outside this vehicle's range {vehicle.year_start}–{vehicle.year_end}."
        )
    return year


async def grade(
    session: AsyncSession,
    vehicle: Vehicle,
    persona: Persona,
    condition: ConditionType,
    model_year: int | None,
    asking_price_ngn: int,
    answers: list[dict[str, str]],
    audio_path: Any = None,
    dashboard_path: Any = None,
    dashboard_running_path: Any = None,
    skip_price: bool = False,
) -> PreparedGrade:
    year = resolve_model_year(vehicle, model_year)
    templates = await load_templates(session, vehicle)
    template_by_id = {template.id: template for template in templates}
    answer_by_id = {answer["item_id"]: answer for answer in answers}

    missing = [template_id for template_id in template_by_id if template_id not in answer_by_id]
    if missing:
        raise ValueError(f"Missing answers for {len(missing)} checklist item(s).")

    results: list[ChecklistItemResult] = []
    failed_dealbreakers: list[str] = []
    for item_id, answer in answer_by_id.items():
        template = template_by_id.get(item_id)
        if template is None:
            raise ValueError(f"Unknown checklist item: {item_id}")
        status = answer["status"]
        if template.is_dealbreaker and status == "fail":
            failed_dealbreakers.append(prompt_for(persona, template))
        results.append(
            ChecklistItemResult(
                item_id=template.id,
                category=template.category.value,
                question=prompt_for(persona, template),
                status=status,  # type: ignore[arg-type]
                weight=template.weight,
                is_dealbreaker=template.is_dealbreaker,
                repair_cost_ngn=repair_cost_for(vehicle, template),
                item_key=template.item_key or "",
                source=answer.get("source", "self"),
            )
        )

    # Ofure v1 is the audio decision engine. The older deterministic analysis remains
    # available as diagnostics in the verdict, but never decides an audio penalty.
    local_audio: AudioAnalysis | None = None
    local_knock = None
    if audio_path:
        try:
            local_audio = analyze_audio(audio_path)
            local_knock = classify_knock(audio_path)
        except Exception as exc:  # noqa: BLE001 - a bad clip must not fail the audit
            audio_error = str(exc)
        else:
            audio_error = ""
    else:
        audio_error = ""

    if dashboard_path:
        try:
            dashboard_path = prepare_photo(dashboard_path)
        except Exception:  # noqa: BLE001 - vision is best-effort
            dashboard_path = None
    if dashboard_running_path:
        try:
            dashboard_running_path = prepare_photo(dashboard_running_path)
        except Exception:  # noqa: BLE001 - vision is best-effort
            dashboard_running_path = None

    ai = await assess(audio_path, dashboard_path, failed_dealbreakers, dashboard_running_path)
    if local_knock is not None:
        # A low/uncertain Ofure score is not a clean bill of health and must not add a
        # penalty or clear the self-reported dealbreaker. A detected knock is risk.
        ai.audio_severity = "severe" if local_knock.classification == "knock" else "none"
        ai.notes = "; ".join(filter(None, [ai.notes, local_knock.reason])) or ai.notes
    if audio_error:
        ai.notes = "; ".join(filter(None, [ai.notes, f"Audio could not be analysed: {audio_error}"]))

    median = market_median(vehicle, condition, year)

    # Media-capable dealbreakers need a media confirmation, not self-report alone.
    media_capable = {"engine_knock": "audio", "dashboard_lights": "image"}
    passed_dealbreakers = {item.item_key for item in results if item.is_dealbreaker and item.status == "pass"}
    verified: set[str] = set()
    source_by_key = {item.item_key: item.source for item in results}
    if (
        dashboard_path
        and ai.dashboard_visible
        and SEVERITY_RANK[ai.dashboard_severity] <= 1
        and source_by_key.get("dashboard_lights") == "image"
    ):
        verified.add("dashboard_lights")
    unverified = sorted(key for key in passed_dealbreakers if key in media_capable and key not in verified)
    if not unverified:
        note = None
    elif audio_path and "engine_knock" in unverified:
        note = (
            "Audio is advisory until it is validated on real recordings; "
            f"A+ is withheld for: {', '.join(ITEM_LABELS.get(key, key.replace('_', ' ')) for key in unverified)}."
        )
    else:
        friendly = ", ".join(ITEM_LABELS.get(key, key.replace("_", " ")) for key in unverified)
        note = f"A+ is withheld until media confirms: {friendly}."
    verification = {
        "verified": sorted(verified & passed_dealbreakers),
        "unverified": unverified,
        "note": note,
    }

    settings_bands = {"none": 0.0, "minor": 5.0, "moderate": 10.0, "severe": 20.0}
    audio_penalty = settings_bands[ai.audio_severity]
    dashboard_penalty = settings_bands[ai.dashboard_severity]

    report = evaluate_vehicle_audit(
        items=results,
        asking_price_ngn=asking_price_ngn,
        market_median_ngn=median,
        ai_audio_penalty=audio_penalty,
        ai_dashboard_penalty=dashboard_penalty,
        ai_critical_fault=ai.critical_fault,
        skip_price=skip_price,
        unverified_dealbreakers=bool(unverified),
    )

    label = vehicle_label(vehicle, year)
    ai_summary, script = build_script(persona, report, label, asking_price_ngn, ai.notes)
    return PreparedGrade(
        report=report,
        ai=ai,
        ai_summary=ai_summary,
        negotiation_script=script,
        market_median_ngn=median,
        vehicle_label=label,
        audio=local_audio,
        verification=verification,
    )
