"""Milestone 1 foundation: consent, password leak, GET writes, pause, attribution."""

from __future__ import annotations

import json
import secrets
import urllib.error
import urllib.request
import uuid

from app.core.config import settings
from app.core.security import hash_password
from app.db.session import SessionLocal
from app.models import Lead, RudraSettings, User
from app.services.rudra_metrics import channel_bucket

API = "http://127.0.0.1:8000"


def call(method: str, path: str, token: str | None = None, payload: dict | None = None, api_key: str | None = None):
    headers: dict[str, str] = {}
    data = None
    if token:
        headers["Authorization"] = f"Bearer {token}"
    if api_key:
        headers["X-API-Key"] = api_key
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

    check("blank source is unclassified", channel_bucket(None, None) == "unclassified")
    check("partner id still maps to dsa", channel_bucket("", uuid.uuid4()) == "dsa_partner")

    db = SessionLocal()
    tag = uuid.uuid4().hex[:8]
    password = secrets.token_urlsafe(16)
    user_ids: list[uuid.UUID] = []
    lead_ids: list[uuid.UUID] = []
    customer_ids: list[uuid.UUID] = []
    original_mode = "supervised"
    original_paused = False
    settings_existed = False
    try:
        control = db.query(RudraSettings).filter(RudraSettings.id == 1).first()
        if control:
            settings_existed = True
            original_mode = control.mode
            original_paused = bool(control.paused)
            before_updated = control.updated_at

        admin = User(
            email=f"rudra-m1-admin-{tag}@verify.rupeedial.in",
            full_name="Rudra M1 Admin",
            password_hash=hash_password(password),
            role="admin",
            is_active=True,
        )
        db.add(admin)
        db.flush()
        user_ids = [admin.id]
        db.commit()
        token = login(admin.email, password)

        status, body = call("GET", "/api/rudra/overview", token=token)
        payload = json.loads(body) if status == 200 else {}
        check("overview stays live", status == 200 and payload.get("live_business_data") is True)
        check("unclassified channel is reported", any(row.get("id") == "unclassified" for row in payload.get("channels") or []))
        channel_leads = sum(int(row.get("leads") or 0) for row in payload.get("channels") or [])
        check("channel lead totals match live leads", channel_leads == payload.get("metrics", {}).get("total_leads"))

        db.expire_all()
        after = db.query(RudraSettings).filter(RudraSettings.id == 1).first()
        if settings_existed and after is not None:
            check("overview GET does not rewrite settings", after.updated_at == before_updated)
        else:
            check("overview GET does not create settings", after is None or settings_existed)

        status, body = call("GET", "/api/rudra/settings", token=token)
        settings_payload = json.loads(body) if status == 200 else {}
        check("settings GET works", status == 200 and "mode" in settings_payload)

        denied, _ = call(
            "POST",
            "/api/public/eligibility",
            api_key=settings.public_lead_api_key,
            payload={
                "full_name": "Synthetic Applicant",
                "mobile": f"98{int(tag[:8], 16) % 100000000:08d}",
                "email": f"elig-deny-{tag}@verify.rupeedial.in",
                "product": "Loan Against Property",
                "accept_consent": False,
            },
        )
        check("eligibility without consent is rejected", denied == 400)

        email = f"elig-ok-{tag}@verify.rupeedial.in"
        status, body = call(
            "POST",
            "/api/public/eligibility",
            api_key=settings.public_lead_api_key,
            payload={
                "full_name": "Synthetic Applicant",
                "mobile": f"97{int(tag[:8], 16) % 100000000:08d}",
                "email": email,
                "city": "Pune",
                "product": "Loan Against Property",
                "accept_consent": True,
                "website_lead_id": f"ELIG-M1-{tag}",
            },
        )
        created = json.loads(body) if status == 200 else {}
        check("eligibility with consent succeeds", status == 200 and created.get("success") is True)
        check("eligibility response has no password", "temporary_password" not in created)
        lead = db.query(Lead).filter(Lead.website_lead_id == f"ELIG-M1-{tag}").first()
        if lead:
            lead_ids.append(lead.id)
            check("stored consent is true", bool((lead.product_details or {}).get("consent")) is True)
        else:
            check("stored consent is true", False)
        customer = db.query(User).filter(User.email == email).first()
        if customer:
            customer_ids.append(customer.id)

        status, body = call("POST", "/api/rudra/settings", token=token, payload={"paused": True})
        check("pause can be saved", status == 200 and json.loads(body).get("paused") is True)
        status, body = call("POST", "/api/rudra/commands", token=token, payload={"command": "Generate monthly MIS"})
        paused_task = json.loads(body) if status == 200 else {}
        check("paused command does not complete", paused_task.get("status") == "paused")
        call("POST", "/api/rudra/settings", token=token, payload={"paused": original_paused, "mode": original_mode})
    finally:
        call("POST", "/api/rudra/settings", token=login(f"rudra-m1-admin-{tag}@verify.rupeedial.in", password) if user_ids else None, payload={"paused": original_paused, "mode": original_mode}) if user_ids else None
        if lead_ids:
            db.query(Lead).filter(Lead.id.in_(lead_ids)).delete(synchronize_session=False)
        if customer_ids:
            db.query(User).filter(User.id.in_(customer_ids)).delete(synchronize_session=False)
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
