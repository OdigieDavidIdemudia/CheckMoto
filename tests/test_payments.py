"""Payment flow tests in mock mode. No Paystack network calls."""

from __future__ import annotations

import hashlib
import hmac
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.environ.setdefault("CHECKMOTO_ENV", "local")
os.environ.setdefault("DATABASE_URL", "sqlite+aiosqlite:///./checkmoto.payments.db")
os.environ["CHECKMOTO_PAYMENTS_MOCK"] = "1"
os.environ["CHECKMOTO_ADMIN_UIDS"] = "dev-user"
_db = Path(os.environ["DATABASE_URL"].split("///", 1)[1])
if _db.exists():
    _db.unlink()

from fastapi.testclient import TestClient

from app import payments
from app.main import app


def main() -> None:
    with TestClient(app) as client:
        me = client.get("/api/me")
        assert me.status_code == 200, me.text

        packages = client.get("/api/payments/packages").json()["packages"]
        assert {row["id"] for row in packages} == {"single", "five", "ten"}
        assert next(row for row in packages if row["id"] == "five")["amount_ngn"] == 7000
        assert next(row for row in packages if row["id"] == "ten")["amount_ngn"] == 12000
        # A bigger pack is never worse value per verdict.
        per = [row["per_verdict_ngn"] for row in sorted(packages, key=lambda row: row["verdicts"])]
        assert per == sorted(per, reverse=True), per

        bad = client.post("/api/payments/initialize", json={"package": "free"})
        assert bad.status_code == 400, bad.text

        started = client.post("/api/payments/initialize", json={"package": "five"})
        assert started.status_code == 200, started.text
        body = started.json()
        assert body["mock"] is True
        reference = body["reference"]

        paid = client.post(f"/api/payments/mock/{reference}")
        assert paid.status_code == 200, paid.text
        assert paid.json()["paid"] is True
        assert paid.json()["credits"] == 5, paid.json()

        again = client.get(f"/api/payments/verify/{reference}")
        assert again.json()["credits"] == 5, again.json()

        wallet = client.get("/api/payments/me").json()
        assert wallet["credits"] == 5, wallet

        stats = client.get("/api/admin/stats")
        assert stats.status_code == 200, stats.text
        assert stats.json()["users"] >= 1
        assert stats.json()["payments"] == 1
        assert stats.json()["revenue_ngn"] == 7000
        assert stats.json()["credits_outstanding"] == 5

    raw = b'{"event":"charge.success"}'
    signature = hmac.new(b"secret", raw, hashlib.sha512).hexdigest()
    assert payments.valid_signature(raw, signature, "secret")
    assert not payments.valid_signature(raw, "bad", "secret")
    print("payment tests passed")


if __name__ == "__main__":
    main()
