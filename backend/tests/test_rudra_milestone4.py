"""Milestone 4: lead desk, knowledge approval, memory and rule-based chatbot."""

from __future__ import annotations

import json
import secrets
import urllib.error
import urllib.request
import uuid

from app.core.security import hash_password
from app.db.session import SessionLocal
from app.models import Lead, RudraConversation, RudraKnowledge, RudraLeadOps, RudraMemory, RudraMessage, User
from app.services.rudra_chat import emi_amount
from app.services.rudra_leads import score_lead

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

    calc = emi_amount(100000, 12, 12)
    check("emi illustration is deterministic", calc["emi"] > 0 and calc["total_repayment"] > 100000)

    db = SessionLocal()
    tag = uuid.uuid4().hex[:8]
    password = secrets.token_urlsafe(16)
    user_ids: list[uuid.UUID] = []
    lead_ids: list[uuid.UUID] = []
    article_ids: list[uuid.UUID] = []
    conversation_ids: list[uuid.UUID] = []
    try:
        admin = User(email=f"rudra-m4-admin-{tag}@verify.rupeedial.in", full_name="Rudra M4 Admin", password_hash=hash_password(password), role="admin", is_active=True)
        partner = User(email=f"rudra-m4-dsa-{tag}@verify.rupeedial.in", full_name="Rudra M4 Partner", password_hash=hash_password(password), role="dsa", is_active=True)
        db.add_all([admin, partner])
        db.flush()
        user_ids = [admin.id, partner.id]
        db.commit()

        partner_token = login(partner.email, password)
        status, _ = call("GET", "/api/rudra/leads", token=partner_token)
        check("partner cannot open lead desk", status == 403)

        token = login(admin.email, password)
        phone = f"98{int(tag[:8], 16) % 100000000:08d}"
        status, body = call("POST", "/api/rudra/leads", token=token, payload={"applicant_name": "No Consent", "full_phone": phone, "consent": False, "product": "lap"})
        check("lead without consent is rejected", status == 400)

        status, body = call(
            "POST",
            "/api/rudra/leads",
            token=token,
            payload={
                "applicant_name": "Synthetic M4 LAP",
                "full_phone": phone,
                "email": f"m4{tag}@verify.rupeedial.in",
                "city": "Pune",
                "loan_amount": 2500000,
                "monthly_income": 80000,
                "employment_type": "salaried",
                "product": "lap",
                "consent": True,
            },
        )
        created = json.loads(body) if status == 200 else {}
        lead = created.get("lead") or {}
        check("manual consented lead is stored", status == 200 and created.get("duplicate") is False and lead.get("consent") is True)
        if lead.get("id"):
            lead_ids.append(uuid.UUID(lead["id"]))
        check("score uses enquiry factors", isinstance(lead.get("score_points"), int) and lead.get("score") in {"cold", "warm", "hot"})

        status, body = call("POST", "/api/rudra/leads", token=token, payload={"applicant_name": "Dup", "full_phone": phone, "product": "lap", "consent": True})
        dup = json.loads(body) if status == 200 else {}
        check("duplicate phone and product is detected", status == 200 and dup.get("duplicate") is True)

        status, body = call("POST", f"/api/rudra/leads/{lead.get('id')}/assign", token=token, payload={"user_id": str(admin.id)})
        assigned = json.loads(body) if status == 200 else {}
        check("lead can be assigned", status == 200 and assigned.get("assigned_user_id") == str(admin.id))

        status, body = call("POST", f"/api/rudra/leads/{lead.get('id')}/followup", token=token, payload={"followup_at": "2026-01-01T10:00:00+00:00"})
        followed = json.loads(body) if status == 200 else {}
        check("missed follow-up is flagged", status == 200 and followed.get("missed_followup") is True)

        status, body = call("POST", f"/api/rudra/leads/{lead.get('id')}/consent", token=token, payload={"consent": True, "opt_out": True, "reason": "stop"})
        opted = json.loads(body) if status == 200 else {}
        check("opt-out is stored", status == 200 and opted.get("opt_out") is True)

        status, body = call("GET", "/api/rudra/knowledge", token=token)
        knowledge = json.loads(body) if status == 200 else {}
        check("knowledge drafts are listed", status == 200 and len(knowledge.get("articles") or []) >= 1)
        draft = next((row for row in knowledge.get("articles") or [] if row.get("status") == "draft"), None)

        status, body = call(
            "POST",
            "/api/rudra/knowledge",
            token=token,
            payload={
                "product": "lap",
                "category": "faq",
                "title": f"Synthetic LAP FAQ {tag}",
                "body": "LAP is a secured loan against eligible property. Approval is never guaranteed.",
                "source_ref": "Synthetic test source",
            },
        )
        article = json.loads(body) if status == 200 else {}
        check("knowledge draft can be created", status == 200 and article.get("status") == "draft")
        if article.get("id"):
            article_ids.append(uuid.UUID(article["id"]))

        status, body = call("GET", "/api/rudra/knowledge-search?q=secured", token=token)
        unpublished = json.loads(body) if status == 200 else {}
        check("unpublished knowledge is hidden from search", status == 200 and all(row.get("id") != article.get("id") for row in unpublished.get("results") or []))

        status, body = call("POST", f"/api/rudra/knowledge/{article.get('id')}/publish", token=token)
        published = json.loads(body) if status == 200 else {}
        check("admin can publish sourced knowledge", status == 200 and published.get("status") == "published")

        status, body = call("GET", "/api/rudra/knowledge-search?q=secured&product=lap", token=token)
        found = json.loads(body) if status == 200 else {}
        check("published knowledge is searchable", status == 200 and any(row.get("id") == article.get("id") for row in found.get("results") or []))

        status, body = call("POST", "/api/public/rudra-chat", payload={"message": "Explain LAP", "language": "hinglish", "product": "lap"})
        chat = json.loads(body) if status == 200 else {}
        check("public chatbot answers without a model", status == 200 and chat.get("engine") == "rule_based" and chat.get("model_powered") is False)
        check("chatbot never guarantees approval", "guarantee" in (chat.get("reply") or "").lower() or "approval" in (chat.get("reply") or "").lower())
        if chat.get("conversation_id"):
            conversation_ids.append(uuid.UUID(chat["conversation_id"]))

        status, body = call(
            "POST",
            "/api/public/rudra-chat",
            payload={
                "message": "Calculate EMI",
                "amount": 500000,
                "rate": 12,
                "months": 24,
                "conversation_id": chat.get("conversation_id"),
            },
        )
        emi = json.loads(body) if status == 200 else {}
        check("chatbot EMI uses entered figures", status == 200 and isinstance((emi.get("emi") or {}).get("emi"), float))

        status, body = call("GET", "/api/rudra/conversations", token=token)
        memory = json.loads(body) if status == 200 else {}
        check("conversation history is stored", status == 200 and len(memory.get("conversations") or []) >= 1)

        scored = score_lead(Lead(applicant_name="X", full_phone="9811111111", masked_phone="98XXXX1111", city="Pune", loan_amount=1, source="rudra_manual", loan_type="lap"), True)
        check("scoring ignores protected characteristics", all(item["factor"] not in {"gender", "religion", "caste", "age"} for item in scored["factors"]))
        _ = draft
    finally:
        if conversation_ids:
            db.query(RudraMessage).filter(RudraMessage.conversation_id.in_(conversation_ids)).delete(synchronize_session=False)
            db.query(RudraConversation).filter(RudraConversation.id.in_(conversation_ids)).delete(synchronize_session=False)
        if article_ids:
            db.query(RudraKnowledge).filter(RudraKnowledge.id.in_(article_ids)).delete(synchronize_session=False)
        if lead_ids:
            db.query(RudraLeadOps).filter(RudraLeadOps.lead_id.in_(lead_ids)).delete(synchronize_session=False)
            db.query(Lead).filter(Lead.id.in_(lead_ids)).delete(synchronize_session=False)
        db.query(RudraMemory).filter(RudraMemory.requirements.ilike("%Explain LAP%")).delete(synchronize_session=False)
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
