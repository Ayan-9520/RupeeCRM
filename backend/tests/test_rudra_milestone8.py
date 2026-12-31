"""Milestone 8: telecalling desk, WhatsApp workflow and disabled adapters."""

from __future__ import annotations

import json
import secrets
import urllib.error
import urllib.request
import uuid

from app.core.security import hash_password
from app.db.session import SessionLocal
from app.models import Lead, RudraCallLog, RudraCallScript, RudraLeadOps, RudraWaMessage, RudraWaTemplate, User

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
    phone = f"98{int(tag, 16) % 100000000:08d}"
    user_ids: list[uuid.UUID] = []
    lead_ids: list[uuid.UUID] = []
    try:
        admin = User(email=f"rudra-m8-admin-{tag}@verify.rupeedial.in", full_name="Rudra M8 Admin", password_hash=hash_password(password), role="admin", is_active=True)
        partner = User(email=f"rudra-m8-dsa-{tag}@verify.rupeedial.in", full_name="Rudra M8 Partner", password_hash=hash_password(password), role="dsa", is_active=True)
        caller = User(email=f"rudra-m8-caller-{tag}@verify.rupeedial.in", full_name="Rudra M8 Caller", password_hash=hash_password(password), role="caller", is_active=True)
        db.add_all([admin, partner, caller])
        db.flush()
        user_ids = [admin.id, partner.id, caller.id]
        db.commit()

        partner_token = login(partner.email, password)
        status, _ = call("GET", "/api/rudra/telecalling", token=partner_token)
        check("partner cannot open telecalling", status == 403)
        status, _ = call("GET", "/api/rudra/whatsapp", token=partner_token)
        check("partner cannot open whatsapp desk", status == 403)

        token = login(admin.email, password)
        status, body = call("GET", "/api/rudra/adapters", token=token)
        adapters = json.loads(body) if status == 200 else {}
        check("calling adapter stays disabled", status == 200 and adapters.get("calling", {}).get("live") is False and adapters.get("calling", {}).get("provider_called") is False)
        check("whatsapp adapter stays disabled", adapters.get("whatsapp", {}).get("live") is False and adapters.get("whatsapp", {}).get("unofficial_automation") is False)

        status, body = call("POST", "/api/rudra/leads", token=token, payload={"applicant_name": f"M8 {tag}", "full_phone": phone, "city": "Pune", "loan_amount": 1500000, "product": "lap", "source": "rudra_manual", "consent": True})
        created = json.loads(body) if status == 200 else {}
        lead_id = (created.get("lead") or {}).get("id")
        check("consented rudra lead is stored", status == 200 and bool(lead_id))
        if lead_id:
            lead_ids.append(uuid.UUID(lead_id))

        status, body = call("GET", "/api/rudra/telecalling", token=token)
        desk = json.loads(body) if status == 200 else {}
        check("telecalling desk is live", status == 200 and desk.get("placed") is False)
        check("approved calling scripts are present", any(item.get("product") == "lap" for item in desk.get("scripts") or []))
        check("rudra lead appears in calling queue", any(item.get("id") == lead_id for item in desk.get("queue") or []))

        status, body = call("POST", f"/api/rudra/telecalling/{lead_id}/assign", token=token, payload={"caller_user_id": str(caller.id)})
        assigned = json.loads(body) if status == 200 else {}
        check("telecaller can be assigned", status == 200 and assigned.get("assigned_user_id") == str(caller.id))

        status, body = call("POST", f"/api/rudra/telecalling/{lead_id}/disposition", token=token, payload={"disposition": "interested", "note": f"m8-{tag}"})
        disposition = json.loads(body) if status == 200 else {}
        check("manual disposition does not place a call", status == 200 and disposition.get("disposition") == "interested" and disposition.get("placed") is False)

        status, body = call("POST", f"/api/rudra/telecalling/{lead_id}/mock", token=token)
        mock = json.loads(body) if status == 200 else {}
        check("mock session does not call provider", status == 200 and mock.get("session") == "mock" and mock.get("placed") is False and mock.get("provider_called") is False)

        status, body = call("POST", f"/api/rudra/telecalling/{lead_id}/call", token=token)
        check("automated call is blocked", status == 409)

        status, body = call("GET", "/api/rudra/whatsapp", token=token)
        wa = json.loads(body) if status == 200 else {}
        templates = wa.get("templates") or []
        check("approved whatsapp templates are present", status == 200 and any(item.get("status") == "approved" for item in templates))
        template_id = next((item["id"] for item in templates if item.get("kind") == "product" and item.get("product") == "lap"), None)

        status, body = call("POST", "/api/rudra/whatsapp/templates", token=token, payload={"kind": "campaign", "title": f"M8 draft {tag}", "body": "Internal campaign draft for manual review only."})
        draft_template = json.loads(body) if status == 200 else {}
        check("campaign template starts as draft", status == 200 and draft_template.get("status") == "draft")

        status, body = call("POST", "/api/rudra/whatsapp/drafts", token=token, payload={"lead_id": lead_id, "template_id": template_id})
        draft = json.loads(body) if status == 200 else {}
        check("whatsapp draft stays unsent", status == 200 and draft.get("status") == "pending" and draft.get("sent") is False)

        status, body = call("POST", f"/api/rudra/whatsapp/messages/{draft.get('id')}/copy", token=token)
        check("unapproved message cannot be copied", status == 409)

        status, body = call("POST", f"/api/rudra/whatsapp/messages/{draft.get('id')}/review", token=token, payload={"decision": "approved"})
        approved = json.loads(body) if status == 200 else {}
        check("approval queues without sending", status == 200 and approved.get("status") == "queued" and approved.get("sent") is False)

        status, body = call("POST", f"/api/rudra/whatsapp/messages/{draft.get('id')}/copy", token=token)
        copied = json.loads(body) if status == 200 else {}
        check("approved message can be copied", status == 200 and copied.get("manual_only") is True and copied.get("sent") is False and copied.get("copy_text"))

        status, body = call("POST", f"/api/rudra/whatsapp/messages/{draft.get('id')}/send", token=token)
        check("whatsapp send is blocked", status == 409)

        status, body = call("POST", f"/api/rudra/leads/{lead_id}/consent", token=token, payload={"consent": False, "opt_out": True, "reason": f"m8-{tag}"})
        check("opt-out can be stored on synthetic lead", status == 200)

        status, body = call("POST", "/api/rudra/whatsapp/drafts", token=token, payload={"lead_id": lead_id, "template_id": template_id})
        check("opted-out lead cannot get a whatsapp draft", status == 409)

        status, body = call("GET", "/api/call-queue", token=token)
        check("existing call queue still works", status == 200)
        status, body = call("GET", "/api/telephony/status", token=token)
        check("existing telephony status still works", status == 200)
        status, body = call("GET", "/api/cases", token=token)
        check("existing cases API still works", status == 200)
    finally:
        if lead_ids:
            db.query(RudraCallLog).filter(RudraCallLog.lead_id.in_(lead_ids)).delete(synchronize_session=False)
            db.query(RudraWaMessage).filter(RudraWaMessage.lead_id.in_(lead_ids)).delete(synchronize_session=False)
            db.query(RudraLeadOps).filter(RudraLeadOps.lead_id.in_(lead_ids)).delete(synchronize_session=False)
            db.query(Lead).filter(Lead.id.in_(lead_ids)).delete(synchronize_session=False)
        db.query(RudraWaTemplate).filter(RudraWaTemplate.title.ilike(f"%{tag}%")).delete(synchronize_session=False)
        db.query(RudraWaMessage).filter(RudraWaMessage.body.ilike(f"%M8 {tag}%")).delete(synchronize_session=False)
        if user_ids:
            db.query(RudraCallLog).filter(RudraCallLog.created_by.in_(user_ids)).delete(synchronize_session=False)
            db.query(RudraWaMessage).filter(RudraWaMessage.created_by.in_(user_ids)).delete(synchronize_session=False)
            db.query(User).filter(User.id.in_(user_ids)).delete(synchronize_session=False)
        db.commit()
        db.close()

    failed = [name for name, ok in checks if not ok]
    print(f"{len(checks) - len(failed)}/{len(checks)} passed")
    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
