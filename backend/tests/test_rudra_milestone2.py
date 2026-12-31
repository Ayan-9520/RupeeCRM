"""Milestone 2: persistent queue, stored channels, handoff, schedules and recommendations."""

from __future__ import annotations

import json
import secrets
import time
import urllib.error
import urllib.request
import uuid

from app.core.security import hash_password
from app.db.session import SessionLocal
from app.models import Lead, RudraAgent, RudraSchedule, User
from app.services.rudra_channels import lead_channel
from app.services.rudra_metrics import channel_bucket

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


def wait_task(token: str, task: dict) -> dict:
    if not task.get("id") or task.get("status") not in {"queued", "running"}:
        return task
    current = task
    for _ in range(25):
        status, body = call("GET", f"/api/rudra/tasks/{task['id']}", token=token)
        current = json.loads(body) if status == 200 else current
        if current.get("status") not in {"queued", "running"}:
            return current
        time.sleep(0.3)
    return current


def main() -> None:
    checks: list[tuple[str, bool]] = []

    def check(name: str, ok: bool) -> None:
        checks.append((name, bool(ok)))
        print(("PASS" if ok else "FAIL"), name)

    check("website lead stays unclassified", lead_channel("website") == "unclassified")
    check("partner referral maps to dsa", lead_channel("partner_referral") == "dsa_partner")
    check("rudra lead maps to rudra direct", lead_channel("RUDRA Direct") == "rudra_direct")
    check("unknown case stays unclassified", channel_bucket("website", None) == "unclassified")

    db = SessionLocal()
    tag = uuid.uuid4().hex[:8]
    password = secrets.token_urlsafe(16)
    user_ids: list[uuid.UUID] = []
    lead_ids: list[uuid.UUID] = []
    try:
        admin = User(email=f"rudra-m2-admin-{tag}@verify.rupeedial.in", full_name="Rudra M2 Admin", password_hash=hash_password(password), role="admin", is_active=True)
        partner = User(email=f"rudra-m2-dsa-{tag}@verify.rupeedial.in", full_name="Rudra M2 Partner", password_hash=hash_password(password), role="dsa", is_active=True)
        db.add_all([admin, partner])
        db.flush()
        user_ids = [admin.id, partner.id]
        lead = Lead(
            applicant_name="Synthetic M2 Applicant",
            full_phone=f"96{int(tag[:8], 16) % 100000000:08d}",
            masked_phone="96XXXX0000",
            city="Pune",
            source="website",
            status="available",
        )
        db.add(lead)
        db.flush()
        lead_ids = [lead.id]
        db.commit()
        db.refresh(lead)
        check("stored website channel is unclassified", lead.business_channel == "unclassified")
        check("agent registry is seeded", db.query(RudraAgent).count() >= 10)
        check("schedules are seeded", db.query(RudraSchedule).count() >= 2)

        token = login(admin.email, password)
        partner_token = login(partner.email, password)
        status, _ = call("GET", "/api/rudra/tasks", token=partner_token)
        check("partner cannot list tasks", status == 403)

        status, body = call("GET", "/api/rudra/overview", token=token)
        payload = json.loads(body) if status == 200 else {}
        check("overview includes engine", status == 200 and isinstance(payload.get("engine"), dict))
        intelligence = payload.get("intelligence") or {}
        check("overview stays rule-based without a local model", intelligence.get("mode") == "rule_based" and intelligence.get("model_powered") is False)
        check("local model download is not attempted", intelligence.get("download_attempted") is False and intelligence.get("paid_api") is False)
        check("overview includes recommendations", isinstance(payload.get("recommendations"), list) and len(payload.get("recommendations") or []) >= 1)
        check("overview includes schedules", isinstance(payload.get("schedules"), list) and len(payload.get("schedules") or []) >= 2)
        check("unclassified channel reports stored leads", any(row.get("id") == "unclassified" and isinstance(row.get("leads"), int) for row in payload.get("channels") or []))
        check("external actions stay disabled", payload.get("external_actions_enabled") is False)

        status, body = call("POST", "/api/rudra/commands", token=token, payload={"command": "Analyze lead conversion"})
        task = wait_task(token, json.loads(body) if status == 200 else {})
        check("lead conversion completes internally", status == 200 and task.get("status") == "completed")
        check("lead conversion stays rule-based", (task.get("result") or {}).get("engine") == "rule_based" and (task.get("result") or {}).get("model_powered") is False)
        status, body = call("GET", "/api/rudra/overview", token=token)
        after = json.loads(body) if status == 200 else {}
        check("lead conversion hands off to document agent", any(row.get("from_agent") == "lead" and row.get("to_agent") == "document" for row in after.get("handoffs") or []))

        status, body = call("POST", "/api/rudra/commands", token=token, payload={"command": "Scan business exceptions"})
        scanned = wait_task(token, json.loads(body) if status == 200 else {})
        check("exception scan is deterministic", status == 200 and scanned.get("status") == "completed" and (scanned.get("result") or {}).get("calculation") == "deterministic")
    finally:
        if lead_ids:
            db.query(Lead).filter(Lead.id.in_(lead_ids)).delete(synchronize_session=False)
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
