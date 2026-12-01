from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Literal, Optional

# The grading engine is named Ofure (Esan/Edo: peace). The name is descriptive;
# the formulas are the ones in car_diagnostic_app_spec.json.
ENGINE_NAME = "Ofure"
ENGINE_VERSION = "0.1.0"

Status = Literal["pass", "fail", "minor_wear", "unsure"]

STATUS_MULTIPLIER: dict[str, float] = {
    "fail": 1.0,
    "minor_wear": 0.5,
    "unsure": 0.25,
    "pass": 0.0,
}

MIN_ADJUSTED_VALUE_NGN = 500_000
OFFER_ROUNDING_NGN = 50_000
OFFER_FACTOR = 0.97
DEALBREAKER_COMPOSITE_CAP = 35.0

GRADE_SCALE: list[tuple[float, str, str]] = [
    (95, "A+", "Superb Condition & Great Deal"),
    (90, "A", "Great Condition"),
    (86, "A-", "Great Condition (Slightly Overpriced)"),
    (82, "B+", "Very Good Condition & Fair Value"),
    (76, "B", "Good Condition"),
    (70, "B-", "Good Core (Negotiate Price Down)"),
    (65, "C+", "Manageable (Budget for Immediate Fixes)"),
    (58, "C", "Fair / Manageable Only at Discount"),
    (50, "D", "Risky — Heavy Deferred Maintenance"),
    (0, "F", "Bad / Walk Away"),
]

DEALBREAKER_HEADLINE = "Critical fault - walk away"

PRICE_BRACKETS: list[tuple[float, float, str]] = [
    (-8.0, 6.0, "Great Deal / Below Adjusted Value"),
    (3.0, 2.0, "Fair Market Price"),
    (10.0, -4.0, "Slightly Overpriced"),
    (20.0, -9.0, "Overpriced"),
    (math.inf, -15.0, "Severely Overpriced"),
]


@dataclass(frozen=True)
class ChecklistItemResult:
    item_id: str
    category: str
    question: str
    status: Status
    weight: float
    is_dealbreaker: bool
    repair_cost_ngn: int
    item_key: str = ""
    source: str = "self"


@dataclass(frozen=True)
class CorrelationReport:
    grade: str
    headline: str
    composite_score: float
    mechanical_score: float
    price_modifier: float
    price_label: str
    total_repair_cost_ngn: int
    fair_offer_price_ngn: int
    price_variance_pct: float
    dealbreakers_triggered: list[str]


def round_half_up(value: float, digits: int = 0) -> float:
    factor = 10**digits
    return math.floor(value * factor + 0.5) / factor


def clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


def grade_for_score(score: float) -> tuple[str, str]:
    for threshold, grade, headline in GRADE_SCALE:
        if score >= threshold:
            return grade, headline
    return "F", "Bad / Walk Away"


def price_modifier_for(variance_pct: float) -> tuple[float, str]:
    for upper_bound, modifier, label in PRICE_BRACKETS:
        if variance_pct <= upper_bound:
            return modifier, label
    return PRICE_BRACKETS[-1][1], PRICE_BRACKETS[-1][2]


def evaluate_vehicle_audit(
    items: list[ChecklistItemResult],
    asking_price_ngn: int,
    market_median_ngn: int,
    ai_audio_penalty: float = 0.0,
    ai_dashboard_penalty: float = 0.0,
    ai_critical_fault: Optional[str] = None,
    skip_price: bool = False,
    unverified_dealbreakers: bool = False,
) -> CorrelationReport:
    penalty = ai_audio_penalty + ai_dashboard_penalty
    repair_total = 0.0
    for item in items:
        multiplier = STATUS_MULTIPLIER[item.status]
        penalty += item.weight * multiplier
        repair_total += item.repair_cost_ngn * multiplier

    mechanical = max(0.0, 100.0 - penalty)
    total_repair_ngn = int(round_half_up(repair_total))

    dealbreakers = [item.question for item in items if item.is_dealbreaker and item.status == "fail"]
    if ai_critical_fault:
        dealbreakers.append(f"Seen in your photos or audio: {ai_critical_fault}")

    if skip_price:
        adjusted_value = 0
        fair_offer = 0
        variance = 0.0
        price_mod, price_label = 0.0, "Price unavailable"
    else:
        adjusted_value = max(MIN_ADJUSTED_VALUE_NGN, market_median_ngn - total_repair_ngn)
        fair_offer = int(
            round_half_up((adjusted_value * OFFER_FACTOR) / OFFER_ROUNDING_NGN) * OFFER_ROUNDING_NGN
        )
        variance = (asking_price_ngn - adjusted_value) / adjusted_value * 100
        price_mod, price_label = price_modifier_for(variance)

    composite = round_half_up(clamp(mechanical + price_mod, 0.0, 100.0), 1)
    if unverified_dealbreakers:
        # A+ is reserved for dealbreakers confirmed by media, not self-report alone.
        composite = min(composite, 94.0)

    if dealbreakers:
        composite = min(composite, DEALBREAKER_COMPOSITE_CAP)
        grade, headline = "F", DEALBREAKER_HEADLINE
    else:
        grade, headline = grade_for_score(composite)

    return CorrelationReport(
        grade=grade,
        headline=headline,
        composite_score=composite,
        mechanical_score=round_half_up(mechanical, 1),
        price_modifier=price_mod,
        price_label=price_label,
        total_repair_cost_ngn=total_repair_ngn,
        fair_offer_price_ngn=fair_offer,
        price_variance_pct=round_half_up(variance, 1),
        dealbreakers_triggered=dealbreakers,
    )