"""Rule-based RUDRA chatbot. Works without a paid or local model."""

from __future__ import annotations

import re
import uuid
from datetime import datetime, timezone
from typing import Any

from sqlalchemy.orm import Session

from app.models import Lead, RudraConversation, RudraMemory, RudraMessage
from app.services.leads import mask_phone, normalize_phone
from app.services.rudra_knowledge import search_published
from app.services.rudra_leads import create_manual, find_duplicate
from app.services.rudra_local_ai import local_ai_status

DISCLAIMER = {
    "en": "This is general guidance. It is not loan approval, and no lender decision is promised.",
    "hi": "Yeh samanya jaankari hai. Yeh loan approval nahi hai, aur kisi lender ka faisla nahi bataya gaya.",
    "hinglish": "Yeh general guidance hai. Loan approval guarantee nahi hai.",
}


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def emi_amount(principal: float, annual_rate: float, months: int) -> dict[str, float]:
    if principal <= 0 or months <= 0:
        raise ValueError("Amount and tenure are required")
    monthly = annual_rate / 12 / 100
    if monthly == 0:
        emi = principal / months
    else:
        factor = (1 + monthly) ** months
        emi = principal * monthly * factor / (factor - 1)
    total = emi * months
    return {"emi": round(emi, 2), "total_repayment": round(total, 2), "interest": round(total - principal, 2)}


def _lang(value: str | None) -> str:
    raw = (value or "en").strip().lower()
    return raw if raw in DISCLAIMER else "en"


def _conversation(db: Session, conversation_id: str | None, language: str, phone: str) -> RudraConversation:
    if conversation_id:
        row = db.query(RudraConversation).filter(RudraConversation.id == uuid.UUID(conversation_id)).first()
        if row:
            return row
    row = RudraConversation(language=language, phone=phone, channel="chatbot")
    db.add(row)
    db.flush()
    return row


def _memory(db: Session, phone: str) -> RudraMemory | None:
    if not phone:
        return None
    row = db.query(RudraMemory).filter(RudraMemory.phone == phone).first()
    if row:
        return row
    row = RudraMemory(phone=phone)
    db.add(row)
    db.flush()
    return row


def _say(db: Session, conversation: RudraConversation, role: str, body: str) -> None:
    db.add(RudraMessage(conversation_id=conversation.id, role=role, body=body))


def chat(db: Session, payload: dict[str, Any]) -> dict[str, Any]:
    language = _lang(payload.get("language"))
    message = str(payload.get("message") or "").strip()
    if len(message) < 2:
        raise ValueError("Message is required")
    phone = normalize_phone(payload.get("phone")) if payload.get("phone") else ""
    conversation = _conversation(db, payload.get("conversation_id"), language, phone)
    if payload.get("consent"):
        conversation.consent = True
    if payload.get("product") in {"lap", "used_car"}:
        conversation.product = payload["product"]
    _say(db, conversation, "user", message)
    text = message.lower()
    reply = ""
    extras: dict[str, Any] = {"model_powered": False, "engine": "rule_based", "local_ai": local_ai_status()}

    if any(word in text for word in ("stop", "unsubscribe", "opt out", "mat bhejo")):
        conversation.opt_out = True
        reply = "You are opted out of further RUDRA messages on this conversation."
    elif conversation.opt_out:
        reply = "This conversation is opted out. No further outreach is stored as a marketing follow-up."
    elif any(word in text for word in ("human", "agent", "executive", "baat karni")):
        conversation.escalated = True
        reply = "A human support request is recorded. No call was placed."
    elif "emi" in text:
        amount = float(payload.get("amount") or 0)
        rate = float(payload.get("rate") or 0)
        months = int(payload.get("months") or 0)
        if amount and rate and months:
            calc = emi_amount(amount, rate, months)
            extras["emi"] = calc
            reply = f"Illustration EMI is ₹{calc['emi']:,.0f}. Total repayment ₹{calc['total_repayment']:,.0f}. This uses the figures you entered, not a lender quote."
        else:
            reply = "Share amount, annual rate and tenure in months for an EMI illustration. I will not invent a lender rate."
    elif any(word in text for word in ("eligib", "patrata", "qualify")):
        income = float(payload.get("monthly_income") or 0)
        amount = float(payload.get("amount") or 0)
        months = int(payload.get("months") or 60)
        if income and amount:
            illustration = emi_amount(amount, float(payload.get("rate") or 12), months)
            foir = round((illustration["emi"] / income) * 100, 1)
            extras["eligibility"] = {"foir_percent": foir, "status": "preliminary"}
            reply = f"Preliminary illustration only. EMI-to-income is {foir}%. This is not eligibility approval."
        else:
            reply = "For a preliminary illustration, share monthly income and loan amount. Final eligibility stays with the lender."
    elif any(word in text for word in ("document", "papers", "dastavez")):
        product = conversation.product or ("used_car" if "car" in text else "lap")
        hits = search_published(db, "document", product)
        reply = hits[0]["body"] if hits else "Published document checklist is not available yet. Typical papers include identity, income and product papers. The lender list can differ."
    elif any(word in text for word in ("status", "application", "aavedan")):
        if not conversation.consent or len(re.sub(r"\D", "", phone)) < 10:
            reply = "Application status needs consent and the same mobile number used on the enquiry."
        else:
            lead = find_duplicate(db, phone, conversation.product or "lap") or db.query(Lead).filter(Lead.full_phone == phone).first()
            if not lead:
                reply = "No matching enquiry was found for this verified number."
            else:
                extras["status"] = {"lead_id": str(lead.id), "status": lead.status, "product": lead.loan_type}
                reply = f"The enquiry on {mask_phone(phone)} is currently {lead.status}. This is CRM status, not a lender sanction."
    elif any(word in text for word in ("callback", "call back", "phone karo")):
        if not conversation.consent:
            reply = "Callback needs consent first."
        else:
            conversation.summary = (conversation.summary + " Callback requested.").strip()
            reply = "Callback request saved. No call was placed."
    elif any(word in text for word in ("apply", "lead", "enquiry", "chahiye")):
        if not conversation.consent or not phone:
            reply = "Lead capture needs consent and a mobile number."
        else:
            from app.models import User

            admin = db.query(User).filter(User.role == "admin").first()
            if not admin:
                reply = "Lead capture is unavailable until an admin account exists."
            else:
                result = create_manual(
                    db,
                    admin,
                    {
                        "applicant_name": payload.get("name") or "Chatbot enquiry",
                        "full_phone": phone,
                        "city": payload.get("city") or "Unknown",
                        "loan_amount": payload.get("amount") or 0,
                        "product": conversation.product or "lap",
                        "source": "rudra_chatbot",
                        "consent": True,
                    },
                )
                conversation.lead_id = uuid.UUID(result["lead"]["id"])
                reply = "Enquiry stored with consent." if not result["duplicate"] else "This number already has this product on file."
                extras["lead"] = result["lead"]
    else:
        product = conversation.product or ("used_car" if "car" in text else "lap" if "lap" in text or "property" in text else None)
        hits = search_published(db, message, product)
        if hits:
            reply = hits[0]["body"]
            extras["knowledge_id"] = hits[0]["id"]
        elif "compare" in text:
            reply = "LAP is secured against property. Used Car Loan is secured against the vehicle. Published comparison text appears after an admin approves a sourced article."
        else:
            reply = "I can explain LAP or Used Car Loan, calculate an EMI illustration, share a document checklist, or record a consented enquiry. I cannot guarantee approval."

    reply = f"{reply} {DISCLAIMER[language]}"
    _say(db, conversation, "assistant", reply)
    conversation.summary = reply[:400]
    conversation.updated_at = utcnow()
    memory = _memory(db, phone) if phone else None
    if memory:
        memory.product_preference = conversation.product or memory.product_preference
        memory.lead_id = conversation.lead_id or memory.lead_id
        memory.requirements = message[:500]
        memory.preferences = {"language": language, "consent": conversation.consent, "opt_out": conversation.opt_out}
    db.commit()
    return {
        "conversation_id": str(conversation.id),
        "reply": reply,
        "language": language,
        "escalated": conversation.escalated,
        "consent": conversation.consent,
        **extras,
    }


def list_conversations(db: Session) -> dict[str, Any]:
    rows = db.query(RudraConversation).order_by(RudraConversation.updated_at.desc()).limit(40).all()
    memory = db.query(RudraMemory).order_by(RudraMemory.updated_at.desc()).limit(40).all()
    return {
        "conversations": [
            {
                "id": str(row.id),
                "channel": row.channel,
                "language": row.language,
                "phone": mask_phone(row.phone) if row.phone else "",
                "product": row.product,
                "summary": row.summary,
                "escalated": row.escalated,
                "consent": row.consent,
                "opt_out": row.opt_out,
            }
            for row in rows
        ],
        "memory": [
            {
                "phone": mask_phone(row.phone),
                "product_preference": row.product_preference,
                "requirements": row.requirements,
                "pending_documents": row.pending_documents,
            }
            for row in memory
        ],
    }


def conversation_detail(db: Session, conversation_id: uuid.UUID) -> dict[str, Any]:
    row = db.query(RudraConversation).filter(RudraConversation.id == conversation_id).first()
    if not row:
        raise KeyError("Conversation not found")
    messages = db.query(RudraMessage).filter(RudraMessage.conversation_id == row.id).order_by(RudraMessage.created_at.asc()).all()
    return {
        "id": str(row.id),
        "messages": [{"role": item.role, "body": item.body} for item in messages],
        "summary": row.summary,
    }


def add_manual_note(db: Session, conversation_id: uuid.UUID, channel: str, note: str) -> dict[str, Any]:
    row = db.query(RudraConversation).filter(RudraConversation.id == conversation_id).first()
    if not row:
        raise KeyError("Conversation not found")
    if channel not in {"calling", "whatsapp", "manual"}:
        raise ValueError("Channel must be calling, whatsapp or manual")
    _say(db, row, channel, note)
    row.summary = note[:400]
    db.commit()
    return conversation_detail(db, conversation_id)
