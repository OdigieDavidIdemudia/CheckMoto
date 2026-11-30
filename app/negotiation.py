from __future__ import annotations

from app.grading_engine import CorrelationReport
from app.models import Persona


def naira(amount: int) -> str:
    return f"₦{amount:,.0f}"


def build_script(
    persona: Persona,
    report: CorrelationReport,
    vehicle_label: str,
    asking_price_ngn: int,
    ai_notes: str | None,
) -> tuple[str, str]:
    """Return (ai_summary, negotiation_script).

    Local template copy. When Gemini is live, its notes are appended to the summary;
    the instruction to keep the person's persona remains the same.
    """
    offer = naira(report.fair_offer_price_ngn)
    repairs = naira(report.total_repair_cost_ngn)
    asking = naira(asking_price_ngn)

    if report.grade == "F" and report.dealbreakers_triggered:
        fault = report.dealbreakers_triggered[0].rstrip(". ")
        summary = (
            f"Do not buy this {vehicle_label}. A critical problem was found: "
            f"{fault}. Repair exposure is about {repairs}, "
            "which is enough to make the car a loss at any normal asking price."
        )
        script = (
            f"I had the {vehicle_label} checked. The inspection found a critical issue: "
            f"{fault}. I am not going ahead with this car. "
            "If you can fix it and show a clean re-inspection, I will reconsider."
        )
        return summary, script

    if report.grade == "F":
        summary = (
            f"This {vehicle_label} scored {report.composite_score}/100 (F). "
            f"Asking price is {asking}, but the repair bill looks like {repairs}. Too risky."
        )
        script = (
            f"Based on the inspection, the {vehicle_label} needs about {repairs} in repairs. "
            f"At {asking} the price does not reflect that. I would only proceed at a much lower price."
        )
        return summary, script

    if report.price_label == "Price unavailable":
        summary = (
            f"Mechanical grade {report.composite_score}/100 ({report.grade}). "
            "This car is outside our price benchmark, so no fair offer is calculated."
        )
        script = (
            f"I had the {vehicle_label} inspected. The mechanical grade came back {report.grade} "
            f"({report.composite_score}/100). I do not have a market benchmark for this model yet, "
            "so I am not making a price offer."
        )
        return summary, script

    verdict_by_persona = {
        Persona.beginner: "The car looks fair overall",
        Persona.everyday_driver: "The car is in workable condition",
        Persona.enthusiast: "Mechanical condition is acceptable with noted wear items",
    }
    opening = verdict_by_persona.get(persona, "The car is in workable condition")
    summary = (
        f"{opening}. It scored {report.composite_score}/100 ({report.grade}: {report.headline}). "
        f"Repair exposure is about {repairs}, so a fair price is around {offer}."
    )
    if report.total_repair_cost_ngn > 0:
        ask_line = (
            f"I have an inspection report. The car needs about {repairs} in repairs, "
            f"so I am offering {offer}. That already accounts for the work."
        )
    else:
        ask_line = f"I have an inspection report. Based on condition, I am offering {offer}."
    script = (
        f"{ask_line} The asking price of {asking} is "
        f"{'above' if report.price_variance_pct >= 0 else 'in line with'} what the car is worth "
        "after repairs. Can we agree at that price?"
    )
    # Development noise (mock AI) should never reach the buyer's summary.
    if ai_notes and not ai_notes.startswith("Mock AI"):
        summary = f"{summary} Note: {ai_notes}"
    return summary, script
