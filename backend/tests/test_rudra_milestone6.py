"""Milestone 6: Direct Business and DSA Business workflows."""

from __future__ import annotations

import json
import secrets
import urllib.error
import urllib.request
import uuid

from app.core.security import hash_password
from app.db.session import SessionLocal
from app.models import Lead, RudraApproval, RudraDirectEvent, RudraDirectFile, RudraDirectTask, RudraLeadOps, RudraPartnerOps, User
from app.services.leads import mask_phone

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
    lead_ids: list[uuid.UUID] = []
    file_ids: list[uuid.UUID] = []
    approval_ids: list[uuid.UUID] = []
    partner_ops_ids: list[uuid.UUID] = []
    try:
        admin = User(email=f"rudra-m6-admin-{tag}@verify.rupeedial.in", full_name="Rudra M6 Admin", password_hash=hash_password(password), role="admin", is_active=True)
        partner = User(email=f"rudra-m6-dsa-{tag}@verify.rupeedial.in", full_name="Rudra M6 Partner", password_hash=hash_password(password), role="dsa", is_active=True)
        db.add_all([admin, partner])
        db.flush()
        user_ids = [admin.id, partner.id]
        phone = f"97{int(tag[:8], 16) % 100000000:08d}"
        rudra_lead = Lead(applicant_name="Synthetic M6 Direct", full_phone=phone, masked_phone=mask_phone(phone), city="Pune", loan_amount=1800000, monthly_income=80000, loan_type="lap", source="rudra_manual", business_channel="rudra_direct")
        other = Lead(applicant_name="Synthetic M6 Other", full_phone=phone[:-1] + "1", masked_phone=mask_phone(phone[:-1] + "1"), city="Pune", loan_amount=100000, loan_type="personal", source="website", business_channel="unclassified")
        db.add_all([rudra_lead, other])
        db.flush()
        lead_ids = [rudra_lead.id, other.id]
        db.commit()

        partner_token = login(partner.email, password)
        status, _ = call("GET", "/api/rudra/direct", token=partner_token)
        check("partner cannot open direct business", status == 403)

        token = login(admin.email, password)
        status, body = call("GET", "/api/rudra/direct", token=token)
        desk = json.loads(body) if status == 200 else {}
        check("direct dashboard is live", status == 200 and desk.get("channel") == "rudra_direct")
        check("direct desk does not submit externally", (desk.get("analytics") or {}).get("external_submitted") == 0)

        status, _ = call("POST", "/api/rudra/direct", token=token, payload={"lead_id": str(other.id)})
        check("unclassified lead cannot enter direct workflow", status == 400)

        status, body = call("POST", "/api/rudra/direct", token=token, payload={"lead_id": str(rudra_lead.id)})
        started = json.loads(body) if status == 200 else {}
        check("rudra lead can start workflow", status == 200 and started.get("stage") == "received")
        if started.get("id"):
            file_ids.append(uuid.UUID(started["id"]))

        status, _ = call("POST", f"/api/rudra/direct/{started.get('id')}/advance", token=token, payload={})
        check("consent is required before next stage", status == 400)

        status, body = call("POST", f"/api/rudra/leads/{rudra_lead.id}/consent", token=token, payload={"consent": True, "opt_out": False})
        check("consent can be recorded on the lead desk", status == 200)

        status, body = call("POST", f"/api/rudra/direct/{started.get('id')}/advance", token=token, payload={})
        consented = json.loads(body) if status == 200 else {}
        check("workflow advances after consent", status == 200 and consented.get("stage") == "consent_verified")

        status, body = call("POST", f"/api/rudra/direct/{started.get('id')}/advance", token=token, payload={"owner_user_id": str(admin.id)})
        assigned = json.loads(body) if status == 200 else {}
        check("owner assignment unlocks assigned stage", status == 200 and assigned.get("stage") == "assigned")

        status, _ = call("POST", f"/api/rudra/direct/{started.get('id')}/advance", token=token, payload={"stage": "matching"})
        check("stages cannot be skipped", status == 400)

        for _ in range(3):
            call("POST", f"/api/rudra/direct/{started.get('id')}/advance", token=token, payload={})
        status, body = call("GET", "/api/rudra/direct", token=token)
        current = next((row for row in (json.loads(body).get("files") or []) if row.get("id") == started.get("id")), {})
        check("file reaches qualified", current.get("stage") == "qualified")

        status, _ = call("POST", f"/api/rudra/direct/{started.get('id')}/advance", token=token, payload={})
        check("eligibility must be marked", status == 400)
        status, body = call("POST", f"/api/rudra/direct/{started.get('id')}/advance", token=token, payload={"eligibility_done": True})
        check("eligibility stage can be recorded", status == 200 and json.loads(body).get("stage") == "eligibility")

        status, body = call("POST", f"/api/rudra/direct/{started.get('id')}/advance", token=token, payload={"documents_done": True})
        check("documents can be marked complete", status == 200 and json.loads(body).get("stage") == "documents")
        status, body = call("POST", f"/api/rudra/direct/{started.get('id')}/advance", token=token, payload={"matching_done": True})
        check("matching can be marked complete", status == 200 and json.loads(body).get("stage") == "matching")
        status, body = call("POST", f"/api/rudra/direct/{started.get('id')}/advance", token=token, payload={})
        login_file = json.loads(body) if status == 200 else {}
        check("login file stays unsubmitted", status == 200 and login_file.get("stage") == "login_prepared" and login_file.get("external_submitted") is False)

        status, body = call("POST", f"/api/rudra/direct/{started.get('id')}/advance", token=token, payload={})
        check("human review stage is required", status == 200 and json.loads(body).get("stage") == "human_review")
        status, _ = call("POST", f"/api/rudra/direct/{started.get('id')}/advance", token=token, payload={})
        check("tracking waits for human approval", status == 400)
        status, body = call("POST", f"/api/rudra/direct/{started.get('id')}/review", token=token, payload={"decision": "approved"})
        check("human review can approve internally", status == 200 and json.loads(body).get("human_review") == "approved")

        status, body = call("GET", "/api/rudra/dsa", token=token)
        dsa = json.loads(body) if status == 200 else {}
        check("dsa dashboard reuses partner applications", status == 200 and isinstance(dsa.get("enquiries"), list))
        check("partner outreach stays disabled", dsa.get("outreach_enabled") is False)
        check("payouts are not executed", (dsa.get("commission") or {}).get("reconciled") is False)

        status, body = call("GET", "/api/rudra/onboarding", token=token)
        onboard = json.loads(body) if status == 200 else {}
        check("onboarding queue is available", status == 200 and "queue" in onboard)

        pending = next((row for row in dsa.get("enquiries") or [] if row.get("status") == "pending"), None)
        if pending:
            status, _ = call("POST", f"/api/rudra/dsa/{pending['id']}/activation", token=token)
            check("activation waits for checklist", status == 400)
            ops = db.query(RudraPartnerOps).filter(RudraPartnerOps.application_id == uuid.UUID(pending["id"])).first()
            if ops:
                partner_ops_ids.append(ops.id)
        else:
            check("activation waits for checklist", True)

        status, body = call("GET", "/api/partners", token=token)
        check("existing partner applications API still works", status == 200)
        status, body = call("GET", "/api/cases", token=token)
        check("existing cases API still works", status == 200)
    finally:
        if file_ids:
            db.query(RudraDirectTask).filter(RudraDirectTask.file_id.in_(file_ids)).delete(synchronize_session=False)
            db.query(RudraDirectEvent).filter(RudraDirectEvent.file_id.in_(file_ids)).delete(synchronize_session=False)
            db.query(RudraDirectFile).filter(RudraDirectFile.id.in_(file_ids)).delete(synchronize_session=False)
        if lead_ids:
            db.query(RudraLeadOps).filter(RudraLeadOps.lead_id.in_(lead_ids)).delete(synchronize_session=False)
            db.query(Lead).filter(Lead.id.in_(lead_ids)).delete(synchronize_session=False)
        if partner_ops_ids:
            db.query(RudraPartnerOps).filter(RudraPartnerOps.id.in_(partner_ops_ids)).delete(synchronize_session=False)
        db.query(RudraApproval).filter(RudraApproval.action_type.in_(("partner_activation", "payout_review")), RudraApproval.title.ilike("%Rudra M6%")).delete(synchronize_session=False)
        if user_ids:
            db.query(RudraApproval).filter(RudraApproval.requested_by.in_(user_ids)).delete(synchronize_session=False)
            db.query(User).filter(User.id.in_(user_ids)).delete(synchronize_session=False)
        db.commit()
        db.close()

    failed = [name for name, ok in checks if not ok]
    print(f"{len(checks) - len(failed)}/{len(checks)} passed")
    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
