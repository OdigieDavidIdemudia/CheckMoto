from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import mimetypes
import os
import time
import uuid
from contextlib import asynccontextmanager
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path

from fastapi import Depends, FastAPI, File, Form, HTTPException, Query, Request, Response, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel
from sqlalchemy import delete, func, or_, select, text, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import AuthUser, current_user
from app.config import get_settings
from app.database import Session, create_schema
from app.models import (
    AdminAudit,
    ChecklistTemplate,
    CommunityReward,
    CommunityView,
    ConditionType,
    ConsentEvent,
    CreditBalance,
    Inspection,
    Payment,
    Persona,
    PriceSource,
    PromoGrant,
    ReportEntitlement,
    User,
    UserSettings,
    Vehicle,
)

from app import vin as vin_service
from app import history as history_service
from app import safety as safety_service
from app import evidence as evidence_service
from app import community as community_service
from app import payments as payment_service
from app import admin as admin_service
from app import wmi as wmi_service
from app.grading_engine import ENGINE_NAME, ENGINE_VERSION
from app.photo_prep import prepare_photo
from app.schemas import (
    MAX_ODOMETER_KM,
    odometer_km,
    AIOut,
    ChecklistItemOut,
    ChecklistOut,
    ConsentRequest,
    ConsentState,
    GradeRequest,
    GradeResponse,
    InspectionOut,
    ItemAnswer,
    MeOut,
    OnboardingRequest,
    PersistedGrade,
    ProfileUpdate,
    VehicleOut,
    VinOut,
    VinResolveOut,
    VinResolveRequest,
)
from app.service import (
    grade,
    load_templates,
    load_vehicle,
    market_median,
    prompt_for,
    repair_cost_for,
    resolve_model_year,
    tier_multiplier,
)
from app import seed

settings = get_settings()
logger = logging.getLogger("checkmoto")


async def get_session():
    async with Session() as session:
        yield session


@asynccontextmanager
async def lifespan(app: FastAPI):
    await create_schema()
    async with Session() as session:
        count = await session.scalar(select(Vehicle).limit(1))
        if count is None:
            vehicles, items = await seed.seed_database()
            print(f"Seeded {vehicles} vehicles and {items} checklist templates.")
    settings.upload_dir.mkdir(parents=True, exist_ok=True)
    updated = await seed.sync_checklist_copy()
    if updated:
        print(f"Updated wording for {updated} checklist templates.")
    yield


app = FastAPI(
    title=settings.app_name,
    version="0.1.0",
    description="CheckMoto — pre-purchase used-car diagnostic and price correlation API.",
    lifespan=lifespan,
    docs_url="/docs" if settings.environment == "local" else None,
    redoc_url="/redoc" if settings.environment == "local" else None,
    openapi_url="/openapi.json" if settings.environment == "local" else None,
)


@app.middleware("http")
async def security_headers(request: Request, call_next):
    try:
        response = await call_next(request)
    finally:
        # The multipart route registers a unique prefix before it writes anything.
        # Clean it on every path, including validation, model and database failures.
        for run_id in getattr(request.state, "upload_runs", []):
            _cleanup_upload_run(run_id)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("Referrer-Policy", "no-referrer")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Strict-Transport-Security", "max-age=31536000; includeSubDomains")
    if request.url.path.startswith("/api/"):
        response.headers.setdefault("Cache-Control", "no-store")
    return response

# Local mode allows any origin so phone/emulator testing over adb reverse or LAN
# is not blocked by CORS. Credentials stay off because "*" cannot be combined with them.
_local = settings.environment == "local"
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"] if _local else settings.cors_origins,
    allow_credentials=not _local,
    allow_methods=["*"],
    allow_headers=["*"],
)

# All media is private. There is no public static mount, even in local mode: audio,
# dashboard photos and VIN plates are only served through the authenticated endpoint
# GET /api/inspections/{id}/media/{kind}.


@app.get("/health")
@app.get("/healthz")
async def health(session: AsyncSession = Depends(get_session)) -> dict:
    catalogue = (await session.scalars(select(Vehicle).where(Vehicle.ngn_price_local_median > 0))).all()
    vehicle_count = len(list(catalogue))
    return {
        "ok": True,
        "engine": "Ofure",
        "environment": settings.environment,
        "gemini_mock": settings.gemini_mock,
        "llm_fallback": bool(settings.opencode_go_api_key),
        "auth_insecure": settings.allow_insecure_auth,
        "vehicles": vehicle_count,
        # Render injects the deployed commit, so a deploy can be verified from outside.
        "commit": (os.getenv("RENDER_GIT_COMMIT") or "local")[:7],
    }


async def _load_me(session: AsyncSession, user: AuthUser) -> MeOut:
    """Ensure the user, settings and consent rows exist, then return the profile."""
    record = await session.get(User, user.uid)
    if record is None:
        record = User(firebase_uid=user.uid, email=user.email, persona=Persona.beginner)
        session.add(record)
        await session.flush()

    settings_row = await session.get(UserSettings, user.uid)
    if settings_row is None:
        settings_row = UserSettings(firebase_uid=user.uid)
        session.add(settings_row)
        await session.flush()

    events = list(
        (
            await session.scalars(
                select(ConsentEvent)
                .where(ConsentEvent.firebase_uid == user.uid)
                .order_by(ConsentEvent.created_at.desc(), ConsentEvent.id.desc())
            )
        ).all()
    )
    consents: dict[str, ConsentState] = {}
    for event in events:
        if event.scope in consents:
            continue
        consents[event.scope] = ConsentState(
            scope=event.scope,
            granted=event.granted,
            version=event.version,
            updated_at=event.created_at.isoformat(),
        )

    await session.commit()
    return MeOut(
        uid=record.firebase_uid,
        email=record.email,
        persona=record.persona,
        audit_credits=record.audit_credits,
        city=settings_row.city,
        onboarding_complete=settings_row.onboarding_complete,
        consents=consents,
        owner=_is_owner(user),
    )


@app.get("/api/me", response_model=MeOut)
async def me(
    user: AuthUser = Depends(current_user),
    session: AsyncSession = Depends(get_session),
) -> MeOut:
    return await _load_me(session, user)


@app.put("/api/me/onboarding", response_model=MeOut)
async def complete_onboarding(
    payload: OnboardingRequest,
    user: AuthUser = Depends(current_user),
    session: AsyncSession = Depends(get_session),
) -> MeOut:
    await _load_me(session, user)
    record = await session.get(User, user.uid)
    settings_row = await session.get(UserSettings, user.uid)
    if record is None or settings_row is None:
        raise HTTPException(status_code=500, detail="Could not create the profile")

    record.persona = payload.persona
    settings_row.city = payload.city
    settings_row.onboarding_complete = True

    for scope, granted in (("processing", payload.processing_consent), ("contribution", payload.contribution_consent)):
        session.add(
            ConsentEvent(
                firebase_uid=user.uid,
                scope=scope,
                granted=granted,
                version=payload.version,
            )
        )
    await session.commit()
    return await _load_me(session, user)


@app.post("/api/me/consents", response_model=MeOut)
async def record_consent(
    payload: ConsentRequest,
    user: AuthUser = Depends(current_user),
    session: AsyncSession = Depends(get_session),
) -> MeOut:
    await _load_me(session, user)
    session.add(
        ConsentEvent(
            firebase_uid=user.uid,
            scope=payload.scope,
            granted=payload.granted,
            version=payload.version,
        )
    )
    await session.commit()
    return await _load_me(session, user)


@app.put("/api/me/profile", response_model=MeOut)
async def update_profile(
    payload: ProfileUpdate,
    user: AuthUser = Depends(current_user),
    session: AsyncSession = Depends(get_session),
) -> MeOut:
    await _load_me(session, user)
    record = await session.get(User, user.uid)
    settings_row = await session.get(UserSettings, user.uid)
    if record is None or settings_row is None:
        raise HTTPException(status_code=500, detail="Could not load the profile")
    if payload.persona is not None:
        record.persona = payload.persona
    if payload.city is not None:
        settings_row.city = payload.city
    await session.commit()
    return await _load_me(session, user)


def _to_vehicle_out(vehicle: Vehicle) -> VehicleOut:
    return VehicleOut(
        id=vehicle.id,
        make=vehicle.make,
        model=vehicle.model,
        year_start=vehicle.year_start,
        year_end=vehicle.year_end,
        brand_tier=vehicle.brand_tier,
        ngn_price_local_median=vehicle.ngn_price_local_median,
        ngn_price_tokunbo_median=vehicle.ngn_price_tokunbo_median,
        price_source=vehicle.price_source.value,
    )


AUDIO_SUFFIXES = {".m4a", ".mp3", ".wav", ".webm", ".ogg", ".mp4", ".aac"}
IMAGE_SUFFIXES = {".jpg", ".jpeg", ".png", ".webp"}


def _safe_suffix(upload: UploadFile, allowed: set[str], default: str) -> str:
    """Use only a known extension; never trust the client's filename in a path."""
    suffix = Path(upload.filename or "").suffix.lower()
    return suffix if suffix in allowed else default


INTEGRITY_VERSION = "app-integrity-v1"
MAX_UPLOAD_BYTES = 15 * 1024 * 1024
_ai_hits: dict[str, list[float]] = {}


def _allow_ai(uid: str, scope: str, limit: int, window: float = 3600.0) -> bool:
    """Small in-process cost guard for model-backed endpoints."""
    key = f"{scope}:{uid}"
    now = time.monotonic()
    hits = [stamp for stamp in _ai_hits.get(key, []) if now - stamp < window]
    if len(hits) >= limit:
        _ai_hits[key] = hits
        return False
    hits.append(now)
    _ai_hits[key] = hits
    return True


def _cleanup_upload_run(run_id: str) -> None:
    """Remove every temporary file owned by one multipart grading request."""
    if not run_id or any(char not in "0123456789abcdef" for char in run_id):
        return
    for path in settings.upload_dir.glob(f"{run_id}_*"):
        try:
            path.unlink(missing_ok=True)
        except OSError:
            logger.warning("Could not remove temporary media file %s", path.name)


def _media_path(url: str | None) -> Path | None:
    """Resolve a stored /uploads URL and refuse anything outside the upload root."""
    if not url or not url.startswith("/uploads/"):
        return None
    base = settings.upload_dir.resolve()
    candidate = (base / url.removeprefix("/uploads/")).resolve()
    if candidate != base and base not in candidate.parents:
        return None
    return candidate


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _canonical_sha(data: dict) -> str:
    return hashlib.sha256(
        json.dumps(data, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    ).hexdigest()


def _write_media(path: Path, data: bytes, mime: str) -> dict:
    """Write one media file atomically and verify the bytes before publishing."""
    if len(data) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="That file is too large. Use a smaller capture.")
    path.parent.mkdir(parents=True, exist_ok=True)
    part = path.with_name(path.name + ".part")
    part.write_bytes(data)
    expected = hashlib.sha256(data).hexdigest()
    if _sha256_file(part) != expected:
        part.unlink(missing_ok=True)
        raise HTTPException(status_code=500, detail="Media write verification failed")
    os.replace(part, path)
    return {"sha256": expected, "bytes": len(data), "mime": mime}


def _refresh_receipt(kind: str, path: Path | None, receipts: dict[str, dict]) -> Path | None:
    """Seal the bytes that are actually stored after photo normalisation."""
    resolved = _resolve_media_path(path)
    if resolved and resolved.exists():
        receipts[kind] = {
            "sha256": _sha256_file(resolved),
            "bytes": resolved.stat().st_size,
            "mime": mimetypes.guess_type(resolved.name)[0] or "application/octet-stream",
        }
    else:
        receipts.pop(kind, None)
    return resolved


def _resolve_media_path(path: Path | None) -> Path | None:
    """Return the file that survived photo normalisation (JPEG may replace a PNG)."""
    if path is None:
        return None
    if path.exists():
        return path
    alternate = path.with_suffix(".jpg")
    return alternate if alternate.exists() else path


def _media_url_for(record: Inspection, answers: dict, kind: str) -> str | None:
    if kind == "audio":
        return record.audio_url
    if kind == "dashboard":
        return record.dashboard_photo_url
    if kind == "dashboard_running":
        return answers.get("dashboard_running_url")
    if kind == "vin":
        return (answers.get("vin_unavailable") or {}).get("photo_url")
    return None


def _check_media(kind: str, url: str | None, receipt: dict | None, retained: bool = True) -> dict:
    if not retained:
        return {
            "kind": kind,
            "ok": None,
            "retained": False,
            "expected": (receipt or {}).get("sha256"),
            "actual": None,
        }
    path = _media_path(url)
    if not path or not path.exists():
        return {
            "kind": kind,
            "ok": False,
            "expected": (receipt or {}).get("sha256"),
            "actual": None,
            "reason": "missing",
        }
    actual = _sha256_file(path)
    return {
        "kind": kind,
        "ok": bool(receipt) and actual == receipt.get("sha256"),
        "expected": (receipt or {}).get("sha256"),
        "actual": actual,
        "bytes": path.stat().st_size,
    }


def _verify_record(record: Inspection) -> dict:
    stored = dict(record.answers or {})
    integrity = stored.pop("integrity", None)
    checked_at = datetime.now(timezone.utc).isoformat()
    if not integrity:
        return {
            "available": False,
            "ok": False,
            "note": "No integrity receipt for this inspection (created before app-integrity-v1).",
            "checked_at": checked_at,
        }

    expected_report = integrity.get("report_sha256")
    actual_report = _canonical_sha(stored)
    retained = bool(stored.get("media_retained", True))
    media_receipts = stored.get("media_receipts") or {}
    media: list[dict] = []
    for kind, receipt in media_receipts.items():
        if kind.startswith("item:"):
            continue  # checked from item_evidence below, with the item id attached
        media.append(_check_media(kind, _media_url_for(record, stored, kind), receipt, retained))

    for entry in stored.get("item_evidence") or []:
        key = entry.get("receipt_key") or ""
        media.append(
            _check_media(
                f"item:{entry.get('item_id', 'unknown')}",
                entry.get("url"),
                media_receipts.get(key),
                retained,
            )
        )

    report_ok = actual_report == expected_report
    # Discarded media cannot be re-hashed; its receipt is only a record of what was graded.
    media_ok = all(item["ok"] for item in media if item.get("retained", True))
    return {
        "available": True,
        "ok": bool(report_ok and media_ok),
        "report": {"ok": report_ok, "expected": expected_report, "actual": actual_report},
        "media_retained": retained,
        "media": media,
        "version": integrity.get("version", INTEGRITY_VERSION),
        "sealed_at": integrity.get("sealed_at"),
        "checked_at": checked_at,
    }


def _discard_media(record: Inspection) -> None:
    """Delete every media file for this inspection. Runs after the verdict is saved.

    The sealed report keeps the media hashes, so the buyer can still see what was graded.
    """
    answers = record.answers or {}
    urls = [
        record.audio_url,
        record.dashboard_photo_url,
        answers.get("dashboard_running_url"),
        (answers.get("vin_unavailable") or {}).get("photo_url"),
        *[entry.get("url") for entry in answers.get("item_evidence") or []],
    ]
    for url in urls:
        path = _media_path(url)
        if path:
            path.unlink(missing_ok=True)


def _require_vin(vin: str | None, reason: str | None, photo_url: str | None) -> str | None:
    """VIN is compulsory: either a valid VIN, or a reason plus a plate photo."""
    if vin:
        normalised = vin_service.normalise(vin)
        valid, warnings = vin_service.validate_vin(normalised)
        if not valid:
            raise HTTPException(status_code=422, detail=warnings[0])
        return normalised
    if not (reason and len(reason.strip()) >= 5 and photo_url):
        raise HTTPException(
            status_code=422,
            detail=(
                "A VIN is required. If it cannot be read, record the reason and attach a photo "
                "of the VIN plate or engine number."
            ),
        )
    return None


@app.get("/api/vehicles", response_model=list[VehicleOut])
async def list_vehicles(
    response: Response,
    q: str | None = Query(default=None),
    session: AsyncSession = Depends(get_session),
) -> list[VehicleOut]:
    response.headers["Cache-Control"] = "public, max-age=300, stale-while-revalidate=86400"
    rows = list(
        (
            await session.scalars(
                select(Vehicle).where(Vehicle.ngn_price_local_median > 0).order_by(Vehicle.make, Vehicle.model)
            )
        ).all()
    )
    if q:
        needle = q.lower()
        rows = [row for row in rows if needle in f"{row.make} {row.model}".lower()]
    return [_to_vehicle_out(row) for row in rows]


class PaymentInitRequest(BaseModel):
    package: str
    inspection_id: str | None = None


class DeleteAccountRequest(BaseModel):
    confirm: str = ""


@app.get("/api/payments/packages")
async def payment_packages() -> dict:
    return {"currency": "NGN", "packages": payment_service.package_list()}


@app.post("/api/payments/initialize")
async def payment_initialize(
    payload: PaymentInitRequest,
    user: AuthUser = Depends(current_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    if not _allow_ai(user.uid, "payment_initialize", 10):
        raise HTTPException(status_code=429, detail="Too many checkout attempts. Try again in a little while.")
    if payload.inspection_id:
        record = await session.get(Inspection, payload.inspection_id)
        if not record or record.firebase_uid != user.uid:
            raise HTTPException(status_code=404, detail="Inspection not found")
        if await payment_service.has_entitlement(session, user.uid, payload.inspection_id):
            raise HTTPException(status_code=409, detail="This verdict is already unlocked.")
    await _load_me(session, user)
    account = await session.get(User, user.uid)
    if account is None:
        raise HTTPException(status_code=500, detail="Could not load the account")
    try:
        return await payment_service.initialize(session, account, payload.package, payload.inspection_id)
    except payment_service.PaymentError as exc:
        raise HTTPException(status_code=503 if "not configured" in str(exc) else 400, detail=str(exc)) from exc


@app.get("/api/payments/verify/{reference}")
async def payment_verify(
    reference: str,
    user: AuthUser = Depends(current_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    if not _allow_ai(user.uid, "payment_verify", 30):
        raise HTTPException(status_code=429, detail="Too many payment checks. Try again in a little while.")
    try:
        return await payment_service.verify(session, reference, user.uid)
    except payment_service.PaymentError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/payments/webhook")
async def payment_webhook(request: Request, session: AsyncSession = Depends(get_session)) -> dict:
    raw = await request.body()
    signature = request.headers.get("x-paystack-signature")
    if not payment_service.valid_signature(raw, signature, settings.paystack_secret_key):
        raise HTTPException(status_code=401, detail="Invalid webhook signature")
    try:
        payload = json.loads(raw)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail="Invalid JSON") from exc
    await payment_service.handle_webhook(session, payload)
    return {"received": True}


@app.post("/api/payments/mock/{reference}")
async def payment_mock(
    reference: str,
    user: AuthUser = Depends(current_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    if settings.environment == "production" or not settings.payments_mock:
        raise HTTPException(status_code=404, detail="Not available")
    try:
        return await payment_service.verify(session, reference, user.uid)
    except payment_service.PaymentError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.get("/api/payments/me")
async def payment_me(
    user: AuthUser = Depends(current_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    return {"credits": await payment_service.credit_balance(session, user.uid)}


@app.post("/api/inspections/{inspection_id}/unlock")
async def unlock_inspection(
    inspection_id: str,
    user: AuthUser = Depends(current_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    record = await session.get(Inspection, inspection_id)
    if not record or record.firebase_uid != user.uid:
        raise HTTPException(status_code=404, detail="Inspection not found")
    paid = await payment_service.spend_credit(session, user.uid, inspection_id)
    if not paid:
        raise HTTPException(status_code=402, detail="No verdict credits. Buy a pack first.")
    return {"paid": True, "credits": await payment_service.credit_balance(session, user.uid)}


def _is_owner(user: AuthUser) -> bool:
    """Owner access bypasses the verdict paywall; it is server-side only."""
    settings = get_settings()
    if user.uid in settings.owner_uids:
        return True
    email = (user.email or "").strip().lower()
    return bool(user.email_verified and email and email in settings.owner_emails)


def _is_admin(user: AuthUser) -> bool:
    """An admin is an allowlisted UID, or a verified email on the admin list."""
    settings = get_settings()
    if user.uid in settings.admin_uids:
        return True
    email = (user.email or "").strip().lower()
    return bool(user.email_verified and email and email in settings.admin_emails)


def require_admin(user: AuthUser = Depends(current_user)) -> AuthUser:
    if not _is_admin(user):
        raise HTTPException(status_code=403, detail="Admin access only")
    return user


@app.get("/api/admin/me")
async def admin_me(user: AuthUser = Depends(current_user)) -> dict:
    if not _is_admin(user):
        raise HTTPException(status_code=403, detail="Admin access only")
    return {"admin": True, "uid": user.uid, "email": user.email}


@app.get("/api/admin/summary")
async def admin_summary(
    admin: AuthUser = Depends(require_admin),
    session: AsyncSession = Depends(get_session),
) -> dict:
    return await admin_service.summary(session)


@app.get("/api/admin/users")
async def admin_users(
    search: str = Query(default="", max_length=200),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    admin: AuthUser = Depends(require_admin),
    session: AsyncSession = Depends(get_session),
) -> dict:
    return await admin_service.users(session, search=search, limit=limit, offset=offset)


@app.get("/api/admin/users/{uid}")
async def admin_user_detail(
    uid: str,
    admin: AuthUser = Depends(require_admin),
    session: AsyncSession = Depends(get_session),
) -> dict:
    detail = await admin_service.user_detail(session, uid)
    if detail is None:
        raise HTTPException(status_code=404, detail="User not found")
    await admin_service.log(
        session,
        admin_uid=admin.uid,
        admin_email=admin.email,
        action="view_user",
        target_uid=uid,
    )
    return detail


@app.get("/api/admin/payments")
async def admin_payments(
    limit: int = Query(default=100, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    admin: AuthUser = Depends(require_admin),
    session: AsyncSession = Depends(get_session),
) -> dict:
    return await admin_service.payments(session, limit=limit, offset=offset)


@app.get("/api/admin/inspections")
async def admin_inspections(
    limit: int = Query(default=100, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    admin: AuthUser = Depends(require_admin),
    session: AsyncSession = Depends(get_session),
) -> dict:
    return await admin_service.inspections(session, limit=limit, offset=offset)


@app.get("/api/admin/community")
async def admin_community(
    limit: int = Query(default=100, ge=1, le=200),
    admin: AuthUser = Depends(require_admin),
    session: AsyncSession = Depends(get_session),
) -> dict:
    return await admin_service.community_overview(session, limit=limit)


@app.get("/api/admin/audit")
async def admin_audit(
    limit: int = Query(default=100, ge=1, le=200),
    admin: AuthUser = Depends(require_admin),
    session: AsyncSession = Depends(get_session),
) -> dict:
    return await admin_service.audit(session, limit=limit)


@app.get("/api/admin/stats")
async def admin_stats(
    user: AuthUser = Depends(current_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    if not _is_admin(user):
        raise HTTPException(status_code=403, detail="Admin access only")
    return await payment_service.admin_stats(session)


@app.get("/api/vin/{vin}", response_model=VinOut)
async def decode_vin_endpoint(
    vin: str,
    user: AuthUser = Depends(current_user),
    session: AsyncSession = Depends(get_session),
) -> VinOut:
    try:
        result = await vin_service.lookup(session, vin)
    except RuntimeError as exc:
        raise HTTPException(status_code=502, detail=VIN_SERVICE_DOWN) from exc
    return VinOut(**result.as_dict())


VIN_SERVICE_DOWN = "The US VIN database (NHTSA) is not answering right now. Try again in a minute."

PREVIEW_LIMIT = 30
PREVIEW_WINDOW_SECONDS = 3600.0
_preview_hits: dict[str, list[float]] = {}


def _preview_allow(key: str) -> bool:
    now = time.monotonic()
    hits = [stamp for stamp in _preview_hits.get(key, []) if now - stamp < PREVIEW_WINDOW_SECONDS]
    if len(hits) >= PREVIEW_LIMIT:
        _preview_hits[key] = hits
        return False
    hits.append(now)
    _preview_hits[key] = hits
    return True


@app.get("/api/preview/{vin}")
async def preview_vin(
    vin: str,
    request: Request,
    response: Response,
    session: AsyncSession = Depends(get_session),
) -> dict:
    """Public VIN preview for the marketing page.

    Returns the free facts: decode, index match, price benchmark and NHTSA counts.
    It never returns a grade, repair estimate or offer, and the result cannot be
    downloaded. Media, checklist answers and history are not stored with it.
    """
    client = request.client.host if request.client else "unknown"
    forwarded = request.headers.get("x-forwarded-for", "")
    if forwarded:
        # Render sits behind Cloudflare; the last hop is the one we did not receive from
        # the caller, so the first value is spoofable.
        client = forwarded.split(",")[-1].strip() or client
    client = request.headers.get("cf-connecting-ip") or client
    if not _preview_allow(client):
        raise HTTPException(status_code=429, detail="Too many previews. Try again in a little while.")
    response.headers["Cache-Control"] = "no-store"

    offline = False
    try:
        result = await vin_service.lookup(session, vin)
    except RuntimeError:
        # NHTSA down or too slow: still show what the VIN itself encodes.
        offline = True
        normalised = vin_service.normalise(vin)
        valid, warnings = vin_service.validate_vin(normalised)
        result = vin_service.VinResult(
            vin=normalised,
            valid=valid,
            warnings=[*warnings, VIN_SERVICE_DOWN] if valid else warnings,
            decoded={"year": vin_service.model_year_from_vin(normalised)} if valid else {},
        )

    maker = wmi_service.lookup(result.vin) if result.valid else None
    decoded = result.decoded or {}
    make = (decoded.get("make") or "").strip()
    model = (decoded.get("model") or "").strip()
    year = decoded.get("year")
    vehicle = None
    adhoc = False
    if result.valid and make and model and year:
        vehicle = await vin_service.find_catalogue_vehicle(session, make, decoded, int(year))
        if vehicle is None:
            # Transient only. The public preview must not write catalogue rows.
            adhoc = True
            vehicle = Vehicle(
                make=make.title(),
                model=model,
                year_start=int(year),
                year_end=int(year),
                brand_tier=vin_service.brand_tier_for(make),
                optimal_specs={"adhoc": True, "decoded": decoded},
                known_weak_points={},
                ngn_price_local_median=0,
                ngn_price_tokunbo_median=0,
                price_source=PriceSource.estimate,
            )
        else:
            adhoc = bool((vehicle.optimal_specs or {}).get("adhoc"))

    async def _history() -> dict | None:
        if vehicle is None:
            return None
        try:
            return await history_service.lookup(session, vehicle, int(year))
        except Exception:  # noqa: BLE001 - a slow history source must not break the preview
            return {"available": False, "note": history_service.UNAVAILABLE_NOTE}

    async def _safety() -> dict | None:
        if vehicle is None or not (make and model and year):
            return None
        return await safety_service.lookup(make, model, int(year))

    history, safety = await asyncio.gather(_history(), _safety())
    community = None
    if result.valid:
        try:
            summary = await community_service.prior_inspections(session, result.vin, public=True)
            community = summary if summary.get("count") else None
        except Exception:  # noqa: BLE001 - the community line is optional; never break the preview
            logger.exception("community preview failed")

    prices = None
    if vehicle is not None and not adhoc and vehicle.ngn_price_local_median:
        prices = {
            "year": int(year),
            "nigerian_used": market_median(vehicle, ConditionType.nigerian_used, int(year)),
            "tokunbo": market_median(vehicle, ConditionType.tokunbo, int(year)),
            "source": vehicle.price_source.value,
        }

    warnings = list(result.warnings)
    label = " ".join(str(part) for part in (year, make, model) if part)
    if result.valid and not model:
        # vPIC gave no model (European/Japanese-market car) or was down: say what the
        # VIN itself encodes, labelled as such, and never pretend it is a full decode.
        brand = make or (maker or {}).get("make")
        country = (maker or {}).get("country")
        if brand:
            where = f", built in {country}" if country else ""
            warnings.append(f"The VIN identifies a {brand}{where}. The model could not be identified.")
        label = " ".join(str(part) for part in (year, brand) if part)

    return {
        "preview": True,
        "downloadable": False,
        "vin": result.vin,
        "valid": result.valid,
        "warnings": warnings,
        "decoded": decoded,
        "maker": maker,
        "offline_decode": offline,
        "label": label,
        "in_index": bool(prices),
        "adhoc": adhoc,
        "prices": prices,
        "history": {
            "available": history.get("available", True),
            "year": history.get("year"),
            "recall_count": history.get("recall_count", 0),
            "complaint_count": history.get("complaint_count", 0),
            "recalls": [
                {"component": row.get("component"), "summary": row.get("summary")}
                for row in (history.get("recalls") or [])[:3]
            ],
            "source": history.get("source"),
            "note": history.get("note"),
        }
        if history
        else None,
        "safety": safety,
        "community": community,
        "links": {
            "nicb": "https://www.nicb.org/vincheck",
            "nhtsa": "https://www.nhtsa.gov/recalls",
        },
        "locked": ["Mechanical grade", "Repair estimate", "Fair offer", "Negotiation script"],
        "note": "Preview only. Start the inspection to see the grade, the repairs and the offer.",
    }


@app.post("/api/vin/resolve", response_model=VinResolveOut)
async def resolve_vin_endpoint(
    payload: VinResolveRequest,
    user: AuthUser = Depends(current_user),
    session: AsyncSession = Depends(get_session),
) -> VinResolveOut:
    try:
        vehicle, adhoc, result = await vin_service.resolve_vehicle(session, payload.vin)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=502, detail=VIN_SERVICE_DOWN) from exc
    return VinResolveOut(
        vehicle=_to_vehicle_out(vehicle),
        adhoc=adhoc,
        warnings=result.warnings,
        decoded=result.decoded,
    )


async def _consent_granted(session: AsyncSession, uid: str, scope: str) -> bool:
    event = await session.scalar(
        select(ConsentEvent)
        .where(ConsentEvent.firebase_uid == uid, ConsentEvent.scope == scope)
        .order_by(ConsentEvent.created_at.desc(), ConsentEvent.id.desc())
        .limit(1)
    )
    return bool(event and event.granted)


@app.get("/api/vin/{vin}/community")
async def vin_community_history(
    vin: str,
    user: AuthUser = Depends(current_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    return await community_service.prior_inspections(session, vin, viewer_uid=user.uid)


@app.get("/api/me/community")
async def my_community(
    user: AuthUser = Depends(current_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    """How many buyers this user's shared inspections helped, and the credits that earned."""
    return await community_service.summary_for(session, user.uid)


@app.get("/api/evidence/bundles")
async def evidence_bundles(user: AuthUser = Depends(current_user)) -> dict:
    return {"bundles": evidence_service.BUNDLES}


@app.post("/api/evidence/analyze")
async def analyze_evidence(
    bundle: str = Form(...),
    files: list[UploadFile] = File(...),
    user: AuthUser = Depends(current_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    definition = evidence_service.BUNDLES.get(bundle)
    if definition is None:
        raise HTTPException(status_code=422, detail="Unknown evidence bundle")
    if not files:
        raise HTTPException(status_code=422, detail="Attach at least one capture")
    expected_files = 1 if definition["kind"] == "audio" else int(definition.get("photos") or 1)
    if len(files) > expected_files:
        raise HTTPException(status_code=422, detail=f"Attach no more than {expected_files} capture(s) for this check.")
    if definition["kind"] == "audio" and len(files) != 1:
        raise HTTPException(status_code=422, detail="Attach one engine audio recording for this check.")
    if not await _consent_granted(session, user.uid, "processing"):
        raise HTTPException(
            status_code=403,
            detail="Media analysis is off for this account. Turn it on in Settings first.",
        )

    if definition["kind"] == "audio" and not _allow_ai(user.uid, "analyze", 60):
        raise HTTPException(status_code=429, detail="Too many media checks. Try again later.")
    if definition["kind"] != "audio" and not _allow_ai(user.uid, "analyze", 40):
        raise HTTPException(status_code=429, detail="Too many media checks. Try again later.")

    run_id = uuid.uuid4().hex
    paths: list[Path] = []
    try:
        for index, upload in enumerate(files):
            data = await upload.read()
            if len(data) > MAX_UPLOAD_BYTES:
                raise HTTPException(status_code=413, detail="That file is too large. Use a smaller capture.")
            suffix = _safe_suffix(
                upload,
                AUDIO_SUFFIXES if definition["kind"] == "audio" else IMAGE_SUFFIXES,
                ".m4a" if definition["kind"] == "audio" else ".jpg",
            )
            path = settings.upload_dir / f"analysis-{run_id}-{index}{suffix}"
            path.write_bytes(data)
            paths.append(path)
            if definition["kind"] != "audio":
                try:
                    paths[-1] = prepare_photo(path)
                except Exception as exc:  # no raw, unvalidated image leaves the device
                    raise HTTPException(status_code=422, detail="That image could not be safely processed.") from exc

        if definition["kind"] == "audio":
            suggestions = await asyncio.to_thread(evidence_service.analyze_audio_bundle, paths[0])
        else:
            suggestions = await evidence_service.analyze_photo_bundle(bundle, paths)
    finally:
        for path in paths:
            path.unlink(missing_ok=True)

    return {"bundle": bundle, "suggestions": [row.as_dict() for row in suggestions]}


@app.get("/api/history/{vehicle_id}")
async def vehicle_history(
    vehicle_id: str,
    year: int | None = Query(default=None, ge=1980, le=2100),
    user: AuthUser = Depends(current_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    vehicle = await load_vehicle(session, vehicle_id)
    if not vehicle:
        raise HTTPException(status_code=404, detail="Vehicle not found")
    return await history_service.lookup(session, vehicle, year)


@app.get("/api/vehicles/{vehicle_id}", response_model=VehicleOut)
async def get_vehicle(vehicle_id: str, session: AsyncSession = Depends(get_session)) -> VehicleOut:
    vehicle = await load_vehicle(session, vehicle_id)
    if not vehicle:
        raise HTTPException(status_code=404, detail="Vehicle not found")
    return _to_vehicle_out(vehicle)


@app.get("/api/vehicles/{vehicle_id}/checklist", response_model=ChecklistOut)
async def checklist(
    vehicle_id: str,
    persona: Persona = Query(default=Persona.beginner),
    session: AsyncSession = Depends(get_session),
) -> ChecklistOut:
    vehicle = await load_vehicle(session, vehicle_id)
    if not vehicle:
        raise HTTPException(status_code=404, detail="Vehicle not found")
    templates = await load_templates(session, vehicle)
    multiplier = tier_multiplier(vehicle)
    return ChecklistOut(
        persona=persona,
        vehicle_id=vehicle.id,
        items=[
            ChecklistItemOut(
                id=template.id,
                item_key=template.item_key,
                category=template.category,
                prompt=prompt_for(persona, template),
                weight=template.weight,
                is_dealbreaker=template.is_dealbreaker,
                repair_cost_ngn=repair_cost_for(vehicle, template),
                repair_cost_base_ngn=template.base_repair_cost_ngn,
                tier_multiplier=multiplier,
            )
            for template in templates
        ],
    )


def _ai_out(assessment, audio=None) -> AIOut:
    bands = {"none": 0.0, "minor": 5.0, "moderate": 10.0, "severe": 20.0}
    return AIOut(
        audio_severity=assessment.audio_severity,
        dashboard_severity=assessment.dashboard_severity,
        ai_audio_penalty=bands[assessment.audio_severity],
        ai_dashboard_penalty=bands[assessment.dashboard_severity],
        critical_fault=assessment.critical_fault,
        notes=assessment.notes,
        audio_metrics=audio.as_metrics() if audio else None,
    )


async def _ensure_db_capacity(session: AsyncSession) -> None:
    """Refuse new inspections once the database reaches the configured cap (Neon storage)."""
    if not settings.database_url.startswith("postgresql"):
        return
    size = await session.scalar(text("select pg_database_size(current_database())"))
    if size and size >= settings.db_cap_gb * 1024**3:
        raise HTTPException(
            status_code=507,
            detail="CheckMoto is at its storage limit right now. Try again later.",
        )


@app.post("/api/grade", response_model=GradeResponse)
async def grade_inspection(
    payload: GradeRequest,
    user: AuthUser = Depends(current_user),
    session: AsyncSession = Depends(get_session),
) -> GradeResponse:
    if any((payload.audio_url, payload.dashboard_photo_url, payload.dashboard_running_url, payload.vin_photo_url)):
        raise HTTPException(status_code=422, detail="Media must be sent through the secure upload route.")
    if not _allow_ai(user.uid, "grade", 20):
        raise HTTPException(status_code=429, detail="Too many grades in an hour. Take a short break and try again.")
    await _ensure_db_capacity(session)
    vehicle = await load_vehicle(session, payload.vehicle_id)
    if not vehicle:
        raise HTTPException(status_code=404, detail="Vehicle not found")
    payload.vin = _require_vin(payload.vin, payload.vin_unavailable_reason, payload.vin_photo_url)
    skip_price = payload.skip_price or (
        vehicle.ngn_price_local_median == 0 and vehicle.ngn_price_tokunbo_median == 0
    )
    try:
        persona = payload.persona or Persona.beginner
        prepared = await grade(
            session=session,
            vehicle=vehicle,
            persona=persona,
            condition=payload.condition_type,
            model_year=payload.model_year,
            asking_price_ngn=payload.asking_price_ngn,
            answers=[answer.model_dump() for answer in payload.answers],
            skip_price=skip_price,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    vin_check = None
    if payload.vin:
        cached = await vin_service.cached(session, payload.vin)
        if cached:
            vin_check = vin_service.compare(cached, vehicle, payload.model_year or vehicle.year_end)

    record = await _persist(
        session,
        user,
        vehicle.id,
        payload,
        prepared,
        persona,
        vin_check=vin_check,
    )
    return await _grade_response(session, user, record, prepared, payload.asking_price_ngn, vin_check)


async def _persist(
    session: AsyncSession,
    user: AuthUser,
    vehicle_id: str,
    payload: GradeRequest,
    prepared,
    persona: Persona,
    vin_check: dict | None = None,
    media_receipts: dict[str, dict] | None = None,
    item_evidence: list[dict] | None = None,
) -> Inspection:
    await _ensure_user(session, user, persona)
    year = resolve_model_year(await load_vehicle(session, vehicle_id), payload.model_year)  # type: ignore[arg-type]
    answers: dict = {
        "engine": ENGINE_NAME,
        "engine_version": ENGINE_VERSION,
        "model_year": year,
        "persona": persona.value,
        "items": [answer.model_dump() for answer in payload.answers],
        "ai": prepared.ai.model_dump(),
        "consent": payload.consent,
        # Full report so the Verdicts page can redisplay exactly what was shown.
        "report": asdict(prepared.report),
        "vehicle_label": prepared.vehicle_label,
        "market_median_ngn": prepared.market_median_ngn,
        "ai_summary": prepared.ai_summary,
        "negotiation_script": prepared.negotiation_script,
        "vin_check": vin_check,
        "verification": prepared.verification,
        "dashboard_running_url": payload.dashboard_running_url,
        "media_receipts": media_receipts or {},
        # Policy: evidence is only needed for this verdict, so the files are deleted after save.
        "media_retained": False,
        "item_evidence": item_evidence or [],
        "vin_unavailable": (
            {"reason": payload.vin_unavailable_reason, "photo_url": payload.vin_photo_url}
            if not payload.vin
            else None
        ),
    }
    if payload.odometer_value is not None:
        # Stored before the integrity seal, so the reading is part of the sealed report.
        answers["odometer"] = {
            "value": payload.odometer_value,
            "unit": payload.odometer_unit,
            "km": odometer_km(payload.odometer_value, payload.odometer_unit),
        }
    answers["integrity"] = {
        "version": INTEGRITY_VERSION,
        "report_sha256": _canonical_sha(answers),
        "sealed_at": datetime.now(timezone.utc).isoformat(),
    }
    record = Inspection(
        firebase_uid=user.uid,
        vehicle_id=vehicle_id,
        vin=payload.vin,
        condition_type=payload.condition_type,
        asking_price_ngn=payload.asking_price_ngn,
        answers=answers,
        audio_url=payload.audio_url,
        dashboard_photo_url=payload.dashboard_photo_url,
        mechanical_score=prepared.report.mechanical_score,
        price_modifier=prepared.report.price_modifier,
        composite_score=prepared.report.composite_score,
        final_grade=prepared.report.grade,
        total_repair_cost_ngn=prepared.report.total_repair_cost_ngn,
        fair_offer_price_ngn=prepared.report.fair_offer_price_ngn,
        ai_summary=prepared.ai_summary,
        negotiation_script=prepared.negotiation_script,
    )
    session.add(record)
    await session.commit()
    # Grant before the response is built, so it already reports paid=True.
    await _maybe_grant_free_verdict(session, user.uid, record.id)
    try:
        await community_service.record_help(session, user.uid, record)
    except Exception:  # noqa: BLE001 - a reward failure must never lose a saved verdict
        await session.rollback()
        logger.exception("community help was not recorded")
    await session.refresh(record)
    _discard_media(record)
    return record


# ---- Launch promo: first verdict free --------------------------------------

_PROMO_LOCK_KEY = 74_201_226  # pg advisory lock id; serialises the cap check


def _as_utc(value: datetime) -> datetime:
    # SQLite returns naive datetimes; they were written as UTC.
    return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value.astimezone(timezone.utc)


def _promo_start() -> datetime | None:
    raw = get_settings().promo_start
    if not raw:
        return None
    try:
        return _as_utc(datetime.fromisoformat(raw.replace("Z", "+00:00")))
    except ValueError:
        return None


async def _promo_granted(session: AsyncSession) -> int:
    return int(await session.scalar(select(func.count()).select_from(PromoGrant)) or 0)


async def _maybe_grant_free_verdict(session: AsyncSession, uid: str, inspection_id: str) -> bool:
    """Grant one free, complete verdict to a new account. Idempotent and capped."""
    start = _promo_start()
    if start is None:
        return False
    if get_settings().database_url.startswith("postgresql"):
        # Held until commit, so two concurrent saves cannot both take grant 100.
        await session.execute(text("SELECT pg_advisory_xact_lock(:key)"), {"key": _PROMO_LOCK_KEY})
    eligible = True
    if await session.get(PromoGrant, uid) is not None:
        eligible = False  # one per account, ever
    else:
        user = await session.get(User, uid)
        if user is None or user.created_at is None or _as_utc(user.created_at) < start:
            eligible = False
        elif await session.get(ReportEntitlement, inspection_id) is not None:
            eligible = False  # already paid; do not spend the grant
        elif await _promo_granted(session) >= get_settings().promo_cap:
            eligible = False
    if not eligible:
        await session.commit()  # nothing pending; releases the lock without expiring objects
        return False
    session.add(PromoGrant(firebase_uid=uid, inspection_id=inspection_id, source="launch_free"))
    session.add(ReportEntitlement(inspection_id=inspection_id, firebase_uid=uid, payment_id=None))
    try:
        await session.commit()
    except IntegrityError:
        await session.rollback()
        return False
    return True


async def _is_launch_offer(session: AsyncSession, uid: str, inspection_id: str) -> bool:
    grant = await session.scalar(select(PromoGrant).where(PromoGrant.inspection_id == inspection_id))
    return bool(grant and grant.firebase_uid == uid)


# ---- Verdict paywall: the server decides what an unpaid verdict shows ------

LOCKED_FIELDS = ["fair_offer", "findings", "script", "download"]
LOCKED_PRICE_LABEL = "Unlock to see the fair offer"
PRICE_UNAVAILABLE = "Price unavailable"


def _locked_summary(report: dict) -> str:
    """Summary for an unpaid verdict. Uses only free fields; never the offer or the gap."""
    repairs = f"₦{int(report.get('total_repair_cost_ngn') or 0):,.0f}"
    # No benchmark means there is no offer to promise, so do not advertise one.
    has_benchmark = report.get("price_label") != PRICE_UNAVAILABLE
    dealbreakers = report.get("dealbreakers_triggered") or []
    if dealbreakers:
        fault = str(dealbreakers[0]).rstrip(". ")
        offer_part = "the fair offer, " if has_benchmark else ""
        return (
            f"A critical problem was found: {fault}. Repair exposure is about {repairs}. "
            f"Unlock the verdict for {offer_part}the repair breakdown and the words to use with the seller."
        )
    offer_part = "the fair offer, " if has_benchmark else ""
    return (
        f"It scored {report.get('composite_score')}/100 ({report.get('grade')}: {report.get('headline')}). "
        f"Repair exposure is about {repairs}. Unlock the verdict to see {offer_part}"
        "the repair breakdown and the words to use with the seller."
    )


def _apply_paywall(payload: dict, paid: bool) -> dict:
    """Redact the locked fields of a verdict response unless the inspection is entitled.

    `payload` holds the response fields: report, ai_summary, negotiation_script,
    market_median_ngn and, for saved verdicts, findings. Used by every verdict response.
    """
    payload["paid"] = paid
    if paid:
        payload["locked_fields"] = []
        return payload
    report = dict(payload["report"])
    no_benchmark = report.get("price_label") == PRICE_UNAVAILABLE
    report["fair_offer_price_ngn"] = 0
    report["price_variance_pct"] = 0.0
    # Without a benchmark there is no offer to unlock; keep that label truthful.
    report["price_label"] = PRICE_UNAVAILABLE if no_benchmark else LOCKED_PRICE_LABEL
    payload["report"] = report
    # The generated summary quotes the offer, and offer = f(median, repairs), so both go.
    payload["ai_summary"] = _locked_summary(report)
    payload["negotiation_script"] = ""
    payload["market_median_ngn"] = None
    if "findings" in payload:
        payload["findings"] = []
    payload["locked_fields"] = list(LOCKED_FIELDS)
    return payload


async def _entitled_ids(session: AsyncSession, uid: str, inspection_ids: list[str]) -> set[str]:
    if not inspection_ids:
        return set()
    rows = await session.scalars(
        select(ReportEntitlement.inspection_id).where(
            ReportEntitlement.firebase_uid == uid,
            ReportEntitlement.inspection_id.in_(inspection_ids),
        )
    )
    return set(rows.all())


async def _grade_response(
    session: AsyncSession,
    user: AuthUser,
    record: Inspection,
    prepared,
    asking_price_ngn: int,
    vin_check: dict | None,
) -> GradeResponse:
    paid = await payment_service.has_entitlement(session, user.uid, record.id) or _is_owner(user)
    payload = _apply_paywall(
        {
            "report": asdict(prepared.report),
            "ai_summary": prepared.ai_summary,
            "negotiation_script": prepared.negotiation_script,
            "market_median_ngn": prepared.market_median_ngn,
        },
        paid,
    )
    return GradeResponse(
        report=payload["report"],  # type: ignore[arg-type]
        ai=_ai_out(prepared.ai, prepared.audio),
        ai_summary=payload["ai_summary"],
        negotiation_script=payload["negotiation_script"],
        inspection_id=record.id,
        market_median_ngn=payload["market_median_ngn"] or 0,
        asking_price_ngn=asking_price_ngn,
        vehicle_label=prepared.vehicle_label,
        vin_check=vin_check,
        verification=prepared.verification,
        integrity=record.answers.get("integrity"),
        paid=paid,
        launch_offer=await _is_launch_offer(session, user.uid, record.id),
        locked_fields=payload["locked_fields"],
        mileage_flag=await community_service.mileage_flag_for(session, record),
    )


@app.get("/api/promo")
async def promo_status(response: Response, session: AsyncSession = Depends(get_session)) -> dict:
    """Public, no PII. The web client uses only `active`; it never displays a count."""
    response.headers["Cache-Control"] = "public, max-age=60"
    cap = get_settings().promo_cap
    granted = await _promo_granted(session)
    return {
        "active": _promo_start() is not None and granted < cap,
        "cap": cap,
        "granted": granted,
        "remaining": max(cap - granted, 0),
    }


async def _ensure_user(session: AsyncSession, user: AuthUser, persona: Persona) -> None:
    existing = await session.get(User, user.uid)
    if existing is None:
        session.add(User(firebase_uid=user.uid, email=user.email, persona=persona))
    elif persona != existing.persona:
        existing.persona = persona


@app.post("/api/grade/upload", response_model=GradeResponse)
async def grade_with_uploads(
    request: Request,
    vehicle_id: str = Form(...),
    condition_type: ConditionType = Form(...),
    asking_price_ngn: int = Form(...),
    persona: Persona = Form(default=Persona.beginner),
    model_year: int | None = Form(default=None),
    vin: str | None = Form(default=None),
    vin_reason: str | None = Form(default=None),
    odometer_value: int | None = Form(default=None),
    odometer_unit: str = Form(default="km"),
    skip_price: bool = Form(default=False),
    consent: str | None = Form(default=None, description="JSON consent record"),
    answers: str = Form(..., description="JSON array of {item_id, status}"),
    audio: UploadFile | None = File(default=None),
    dashboard: UploadFile | None = File(default=None),
    dashboard_running: UploadFile | None = File(default=None),
    vin_photo: UploadFile | None = File(default=None),
    item_media: str | None = Form(default=None, description="JSON array aligned with item_files"),
    item_files: list[UploadFile] = File(default=[]),
    user: AuthUser = Depends(current_user),
    session: AsyncSession = Depends(get_session),
) -> GradeResponse:
    await _ensure_db_capacity(session)
    vehicle = await load_vehicle(session, vehicle_id)
    if not vehicle:
        raise HTTPException(status_code=404, detail="Vehicle not found")
    if (
        audio is not None
        or dashboard is not None
        or dashboard_running is not None
        or vin_photo is not None
        or item_files
    ) and not await _consent_granted(session, user.uid, "processing"):
        raise HTTPException(
            status_code=403,
            detail="Media analysis is off for this account. Turn it on in Settings first.",
        )
    try:
        parsed_answers = [ItemAnswer.model_validate(item) for item in json.loads(answers)]
    except (json.JSONDecodeError, ValueError) as exc:
        raise HTTPException(status_code=422, detail="answers must be a JSON array of {item_id, status}") from exc

    try:
        item_meta = json.loads(item_media) if item_media else []
    except json.JSONDecodeError as exc:
        raise HTTPException(status_code=422, detail="item_media must be a JSON array") from exc
    if not isinstance(item_meta, list) or len(item_meta) != len(item_files):
        raise HTTPException(
            status_code=422,
            detail="item_media must be a JSON array with one entry per item_files upload",
        )
    item_template_ids: set[str] = set()
    if item_files:
        item_template_ids = {template.id for template in await load_templates(session, vehicle)}

    run_id = uuid.uuid4().hex
    request.state.upload_runs = [*getattr(request.state, "upload_runs", []), run_id]
    # Validate VIN evidence before writing anything, so a rejected request leaves no orphan file.
    vin = _require_vin(vin, vin_reason, "/uploads/pending" if vin_photo is not None else None)
    odometer_unit = (odometer_unit or "km").lower()
    if odometer_unit not in {"km", "mi"}:
        raise HTTPException(status_code=422, detail="odometer_unit must be km or mi")
    if odometer_value is not None and not (
        0 <= (odometer_km(odometer_value, odometer_unit) or 0) <= MAX_ODOMETER_KM
    ):
        raise HTTPException(status_code=422, detail="Odometer reading is out of range.")

    audio_path = None
    dashboard_path = None
    dashboard_running_path = None
    vin_photo_path = None
    media_receipts: dict[str, dict] = {}
    if audio is not None:
        audio_path = settings.upload_dir / f"{run_id}_audio{_safe_suffix(audio, AUDIO_SUFFIXES, '.m4a')}"
        media_receipts["audio"] = _write_media(
            audio_path, await audio.read(), audio.content_type or "audio/mp4"
        )
    if dashboard is not None:
        dashboard_path = settings.upload_dir / f"{run_id}_dashboard{_safe_suffix(dashboard, IMAGE_SUFFIXES, '.jpg')}"
        media_receipts["dashboard"] = _write_media(
            dashboard_path, await dashboard.read(), dashboard.content_type or "image/jpeg"
        )
    if dashboard_running is not None:
        dashboard_running_path = settings.upload_dir / (
            f"{run_id}_dashboard_running{_safe_suffix(dashboard_running, IMAGE_SUFFIXES, '.jpg')}"
        )
        media_receipts["dashboard_running"] = _write_media(
            dashboard_running_path,
            await dashboard_running.read(),
            dashboard_running.content_type or "image/jpeg",
        )
    if vin_photo is not None:
        vin_photo_path = settings.upload_dir / f"{run_id}_vin{_safe_suffix(vin_photo, IMAGE_SUFFIXES, '.jpg')}"
        media_receipts["vin"] = _write_media(
            vin_photo_path, await vin_photo.read(), vin_photo.content_type or "image/jpeg"
        )

    # Validate and strip EXIF before a photo can be analysed or remain on disk. The
    # middleware removes these files if any later operation fails.
    for label, path in (("dashboard", dashboard_path), ("dashboard_running", dashboard_running_path), ("vin", vin_photo_path)):
        if path is None:
            continue
        try:
            normalised = prepare_photo(path)
        except Exception as exc:
            raise HTTPException(status_code=422, detail="That image could not be safely processed.") from exc
        if label == "dashboard":
            dashboard_path = normalised
        elif label == "dashboard_running":
            dashboard_running_path = normalised
        else:
            vin_photo_path = normalised

    item_evidence: list[dict] = []
    item_paths: list[Path] = []
    seen_item_ids: set[str] = set()
    for position, (upload, meta) in enumerate(zip(item_files, item_meta)):
        item_id = str(meta.get("item_id") or "")
        kind = str(meta.get("kind") or "")
        if item_id in seen_item_ids:
            raise HTTPException(status_code=422, detail="Attach only one evidence file per checklist item")
        seen_item_ids.add(item_id)
        if item_id not in item_template_ids:
            raise HTTPException(status_code=422, detail="item_media contains an unknown checklist item")
        if kind not in {"image", "audio"}:
            raise HTTPException(status_code=422, detail="item_media kind must be image or audio")
        suffix = _safe_suffix(
            upload,
            IMAGE_SUFFIXES if kind == "image" else AUDIO_SUFFIXES,
            ".jpg" if kind == "image" else ".m4a",
        )
        path = settings.upload_dir / f"{run_id}_item_{position}{suffix}"
        receipt_key = f"item:{position}"
        media_receipts[receipt_key] = _write_media(
            path,
            await upload.read(),
            upload.content_type or ("image/jpeg" if kind == "image" else "audio/mp4"),
        )
        item_paths.append(path)
        item_evidence.append(
            {
                "item_id": item_id,
                "kind": kind,
                "url": f"/uploads/{path.name}",
                "receipt_key": receipt_key,
            }
        )

    vin_photo_url = f"/uploads/{vin_photo_path.name}" if vin_photo_path else None
    skip_price = skip_price or (
        vehicle.ngn_price_local_median == 0 and vehicle.ngn_price_tokunbo_median == 0
    )

    try:
        prepared = await grade(
            session=session,
            vehicle=vehicle,
            persona=persona,
            condition=condition_type,
            model_year=model_year,
            asking_price_ngn=asking_price_ngn,
            answers=[answer.model_dump() for answer in parsed_answers],
            audio_path=audio_path,
            dashboard_path=dashboard_path,
            dashboard_running_path=dashboard_running_path,
            skip_price=skip_price,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    # Photo normalisation can rewrite or rename the file, so seal the stored bytes.
    audio_path = _refresh_receipt("audio", audio_path, media_receipts)
    dashboard_path = _refresh_receipt("dashboard", dashboard_path, media_receipts)
    dashboard_running_path = _refresh_receipt("dashboard_running", dashboard_running_path, media_receipts)
    vin_photo_path = _refresh_receipt("vin", vin_photo_path, media_receipts)

    for entry, item_path in zip(item_evidence, item_paths):
        if entry["kind"] == "image":
            try:
                item_path = prepare_photo(item_path)
            except Exception:  # noqa: BLE001 - keep the original if normalisation fails
                pass
        resolved_item_path = _refresh_receipt(entry["receipt_key"], item_path, media_receipts)
        entry["url"] = f"/uploads/{resolved_item_path.name}" if resolved_item_path else None

    try:
        parsed_consent = json.loads(consent) if consent else None
    except json.JSONDecodeError as exc:
        raise HTTPException(status_code=422, detail="consent must be a JSON object") from exc

    payload = GradeRequest(
        vehicle_id=vehicle_id,
        condition_type=condition_type,
        model_year=model_year,
        asking_price_ngn=asking_price_ngn,
        answers=parsed_answers,
        persona=persona,
        vin=vin,
        vin_unavailable_reason=vin_reason,
        vin_photo_url=vin_photo_url,
        skip_price=skip_price,
        odometer_value=odometer_value,
        odometer_unit=odometer_unit,  # type: ignore[arg-type]
        audio_url=f"/uploads/{audio_path.name}" if audio_path else None,
        dashboard_photo_url=f"/uploads/{dashboard_path.name}" if dashboard_path else None,
        dashboard_running_url=f"/uploads/{dashboard_running_path.name}" if dashboard_running_path else None,
        consent=parsed_consent,
    )
    vin_check = None
    if vin:
        cached = await vin_service.cached(session, vin)
        if cached:
            vin_check = vin_service.compare(cached, vehicle, model_year or vehicle.year_end)

    record = await _persist(
        session,
        user,
        vehicle.id,
        payload,
        prepared,
        persona,
        vin_check=vin_check,
        media_receipts=media_receipts,
        item_evidence=item_evidence,
    )
    return await _grade_response(session, user, record, prepared, asking_price_ngn, vin_check)


def _inspection_out(record: Inspection, vehicle: Vehicle | None = None, paid: bool = False) -> InspectionOut:
    data = record.answers or {}
    year = int(data.get("model_year", 0))
    report = data.get("report") or {}
    price_label = report.get("price_label")
    if not paid and price_label != PRICE_UNAVAILABLE:
        price_label = LOCKED_PRICE_LABEL
    return InspectionOut(
        id=record.id,
        vehicle_id=record.vehicle_id,
        make=vehicle.make if vehicle else None,
        model=vehicle.model if vehicle else None,
        model_year=year,
        condition_type=record.condition_type,
        asking_price_ngn=record.asking_price_ngn,
        final_grade=record.final_grade,
        composite_score=record.composite_score,
        mechanical_score=record.mechanical_score,
        total_repair_cost_ngn=record.total_repair_cost_ngn,
        fair_offer_price_ngn=record.fair_offer_price_ngn if paid else 0,
        headline=report.get("headline"),
        price_label=price_label,
        created_at=record.created_at.isoformat() if isinstance(record.created_at, datetime) else str(record.created_at),
        paid=paid,
    )


@app.get("/api/inspections", response_model=list[InspectionOut])
async def my_inspections(
    limit: int = Query(default=50, ge=1, le=200),
    q: str | None = Query(default=None, description="match make or model"),
    user: AuthUser = Depends(current_user),
    session: AsyncSession = Depends(get_session),
) -> list[InspectionOut]:
    stmt = (
        select(Inspection, Vehicle)
        .join(Vehicle, Inspection.vehicle_id == Vehicle.id)
        .where(Inspection.firebase_uid == user.uid)
        .order_by(Inspection.created_at.desc())
        .limit(limit)
    )
    rows = list((await session.execute(stmt)).all())
    if q:
        needle = q.strip().lower()
        rows = [
            (record, vehicle)
            for record, vehicle in rows
            if needle in f"{vehicle.make} {vehicle.model}".lower()
        ]
    entitled = await _entitled_ids(session, user.uid, [record.id for record, _ in rows])
    if _is_owner(user):
        entitled = {record.id for record, _ in rows}
    return [_inspection_out(record, vehicle, record.id in entitled) for record, vehicle in rows]


@app.get("/api/inspections/{inspection_id}", response_model=PersistedGrade)
async def get_inspection(
    inspection_id: str,
    user: AuthUser = Depends(current_user),
    session: AsyncSession = Depends(get_session),
) -> PersistedGrade:
    record = await session.get(Inspection, inspection_id)
    if not record or record.firebase_uid != user.uid:
        raise HTTPException(status_code=404, detail="Inspection not found")
    vehicle = await load_vehicle(session, record.vehicle_id)
    data = record.answers or {}
    report = data.get("report") or {
        "grade": record.final_grade,
        "headline": "",
        "composite_score": record.composite_score,
        "mechanical_score": record.mechanical_score,
        "price_modifier": record.price_modifier,
        "price_label": "",
        "total_repair_cost_ngn": record.total_repair_cost_ngn,
        "fair_offer_price_ngn": record.fair_offer_price_ngn,
        "price_variance_pct": 0.0,
        "dealbreakers_triggered": [],
    }
    # Rebuild the "what needs attention" list from the stored answers.
    findings: list[dict] = []
    if vehicle:
        templates = await load_templates(session, vehicle)
        by_id = {template.id: template for template in templates}
        persona = Persona(data.get("persona") or "beginner")
        for answer in data.get("items", []):
            if answer.get("status") not in {"fail", "minor_wear"}:
                continue
            template = by_id.get(answer.get("item_id"))
            if not template:
                continue
            findings.append(
                {
                    "prompt": prompt_for(persona, template),
                    "status": answer["status"],
                    "repair_cost_ngn": repair_cost_for(vehicle, template),
                }
            )

    paid = await payment_service.has_entitlement(session, user.uid, inspection_id) or _is_owner(user)
    payload = _apply_paywall(
        {
            "report": report,
            "ai_summary": data.get("ai_summary") or record.ai_summary or "",
            "negotiation_script": data.get("negotiation_script") or record.negotiation_script or "",
            "findings": findings,
            "market_median_ngn": data.get("market_median_ngn"),
        },
        paid,
    )
    return PersistedGrade(
        inspection=_inspection_out(record, vehicle, paid),
        report=payload["report"],  # type: ignore[arg-type]
        ai_summary=payload["ai_summary"],
        negotiation_script=payload["negotiation_script"],
        findings=payload["findings"],
        market_median_ngn=payload["market_median_ngn"],
        vin_check=data.get("vin_check"),
        verification=data.get("verification"),
        integrity=data.get("integrity"),
        item_evidence=data.get("item_evidence") or [],
        paid=paid,
        launch_offer=await _is_launch_offer(session, user.uid, inspection_id),
        locked_fields=payload["locked_fields"],
        credits=await payment_service.credit_balance(session, user.uid),
        mileage_flag=await community_service.mileage_flag_for(session, record),
    )


@app.get("/api/inspections/{inspection_id}/verify")
async def verify_inspection(
    inspection_id: str,
    user: AuthUser = Depends(current_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    record = await session.get(Inspection, inspection_id)
    if not record or record.firebase_uid != user.uid:
        raise HTTPException(status_code=404, detail="Inspection not found")
    return _verify_record(record)


@app.get("/api/inspections/{inspection_id}/evidence/{index}")
async def inspection_item_evidence(
    inspection_id: str,
    index: int,
    user: AuthUser = Depends(current_user),
    session: AsyncSession = Depends(get_session),
) -> FileResponse:
    record = await session.get(Inspection, inspection_id)
    if not record or record.firebase_uid != user.uid:
        raise HTTPException(status_code=404, detail="Inspection not found")
    evidence = (record.answers or {}).get("item_evidence") or []
    if index < 0 or index >= len(evidence):
        raise HTTPException(status_code=404, detail="No evidence at that index")
    url = evidence[index].get("url")
    path = _media_path(url)
    if not path:
        raise HTTPException(status_code=404, detail="No media for this evidence item")
    if not path.exists():
        raise HTTPException(status_code=404, detail="Media was deleted after the verdict. Only its sealed hash is kept.")
    return FileResponse(path)


@app.get("/api/inspections/{inspection_id}/media/{kind}")
async def inspection_media(
    inspection_id: str,
    kind: str,
    user: AuthUser = Depends(current_user),
    session: AsyncSession = Depends(get_session),
) -> FileResponse:
    if kind not in {"audio", "dashboard", "dashboard_running", "vin"}:
        raise HTTPException(status_code=404, detail="Unknown media kind")
    record = await session.get(Inspection, inspection_id)
    if not record or record.firebase_uid != user.uid:
        raise HTTPException(status_code=404, detail="Inspection not found")

    if kind == "vin":
        unavailable = (record.answers or {}).get("vin_unavailable") or {}
        url = unavailable.get("photo_url")
    elif kind == "dashboard_running":
        url = (record.answers or {}).get("dashboard_running_url")
    else:
        url = record.audio_url if kind == "audio" else record.dashboard_photo_url
    if not url or not url.startswith("/uploads/"):
        raise HTTPException(status_code=404, detail="No media for this inspection")
    path = _media_path(url)
    if not path:
        raise HTTPException(status_code=404, detail="No media for this inspection")
    if not path.exists():
        raise HTTPException(status_code=404, detail="Media was deleted after the verdict. Only its sealed hash is kept.")
    return FileResponse(path)


@app.delete("/api/inspections/{inspection_id}")
async def delete_inspection(
    inspection_id: str,
    user: AuthUser = Depends(current_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    record = await session.get(Inspection, inspection_id)
    if not record or record.firebase_uid != user.uid:
        raise HTTPException(status_code=404, detail="Inspection not found")

    # Remove the media with the report, unless it is shared with another inspection.
    vin_photo_url = ((record.answers or {}).get("vin_unavailable") or {}).get("photo_url")
    dashboard_running_url = (record.answers or {}).get("dashboard_running_url")
    for url in (record.audio_url, record.dashboard_photo_url, dashboard_running_url, vin_photo_url):
        if not url or not url.startswith("/uploads/"):
            continue
        name = url.removeprefix("/uploads/")
        shared = await session.scalar(
            select(Inspection).where(
                (Inspection.audio_url == url) | (Inspection.dashboard_photo_url == url)
            ).where(Inspection.id != record.id).limit(1)
        )
        if shared:
            continue
        path = _media_path(url)
        if path and path.exists():
            path.unlink()

    for entry in (record.answers or {}).get("item_evidence") or []:
        path = _media_path(entry.get("url"))
        if path and path.exists():
            path.unlink()

    # Paid/free verdict rows reference the inspection. Release them before the delete so
    # Postgres foreign keys do not reject it. Keep the promo grant for the cap and the
    # one-free-per-account rule; only detach its inspection.
    entitlement = await session.get(ReportEntitlement, inspection_id)
    if entitlement is not None:
        await session.delete(entitlement)
    grant = await session.get(PromoGrant, user.uid)
    if grant is not None and grant.inspection_id == inspection_id:
        grant.inspection_id = None
    payments = (
        await session.scalars(select(Payment).where(Payment.inspection_id == inspection_id))
    ).all()
    for payment in payments:
        payment.inspection_id = None
    await session.flush()

    await session.delete(record)
    await session.commit()
    return {"deleted": True}


def _inspection_media_urls(record: Inspection) -> set[str]:
    answers = record.answers or {}
    urls = {
        record.audio_url,
        record.dashboard_photo_url,
        answers.get("dashboard_running_url"),
        (answers.get("vin_unavailable") or {}).get("photo_url"),
        *[entry.get("url") for entry in answers.get("item_evidence") or []],
    }
    return {url for url in urls if url and url.startswith("/uploads/")}


@app.delete("/api/account")
async def delete_account(
    payload: DeleteAccountRequest,
    user: AuthUser = Depends(current_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    """Close an account and remove the person's data.

    Payment rows are kept for accounting and disputes, but moved to a one-way
    tombstone with the Paystack payload stripped. The Firebase sign-in is deleted
    inside the same database transaction so a failure leaves both sides intact.
    """
    if payload.confirm.strip().upper() != "DELETE":
        raise HTTPException(status_code=422, detail="Type DELETE to confirm.")

    record = await session.get(User, user.uid)
    if record is None:
        return {"deleted": True}

    inspections = (
        await session.scalars(select(Inspection).where(Inspection.firebase_uid == user.uid))
    ).all()
    inspection_ids = [row.id for row in inspections]
    media_urls: set[str] = set()
    for row in inspections:
        media_urls.update(_inspection_media_urls(row))

    await session.execute(
        delete(CommunityView).where(
            or_(CommunityView.contributor_uid == user.uid, CommunityView.viewer_uid == user.uid)
        )
    )
    await session.execute(delete(CommunityReward).where(CommunityReward.contributor_uid == user.uid))
    if inspection_ids:
        await session.execute(
            delete(ReportEntitlement).where(
                or_(
                    ReportEntitlement.firebase_uid == user.uid,
                    ReportEntitlement.inspection_id.in_(inspection_ids),
                )
            )
        )
    else:
        await session.execute(delete(ReportEntitlement).where(ReportEntitlement.firebase_uid == user.uid))
    await session.execute(delete(CreditBalance).where(CreditBalance.firebase_uid == user.uid))
    await session.execute(delete(UserSettings).where(UserSettings.firebase_uid == user.uid))
    await session.execute(delete(ConsentEvent).where(ConsentEvent.firebase_uid == user.uid))

    payments = (
        await session.scalars(select(Payment).where(Payment.firebase_uid == user.uid))
    ).all()
    grant = await session.get(PromoGrant, user.uid)
    tombstone: str | None = None
    if payments or grant is not None:
        tombstone = "deleted-" + hashlib.sha256(user.uid.encode("utf-8")).hexdigest()[:32]
        if await session.get(User, tombstone) is None:
            session.add(User(firebase_uid=tombstone, email=None, persona=record.persona))
            await session.flush()
        for payment in payments:
            payment.firebase_uid = tombstone
            payment.inspection_id = None
            payment.raw = {}
        if grant is not None:
            if await session.get(PromoGrant, tombstone) is None:
                session.add(
                    PromoGrant(
                        firebase_uid=tombstone,
                        inspection_id=None,
                        granted_at=grant.granted_at,
                        source=grant.source,
                    )
                )
            await session.delete(grant)

    if inspection_ids:
        await session.execute(
            update(Payment)
            .where(Payment.inspection_id.in_(inspection_ids))
            .values(inspection_id=None)
        )

    for row in inspections:
        await session.delete(row)
    await session.flush()

    session.add(
        AdminAudit(
            admin_uid="system",
            admin_email=None,
            action="delete_account",
            target_uid=tombstone or "deleted",
            detail={"inspections": len(inspection_ids), "payments_retained": len(payments)},
        )
    )
    await session.flush()

    if not get_settings().allow_insecure_auth:
        try:
            from firebase_admin import auth as firebase_auth

            from app.auth import _firebase_app

            _firebase_app()
            firebase_auth.delete_user(user.uid)
        except Exception as exc:  # noqa: BLE001 - Firebase raises several types
            if exc.__class__.__name__ != "UserNotFoundError":
                await session.rollback()
                logger.exception("Could not delete the Firebase user")
                raise HTTPException(
                    status_code=502,
                    detail="Could not close the sign-in. Try again in a moment.",
                ) from exc

    # Sign-in is closed and the rows are staged. Remove the files last so a failed
    # Firebase call can still roll the transaction back with the media intact.
    for url in media_urls:
        shared = await session.scalar(
            select(Inspection.id)
            .where(or_(Inspection.audio_url == url, Inspection.dashboard_photo_url == url))
            .limit(1)
        )
        if shared:
            continue
        path = _media_path(url)
        if path and path.exists():
            try:
                path.unlink()
            except OSError:
                logger.warning("Could not remove media during account deletion: %s", path.name)

    await session.delete(record)
    await session.commit()
    logger.info("Account deleted; inspections=%d", len(inspection_ids))
    return {"deleted": True}
