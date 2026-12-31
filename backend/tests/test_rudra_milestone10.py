"""Milestone 10: complete internal end-to-end journey with synthetic records."""

from __future__ import annotations

import json
import secrets
import time
import urllib.error
import urllib.request
import uuid

from app.core.security import hash_password
from app.db.session import SessionLocal
from app.models import (
    CaseApplication,
    CommissionSnapshot,
    Lead,
    LedgerNote,
    LoanCase,
    PayoutAdjustment,
    RudraApproval,
    RudraAudit,
    RudraCalcRun,
    RudraCallLog,
    RudraCampaign,
    RudraCampaignExpense,
    RudraCampaignLead,
    RudraConversation,
    RudraDirectEvent,
    RudraDirectFile,
    RudraDirectTask,
    RudraDocEvent,
    RudraDocJob,
    RudraExpense,
    RudraHandoff,
    RudraKnowledge,
    RudraKnowledgeVersion,
    RudraLeadEvent,
    RudraLeadOps,
    RudraLeadTask,
    RudraLenderPolicy,
    RudraMatchRun,
    RudraMemory,
    RudraMessage,
    RudraReport,
    RudraSettings,
    RudraTask,
    RudraWaMessage,
    User,
)
from app.services.rudra_orchestrator import INTENTS

API = "http://127.0.0.1:8000"
PDF = b"""%PDF-1.1
1 0 obj<< /Type /Catalog /Pages 2 0 R >>endobj
2 0 obj<< /Type /Pages /Kids [3 0 R] /Count 1 >>endobj
3 0 obj<< /Type /Page /Parent 2 0 R /MediaBox [0 0 300 144] /Contents 4 0 R /Resources<< /Font<< /F1 5 0 R >> >> >>endobj
4 0 obj<< /Length 55 >>stream
BT /F1 12 Tf 20 100 Td (PAN ABCDE1234F salary) Tj ET
endstream
endobj
5 0 obj<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>endobj
trailer<< /Root 1 0 R >>
%%EOF
"""


def call(method: str, path: str, token: str | None = None, payload: dict | None = None, raw: bytes | None = None, headers: dict | None = None):
    hdrs = dict(headers or {})
    data = raw
    if token:
        hdrs["Authorization"] = f"Bearer {token}"
    if payload is not None:
        data = json.dumps(payload).encode()
        hdrs["Content-Type"] = "application/json"
    req = urllib.request.Request(API + path, data=data, headers=hdrs, method=method)
    try:
        with urllib.request.urlopen(req, timeout=40) as res:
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
    for _ in range(30):
        status, body = call("GET", f"/api/rudra/tasks/{task['id']}", token=token)
        current = json.loads(body) if status == 200 else current
        if current.get("status") not in {"queued", "running"}:
            return current
        time.sleep(0.3)
    return current


def multipart(fields: dict[str, str], filename: str, content: bytes, mime: str) -> tuple[bytes, str]:
    boundary = "----RudraM10Boundary"
    chunks: list[bytes] = []
    for key, value in fields.items():
        chunks.append(f"--{boundary}\r\nContent-Disposition: form-data; name=\"{key}\"\r\n\r\n{value}\r\n".encode())
    chunks.append(
        f"--{boundary}\r\nContent-Disposition: form-data; name=\"file\"; filename=\"{filename}\"\r\nContent-Type: {mime}\r\n\r\n".encode()
        + content
        + b"\r\n"
    )
    chunks.append(f"--{boundary}--\r\n".encode())
    return b"".join(chunks), f"multipart/form-data; boundary={boundary}"


def main() -> None:
    checks: list[tuple[str, bool]] = []

    def check(name: str, ok: bool) -> None:
        checks.append((name, bool(ok)))
        print(("PASS" if ok else "FAIL"), name)

    check("command keywords stay unchanged", [item[0] for item in INTENTS] == [
        "direct_report",
        "lead_conversion",
        "dsa_campaign",
        "pending_docs",
        "monthly_mis",
        "payout_recon",
        "campaign_review",
        "exception_scan",
    ])

    db = SessionLocal()
    tag = uuid.uuid4().hex[:8]
    password = secrets.token_urlsafe(16)
    phone = f"97{int(tag, 16) % 100000000:08d}"
    user_ids: list[uuid.UUID] = []
    lead_ids: list[uuid.UUID] = []
    campaign_ids: list[uuid.UUID] = []
    article_ids: list[uuid.UUID] = []
    conversation_ids: list[uuid.UUID] = []
    job_ids: list[uuid.UUID] = []
    policy_ids: list[uuid.UUID] = []
    file_ids: list[uuid.UUID] = []
    expense_ids: list[uuid.UUID] = []
    report_ids: list[uuid.UUID] = []
    case_ids: list[uuid.UUID] = []
    original_mode = "supervised"
    original_paused = False
    token = ""
    try:
        control = db.query(RudraSettings).filter(RudraSettings.id == 1).first()
        if control:
            original_mode = control.mode
            original_paused = bool(control.paused)

        admin = User(email=f"rudra-m10-admin-{tag}@verify.rupeedial.in", full_name="Rudra M10 Admin", password_hash=hash_password(password), role="admin", is_active=True)
        partner = User(email=f"rudra-m10-dsa-{tag}@verify.rupeedial.in", full_name="Rudra M10 Partner", password_hash=hash_password(password), role="dsa", is_active=True)
        db.add_all([admin, partner])
        db.flush()
        user_ids = [admin.id, partner.id]
        db.commit()

        partner_token = login(partner.email, password)
        status, _ = call("GET", "/api/rudra/overview", token=partner_token)
        check("partner cannot open command centre", status == 403)

        token = login(admin.email, password)
        status, body = call("GET", "/api/rudra/integrations", token=token)
        centre = json.loads(body) if status == 200 else {}
        providers = centre.get("providers") or []
        check("external credentials stay disconnected", status == 200 and centre.get("live_ads") is False and all(item.get("live") is False and item.get("provider_called") is False for item in providers))

        status, body = call(
            "POST",
            "/api/rudra/campaigns",
            token=token,
            payload={
                "name": f"M10 LAP {tag}",
                "product": "lap",
                "platform": "facebook",
                "budget": 10000,
                "target_leads": 10,
                "target_cpl": 400,
                "creative_brief": "Internal synthetic journey. Do not publish.",
            },
        )
        campaign = json.loads(body) if status == 200 else {}
        check("manual campaign draft is stored", status == 200 and campaign.get("status") == "draft")
        campaign_id = campaign.get("id")
        if campaign_id:
            campaign_ids.append(uuid.UUID(campaign_id))

        status, body = call("POST", f"/api/rudra/campaigns/{campaign_id}/publish", token=token)
        published = json.loads(body) if status == 200 else {}
        check("campaign publish does not start live ads", status == 200 and published.get("published") is False and published.get("live_ads") is False)

        csv_text = "applicant_name,full_phone,email,city,state,product,loan_amount,consent\n"
        csv_text += f"Synthetic M10 {tag},{phone},m10{tag}@verify.rupeedial.in,Pune,MH,lap,1800000,yes\n"
        csv_text += f"No Consent {tag},96{int(tag, 16) % 100000000:08d},bad,Pune,MH,lap,100000,no\n"
        raw, ctype = multipart({}, "leads.csv", csv_text.encode(), "text/csv")
        status, body = call("POST", f"/api/rudra/campaigns/{campaign_id}/import", token=token, raw=raw, headers={"Content-Type": ctype})
        imported = json.loads(body) if status == 200 else {}
        check("csv import stores consented lead", status == 200 and imported.get("imported") == 1)
        check("csv import rejects missing consent", any("Consent" in (row.get("reason") or "") for row in imported.get("rejected") or []))

        status, body = call("POST", f"/api/rudra/campaigns/{campaign_id}/import", token=token, raw=raw, headers={"Content-Type": ctype})
        again = json.loads(body) if status == 200 else {}
        check("duplicate csv row is detected", status == 200 and again.get("duplicates") == 1)

        db.expire_all()
        lead = db.query(Lead).filter(Lead.full_phone.contains(phone[-10:])).first()
        check("imported lead is attributed to rudra", lead is not None and "rudra" in (lead.source or "") and lead.is_marketplace is False)
        lead_id = str(lead.id) if lead else ""
        if lead:
            lead_ids.append(lead.id)

        status, body = call("POST", f"/api/rudra/leads/{lead_id}/consent", token=token, payload={"consent": True, "opt_out": False})
        consented = json.loads(body) if status == 200 else {}
        check("consent is verified on the lead desk", status == 200 and consented.get("consent") is True)

        status, body = call("POST", f"/api/rudra/leads/{lead_id}/assign", token=token, payload={"user_id": str(admin.id)})
        assigned = json.loads(body) if status == 200 else {}
        check("lead can be assigned", status == 200 and assigned.get("assigned_user_id") == str(admin.id))

        status, body = call("GET", f"/api/rudra/leads?q={phone[-10:]}", token=token)
        desk = json.loads(body) if status == 200 else {}
        row = next((item for item in desk.get("leads") or [] if item.get("id") == lead_id), {})
        check("lead qualification uses enquiry score", status == 200 and row.get("score") in {"cold", "warm", "hot"} and isinstance(row.get("score_points"), int))

        status, body = call(
            "POST",
            "/api/rudra/knowledge",
            token=token,
            payload={
                "product": "lap",
                "category": "faq",
                "title": f"Synthetic M10 FAQ {tag}",
                "body": "LAP is a secured loan against eligible property. Approval is never guaranteed.",
                "source_ref": f"m10-{tag}",
            },
        )
        article = json.loads(body) if status == 200 else {}
        if article.get("id"):
            article_ids.append(uuid.UUID(article["id"]))
        status, body = call("POST", f"/api/rudra/knowledge/{article.get('id')}/publish", token=token)
        check("sourced knowledge can be published", status == 200 and json.loads(body).get("status") == "published")

        status, body = call("POST", "/api/public/rudra-chat", payload={"message": "Explain LAP", "language": "hinglish", "product": "lap"})
        chat = json.loads(body) if status == 200 else {}
        check("knowledge chatbot answers without a paid model", status == 200 and chat.get("engine") == "rule_based" and chat.get("model_powered") is False)
        if chat.get("conversation_id"):
            conversation_ids.append(uuid.UUID(chat["conversation_id"]))

        status, body = call("POST", "/api/rudra/calculators", token=token, payload={"kind": "eligibility", "product": "lap", "amount": 1800000, "monthly_income": 80000, "existing_emi": 10000, "asset_value": 4000000})
        eligible = json.loads(body) if status == 200 else {}
        check("preliminary eligibility is calculated", status == 200 and eligible.get("eligible_amount", 0) > 0 and eligible.get("disclaimer"))

        status, body = call("GET", f"/api/rudra/documents/completeness?product=lap&lead_id={lead_id}", token=token)
        checklist = json.loads(body) if status == 200 else {}
        check("document checklist is available", status == 200 and len(checklist.get("required") or []) >= 5 and isinstance(checklist.get("missing"), list))

        raw, ctype = multipart({"product": "lap", "doc_slug": "pan_card", "lead_id": lead_id}, "pan.pdf", PDF, "application/pdf")
        status, body = call("POST", "/api/rudra/documents", token=token, raw=raw, headers={"Content-Type": ctype})
        uploaded = json.loads(body) if status == 200 else {}
        check("ocr review does not claim authenticity", status == 200 and uploaded.get("authenticity_claimed") is False)
        if uploaded.get("id"):
            job_ids.append(uuid.UUID(uploaded["id"]))
        status, body = call("POST", f"/api/rudra/documents/{uploaded.get('id')}/review", token=token, payload={"status": "verified", "notes": f"m10-{tag}"})
        reviewed = json.loads(body) if status == 200 else {}
        check("human document review is stored", status == 200 and reviewed.get("status") == "verified" and reviewed.get("ocr_is_authenticity") is False)

        status, body = call("POST", "/api/rudra/lenders", token=token, payload={"lender_name": f"Synthetic M10 Bank {tag}", "product": "lap", "min_amount": 500000, "max_amount": 5000000, "max_ltv": 60, "max_foir": 55, "min_income": 30000, "tenure_min": 36, "tenure_max": 180, "cities": ["Pune"], "source_ref": f"m10-{tag}"})
        policy = json.loads(body) if status == 200 else {}
        if policy.get("id"):
            policy_ids.append(uuid.UUID(policy["id"]))
        status, _ = call("POST", f"/api/rudra/lenders/{policy.get('id')}/publish", token=token)
        check("sourced lender policy can be published", status == 200)
        status, body = call("POST", "/api/rudra/lenders/match", token=token, payload={"product": "lap", "amount": 1800000, "monthly_income": 80000, "existing_emi": 10000, "asset_value": 4000000, "city": "Pune", "months": 120})
        matched = json.loads(body) if status == 200 else {}
        hit = next((item for item in matched.get("results") or [] if item.get("policy_id") == policy.get("id")), None)
        check("lender matching stays advisory", status == 200 and hit is not None and matched.get("final_decision") is False)

        status, body = call("POST", "/api/cases", token=token, payload={"loan_type": "LAP", "client_name": f"Synthetic M10 {tag}", "client_phone": phone, "loan_amount": 1800000, "bank_name": f"Synthetic M10 Bank {tag}"})
        case = json.loads(body) if status == 200 else {}
        check("loan case can be prepared internally", status == 200 and case.get("stage") == "draft" and case.get("id"))
        if case.get("id"):
            case_ids.append(uuid.UUID(case["id"]))

        status, body = call("POST", "/api/rudra/direct", token=token, payload={"lead_id": lead_id})
        started = json.loads(body) if status == 200 else {}
        check("direct business tracking starts", status == 200 and started.get("stage") == "received")
        if started.get("id"):
            file_ids.append(uuid.UUID(started["id"]))
        call("POST", f"/api/rudra/direct/{started.get('id')}/advance", token=token, payload={})
        call("POST", f"/api/rudra/direct/{started.get('id')}/advance", token=token, payload={"owner_user_id": str(admin.id)})
        for _ in range(3):
            call("POST", f"/api/rudra/direct/{started.get('id')}/advance", token=token, payload={})
        call("POST", f"/api/rudra/direct/{started.get('id')}/advance", token=token, payload={"eligibility_done": True})
        call("POST", f"/api/rudra/direct/{started.get('id')}/advance", token=token, payload={"documents_done": True})
        call("POST", f"/api/rudra/direct/{started.get('id')}/advance", token=token, payload={"matching_done": True})
        status, body = call("POST", f"/api/rudra/direct/{started.get('id')}/advance", token=token, payload={})
        login_file = json.loads(body) if status == 200 else {}
        check("login file stays unsubmitted", status == 200 and login_file.get("stage") == "login_prepared" and login_file.get("external_submitted") is False)
        call("POST", f"/api/rudra/direct/{started.get('id')}/advance", token=token, payload={})
        status, _ = call("POST", f"/api/rudra/direct/{started.get('id')}/advance", token=token, payload={})
        check("direct tracking waits for human approval", status == 400)
        status, body = call("POST", f"/api/rudra/direct/{started.get('id')}/review", token=token, payload={"decision": "approved"})
        check("human review can approve internally", status == 200 and json.loads(body).get("human_review") == "approved")

        status, body = call("GET", "/api/rudra/dsa", token=token)
        dsa = json.loads(body) if status == 200 else {}
        check("dsa business tracking is available", status == 200 and isinstance(dsa.get("enquiries"), list) and dsa.get("outreach_enabled") is False)
        check("dsa payouts are not executed", (dsa.get("commission") or {}).get("reconciled") is False)

        status, body = call("POST", "/api/rudra/ledger", token=token, payload={"category": "calling", "amount": 750, "channel": "rudra_direct", "note": f"m10-{tag}"})
        expense = json.loads(body) if status == 200 else {}
        check("expense recording starts pending", status == 200 and expense.get("status") == "pending" and expense.get("paid") is False)
        if expense.get("id"):
            expense_ids.append(uuid.UUID(expense["id"]))
        status, body = call("POST", f"/api/rudra/ledger/{expense.get('id')}/review", token=token, payload={"decision": "approved"})
        approved = json.loads(body) if status == 200 else {}
        check("expense approval does not pay", status == 200 and approved.get("status") == "approved" and approved.get("paid") is False)

        status, body = call("GET", "/api/rudra/finance", token=token)
        finance = json.loads(body) if status == 200 else {}
        check("commission and profitability stay internal", status == 200 and finance.get("payments_executed") is False and "commission_revenue" in finance)
        status, body = call("GET", "/api/rudra/ledger", token=token)
        book = json.loads(body) if status == 200 else {}
        check("channel profitability is reported", status == 200 and len((book.get("profitability") or {}).get("channels") or []) == 4)

        status, body = call("POST", "/api/rudra/reports", token=token, payload={"kind": "monthly_mis"})
        report = json.loads(body) if status == 200 else {}
        check("internal mis is generated", status == 200 and (report.get("payload") or {}).get("calculation") == "deterministic")
        if report.get("id"):
            report_ids.append(uuid.UUID(report["id"]))

        status, body = call("GET", "/api/rudra/telecalling", token=token)
        calling = json.loads(body) if status == 200 else {}
        check("telecalling stays unplaced", status == 200 and calling.get("placed") is False)
        status, body = call("POST", f"/api/rudra/telecalling/{lead_id}/mock", token=token)
        mock = json.loads(body) if status == 200 else {}
        check("mock call does not reach a provider", status == 200 and mock.get("provider_called") is False and mock.get("placed") is False)
        status, _ = call("POST", f"/api/rudra/telecalling/{lead_id}/call", token=token)
        check("live call is blocked", status == 409)

        status, body = call("GET", "/api/rudra/whatsapp", token=token)
        wa = json.loads(body) if status == 200 else {}
        template_id = next((item["id"] for item in wa.get("templates") or [] if item.get("kind") == "product" and item.get("product") == "lap" and item.get("status") == "approved"), None)
        status, body = call("POST", "/api/rudra/whatsapp/drafts", token=token, payload={"lead_id": lead_id, "template_id": template_id})
        draft = json.loads(body) if status == 200 else {}
        check("whatsapp draft stays unsent", status == 200 and draft.get("sent") is False)
        status, _ = call("POST", f"/api/rudra/whatsapp/messages/{draft.get('id')}/send", token=token)
        check("whatsapp send is blocked", status == 409)

        status, body = call("POST", "/api/rudra/commands", token=token, payload={"command": "Analyze lead conversion"})
        task = wait_task(token, json.loads(body) if status == 200 else {})
        check("agent task executes internally", status == 200 and task.get("status") == "completed")

        status, body = call("POST", "/api/rudra/commands", token=token, payload={"command": "Prepare a DSA onboarding campaign"})
        held = json.loads(body) if status == 200 else {}
        check("restricted command waits for approval", status == 200 and held.get("status") == "awaiting_approval")
        status, body = call("POST", f"/api/rudra/approvals/{held.get('approval_id')}", token=token, payload={"decision": "approved", "reason": f"m10-{tag}"})
        decided = json.loads(body) if status == 200 else {}
        check("approval does not send or pay", status == 200 and (decided.get("execution_result") or {}).get("external_action") is False)

        status, body = call("GET", "/api/rudra/audit", token=token)
        audit = json.loads(body) if status == 200 else {}
        check("audit log is stored", status == 200 and len(audit.get("events") or []) >= 1)

        status, body = call("POST", "/api/rudra/settings", token=token, payload={"paused": True})
        check("emergency pause can be saved", status == 200 and json.loads(body).get("paused") is True)
        status, body = call("POST", "/api/rudra/commands", token=token, payload={"command": "Generate monthly MIS"})
        paused_task = json.loads(body) if status == 200 else {}
        check("paused command does not complete", paused_task.get("status") == "paused")
        status, body = call("POST", "/api/rudra/leads", token=token, payload={"applicant_name": "Paused", "full_phone": f"95{int(tag, 16) % 100000000:08d}", "product": "lap", "consent": True})
        check("paused lead desk is blocked", status in {403, 409})
        call("POST", "/api/rudra/settings", token=token, payload={"paused": original_paused, "mode": original_mode})

        status, body = call("GET", "/api/rudra/overview", token=token)
        overview = json.loads(body) if status == 200 else {}
        check("dashboard updates from live data", status == 200 and overview.get("live_business_data") is True and isinstance((overview.get("metrics") or {}).get("total_leads"), int))
        check("dashboard keeps external actions off", overview.get("external_actions_enabled") is False and (overview.get("finance") or {}).get("payments_executed") is False)

        status, _ = call("GET", "/api/cases", token=token)
        check("existing cases API still works", status == 200)
        status, _ = call("GET", "/api/partners", token=token)
        check("existing partner applications API still works", status == 200)
        status, _ = call("GET", "/api/call-queue", token=token)
        check("existing call queue still works", status == 200)
    finally:
        if token:
            call("POST", "/api/rudra/settings", token=token, payload={"paused": original_paused, "mode": original_mode})
        if case_ids:
            db.query(CaseApplication).filter(CaseApplication.loan_case_id.in_(case_ids)).delete(synchronize_session=False)
            db.query(LedgerNote).filter(LedgerNote.loan_case_id.in_(case_ids)).delete(synchronize_session=False)
            db.query(CommissionSnapshot).filter(CommissionSnapshot.loan_case_id.in_(case_ids)).delete(synchronize_session=False)
            db.query(PayoutAdjustment).filter(PayoutAdjustment.loan_case_id.in_(case_ids)).delete(synchronize_session=False)
            db.query(LoanCase).filter(LoanCase.id.in_(case_ids)).delete(synchronize_session=False)
        if file_ids:
            db.query(RudraDirectTask).filter(RudraDirectTask.file_id.in_(file_ids)).delete(synchronize_session=False)
            db.query(RudraDirectEvent).filter(RudraDirectEvent.file_id.in_(file_ids)).delete(synchronize_session=False)
            db.query(RudraDirectFile).filter(RudraDirectFile.id.in_(file_ids)).delete(synchronize_session=False)
        if job_ids:
            db.query(RudraDocEvent).filter(RudraDocEvent.job_id.in_(job_ids)).delete(synchronize_session=False)
            db.query(RudraDocJob).filter(RudraDocJob.id.in_(job_ids)).delete(synchronize_session=False)
        if policy_ids:
            db.query(RudraLenderPolicy).filter(RudraLenderPolicy.id.in_(policy_ids)).delete(synchronize_session=False)
        if conversation_ids:
            db.query(RudraMessage).filter(RudraMessage.conversation_id.in_(conversation_ids)).delete(synchronize_session=False)
            db.query(RudraConversation).filter(RudraConversation.id.in_(conversation_ids)).delete(synchronize_session=False)
        if article_ids:
            db.query(RudraKnowledgeVersion).filter(RudraKnowledgeVersion.article_id.in_(article_ids)).delete(synchronize_session=False)
            db.query(RudraKnowledge).filter(RudraKnowledge.id.in_(article_ids)).delete(synchronize_session=False)
        if campaign_ids:
            db.query(RudraCampaignLead).filter(RudraCampaignLead.campaign_id.in_(campaign_ids)).delete(synchronize_session=False)
            db.query(RudraCampaignExpense).filter(RudraCampaignExpense.campaign_id.in_(campaign_ids)).delete(synchronize_session=False)
            db.query(RudraCampaign).filter(RudraCampaign.id.in_(campaign_ids)).delete(synchronize_session=False)
        if lead_ids:
            db.query(RudraCallLog).filter(RudraCallLog.lead_id.in_(lead_ids)).delete(synchronize_session=False)
            db.query(RudraWaMessage).filter(RudraWaMessage.lead_id.in_(lead_ids)).delete(synchronize_session=False)
            db.query(RudraLeadTask).filter(RudraLeadTask.lead_id.in_(lead_ids)).delete(synchronize_session=False)
            db.query(RudraLeadEvent).filter(RudraLeadEvent.lead_id.in_(lead_ids)).delete(synchronize_session=False)
            db.query(RudraLeadOps).filter(RudraLeadOps.lead_id.in_(lead_ids)).delete(synchronize_session=False)
            db.query(Lead).filter(Lead.id.in_(lead_ids)).delete(synchronize_session=False)
        db.query(RudraExpense).filter(RudraExpense.note.ilike(f"%m10-{tag}%")).delete(synchronize_session=False)
        if expense_ids:
            db.query(RudraExpense).filter(RudraExpense.id.in_(expense_ids)).delete(synchronize_session=False)
        if report_ids:
            db.query(RudraReport).filter(RudraReport.id.in_(report_ids)).delete(synchronize_session=False)
        db.query(RudraMemory).filter(RudraMemory.requirements.ilike("%Explain LAP%")).delete(synchronize_session=False)
        if user_ids:
            task_ids = [row.id for row in db.query(RudraTask).filter(RudraTask.created_by.in_(user_ids)).all()]
            if task_ids:
                db.query(RudraHandoff).filter(RudraHandoff.from_task_id.in_(task_ids)).delete(synchronize_session=False)
                db.query(RudraHandoff).filter(RudraHandoff.to_task_id.in_(task_ids)).delete(synchronize_session=False)
                db.query(RudraApproval).filter(RudraApproval.task_id.in_(task_ids)).delete(synchronize_session=False)
            db.query(RudraTask).filter(RudraTask.created_by.in_(user_ids)).delete(synchronize_session=False)
            db.query(RudraApproval).filter(RudraApproval.requested_by.in_(user_ids)).delete(synchronize_session=False)
            db.query(RudraAudit).filter(RudraAudit.actor_user_id.in_(user_ids)).delete(synchronize_session=False)
            db.query(RudraCalcRun).filter(RudraCalcRun.actor_user_id.in_(user_ids)).delete(synchronize_session=False)
            db.query(RudraMatchRun).filter(RudraMatchRun.actor_user_id.in_(user_ids)).delete(synchronize_session=False)
            db.query(RudraReport).filter(RudraReport.created_by.in_(user_ids)).delete(synchronize_session=False)
            db.query(User).filter(User.id.in_(user_ids)).delete(synchronize_session=False)
        db.commit()
        db.close()

    failed = [name for name, ok in checks if not ok]
    print(f"{len(checks) - len(failed)}/{len(checks)} passed")
    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
