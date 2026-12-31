"""Milestone 9: command centre finance panel and disconnected integration centre."""

from __future__ import annotations

import json
import secrets
import urllib.error
import urllib.request
import uuid

from app.core.security import hash_password
from app.db.session import SessionLocal
from app.models import RudraIntegration, User

API = "http://127.0.0.1:8000"


def call(method: str, path: str, token: str | None = None, payload: dict | None = None):
    headers: dict[str, str] = {}
    data = None
    if token:
        headers["Authorization"] = f"Bearer {token}"
    if payload is not None:
        data = json.dumps(payload).encode()
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(API + path, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=30) as res:
            return res.status, res.read()
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read()


def login(email: str, password: str) -> str:
    status, body = call("POST", "/api/auth/login", payload={"email": email, "password": password})
    if status != 200:
        raise RuntimeError(f"login failed: {status}")
    return json.loads(body)["access_token"]


def main() -> None:
    checks: list[tuple[str, bool]] = []

    def check(name: str, ok: bool) -> None:
        checks.append((name, bool(ok)))
        print(("PASS" if ok else "FAIL"), name)

    db = SessionLocal()
    tag = uuid.uuid4().hex[:8]
    password = secrets.token_urlsafe(16)
    user_ids: list[uuid.UUID] = []
    try:
        admin = User(email=f"rudra-m9-admin-{tag}@verify.rupeedial.in", full_name="Rudra M9 Admin", password_hash=hash_password(password), role="admin", is_active=True)
        partner = User(email=f"rudra-m9-dsa-{tag}@verify.rupeedial.in", full_name="Rudra M9 Partner", password_hash=hash_password(password), role="dsa", is_active=True)
        db.add_all([admin, partner])
        db.flush()
        user_ids = [admin.id, partner.id]
        db.commit()

        partner_token = login(partner.email, password)
        status, _ = call("GET", "/api/rudra/integrations", token=partner_token)
        check("partner cannot open integrations", status == 403)

        token = login(admin.email, password)
        status, body = call("GET", "/api/rudra/overview", token=token)
        overview = json.loads(body) if status == 200 else {}
        check("command centre stays on phase 9", status == 200 and overview.get("phase") == 9)
        check("finance panel does not execute payments", (overview.get("finance") or {}).get("payments_executed") is False)
        check("external actions stay disabled", overview.get("external_actions_enabled") is False)

        status, body = call("GET", "/api/rudra/integrations", token=token)
        centre = json.loads(body) if status == 200 else {}
        providers = centre.get("providers") or []
        check("meta stays disabled", status == 200 and (centre.get("meta") or {}).get("live") is False and centre.get("live_ads") is False)
        check("provider catalogue is present", len(providers) >= 15)
        check("providers do not call out", all(item.get("live") is False and item.get("provider_called") is False for item in providers))

        secret = f"m9-secret-{tag}-9988"
        status, body = call("POST", "/api/rudra/integrations/google_ads", token=token, payload={"mode": "mock", "credential": secret, "budget_limit": 0})
        saved = json.loads(body) if status == 200 else {}
        check("mock mode stores a masked credential", status == 200 and saved.get("mode") == "mock" and saved.get("live") is False and secret not in json.dumps(saved) and saved.get("credential_mask", "").endswith("9988"))

        status, body = call("POST", "/api/rudra/integrations/google_ads", token=token, payload={"mode": "live"})
        check("live mode is rejected", status == 409)

        status, body = call("POST", "/api/rudra/integrations/google_ads/test", token=token)
        tested = json.loads(body) if status == 200 else {}
        check("connection test does not call provider", status == 200 and tested.get("provider_called") is False and tested.get("connected") is False)

        status, body = call("POST", "/api/rudra/integrations/google_ads/disable", token=token)
        disabled = json.loads(body) if status == 200 else {}
        check("emergency disable disconnects provider", status == 200 and disabled.get("disabled") is True and disabled.get("mode") == "disconnected")

        status, body = call("GET", "/api/cases", token=token)
        check("existing cases API still works", status == 200)
    finally:
        db.query(RudraIntegration).filter(RudraIntegration.provider == "google_ads").delete(synchronize_session=False)
        if user_ids:
            db.query(User).filter(User.id.in_(user_ids)).delete(synchronize_session=False)
        db.commit()
        db.close()

    failed = [name for name, ok in checks if not ok]
    print(f"{len(checks) - len(failed)}/{len(checks)} passed")
    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
