"""Admin access: an allowlisted UID or a verified admin email. Offline."""

from __future__ import annotations

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.environ.setdefault("CHECKMOTO_ENV", "local")
os.environ.setdefault("DATABASE_URL", "sqlite+aiosqlite:///./checkmoto.admin.db")
os.environ["CHECKMOTO_GEMINI_MOCK"] = "true"
os.environ["CHECKMOTO_ADMIN_UIDS"] = "uid-admin"
os.environ["CHECKMOTO_ADMIN_EMAILS"] = "admin@example.com,second@example.com"
_db = Path(os.environ["DATABASE_URL"].split("///", 1)[1])
if _db.exists():
    _db.unlink()

from fastapi.testclient import TestClient

from app.auth import AuthUser, current_user
from app.main import app

state = {"user": AuthUser(uid="uid-admin", email="uid@example.com", email_verified=True)}


def _as(user: AuthUser) -> AuthUser:
    state["user"] = user
    return user


def main() -> None:
    app.dependency_overrides[current_user] = lambda: state["user"]
    with TestClient(app) as client:
        # 1. A UID on the allowlist works without an email.
        _as(AuthUser(uid="uid-admin", email="uid@example.com", email_verified=True))
        assert client.get("/api/admin/me").status_code == 200
        stats = client.get("/api/admin/stats")
        assert stats.status_code == 200 and "users" in stats.json(), stats.text

        # The tabbed dashboard reads from the same allowlist.
        profile = client.get("/api/me").json()
        summary = client.get("/api/admin/summary")
        assert summary.status_code == 200 and "community_views" in summary.json(), summary.text
        users = client.get("/api/admin/users").json()
        assert users["total"] >= 1 and any(row["uid"] == "uid-admin" for row in users["users"]), users
        detail = client.get("/api/admin/users/uid-admin")
        assert detail.status_code == 200 and detail.json()["user"]["uid"] == "uid-admin", detail.text
        assert detail.json()["community"]["helped"] == 0, detail.text
        audit = client.get("/api/admin/audit").json()
        assert any(item["action"] == "view_user" and item["target_uid"] == "uid-admin" for item in audit["audit"]), audit
        for path in ("/api/admin/payments", "/api/admin/inspections", "/api/admin/community"):
            response = client.get(path)
            assert response.status_code == 200, (path, response.text)
        assert profile["uid"] == "uid-admin"

        # 2. A verified email on the allowlist works, case-insensitively.
        _as(AuthUser(uid="email-admin", email="ADMIN@example.com", email_verified=True))
        me = client.get("/api/admin/me")
        assert me.status_code == 200 and me.json()["admin"] is True, me.text
        assert client.get("/api/admin/stats").status_code == 200

        # 3. An allowlisted email is not enough if Firebase has not verified it.
        _as(AuthUser(uid="email-admin", email="admin@example.com", email_verified=False))
        assert client.get("/api/admin/me").status_code == 403
        assert client.get("/api/admin/stats").status_code == 403

        # 4. A verified stranger is still refused.
        _as(AuthUser(uid="other", email="other@example.com", email_verified=True))
        assert client.get("/api/admin/me").status_code == 403

        # 5. A UID stranger with no email is refused.
        _as(AuthUser(uid="no-email"))
        assert client.get("/api/admin/stats").status_code == 403

    app.dependency_overrides.clear()
    print("admin tests passed: uid, verified email, unverified blocked, stranger blocked")


if __name__ == "__main__":
    main()
