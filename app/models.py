from __future__ import annotations

import enum
import uuid
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import JSON, BigInteger, Boolean, DateTime, Enum, Float, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Persona(str, enum.Enum):
    beginner = "beginner"
    everyday_driver = "everyday_driver"
    enthusiast = "enthusiast"


class BrandTier(str, enum.Enum):
    japanese = "japanese"
    korean = "korean"
    german_luxury = "german_luxury"
    american = "american"


class ChecklistCategory(str, enum.Enum):
    engine_sound = "engine_sound"
    transmission = "transmission"
    suspension = "suspension"
    electronics = "electronics"
    body_flood = "body_flood"


class ConditionType(str, enum.Enum):
    tokunbo = "tokunbo"
    nigerian_used = "nigerian_used"


class PriceSource(str, enum.Enum):
    estimate = "estimate"
    scraped = "scraped"


class Base(DeclarativeBase):
    pass


def _uuid() -> str:
    return str(uuid.uuid4())


# IDs are UUID strings (portable across SQLite and Postgres). JSONB on Postgres,
# plain JSON elsewhere so local tests run without a database server.
JsonType = JSONB().as_generic().with_variant(JSON(), "sqlite")


class User(Base):
    __tablename__ = "users"

    firebase_uid: Mapped[str] = mapped_column(String(128), primary_key=True)
    email: Mapped[str | None] = mapped_column(String(320), unique=True)
    persona: Mapped[Persona] = mapped_column(Enum(Persona, name="persona"), default=Persona.beginner)
    audit_credits: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class UserSettings(Base):
    __tablename__ = "user_settings"

    firebase_uid: Mapped[str] = mapped_column(ForeignKey("users.firebase_uid"), primary_key=True)
    city: Mapped[str | None] = mapped_column(String(64))
    onboarding_complete: Mapped[bool] = mapped_column(Boolean, default=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class ConsentEvent(Base):
    """Append-only consent history. The latest row per scope is the current state."""

    __tablename__ = "consent_events"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    firebase_uid: Mapped[str] = mapped_column(ForeignKey("users.firebase_uid"), index=True)
    scope: Mapped[str] = mapped_column(String(32))  # processing | contribution
    granted: Mapped[bool] = mapped_column(Boolean)
    version: Mapped[str] = mapped_column(String(32))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Vehicle(Base):
    __tablename__ = "vehicles"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    make: Mapped[str] = mapped_column(String(64))
    model: Mapped[str] = mapped_column(String(64))
    year_start: Mapped[int] = mapped_column(Integer)
    year_end: Mapped[int] = mapped_column(Integer)
    engine_code: Mapped[str | None] = mapped_column(String(32))
    brand_tier: Mapped[BrandTier] = mapped_column(Enum(BrandTier, name="brand_tier"))
    optimal_specs: Mapped[dict[str, Any]] = mapped_column(JsonType, default=dict)
    known_weak_points: Mapped[dict[str, Any]] = mapped_column(JsonType, default=dict)
    ngn_price_local_median: Mapped[int] = mapped_column(BigInteger)
    ngn_price_tokunbo_median: Mapped[int] = mapped_column(BigInteger)
    price_source: Mapped[PriceSource] = mapped_column(Enum(PriceSource, name="price_source"), default=PriceSource.estimate)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class ChecklistTemplate(Base):
    __tablename__ = "checklist_templates"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    item_key: Mapped[str | None] = mapped_column(String(64), index=True)
    vehicle_id: Mapped[str | None] = mapped_column(ForeignKey("vehicles.id"), nullable=True)
    category: Mapped[ChecklistCategory] = mapped_column(Enum(ChecklistCategory, name="checklist_category"))
    beginner_prompt: Mapped[str] = mapped_column(Text)
    everyday_prompt: Mapped[str] = mapped_column(Text)
    enthusiast_prompt: Mapped[str] = mapped_column(Text)
    reference_media_url: Mapped[str | None] = mapped_column(Text)
    weight: Mapped[float] = mapped_column(Float)
    is_dealbreaker: Mapped[bool] = mapped_column(Boolean, default=False)
    base_repair_cost_ngn: Mapped[int] = mapped_column(Integer)


class Payment(Base):
    """One Paystack purchase. Amounts are in kobo."""

    __tablename__ = "payments"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    firebase_uid: Mapped[str] = mapped_column(ForeignKey("users.firebase_uid"), index=True)
    inspection_id: Mapped[str | None] = mapped_column(ForeignKey("inspections.id"), nullable=True, index=True)
    package: Mapped[str] = mapped_column(String(32))
    verdicts: Mapped[int] = mapped_column(Integer, default=1)
    amount_kobo: Mapped[int] = mapped_column(BigInteger)
    reference: Mapped[str] = mapped_column(String(80), unique=True, index=True)
    status: Mapped[str] = mapped_column(String(20), default="pending", index=True)
    channel: Mapped[str | None] = mapped_column(String(40))
    paid_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    raw: Mapped[dict[str, Any]] = mapped_column(JsonType, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class CreditBalance(Base):
    """Verdict credits bought in a pack and not yet spent."""

    __tablename__ = "credit_balances"

    firebase_uid: Mapped[str] = mapped_column(ForeignKey("users.firebase_uid"), primary_key=True)
    credits: Mapped[int] = mapped_column(Integer, default=0)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class ReportEntitlement(Base):
    """A paid verdict. The inspection id is unique so a report is bought once."""

    __tablename__ = "report_entitlements"

    inspection_id: Mapped[str] = mapped_column(ForeignKey("inspections.id"), primary_key=True)
    firebase_uid: Mapped[str] = mapped_column(ForeignKey("users.firebase_uid"), index=True)
    payment_id: Mapped[str | None] = mapped_column(ForeignKey("payments.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class PromoGrant(Base):
    """Launch offer: one free verdict per account, ever. Capped by CHECKMOTO_PROMO_CAP."""

    __tablename__ = "promo_grants"

    firebase_uid: Mapped[str] = mapped_column(ForeignKey("users.firebase_uid"), primary_key=True)
    inspection_id: Mapped[str | None] = mapped_column(
        ForeignKey("inspections.id", ondelete="SET NULL"), unique=True, nullable=True
    )
    granted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    source: Mapped[str] = mapped_column(String(32), default="launch_free")


class CommunityView(Base):
    """A buyer was shown a contributor's shared inspection, then saved their own for the VIN.

    One help per buyer per contributor, so a reward cannot be farmed by one account.
    """

    __tablename__ = "community_views"
    __table_args__ = (UniqueConstraint("contributor_uid", "viewer_uid", name="uq_community_contributor_viewer"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    source_inspection_id: Mapped[str] = mapped_column(ForeignKey("inspections.id", ondelete="CASCADE"))
    contributor_uid: Mapped[str] = mapped_column(ForeignKey("users.firebase_uid"), index=True)
    viewer_uid: Mapped[str] = mapped_column(ForeignKey("users.firebase_uid"), index=True)
    viewer_inspection_id: Mapped[str] = mapped_column(ForeignKey("inspections.id", ondelete="CASCADE"))
    vin: Mapped[str] = mapped_column(String(17))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class CommunityReward(Base):
    """One verdict credit earned by a contributor for helping buyers."""

    __tablename__ = "community_rewards"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    contributor_uid: Mapped[str] = mapped_column(ForeignKey("users.firebase_uid"), index=True)
    credits: Mapped[int] = mapped_column(Integer, default=1)
    helped_count_at_grant: Mapped[int] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class AdminAudit(Base):
    """Read-only record of sensitive admin views and actions."""

    __tablename__ = "admin_audit"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    admin_uid: Mapped[str] = mapped_column(String(128), index=True)
    admin_email: Mapped[str | None] = mapped_column(String(320))
    action: Mapped[str] = mapped_column(String(64))
    target_uid: Mapped[str | None] = mapped_column(String(128), index=True)
    detail: Mapped[dict[str, Any]] = mapped_column(JsonType, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class VehicleHistory(Base):
    """Cached NHTSA recalls/complaints for a make/model/year."""

    __tablename__ = "vehicle_histories"

    key: Mapped[str] = mapped_column(String(160), primary_key=True)
    data: Mapped[dict[str, Any]] = mapped_column(JsonType, default=dict)
    fetched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class VinDecode(Base):
    """A cached NHTSA vPIC decode. A VIN never changes, so this is permanent."""

    __tablename__ = "vin_decodes"

    vin: Mapped[str] = mapped_column(String(17), primary_key=True)
    data: Mapped[dict[str, Any]] = mapped_column(JsonType, default=dict)
    warnings: Mapped[list[str]] = mapped_column(JsonType, default=list)
    decoded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class ReferenceAsset(Base):
    """A labelled correct/faulty example stored as a 64-dim fingerprint."""

    __tablename__ = "reference_assets"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    item_key: Mapped[str] = mapped_column(String(64), index=True)
    vehicle_id: Mapped[str | None] = mapped_column(ForeignKey("vehicles.id"), nullable=True)
    kind: Mapped[str] = mapped_column(String(8))  # audio | image
    label: Mapped[str] = mapped_column(String(8))  # good | bad
    fault_tag: Mapped[str | None] = mapped_column(String(64))
    source: Mapped[str] = mapped_column(String(64))
    licence: Mapped[str | None] = mapped_column(String(64))
    sha256: Mapped[str] = mapped_column(String(64), unique=True)
    media_url: Mapped[str | None] = mapped_column(Text)
    embedding: Mapped[list[float]] = mapped_column(JsonType)
    features: Mapped[dict[str, Any]] = mapped_column(JsonType, default=dict)
    embed_model: Mapped[str] = mapped_column(String(32))
    preprocess_version: Mapped[int] = mapped_column(Integer, default=1)
    quality: Mapped[float] = mapped_column(Float, default=1.0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Inspection(Base):
    __tablename__ = "inspections"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    firebase_uid: Mapped[str] = mapped_column(ForeignKey("users.firebase_uid"))
    vehicle_id: Mapped[str] = mapped_column(ForeignKey("vehicles.id"))
    vin: Mapped[str | None] = mapped_column(String(17))
    condition_type: Mapped[ConditionType] = mapped_column(Enum(ConditionType, name="condition_type"))
    asking_price_ngn: Mapped[int] = mapped_column(BigInteger)
    answers: Mapped[dict[str, Any]] = mapped_column(JsonType, default=dict)
    audio_url: Mapped[str | None] = mapped_column(Text)
    dashboard_photo_url: Mapped[str | None] = mapped_column(Text)
    mechanical_score: Mapped[float] = mapped_column(Float)
    price_modifier: Mapped[float] = mapped_column(Float)
    composite_score: Mapped[float] = mapped_column(Float)
    final_grade: Mapped[str] = mapped_column(String(2))
    total_repair_cost_ngn: Mapped[int] = mapped_column(BigInteger)
    fair_offer_price_ngn: Mapped[int] = mapped_column(BigInteger)
    ai_summary: Mapped[str | None] = mapped_column(Text)
    negotiation_script: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
