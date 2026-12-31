"""RUDRA Phase 2: auth, approvals, channel buckets and finance math."""

from __future__ import annotations

import json
import secrets
import urllib.error
import urllib.request
import uuid

from app.core.security import hash_password
from app.db.session import SessionLocal
from app.models import User
from app.services.rudra_finance import _money
from app.services.rudra_metrics import channel_bucket
from app.services.rudra_orchestrator import interpret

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

    check("money rounds to 2 decimals", _money(10.456) == 10.46)
    check("retained math is deterministic", round(100.10 - 40.05, 2) == 60.05)
    check("rudra source stays on rudra channel", channel_bucket("RUDRA Direct", None) == "rudra_direct")
    check("self source stays on human channel", channel_bucket("Self Business", None) == "human_direct")
    check("connector stays on dsa channel", channel_bucket("Connector", uuid.uuid4()) == "dsa_partner")
    check("missing source is unclassified", channel_bucket("", None) == "unclassified")
    check("unknown source is unclassified", channel_bucket("website", None) == "unclassified")
    parsed = interpret("Prepare a DSA onboarding campaign")
    check("dsa campaign requires approval", parsed["requires_approval"] is True)
    check("mis command is internal", interpret("Generate monthly MIS")["requires_approval"] is False)

    db = SessionLocal()
    tag = uuid.uuid4().hex[:8]
    password = secrets.token_urlsafe(16)
    user_ids: list[uuid.UUID] = []
    try:
        admin = User(email=f"rudra2-admin-{tag}@verify.rupeedial.in", full_name="Rudra2 Admin", password_hash=hash_password(password), role="admin", is_active=True)
        partner = User(email=f"rudra2-dsa-{tag}@verify.rupeedial.in", full_name="Rudra2 Partner", password_hash=hash_password(password), role="dsa", is_active=True)
        db.add_all([admin, partner])
        db.flush()
        user_ids = [admin.id, partner.id]
        db.commit()

        status, _ = call("GET", "/api/rudra/overview")
        check("signed out overview is 401", status == 401)
        partner_token = login(partner.email, password)
        status, _ = call("GET", "/api/rudra/overview", token=partner_token)
        check("partner cannot read live overview", status == 403)
        status, _ = call("POST", "/api/rudra/commands", token=partner_token, payload={"command": "Generate monthly MIS"})
        check("partner cannot create a command", status == 403)

        token = login(admin.email, password)
        status, body = call("GET", "/api/rudra/overview", token=token)
        payload = json.loads(body) if status == 200 else {}
        check("admin overview is live", status == 200 and payload.get("live_business_data") is True)
        check("overview metrics include total leads", isinstance(payload.get("metrics", {}).get("total_leads"), int))
        check("external actions stay disabled", payload.get("external_actions_enabled") is False)

        status, body = call("POST", "/api/rudra/commands", token=token, payload={"command": "Generate monthly MIS"})
        task = json.loads(body) if status == 200 else {}
        if task.get("id") and task.get("status") in {"queued", "running"}:
            for _ in range(25):
                poll_status, poll_body = call("GET", f"/api/rudra/tasks/{task['id']}", token=token)
                task = json.loads(poll_body) if poll_status == 200 else task
                if task.get("status") not in {"queued", "running"}:
                    break
                import time
                time.sleep(0.3)
        check("mis command completes internally", status == 200 and task.get("status") == "completed")
        check("mis result is deterministic", (task.get("result") or {}).get("calculation") == "deterministic")
        check("mis result is rule-based", (task.get("result") or {}).get("engine") == "rule_based")

        status, body = call("POST", "/api/rudra/commands", token=token, payload={"command": "Prepare a DSA onboarding campaign"})
        held = json.loads(body) if status == 200 else {}
        check("restricted command waits for approval", status == 200 and held.get("status") == "awaiting_approval")
        approval_id = held.get("approval_id")
        status, body = call("POST", f"/api/rudra/tasks/{held.get('id')}/run", token=token)
        blocked = json.loads(body) if status == 200 else {}
        check("backend blocks restricted run before approval", blocked.get("status") == "awaiting_approval")

        status, body = call("POST", f"/api/rudra/approvals/{approval_id}", token=token, payload={"decision": "approved", "reason": "Phase 2 local test"})
        decided = json.loads(body) if status == 200 else {}
        check("approval can be recorded", status == 200 and decided.get("status") == "approved")
        check("approval does not send or pay", (decided.get("execution_result") or {}).get("external_action") is False)

        status, body = call("GET", "/api/cases", token=token)
        check("existing cases API still works", status == 200)
    finally:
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
