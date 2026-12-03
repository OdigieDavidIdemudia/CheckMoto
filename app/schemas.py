from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from app.grading_engine import CorrelationReport
from app.models import BrandTier, ChecklistCategory, ConditionType, Persona


class ConsentState(BaseModel):
    scope: str
    granted: bool
    version: str
    updated_at: str


class MeOut(BaseModel):
    uid: str
    email: str | None
    persona: Persona
    audit_credits: int
    city: str | None = None
    onboarding_complete: bool = False
    consents: dict[str, ConsentState] = {}
    owner: bool = False


class OnboardingRequest(BaseModel):
    persona: Persona
    city: str | None = None
    processing_consent: bool = True
    contribution_consent: bool = False
    version: str = "2026-11-29"


class ConsentRequest(BaseModel):
    scope: Literal["processing", "contribution"]
    granted: bool
    version: str = "2026-11-29"


class ProfileUpdate(BaseModel):
    persona: Persona | None = None
    city: str | None = None


class VehicleOut(BaseModel):
    id: str
    make: str
    model: str
    year_start: int
    year_end: int
    brand_tier: BrandTier
    ngn_price_local_median: int
    ngn_price_tokunbo_median: int
    price_source: str


class ChecklistItemOut(BaseModel):
    id: str
    item_key: str | None
    category: ChecklistCategory
    prompt: str
    weight: float
    is_dealbreaker: bool
    repair_cost_ngn: int
    repair_cost_base_ngn: int
    tier_multiplier: float


class ChecklistOut(BaseModel):
    persona: Persona
    vehicle_id: str | None
    items: list[ChecklistItemOut]


class ItemAnswer(BaseModel):
    item_id: str
    status: Literal["pass", "fail", "minor_wear", "unsure"]
    source: Literal["self", "audio", "image"] = "self"
    confidence: float | None = None


class GradeRequest(BaseModel):
    vehicle_id: str
    condition_type: ConditionType
    model_year: int | None = None
    asking_price_ngn: int = Field(ge=0)
    answers: list[ItemAnswer]
    persona: Persona | None = None
    vin: str | None = Field(default=None, max_length=17)
    vin_unavailable_reason: str | None = Field(default=None, max_length=200)
    vin_photo_url: str | None = None
    skip_price: bool = False
    audio_url: str | None = None
    dashboard_photo_url: str | None = None
    dashboard_running_url: str | None = None
    consent: dict | None = None


class AIOut(BaseModel):
    audio_severity: str
    dashboard_severity: str
    ai_audio_penalty: float
    ai_dashboard_penalty: float
    critical_fault: str | None
    notes: str | None
    audio_metrics: dict | None = None


class GradeResponse(BaseModel):
    report: CorrelationReport
    ai: AIOut
    ai_summary: str
    negotiation_script: str
    inspection_id: str
    market_median_ngn: int
    asking_price_ngn: int
    vehicle_label: str
    vin_check: dict | None = None
    verification: dict | None = None
    integrity: dict | None = None
    paid: bool = False
    launch_offer: bool = False
    locked_fields: list[str] = []


class VinOut(BaseModel):
    vin: str
    valid: bool
    warnings: list[str] = []
    decoded: dict = {}
    cached: bool = False
    decoded_at: str | None = None


class VinResolveRequest(BaseModel):
    vin: str = Field(min_length=17, max_length=17)


class VinResolveOut(BaseModel):
    vehicle: VehicleOut
    adhoc: bool
    warnings: list[str] = []
    decoded: dict = {}


class InspectionOut(BaseModel):
    id: str
    vehicle_id: str
    make: str | None = None
    model: str | None = None
    model_year: int
    condition_type: ConditionType
    asking_price_ngn: int
    final_grade: str
    composite_score: float
    mechanical_score: float
    total_repair_cost_ngn: int
    fair_offer_price_ngn: int
    headline: str | None = None
    price_label: str | None = None
    created_at: str
    paid: bool = False


class PersistedGrade(BaseModel):
    inspection: InspectionOut
    report: CorrelationReport
    ai_summary: str
    negotiation_script: str
    findings: list[dict] = []
    market_median_ngn: int | None = None
    vin_check: dict | None = None
    verification: dict | None = None
    integrity: dict | None = None
    item_evidence: list[dict] = []
    paid: bool = False
    launch_offer: bool = False
    locked_fields: list[str] = []
    credits: int = 0
