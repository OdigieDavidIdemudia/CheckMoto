from __future__ import annotations

import json
import os
from pathlib import Path

from fastapi import Header, HTTPException
from pydantic import BaseModel

from app.config import get_settings


class AuthUser(BaseModel):
    uid: str
    email: str | None = None
    name: str | None = None
    email_verified: bool = False


def _firebase_app() -> None:
    import firebase_admin
    from firebase_admin import credentials

    if firebase_admin._apps:
        return
    # A JSON blob in an env var is the norm on Render/Fly; a file path also works.
    raw = os.getenv("FIREBASE_CREDENTIALS_JSON")
    path = os.getenv("GOOGLE_APPLICATION_CREDENTIALS")
    if raw:
        cred = credentials.Certificate(json.loads(raw))
    elif path and Path(path).exists():
        cred = credentials.Certificate(path)
    else:
        cred = credentials.ApplicationDefault()
    settings = get_settings()
    if not settings.firebase_project_id:
        raise RuntimeError("GOOGLE_CLOUD_PROJECT must be set to verify Firebase tokens.")
    firebase_admin.initialize_app(cred, {"projectId": settings.firebase_project_id})


def current_user(authorization: str | None = Header(default=None)) -> AuthUser:
    """Verify the Firebase ID token. In local mode, a bearer-less request is allowed."""
    settings = get_settings()
    if settings.allow_insecure_auth:
        return AuthUser(
            uid=settings.debug_uid,
            email=settings.debug_email or f"{settings.debug_uid}@checkmoto.local",
            name="Local dev",
            email_verified=True,
        )

    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(status_code=401, detail="Sign in with a Firebase account.")
    token = authorization.split(" ", 1)[1].strip()
    try:
        from firebase_admin import auth

        _firebase_app()
        decoded = auth.verify_id_token(token, check_revoked=False)
    except Exception as exc:  # noqa: BLE001 - Firebase raises several types
        raise HTTPException(status_code=401, detail="Invalid or expired session.") from exc

    return AuthUser(
        uid=str(decoded["uid"]),
        email=decoded.get("email"),
        name=decoded.get("name"),
        email_verified=bool(decoded.get("email_verified", False)),
    )
