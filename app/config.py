from __future__ import annotations

import os
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

ROOT = Path(__file__).resolve().parent.parent


def _bool(value: str | None, default: bool) -> bool:
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def _int(value: str | None, default: int) -> int:
    try:
        return int(value or default)
    except (TypeError, ValueError):
        return default


def _load_env() -> None:
    try:
        from dotenv import load_dotenv
    except ImportError:
        return
    load_dotenv(ROOT / ".env")


@dataclass(frozen=True)
class Settings:
    app_name: str = "CheckMoto API"
    environment: str = "local"
    database_url: str = "sqlite+aiosqlite:///./checkmoto.local.db"
    upload_dir: Path = field(default_factory=lambda: ROOT / "uploads")
    cors_origins: list[str] = field(default_factory=lambda: ["http://localhost:5173", "http://localhost:3000"])
    allow_insecure_auth: bool = False
    debug_uid: str = "dev-user"
    debug_email: str | None = None
    firebase_project_id: str | None = None
    gemini_api_keys: list[str] = field(default_factory=list)
    gemini_model: str = "gemini-3.8-flash"
    gemini_model_fallbacks: list[str] = field(default_factory=list)
    gemini_mock: bool = True
    opencode_go_api_key: str | None = None
    db_cap_gb: float = 5.0
    paystack_secret_key: str | None = None
    paystack_public_key: str | None = None
    paystack_base_url: str = "https://api.paystack.co"
    payments_mock: bool = False
    frontend_url: str = "https://checkmoto.web.app"
    admin_uids: list[str] = field(default_factory=list)
    admin_emails: list[str] = field(default_factory=list)
    owner_uids: list[str] = field(default_factory=list)
    owner_emails: list[str] = field(default_factory=list)
    # Launch promo: first verdict free for accounts created on/after promo_start (ISO).
    promo_start: str | None = None
    promo_cap: int = 100
    ai_penalty_bands: dict[str, float] = field(
        default_factory=lambda: {"none": 0.0, "minor": 5.0, "moderate": 10.0, "severe": 20.0}
    )


def _csv(value: str | None) -> list[str]:
    return [part.strip() for part in (value or "").split(",") if part.strip()]


def _keys(*values: str | None) -> list[str]:
    """Accept comma, semicolon or newline separated keys, de-duplicated in order."""
    found: list[str] = []
    for value in values:
        for part in (value or "").replace(";", ",").replace("\n", ",").split(","):
            key = part.strip()
            if key and key not in found:
                found.append(key)
    return found


def normalize_database_url(url: str) -> str:
    """Accept a plain Postgres URL (for example from Neon) and make it asyncpg-compatible.

    asyncpg rejects libpq-only parameters such as `sslmode` and `channel_binding`, so
    `sslmode` becomes asyncpg's `ssl` and `channel_binding` is dropped.
    """
    if url.startswith("postgres://"):
        url = "postgresql://" + url[len("postgres://"):]
    if url.startswith("postgresql://"):
        url = "postgresql+asyncpg://" + url[len("postgresql://"):]
    if not url.startswith("postgresql+asyncpg://"):
        return url
    parts = urlsplit(url)
    params = []
    for key, value in parse_qsl(parts.query, keep_blank_values=True):
        if key == "channel_binding":
            continue
        if key == "sslmode":
            key = "ssl"
            value = "require" if value in {"require", "verify-ca", "verify-full"} else value
        params.append((key, value))
    return urlunsplit(parts._replace(query=urlencode(params)))


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    _load_env()
    environment = (os.getenv("CHECKMOTO_ENV") or "local").lower()
    database_url = normalize_database_url(
        os.getenv("DATABASE_URL")
        or os.getenv("POSTGRES_URL")
        or f"sqlite+aiosqlite:///{ROOT / 'checkmoto.local.db'}"
    )
    return Settings(
        environment=environment,
        database_url=database_url,
        upload_dir=Path(os.getenv("CHECKMOTO_UPLOAD_DIR") or (ROOT / "uploads")),
        cors_origins=_csv(os.getenv("CHECKMOTO_CORS_ORIGINS")) or ["http://localhost:5173", "http://localhost:3000"],
        allow_insecure_auth=_bool(os.getenv("CHECKMOTO_ALLOW_INSECURE_AUTH"), environment == "local"),
        debug_uid=os.getenv("CHECKMOTO_DEBUG_UID") or "dev-user",
        debug_email=os.getenv("CHECKMOTO_DEBUG_EMAIL"),
        firebase_project_id=os.getenv("GOOGLE_CLOUD_PROJECT") or os.getenv("GCLOUD_PROJECT"),
        gemini_api_keys=_keys(os.getenv("GEMINI_API_KEY"), os.getenv("GEMINI_API_KEYS")),
        gemini_model=os.getenv("CHECKMOTO_GEMINI_MODEL") or "gemini-3.8-flash",
        gemini_model_fallbacks=_csv(os.getenv("CHECKMOTO_GEMINI_FALLBACKS"))
        or ["gemini-3.8-flash", "gemini-3.7-flash", "gemini-3.5-flash"],
        gemini_mock=_bool(os.getenv("CHECKMOTO_GEMINI_MOCK"), environment == "local"),
        opencode_go_api_key=os.getenv("OPENCODE_GO_API_KEY"),
        db_cap_gb=float(os.getenv("CHECKMOTO_DB_CAP_GB") or 5.0),
        paystack_secret_key=os.getenv("PAYSTACK_SECRET_KEY"),
        paystack_public_key=os.getenv("PAYSTACK_PUBLIC_KEY"),
        paystack_base_url=os.getenv("PAYSTACK_BASE_URL") or "https://api.paystack.co",
        payments_mock=_bool(os.getenv("CHECKMOTO_PAYMENTS_MOCK"), environment == "local"),
        frontend_url=os.getenv("CHECKMOTO_FRONTEND_URL") or "https://checkmoto.web.app",
        admin_uids=_csv(os.getenv("CHECKMOTO_ADMIN_UIDS")),
        admin_emails=[email.lower() for email in _csv(os.getenv("CHECKMOTO_ADMIN_EMAILS"))],
        owner_uids=_csv(os.getenv("CHECKMOTO_OWNER_UIDS")),
        owner_emails=[email.lower() for email in _csv(os.getenv("CHECKMOTO_OWNER_EMAILS"))],
        promo_start=(os.getenv("CHECKMOTO_PROMO_START") or "").strip() or None,
        promo_cap=_int(os.getenv("CHECKMOTO_PROMO_CAP"), 100),
    )
