from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.auth import current_user
from app.db import get_db
from app.meta import meta_status
from app.models import (
    Approval,
    Audit,
    CallLog,
    Campaign,
    Conversation,
    DocumentJob,
    Expense,
    Knowledge,
    Lead,
    LenderPolicy,
    MetaEvent,
    Task,
    User,
    WaDraft,
)
from app.orchestrator import MODES, enqueue, settings_row

router = APIRouter(prefix="/api/rudra")

REQUIRED_DOCS = {
    "lap": [
        {"slug": "pan_card", "label": "PAN card"},
        {"slug": "aadhaar", "label": "Aadhaar"},
        {"slug": "income_proof", "label": "Income proof"},
        {"slug": "property_papers", "label": "Property papers"},
        {"slug": "bank_statement", "label": "Bank statement"},
    ],
    "used_car": [
        {"slug": "pan_card", "label": "PAN card"},
        {"slug": "aadhaar", "label": "Aadhaar"},
        {"slug": "income_proof", "label": "Income proof"},
        {"slug": "rc_copy", "label": "RC copy"},
        {"slug": "bank_statement", "label": "Bank statement"},
    ],
}

AGENTS = [
    ("campaign", "Campaign Agent"),
    ("lead", "Lead Agent"),
    ("calling", "Calling Agent"),
    ("loan", "Loan Processing Agent"),
    ("document", "Document Agent"),
    ("lender", "Lender Matching Agent"),
    ("login", "Login Desk Agent"),
    ("approval", "Approval Agent"),
    ("finance", "Finance Agent"),
    ("mis", "MIS Agent"),
]


def mask_phone(phone: str) -> str:
    digits = "".join(ch for ch in phone if ch.isdigit())
    if len(digits) < 4:
        return "XXXX"
    return f"{'X' * max(len(digits) - 4, 0)}{digits[-4:]}"


def age_days(created_at: datetime | None) -> int:
    if not created_at:
        return 0
    now = datetime.now(timezone.utc)
    stamp = created_at if created_at.tzinfo else created_at.replace(tzinfo=timezone.utc)
    return max((now - stamp).days, 0)


def desk_lead(row: Lead) -> dict:
    return {
        "id": row.id,
        "applicant_name": row.applicant_name,
        "masked_phone": mask_phone(row.phone),
        "city": row.city,
        "product": row.product,
        "source": "meta",
        "score": row.score,
        "score_points": row.score_points,
        "assigned_user_id": row.assigned_to or None,
        "consent": row.consent,
        "opt_out": row.opt_out,
        "followup_at": None,
        "age_days": age_days(row.created_at),
        "missed_followup": False,
        "converted": row.stage in {"login", "disbursed"},
    }


def campaign_row(row: Campaign, leads: list[Lead]) -> dict:
    related = [lead for lead in leads if lead.campaign_ext_id and lead.campaign_ext_id == row.campaign_ext_id]
    qualified = sum(1 for lead in related if lead.score in {"hot", "warm"})
    return {
        "id": row.id,
        "name": row.name,
        "product": row.product,
        "platform": row.platform,
        "status": row.status,
        "budget": row.budget,
        "target_leads": 0,
        "target_cpl": 0,
        "creative_brief": "",
        "campaign_ext_id": row.campaign_ext_id,
        "adset_id": "",
        "ad_id": "",
        "actual_spend": None,
        "spend_source": "unavailable",
        "raw_leads": len(related),
        "qualified_leads": qualified,
        "loan_logins": 0,
        "disbursements": 0,
        "commission_revenue": 0,
        "cost_per_lead": None,
        "cost_per_qualified_lead": None,
        "profitability": None,
        "budget_utilization": None,
        "impressions": None,
        "clicks": None,
    }


def task_out(row: Task) -> dict:
    parsed = (row.result or {}).get("parsed") or {}
    return {
        "id": row.id,
        "command_text": row.command_text,
        "intent": row.intent,
        "agent_id": parsed.get("agent_id") or "mis",
        "channel": parsed.get("channel") or "company",
        "status": row.status,
        "requires_approval": row.status == "awaiting_approval",
        "approval_id": None,
        "result": row.result or {},
        "error": None,
        "retry_count": 0,
        "cost_units": 0,
        "parent_task_id": None,
        "handoff_from_agent": None,
        "created_at": row.created_at.isoformat() if row.created_at else None,
        "queued_at": row.created_at.isoformat() if row.created_at else None,
        "finished_at": None,
    }


class CommandIn(BaseModel):
    command: str


class SettingsIn(BaseModel):
    mode: str | None = None
    paused: bool | None = None


@router.get("/overview")
def overview(user: User = Depends(current_user), db: Session = Depends(get_db)) -> dict:
    leads = db.query(Lead).filter(Lead.source == "meta").all()
    calls = db.query(CallLog).count()
    docs = db.query(DocumentJob).all()
    cfg = settings_row(db)
    pending_docs = 0
    for product, checklist in REQUIRED_DOCS.items():
        uploaded = {job.doc_slug for job in docs if job.product == product}
        pending_docs += sum(1 for item in checklist if item["slug"] not in uploaded)
    qualified = sum(1 for row in leads if row.score in {"hot", "warm"})
    tasks = db.query(Task).order_by(Task.created_at.desc()).limit(8).all()
    activity = db.query(Audit).order_by(Audit.created_at.desc()).limit(8).all()
    return {
        "phase": 9,
        "name": "RUDRA AI",
        "status": "ready",
        "mode": cfg.mode,
        "paused": cfg.paused,
        "autonomous": False,
        "simulation": cfg.mode == "simulation",
        "live_business_data": True,
        "external_actions_enabled": False,
        "viewer": {"role": user.role, "name": user.full_name},
        "modules": [],
        "channels": [
            {"id": "rudra_direct", "title": "RUDRA Direct Business", "owner": "Meta Lead Ads only", "note": "Only Meta leads enter this channel. CRM and website leads stay out.", "cases": 0, "disbursed_amount": 0, "leads": len(leads)},
            {"id": "human_direct", "title": "Human Direct Sales", "owner": "Outside RUDRA", "note": "CRM sales files stay outside RUDRA.", "cases": 0, "disbursed_amount": 0, "leads": 0},
            {"id": "dsa_partner", "title": "DSA & Partner Distribution", "owner": "Outside RUDRA", "note": "CRM partners and employees stay outside RUDRA.", "cases": 0, "disbursed_amount": 0, "leads": 0},
            {"id": "unclassified", "title": "Unclassified", "owner": "Needs review", "note": "No CRM or website lead is stored here.", "cases": 0, "disbursed_amount": 0, "leads": 0},
        ],
        "metrics": {
            "connected": True,
            "note": "Meta leads only",
            "total_leads": len(leads),
            "qualified_leads": qualified,
            "qualified_basis": "Meta lead score warm or hot",
            "calls_completed": calls,
            "active_cases": sum(1 for row in leads if row.stage not in {"closed", "disbursed"}),
            "logins": 0,
            "disbursements": 0,
            "pending_documents": pending_docs,
            "commission_revenue": 0,
            "dsa_payouts": 0,
            "retained_revenue": 0,
        },
        "approvals_pending": db.query(Approval).filter(Approval.status == "pending").count(),
        "agents": [{"id": agent_id, "title": title, "status": "idle", "progress": 0} for agent_id, title in AGENTS],
        "activity": [{"id": row.id, "action": row.action, "created_at": row.created_at.isoformat() if row.created_at else None} for row in activity],
        "tasks": [task_out(row) for row in tasks],
        "engine": {"backend": "in-process", "redis": False, "sync_fallback": True, "queued": db.query(Task).filter(Task.status == "queued").count()},
        "intelligence": {"mode": "rules", "model_powered": False, "local_ai_enabled": False, "available": False, "reason": "Rule-based Meta desk. No paid model is called.", "download_attempted": False, "paid_api": False},
        "recommendations": [
            {"id": "mis", "title": "Generate monthly MIS", "command": "Generate monthly MIS", "reason": "Uses stored Meta leads only."},
            {"id": "conversion", "title": "Analyze lead conversion", "command": "Analyze lead conversion", "reason": "Counts Meta leads by stage."},
        ],
        "exceptions": [
            {"id": "opt_out", "severity": "medium", "title": "Opt-out", "count": sum(1 for row in leads if row.opt_out), "note": "Meta leads marked do-not-contact."},
        ],
        "handoffs": [],
        "schedules": [],
        "finance": {"operating_expenses": None, "campaign_expenses": None, "payments_executed": False},
    }


@router.post("/commands")
def commands(body: CommandIn, _user: User = Depends(current_user), db: Session = Depends(get_db)) -> dict:
    return task_out(enqueue(db, body.command))


@router.get("/tasks/{task_id}")
def task_detail(task_id: str, _user: User = Depends(current_user), db: Session = Depends(get_db)) -> dict:
    row = db.get(Task, task_id)
    if not row:
        raise HTTPException(status_code=404, detail="Task not found")
    return task_out(row)


@router.get("/approvals")
def approvals(_user: User = Depends(current_user), db: Session = Depends(get_db)) -> dict:
    rows = db.query(Approval).order_by(Approval.created_at.desc()).all()
    return {"approvals": [{"id": row.id, "task_id": row.task_id, "action_type": "internal", "title": row.title, "status": row.status, "reason": None} for row in rows]}


@router.post("/approvals/{approval_id}")
def decide(approval_id: str, body: dict, _user: User = Depends(current_user), db: Session = Depends(get_db)) -> dict:
    row = db.get(Approval, approval_id)
    if not row:
        raise HTTPException(status_code=404, detail="Approval not found")
    decision = str(body.get("decision") or "")
    row.status = "approved" if decision in {"approve", "approved"} else "rejected"
    db.commit()
    return {"id": row.id, "task_id": row.task_id, "action_type": "internal", "title": row.title, "status": row.status, "reason": body.get("reason")}


@router.get("/settings")
def get_settings(_user: User = Depends(current_user), db: Session = Depends(get_db)) -> dict:
    cfg = settings_row(db)
    return {"mode": cfg.mode, "paused": cfg.paused}


@router.post("/settings")
def save_settings(body: SettingsIn, _user: User = Depends(current_user), db: Session = Depends(get_db)) -> dict:
    cfg = settings_row(db)
    if body.mode:
        if body.mode not in MODES:
            raise HTTPException(status_code=400, detail="Unknown mode")
        cfg.mode = body.mode
    if body.paused is not None:
        cfg.paused = body.paused
    db.commit()
    return {"mode": cfg.mode, "paused": cfg.paused}


@router.get("/integrations")
def integrations(_user: User = Depends(current_user)) -> dict:
    meta = meta_status()
    return {
        "meta": {"live": False},
        "external_actions_enabled": False,
        "live_ads": False,
        "providers": [
            {"id": "meta", "title": "Meta Lead Ads", "note": meta["reason"], "mode": "disconnected", "live": False, "connected": False, "provider_called": False, "credential_mask": "", "approval_required": True, "disabled": True}
        ],
        "note": "Live providers stay disconnected. Meta webhooks can still store leads when configured.",
    }


@router.post("/integrations/{provider}")
def configure_integration(provider: str, _user: User = Depends(current_user)) -> dict:
    return {"id": provider, "title": provider, "note": "Live mode stays off.", "mode": "disconnected", "live": False, "connected": False, "provider_called": False, "credential_mask": "", "approval_required": True, "disabled": True}


@router.post("/integrations/{provider}/test")
def test_integration(provider: str, _user: User = Depends(current_user)) -> dict:
    return {"provider_called": False, "message": f"{provider} stays disconnected."}


@router.post("/integrations/{provider}/disable")
def disable_integration(provider: str, _user: User = Depends(current_user)) -> dict:
    return configure_integration(provider, _user)


@router.get("/leads")
def leads(_user: User = Depends(current_user), db: Session = Depends(get_db)) -> dict:
    rows = db.query(Lead).filter(Lead.source == "meta").order_by(Lead.created_at.desc()).all()
    return {"leads": [desk_lead(row) for row in rows], "alerts": [], "scoring": "Scoring uses Meta enquiry fields only. CRM and website leads are not imported."}


@router.post("/leads")
def create_lead(_user: User = Depends(current_user)) -> dict:
    raise HTTPException(status_code=403, detail="RUDRA accepts Meta leads only")


@router.post("/leads/import")
def import_leads(_user: User = Depends(current_user)) -> dict:
    raise HTTPException(status_code=403, detail="RUDRA accepts Meta leads only")


@router.post("/leads/{lead_id}/assign")
def assign_lead(lead_id: str, body: dict, _user: User = Depends(current_user), db: Session = Depends(get_db)) -> dict:
    row = db.get(Lead, lead_id)
    if not row or row.source != "meta":
        raise HTTPException(status_code=404, detail="Meta lead not found")
    row.assigned_to = str(body.get("user_id") or "")
    row.stage = "assigned"
    db.commit()
    return desk_lead(row)


@router.post("/leads/{lead_id}/followup")
def followup(lead_id: str, _user: User = Depends(current_user), db: Session = Depends(get_db)) -> dict:
    row = db.get(Lead, lead_id)
    if not row or row.source != "meta":
        raise HTTPException(status_code=404, detail="Meta lead not found")
    return desk_lead(row)


@router.post("/leads/{lead_id}/consent")
def consent(lead_id: str, body: dict, _user: User = Depends(current_user), db: Session = Depends(get_db)) -> dict:
    row = db.get(Lead, lead_id)
    if not row or row.source != "meta":
        raise HTTPException(status_code=404, detail="Meta lead not found")
    row.consent = bool(body.get("consent"))
    row.opt_out = bool(body.get("opt_out"))
    db.commit()
    return desk_lead(row)


@router.get("/campaigns")
def campaigns(_user: User = Depends(current_user), db: Session = Depends(get_db)) -> dict:
    leads = db.query(Lead).filter(Lead.source == "meta").all()
    rows = db.query(Campaign).order_by(Campaign.created_at.desc()).all()
    meta = meta_status()
    return {"campaigns": [campaign_row(row, leads) for row in rows], "meta": {"live": False, "reason": meta["reason"]}, "live_ads": False}


@router.post("/campaigns")
def create_campaign(body: dict, _user: User = Depends(current_user), db: Session = Depends(get_db)) -> dict:
    row = Campaign(name=str(body.get("name") or "Meta draft"), product=str(body.get("product") or "lap"), platform=str(body.get("platform") or "facebook"), campaign_ext_id=str(body.get("campaign_ext_id") or ""), budget=float(body.get("budget") or 0), status="draft")
    db.add(row)
    db.commit()
    db.refresh(row)
    return campaign_row(row, [])


@router.post("/campaigns/{campaign_id}/import")
async def import_campaign(campaign_id: str, file: UploadFile = File(...), _user: User = Depends(current_user)) -> dict:
    raise HTTPException(status_code=403, detail="Campaign CSV import is closed. Leads come from Meta only.")


@router.post("/campaigns/{campaign_id}/expenses")
def campaign_expense(campaign_id: str, body: dict, _user: User = Depends(current_user), db: Session = Depends(get_db)) -> dict:
    row = Expense(category="ads", amount=float(body.get("amount") or 0), note=str(body.get("note") or campaign_id), status="pending", paid=False)
    db.add(row)
    db.commit()
    return {"id": row.id, "status": row.status, "paid": False}


@router.post("/campaigns/{campaign_id}/publish")
def publish_campaign(campaign_id: str, _user: User = Depends(current_user)) -> dict:
    return {"published": False, "note": "Live ads stay unpublished."}


@router.get("/marketing")
def marketing(_user: User = Depends(current_user), db: Session = Depends(get_db)) -> dict:
    leads = db.query(Lead).filter(Lead.source == "meta").all()
    campaigns = [campaign_row(row, leads) for row in db.query(Campaign).all()]
    facebook = sum(1 for row in leads if row.platform == "facebook")
    instagram = sum(1 for row in leads if row.platform == "instagram")
    qualified = sum(1 for row in leads if row.score in {"hot", "warm"})
    geo: dict[str, int] = {}
    for row in leads:
        geo[row.city or "Unknown"] = geo.get(row.city or "Unknown", 0) + 1
    return {
        "meta": {"live": False, "reason": meta_status()["reason"], "provider_called": False},
        "totals": {"raw_leads": len(leads), "qualified_leads": qualified, "spend": None},
        "facebook": {"raw_leads": facebook},
        "instagram": {"raw_leads": instagram},
        "products": {"lap": {"raw_leads": sum(1 for row in leads if row.product == "lap")}, "used_car": {"raw_leads": sum(1 for row in leads if row.product == "used_car")}},
        "funnel": {"raw_leads": len(leads), "qualified_leads": qualified, "loan_logins": 0, "disbursements": 0},
        "campaigns": campaigns,
        "best": campaigns[:3],
        "worst": list(reversed(campaigns[-3:])),
        "geo": [{"city": city, "state": "", "leads": count} for city, count in geo.items()],
        "trends": {"daily": [], "weekly": [], "monthly": []},
        "alerts": [],
        "live_ads": False,
    }


@router.get("/meta/history")
def meta_history(_user: User = Depends(current_user), db: Session = Depends(get_db)) -> dict:
    rows = db.query(MetaEvent).order_by(MetaEvent.created_at.desc()).limit(50).all()
    return {
        "meta": {"live": False, "reason": meta_status()["reason"]},
        "runs": [],
        "events": [{"id": row.id, "platform": row.platform, "status": row.status, "leadgen_id": row.leadgen_id} for row in rows],
    }


@router.post("/meta/retry")
def meta_retry(_user: User = Depends(current_user)) -> dict:
    return {"retried": 0, "live": False}


@router.get("/knowledge")
def knowledge(_user: User = Depends(current_user), db: Session = Depends(get_db)) -> dict:
    rows = db.query(Knowledge).all()
    articles = [{"id": row.id, "product": row.product, "category": "product", "title": row.title, "body": row.body, "status": row.status, "version": 1, "source_ref": row.source_ref, "expired": False} for row in rows]
    return {"articles": articles, "expired_alerts": []}


@router.post("/knowledge")
def save_knowledge(body: dict, _user: User = Depends(current_user), db: Session = Depends(get_db)) -> dict:
    row = Knowledge(product=str(body.get("product") or "lap"), title=str(body.get("title") or "Untitled"), body=str(body.get("body") or ""), source_ref=str(body.get("source_ref") or ""), status="draft")
    db.add(row)
    db.commit()
    db.refresh(row)
    return {"id": row.id, "product": row.product, "category": "product", "title": row.title, "body": row.body, "status": row.status, "version": 1, "source_ref": row.source_ref, "expired": False}


@router.post("/knowledge/{item_id}/publish")
def publish_knowledge(item_id: str, _user: User = Depends(current_user), db: Session = Depends(get_db)) -> dict:
    row = db.get(Knowledge, item_id)
    if not row:
        raise HTTPException(status_code=404, detail="Knowledge not found")
    if not row.source_ref.strip():
        raise HTTPException(status_code=400, detail="Source reference is required before publish")
    row.status = "published"
    db.commit()
    return {"id": row.id, "product": row.product, "category": "product", "title": row.title, "body": row.body, "status": row.status, "version": 1, "source_ref": row.source_ref, "expired": False}


@router.get("/conversations")
def conversations(_user: User = Depends(current_user), db: Session = Depends(get_db)) -> dict:
    rows = db.query(Conversation).order_by(Conversation.created_at.desc()).limit(50).all()
    return {"conversations": [{"id": row.id, "phone": "", "summary": row.last_message, "escalated": False, "language": "en"} for row in rows], "memory": []}


@router.post("/chat")
def chat(body: dict, _user: User = Depends(current_user), db: Session = Depends(get_db)) -> dict:
    message = str(body.get("message") or "")
    published = db.query(Knowledge).filter(Knowledge.status == "published").all()
    reply = "I can answer from published LAP and Used Car knowledge only."
    text = message.lower()
    for item in published:
        if item.product.replace("_", " ") in text or item.title.lower() in text or "document" in text:
            reply = f"{item.title}: {item.body}"
            break
    row = Conversation(lead_id=str(body.get("lead_id") or ""), last_message=message)
    db.add(row)
    db.commit()
    db.refresh(row)
    return {"conversation_id": row.id, "reply": reply, "engine": "rules", "model_powered": False}


@router.get("/telecalling")
def telecalling(_user: User = Depends(current_user), db: Session = Depends(get_db)) -> dict:
    leads = db.query(Lead).filter(Lead.source == "meta").all()
    queue = [row for row in leads if not row.opt_out]
    blocked = [row for row in leads if row.opt_out]
    logs = {row.lead_id: row.disposition for row in db.query(CallLog).all()}
    return {
        "queue": [{"id": row.id, "applicant_name": row.applicant_name, "masked_phone": mask_phone(row.phone), "product": row.product, "score": row.score, "assigned_user_id": None, "consent": row.consent, "last_disposition": logs.get(row.id, ""), "missed_callback": False} for row in queue],
        "do_not_contact": [{"id": row.id, "applicant_name": row.applicant_name, "masked_phone": mask_phone(row.phone)} for row in blocked],
        "scripts": [{"id": "lap", "product": "lap", "title": "LAP Meta script", "body": "Confirm Meta enquiry, consent and documents. Do not promise approval."}],
        "callers": [],
        "alerts": [],
        "productivity": [],
        "supervisor": {"queue": len(queue), "do_not_contact": len(blocked), "pending_callbacks": 0, "interested": 0},
        "adapter": {"live": False, "placed": False, "reason": "Live calls stay off. CRM callers are not loaded."},
        "note": "Telecalling uses Meta leads only. CRM employees are not assigned here.",
    }


@router.post("/telecalling/{lead_id}/assign")
def assign_caller(lead_id: str, _user: User = Depends(current_user)) -> dict:
    raise HTTPException(status_code=403, detail="CRM employees are not assigned on the RUDRA desk")


@router.post("/telecalling/{lead_id}/disposition")
def disposition(lead_id: str, body: dict, _user: User = Depends(current_user), db: Session = Depends(get_db)) -> dict:
    if not db.get(Lead, lead_id):
        raise HTTPException(status_code=404, detail="Meta lead not found")
    db.add(CallLog(lead_id=lead_id, disposition=str(body.get("disposition") or ""), placed=False))
    db.commit()
    return {"disposition": str(body.get("disposition") or ""), "placed": False}


@router.post("/telecalling/{lead_id}/mock")
def mock_call(lead_id: str, _user: User = Depends(current_user), db: Session = Depends(get_db)) -> dict:
    if not db.get(Lead, lead_id):
        raise HTTPException(status_code=404, detail="Meta lead not found")
    row = CallLog(lead_id=lead_id, disposition="mock", placed=False)
    db.add(row)
    db.commit()
    return {"session": row.id, "placed": False}


@router.get("/whatsapp")
def whatsapp(_user: User = Depends(current_user), db: Session = Depends(get_db)) -> dict:
    rows = db.query(WaDraft).all()
    drafts = [{"id": row.id, "body": row.body, "status": row.status, "sent": False} for row in rows]
    return {"templates": [], "drafts": drafts, "queue": drafts, "history": [], "adapter": {"live": False, "sent": False, "reason": "WhatsApp send stays off."}, "note": "Drafts only. Nothing is sent."}


@router.post("/whatsapp/drafts")
def wa_draft(body: dict, _user: User = Depends(current_user), db: Session = Depends(get_db)) -> dict:
    row = WaDraft(lead_id=str(body.get("lead_id") or ""), body=str(body.get("body") or ""), status="pending", sent=False)
    db.add(row)
    db.commit()
    db.refresh(row)
    return {"id": row.id, "status": row.status, "sent": False}


@router.post("/whatsapp/messages/{draft_id}/review")
def wa_review(draft_id: str, body: dict, _user: User = Depends(current_user), db: Session = Depends(get_db)) -> dict:
    row = db.get(WaDraft, draft_id)
    if not row:
        raise HTTPException(status_code=404, detail="Draft not found")
    row.status = "approved" if str(body.get("decision") or "") in {"approve", "approved"} else "rejected"
    row.sent = False
    db.commit()
    return {"id": row.id, "status": row.status, "sent": False}


@router.post("/whatsapp/messages/{draft_id}/copy")
def wa_copy(draft_id: str, _user: User = Depends(current_user), db: Session = Depends(get_db)) -> dict:
    row = db.get(WaDraft, draft_id)
    if not row:
        raise HTTPException(status_code=404, detail="Draft not found")
    return {"copy_text": row.body, "sent": False, "manual_only": True}


@router.get("/calculators")
def calculators(_user: User = Depends(current_user)) -> dict:
    policy = {"product": "lap", "max_foir": 50, "max_ltv": 60, "default_rate": 10.5, "default_tenure": 180, "min_income": 25000, "max_vehicle_age": 0, "notes": "Preliminary only", "label": "LAP"}
    car = {**policy, "product": "used_car", "max_vehicle_age": 8, "label": "Used Car"}
    return {"policies": [policy, car], "runs": [], "disclaimer": "Preliminary estimate only. Final eligibility depends on lender policy."}


@router.post("/calculators")
def run_calculator(body: dict, _user: User = Depends(current_user)) -> dict:
    income = float(body.get("monthly_income") or 0)
    loan = float(body.get("loan_amount") or 0)
    tenure = int(body.get("tenure_months") or 180)
    rate = float(body.get("annual_rate") or 10.5)
    value = float(body.get("property_value") or body.get("vehicle_value") or 0)
    emi_est = loan / max(tenure, 1)
    foir = ((float(body.get("existing_emi") or 0) + emi_est) / income * 100) if income else None
    ltv = (loan / value * 100) if value else None
    monthly_rate = rate / 12 / 100
    emi = 0.0
    if loan and tenure:
        if monthly_rate:
            factor = (1 + monthly_rate) ** tenure
            emi = loan * monthly_rate * factor / (factor - 1)
        else:
            emi = loan / tenure
    return {"product": body.get("product") or "lap", "foir": None if foir is None else round(foir, 2), "ltv": None if ltv is None else round(ltv, 2), "emi": round(emi, 2), "preliminary": True}


@router.patch("/calculators/policies/{product}")
def save_calc_policy(product: str, body: dict, _user: User = Depends(current_user)) -> dict:
    return {"product": product, "max_foir": float(body.get("max_foir") or 50), "max_ltv": float(body.get("max_ltv") or 60), "default_rate": 10.5, "default_tenure": 180, "min_income": 25000, "max_vehicle_age": 8, "notes": "Preliminary only", "label": product}


@router.get("/documents")
def documents(product: str = "lap", _user: User = Depends(current_user), db: Session = Depends(get_db)) -> dict:
    checklist = REQUIRED_DOCS.get(product, REQUIRED_DOCS["lap"])
    jobs = db.query(DocumentJob).filter(DocumentJob.product == product).all()
    uploaded = {job.doc_slug for job in jobs}
    missing = [item for item in checklist if item["slug"] not in uploaded]
    payload = [{"id": job.id, "product": job.product, "doc_slug": job.doc_slug, "file_name": job.file_name, "status": job.status, "ocr_status": "extracted" if job.extracted_text else "unavailable", "extracted_fields": {"authenticity_verified": False}, "expires_on": None, "duplicate_of": None, "expiry_soon": False} for job in jobs]
    return {"jobs": payload, "review_queue": payload, "expiry_reminders": [], "checklist": checklist, "completeness": {"missing": missing, "complete": not missing}, "ocr_available": False, "note": "Text extract is not authenticity. CRM customer files are not used."}


@router.post("/documents")
async def upload_document(file: UploadFile = File(...), product: str = Form("lap"), doc_slug: str = Form("pan_card"), _user: User = Depends(current_user), db: Session = Depends(get_db)) -> dict:
    job = DocumentJob(lead_id="", product=product, doc_slug=doc_slug, file_name=file.filename or "upload.pdf", status="uploaded", authenticity_claimed=False)
    db.add(job)
    db.commit()
    db.refresh(job)
    return {"id": job.id, "product": job.product, "doc_slug": job.doc_slug, "file_name": job.file_name, "status": job.status, "ocr_status": "unavailable", "extracted_fields": {"authenticity_verified": False}, "expires_on": None, "duplicate_of": None, "expiry_soon": False}


@router.post("/documents/{job_id}/review")
def review_document(job_id: str, body: dict, _user: User = Depends(current_user), db: Session = Depends(get_db)) -> dict:
    job = db.get(DocumentJob, job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Document not found")
    job.status = str(body.get("status") or job.status)
    db.commit()
    return {"id": job.id, "product": job.product, "doc_slug": job.doc_slug, "file_name": job.file_name, "status": job.status, "ocr_status": "unavailable", "extracted_fields": {"authenticity_verified": False}, "expires_on": None, "duplicate_of": None, "expiry_soon": False}


@router.get("/lenders")
def lenders(_user: User = Depends(current_user), db: Session = Depends(get_db)) -> dict:
    rows = db.query(LenderPolicy).all()
    policies = [{"id": row.id, "lender_name": row.lender_name, "product": row.product, "min_amount": 0, "max_amount": 0, "max_ltv": row.max_ltv, "max_foir": row.max_foir, "status": row.status, "source_ref": row.source_ref} for row in rows]
    return {"policies": policies, "lender_master": [], "analytics": {"lenders": [], "published_policies": sum(1 for row in rows if row.status == "published"), "note": "CRM lender cases are not used."}, "note": "Matching uses published sourced policy only."}


@router.post("/lenders")
def save_lender(body: dict, _user: User = Depends(current_user), db: Session = Depends(get_db)) -> dict:
    row = LenderPolicy(lender_name=str(body.get("lender_name") or "Lender"), product=str(body.get("product") or "lap"), min_income=float(body.get("min_income") or 0), max_foir=float(body.get("max_foir") or 50), max_ltv=float(body.get("max_ltv") or 60), source_ref=str(body.get("source_ref") or ""), status="draft")
    db.add(row)
    db.commit()
    db.refresh(row)
    return {"id": row.id, "lender_name": row.lender_name, "product": row.product, "min_amount": 0, "max_amount": 0, "max_ltv": row.max_ltv, "max_foir": row.max_foir, "status": row.status, "source_ref": row.source_ref}


@router.post("/lenders/{policy_id}/publish")
def publish_lender(policy_id: str, _user: User = Depends(current_user), db: Session = Depends(get_db)) -> dict:
    row = db.get(LenderPolicy, policy_id)
    if not row:
        raise HTTPException(status_code=404, detail="Policy not found")
    if not row.source_ref.strip():
        raise HTTPException(status_code=400, detail="Source reference is required before publish")
    row.status = "published"
    db.commit()
    return {"id": row.id, "lender_name": row.lender_name, "product": row.product, "min_amount": 0, "max_amount": 0, "max_ltv": row.max_ltv, "max_foir": row.max_foir, "status": row.status, "source_ref": row.source_ref}


@router.post("/lenders/match")
def match_lenders(body: dict, _user: User = Depends(current_user), db: Session = Depends(get_db)) -> dict:
    product = str(body.get("product") or "lap")
    income = float(body.get("monthly_income") or 0)
    matches = []
    mismatches = []
    published = db.query(LenderPolicy).filter(LenderPolicy.status == "published", LenderPolicy.product == product).all()
    for row in published:
        item = {"lender_name": row.lender_name, "reasons": [row.source_ref], "mismatches": []}
        if income < row.min_income:
            item["mismatches"].append("Income below published minimum")
            mismatches.append(item)
        else:
            matches.append(item)
    return {"matches": matches, "mismatches": mismatches, "disclaimer": "Preliminary match from published policy only.", "foir_percent": None, "ltv_percent": None, "published_policies": len(published)}


@router.get("/direct")
def direct(_user: User = Depends(current_user), db: Session = Depends(get_db)) -> dict:
    leads = db.query(Lead).filter(Lead.source == "meta").all()
    files = [row for row in leads if row.stage not in {"received"}]
    open_leads = [row for row in leads if row.stage == "received"]
    return {
        "files": [{"id": row.id, "applicant_name": row.applicant_name, "masked_phone": mask_phone(row.phone), "stage": row.stage, "next_stage": "assigned" if row.stage == "received" else None, "consent": row.consent, "exception": row.opt_out} for row in files],
        "open_leads": [{"id": row.id, "applicant_name": row.applicant_name, "masked_phone": mask_phone(row.phone), "started": False} for row in open_leads],
        "alerts": [],
        "analytics": {"files": len(files), "disbursed": 0, "revenue_recorded": 0, "conversion_percent": 0},
        "note": "Direct Business uses Meta leads only. CRM files stay outside this desk.",
    }


@router.post("/direct")
def start_direct(body: dict, _user: User = Depends(current_user), db: Session = Depends(get_db)) -> dict:
    row = db.get(Lead, str(body.get("lead_id") or ""))
    if not row or row.source != "meta":
        raise HTTPException(status_code=404, detail="Meta lead not found")
    row.stage = "qualified"
    db.commit()
    return {"id": row.id, "stage": row.stage}


@router.post("/direct/{file_id}/advance")
def advance_direct(file_id: str, _user: User = Depends(current_user), db: Session = Depends(get_db)) -> dict:
    row = db.get(Lead, file_id)
    if not row or row.source != "meta":
        raise HTTPException(status_code=404, detail="Meta lead not found")
    row.stage = "assigned" if row.stage == "qualified" else row.stage
    db.commit()
    return {"id": row.id, "stage": row.stage}


@router.post("/direct/{file_id}/review")
def review_direct(file_id: str, body: dict, _user: User = Depends(current_user), db: Session = Depends(get_db)) -> dict:
    row = db.get(Lead, file_id)
    if not row or row.source != "meta":
        raise HTTPException(status_code=404, detail="Meta lead not found")
    return {"id": row.id, "human_review": str(body.get("decision") or "approved")}


@router.get("/dsa")
def dsa(_user: User = Depends(current_user)) -> dict:
    return {
        "pending": 0,
        "approved": 0,
        "dsa_leads": 0,
        "dsa_cases": 0,
        "active_partners": 0,
        "inactive_partners": 0,
        "pending_payouts": 0,
        "outreach_enabled": False,
        "note": "CRM partners and employees stay outside RUDRA. This desk does not load Partner Applications.",
        "enquiries": [],
        "performance": [],
        "commission": {"estimated_payable": 0, "note": "No payout is executed from this desk."},
    }


@router.get("/onboarding")
def onboarding(_user: User = Depends(current_user)) -> dict:
    return {"queue": [], "note": "CRM partner onboarding and employee logins stay outside RUDRA.", "activation_path": ""}


@router.patch("/dsa/{partner_id}")
def save_partner(partner_id: str, _user: User = Depends(current_user)) -> dict:
    raise HTTPException(status_code=403, detail="CRM partners are not updated from RUDRA")


@router.post("/dsa/{partner_id}/activation")
def activate_partner(partner_id: str, _user: User = Depends(current_user)) -> dict:
    raise HTTPException(status_code=403, detail="CRM partner login stays on Partner Applications")


@router.get("/finance")
def finance(_user: User = Depends(current_user), db: Session = Depends(get_db)) -> dict:
    rows = db.query(Expense).all()
    approved = [row for row in rows if row.status == "approved"]
    return {"operating_expenses": sum(row.amount for row in approved) if approved else None, "campaign_expenses": None, "payments_executed": False}


@router.get("/ledger")
def ledger(_user: User = Depends(current_user), db: Session = Depends(get_db)) -> dict:
    rows = db.query(Expense).all()
    return {
        "expenses": [{"id": row.id, "category": row.category, "amount": row.amount, "status": row.status, "spent_on": "", "paid": False} for row in rows],
        "pending": sum(1 for row in rows if row.status == "pending"),
        "note": "Operating expenses stay unavailable until an approved ledger entry exists. Payments stay off.",
        "profitability": {"snapshot": {}, "channels": []},
    }


@router.post("/ledger")
def add_ledger(body: dict, _user: User = Depends(current_user), db: Session = Depends(get_db)) -> dict:
    row = Expense(category=str(body.get("category") or "ads"), amount=float(body.get("amount") or 0), note=str(body.get("note") or ""), status="pending", paid=False)
    db.add(row)
    db.commit()
    db.refresh(row)
    return {"id": row.id, "status": row.status, "paid": False}


@router.post("/ledger/{expense_id}/review")
def review_ledger(expense_id: str, body: dict, _user: User = Depends(current_user), db: Session = Depends(get_db)) -> dict:
    row = db.get(Expense, expense_id)
    if not row:
        raise HTTPException(status_code=404, detail="Expense not found")
    row.status = "approved" if str(body.get("decision") or "") in {"approve", "approved"} else "rejected"
    row.paid = False
    db.commit()
    return {"id": row.id, "status": row.status, "paid": False}


@router.get("/forecast")
def forecast(_user: User = Depends(current_user)) -> dict:
    return {"expected_commission_revenue": None, "warnings": ["Forecast uses Meta desk history only."], "assumptions": ["CRM commission is not included."], "guaranteed": False}


@router.get("/pilot")
def pilot(_user: User = Depends(current_user), db: Session = Depends(get_db)) -> dict:
    leads = db.query(Lead).filter(Lead.source == "meta").count()
    return {"name": "JFM 2027", "start_on": "2027-01-01", "end_on": "2027-03-31", "comparison": [{"metric": "Meta leads", "target": 0, "actual": leads}], "alerts": [], "note": "Pilot counts Meta leads only."}


@router.post("/pilot/simulate")
def simulate_pilot(_user: User = Depends(current_user)) -> dict:
    return {"revenue": 0, "simulation": True, "actual": False, "note": "Simulation only. No payment is made."}


@router.post("/reports")
def reports(body: dict, _user: User = Depends(current_user)) -> dict:
    return {"id": "mis", "kind": str(body.get("kind") or "monthly_mis")}


@router.get("/reports/export")
def export_report(kind: str = "monthly_mis", format: str = "csv", _user: User = Depends(current_user), db: Session = Depends(get_db)):
    from fastapi.responses import PlainTextResponse

    leads = db.query(Lead).filter(Lead.source == "meta").count()
    body = f"kind,leads\n{kind},{leads}\n"
    return PlainTextResponse(body, media_type="text/csv")
