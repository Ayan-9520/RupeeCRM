from __future__ import annotations

import json
from contextlib import asynccontextmanager
from typing import Any

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.auth import create_token, current_user, verify_password
from app.compat import router as rudra_compat_router
from app.config import settings
from app.db import Base, SessionLocal, engine, get_db
from app.meta import extract_leadgen_events, fetch_lead, lead_from_fields, meta_status, valid_signature, verify_webhook
from app.models import (
    Approval,
    CallLog,
    Campaign,
    Conversation,
    DocumentJob,
    Expense,
    Knowledge,
    Lead,
    LenderPolicy,
    MetaEvent,
    Setting,
    Task,
    User,
    WaDraft,
)
from app.orchestrator import MODES, enqueue, settings_row
from app.scoring import score_lead
from app.seed import seed

REQUIRED_DOCS = {
    "lap": ["pan_card", "aadhaar", "income_proof", "property_papers", "bank_statement"],
    "used_car": ["pan_card", "aadhaar", "income_proof", "rc_copy", "bank_statement"],
}


@asynccontextmanager
async def lifespan(_app: FastAPI):
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        seed(db)
    finally:
        db.close()
    yield


app = FastAPI(title="RUDRA AI", version="1.0.0", lifespan=lifespan)
app.include_router(rudra_compat_router)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class LoginIn(BaseModel):
    email: str
    password: str


class CommandIn(BaseModel):
    command: str


class SettingsIn(BaseModel):
    mode: str | None = None
    paused: bool | None = None


class CampaignIn(BaseModel):
    name: str
    product: str = "lap"
    platform: str = "facebook"
    campaign_ext_id: str = ""
    budget: float = 0


class KnowledgeIn(BaseModel):
    product: str = "lap"
    title: str
    body: str
    source_ref: str = ""


class ChatIn(BaseModel):
    message: str
    lead_id: str = ""


class CalcIn(BaseModel):
    product: str = "lap"
    monthly_income: float = 0
    existing_emi: float = 0
    loan_amount: float = 0
    property_value: float = 0
    tenure_months: int = 180
    annual_rate: float = 10.5


class PolicyIn(BaseModel):
    lender_name: str
    product: str = "lap"
    min_income: float = 0
    max_foir: float = 50
    max_ltv: float = 60
    source_ref: str = ""


class ExpenseIn(BaseModel):
    category: str = "ads"
    amount: float = 0
    note: str = ""


class AssignIn(BaseModel):
    assigned_to: str


class DispositionIn(BaseModel):
    disposition: str


class WaIn(BaseModel):
    lead_id: str
    body: str


class TestLeadIn(BaseModel):
    leadgen_id: str
    platform: str = "facebook"
    campaign_ext_id: str = ""
    adset_id: str = ""
    ad_id: str = ""
    full_name: str = "Meta Lead"
    phone: str = ""
    email: str = ""
    city: str = ""
    product: str = "lap"
    loan_amount: float = 0
    monthly_income: float = 0


def lead_out(row: Lead) -> dict[str, Any]:
    return {
        "id": row.id,
        "leadgen_id": row.leadgen_id,
        "applicant_name": row.applicant_name,
        "phone": row.phone,
        "email": row.email,
        "city": row.city,
        "product": row.product,
        "loan_amount": row.loan_amount,
        "monthly_income": row.monthly_income,
        "campaign_ext_id": row.campaign_ext_id,
        "platform": row.platform,
        "source": row.source,
        "consent": row.consent,
        "opt_out": row.opt_out,
        "assigned_to": row.assigned_to,
        "score": row.score,
        "score_points": row.score_points,
        "stage": row.stage,
        "created_at": row.created_at.isoformat() if row.created_at else None,
    }


def upsert_meta_lead(db: Session, data: dict[str, Any]) -> Lead:
    leadgen_id = str(data.get("leadgen_id") or "").strip()
    if not leadgen_id:
        raise HTTPException(status_code=400, detail="Meta leadgen_id is required")
    row = db.query(Lead).filter(Lead.leadgen_id == leadgen_id).first()
    if row:
        return row
    row = Lead(
        leadgen_id=leadgen_id,
        applicant_name=data.get("applicant_name") or "Meta Lead",
        phone=data.get("phone") or "",
        email=data.get("email") or "",
        city=data.get("city") or "",
        product=data.get("product") or "lap",
        loan_amount=float(data.get("loan_amount") or 0),
        monthly_income=float(data.get("monthly_income") or 0),
        campaign_ext_id=data.get("campaign_ext_id") or "",
        adset_id=data.get("adset_id") or "",
        ad_id=data.get("ad_id") or "",
        platform=data.get("platform") or "facebook",
        source="meta",
        consent=bool(data.get("consent", True)),
        payload=data.get("payload") or {},
        stage="received",
    )
    row.score, row.score_points = score_lead(row)
    db.add(row)
    db.flush()
    return row


def store_webhook(db: Session, platform: str, payload: dict[str, Any]) -> dict[str, Any]:
    stored = 0
    created = 0
    pending = 0
    for event in extract_leadgen_events(payload, platform):
        existing = db.query(MetaEvent).filter(MetaEvent.event_key == event["event_key"]).first()
        if existing:
            continue
        row = MetaEvent(
            event_key=event["event_key"],
            leadgen_id=event["leadgen_id"],
            platform=platform,
            payload=event["payload"],
            status="stored",
        )
        db.add(row)
        stored += 1
        lead_data = None
        if event.get("field_data"):
            from app.meta import _field_map

            lead_data = lead_from_fields(_field_map(event["field_data"]), event)
        elif event["leadgen_id"]:
            fetched = fetch_lead(event["leadgen_id"])
            if fetched.get("lead"):
                lead_data = fetched["lead"]
            else:
                row.status = "pending_fetch"
                row.error = fetched.get("reason") or ""
                pending += 1
        if lead_data:
            upsert_meta_lead(db, lead_data)
            row.status = "lead_created"
            created += 1
    db.commit()
    return {"stored": stored, "leads_created": created, "pending_fetch": pending, "provider_called": settings.meta_live}


@app.get("/health")
@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok", "service": "rudra-ai"}


@app.post("/api/auth/login")
def login(body: LoginIn, db: Session = Depends(get_db)) -> dict:
    user = db.query(User).filter(User.email == body.email).first()
    if not user or not verify_password(body.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid login")
    return {"token": create_token(user), "user": {"email": user.email, "full_name": user.full_name, "role": user.role}}


@app.get("/api/overview")
def overview(_user: User = Depends(current_user), db: Session = Depends(get_db)) -> dict:
    leads = db.query(Lead).all()
    cfg = settings_row(db)
    return {
        "mode": cfg.mode,
        "paused": cfg.paused,
        "leads": len(leads),
        "hot": sum(1 for row in leads if row.score == "hot"),
        "assigned": sum(1 for row in leads if row.assigned_to),
        "meta": meta_status(),
        "source": "meta",
        "tasks": db.query(Task).count(),
        "approvals": db.query(Approval).filter(Approval.status == "pending").count(),
    }


@app.post("/api/commands")
def commands(body: CommandIn, _user: User = Depends(current_user), db: Session = Depends(get_db)) -> dict:
    task = enqueue(db, body.command)
    return {"id": task.id, "intent": task.intent, "status": task.status, "result": task.result}


@app.get("/api/tasks")
def tasks(_user: User = Depends(current_user), db: Session = Depends(get_db)) -> dict:
    rows = db.query(Task).order_by(Task.created_at.desc()).limit(50).all()
    return {"items": [{"id": row.id, "command_text": row.command_text, "intent": row.intent, "status": row.status, "result": row.result} for row in rows]}


@app.get("/api/approvals")
def approvals(_user: User = Depends(current_user), db: Session = Depends(get_db)) -> dict:
    rows = db.query(Approval).order_by(Approval.created_at.desc()).all()
    return {"items": [{"id": row.id, "task_id": row.task_id, "title": row.title, "status": row.status} for row in rows]}


@app.post("/api/approvals/{approval_id}")
def decide(approval_id: str, decision: str, _user: User = Depends(current_user), db: Session = Depends(get_db)) -> dict:
    row = db.get(Approval, approval_id)
    if not row:
        raise HTTPException(status_code=404, detail="Approval not found")
    row.status = "approved" if decision == "approve" else "rejected"
    task = db.get(Task, row.task_id)
    if task:
        task.status = "completed" if row.status == "approved" else "rejected"
        if row.status == "approved":
            task.result = {**(task.result or {}), "output": {"blocked": True, "reason": "Approved internally. External spend, calls, WhatsApp and payments stay off."}}
    db.commit()
    return {"id": row.id, "status": row.status}


@app.get("/api/settings")
def get_settings(_user: User = Depends(current_user), db: Session = Depends(get_db)) -> dict:
    cfg = settings_row(db)
    return {"mode": cfg.mode, "paused": cfg.paused, "meta": meta_status()}


@app.post("/api/settings")
def save_settings(body: SettingsIn, _user: User = Depends(current_user), db: Session = Depends(get_db)) -> dict:
    cfg = settings_row(db)
    if body.mode:
        if body.mode not in MODES:
            raise HTTPException(status_code=400, detail="Unknown mode")
        cfg.mode = body.mode
    if body.paused is not None:
        cfg.paused = body.paused
    db.commit()
    return {"mode": cfg.mode, "paused": cfg.paused, "meta": meta_status()}


@app.get("/api/leads")
def list_leads(_user: User = Depends(current_user), db: Session = Depends(get_db)) -> dict:
    rows = db.query(Lead).order_by(Lead.created_at.desc()).all()
    return {"items": [lead_out(row) for row in rows], "source": "meta"}


@app.post("/api/leads/{lead_id}/assign")
def assign_lead(lead_id: str, body: AssignIn, _user: User = Depends(current_user), db: Session = Depends(get_db)) -> dict:
    row = db.get(Lead, lead_id)
    if not row:
        raise HTTPException(status_code=404, detail="Lead not found")
    row.assigned_to = body.assigned_to
    row.stage = "assigned"
    db.commit()
    return lead_out(row)


@app.post("/api/leads/{lead_id}/opt-out")
def opt_out(lead_id: str, _user: User = Depends(current_user), db: Session = Depends(get_db)) -> dict:
    row = db.get(Lead, lead_id)
    if not row:
        raise HTTPException(status_code=404, detail="Lead not found")
    row.opt_out = True
    db.commit()
    return lead_out(row)


@app.get("/api/campaigns")
def list_campaigns(_user: User = Depends(current_user), db: Session = Depends(get_db)) -> dict:
    rows = db.query(Campaign).order_by(Campaign.created_at.desc()).all()
    return {
        "items": [
            {
                "id": row.id,
                "name": row.name,
                "product": row.product,
                "platform": row.platform,
                "campaign_ext_id": row.campaign_ext_id,
                "budget": row.budget,
                "status": row.status,
                "live_ads": False,
            }
            for row in rows
        ]
    }


@app.post("/api/campaigns")
def create_campaign(body: CampaignIn, _user: User = Depends(current_user), db: Session = Depends(get_db)) -> dict:
    row = Campaign(name=body.name, product=body.product, platform=body.platform, campaign_ext_id=body.campaign_ext_id, budget=body.budget, status="draft")
    db.add(row)
    db.commit()
    db.refresh(row)
    return {"id": row.id, "status": row.status, "live_ads": False}


@app.get("/api/knowledge")
def list_knowledge(_user: User = Depends(current_user), db: Session = Depends(get_db)) -> dict:
    rows = db.query(Knowledge).all()
    return {"items": [{"id": row.id, "product": row.product, "title": row.title, "body": row.body, "source_ref": row.source_ref, "status": row.status} for row in rows]}


@app.post("/api/knowledge")
def add_knowledge(body: KnowledgeIn, _user: User = Depends(current_user), db: Session = Depends(get_db)) -> dict:
    row = Knowledge(product=body.product, title=body.title, body=body.body, source_ref=body.source_ref, status="draft")
    db.add(row)
    db.commit()
    db.refresh(row)
    return {"id": row.id, "status": row.status}


@app.post("/api/knowledge/{item_id}/publish")
def publish_knowledge(item_id: str, _user: User = Depends(current_user), db: Session = Depends(get_db)) -> dict:
    row = db.get(Knowledge, item_id)
    if not row:
        raise HTTPException(status_code=404, detail="Knowledge not found")
    if not row.source_ref.strip():
        raise HTTPException(status_code=400, detail="Source reference is required before publish")
    row.status = "published"
    db.commit()
    return {"id": row.id, "status": row.status}


@app.post("/api/chat")
def chat(body: ChatIn, _user: User = Depends(current_user), db: Session = Depends(get_db)) -> dict:
    text = body.message.strip().lower()
    published = db.query(Knowledge).filter(Knowledge.status == "published").all()
    answer = "I can answer from published LAP and Used Car knowledge only."
    for item in published:
        if item.product.replace("_", " ") in text or item.title.lower() in text or "document" in text:
            answer = f"{item.title}: {item.body}"
            break
    db.add(Conversation(lead_id=body.lead_id, last_message=body.message))
    db.commit()
    return {"answer": answer, "source": "published_knowledge"}


@app.get("/api/conversations")
def conversations(_user: User = Depends(current_user), db: Session = Depends(get_db)) -> dict:
    rows = db.query(Conversation).order_by(Conversation.created_at.desc()).limit(50).all()
    return {"items": [{"id": row.id, "lead_id": row.lead_id, "last_message": row.last_message} for row in rows]}


@app.post("/api/calculators")
def calculators(body: CalcIn, _user: User = Depends(current_user)) -> dict:
    income = max(body.monthly_income, 0)
    foir = ((body.existing_emi + (body.loan_amount / max(body.tenure_months, 1))) / income * 100) if income else None
    ltv = (body.loan_amount / body.property_value * 100) if body.property_value else None
    monthly_rate = body.annual_rate / 12 / 100
    emi = 0.0
    if body.loan_amount and body.tenure_months:
        if monthly_rate:
            factor = (1 + monthly_rate) ** body.tenure_months
            emi = body.loan_amount * monthly_rate * factor / (factor - 1)
        else:
            emi = body.loan_amount / body.tenure_months
    return {
        "product": body.product,
        "foir": round(foir, 2) if foir is not None else None,
        "ltv": round(ltv, 2) if ltv is not None else None,
        "emi": round(emi, 2),
        "preliminary": True,
        "note": "Preliminary estimate only. Final eligibility depends on lender policy.",
    }


@app.get("/api/documents")
def documents(product: str = "lap", _user: User = Depends(current_user), db: Session = Depends(get_db)) -> dict:
    required = REQUIRED_DOCS.get(product, REQUIRED_DOCS["lap"])
    jobs = db.query(DocumentJob).filter(DocumentJob.product == product).all()
    uploaded = {job.doc_slug for job in jobs}
    return {
        "product": product,
        "required": required,
        "missing": [slug for slug in required if slug not in uploaded],
        "items": [{"id": job.id, "lead_id": job.lead_id, "doc_slug": job.doc_slug, "status": job.status, "authenticity_claimed": False} for job in jobs],
    }


@app.post("/api/documents")
def add_document(lead_id: str, product: str, doc_slug: str, file_name: str = "upload.pdf", extracted_text: str = "", _user: User = Depends(current_user), db: Session = Depends(get_db)) -> dict:
    job = DocumentJob(lead_id=lead_id, product=product, doc_slug=doc_slug, file_name=file_name, extracted_text=extracted_text, status="extracted" if extracted_text else "uploaded", authenticity_claimed=False)
    db.add(job)
    db.commit()
    db.refresh(job)
    return {"id": job.id, "status": job.status, "authenticity_claimed": False, "note": "OCR or text extract is not authenticity."}


@app.get("/api/lenders")
def lenders(_user: User = Depends(current_user), db: Session = Depends(get_db)) -> dict:
    rows = db.query(LenderPolicy).all()
    return {"items": [{"id": row.id, "lender_name": row.lender_name, "product": row.product, "min_income": row.min_income, "max_foir": row.max_foir, "max_ltv": row.max_ltv, "source_ref": row.source_ref, "status": row.status} for row in rows]}


@app.post("/api/lenders")
def add_lender(body: PolicyIn, _user: User = Depends(current_user), db: Session = Depends(get_db)) -> dict:
    row = LenderPolicy(**body.model_dump(), status="draft")
    db.add(row)
    db.commit()
    db.refresh(row)
    return {"id": row.id, "status": row.status}


@app.post("/api/lenders/{policy_id}/publish")
def publish_lender(policy_id: str, _user: User = Depends(current_user), db: Session = Depends(get_db)) -> dict:
    row = db.get(LenderPolicy, policy_id)
    if not row:
        raise HTTPException(status_code=404, detail="Policy not found")
    if not row.source_ref.strip():
        raise HTTPException(status_code=400, detail="Source reference is required before publish")
    row.status = "published"
    db.commit()
    return {"id": row.id, "status": row.status}


@app.post("/api/lenders/match")
def match_lenders(body: CalcIn, _user: User = Depends(current_user), db: Session = Depends(get_db)) -> dict:
    calc = calculators(body, _user)
    matches = []
    for row in db.query(LenderPolicy).filter(LenderPolicy.status == "published", LenderPolicy.product == body.product).all():
        ok = body.monthly_income >= row.min_income
        if calc["foir"] is not None and calc["foir"] > row.max_foir:
            ok = False
        if calc["ltv"] is not None and calc["ltv"] > row.max_ltv:
            ok = False
        matches.append({"lender_name": row.lender_name, "eligible": ok, "source_ref": row.source_ref})
    return {"matches": matches, "policy": "published_sourced_only"}


@app.get("/api/telecalling")
def telecalling(_user: User = Depends(current_user), db: Session = Depends(get_db)) -> dict:
    leads = db.query(Lead).filter(Lead.opt_out.is_(False)).all()
    logs = db.query(CallLog).all()
    return {
        "queue": [lead_out(row) for row in leads],
        "logs": [{"id": row.id, "lead_id": row.lead_id, "disposition": row.disposition, "placed": False} for row in logs],
        "live_calls": False,
    }


@app.post("/api/telecalling/{lead_id}/disposition")
def disposition(lead_id: str, body: DispositionIn, _user: User = Depends(current_user), db: Session = Depends(get_db)) -> dict:
    if not db.get(Lead, lead_id):
        raise HTTPException(status_code=404, detail="Lead not found")
    row = CallLog(lead_id=lead_id, disposition=body.disposition, placed=False)
    db.add(row)
    db.commit()
    return {"id": row.id, "placed": False}


@app.post("/api/telecalling/{lead_id}/mock")
def mock_call(lead_id: str, _user: User = Depends(current_user), db: Session = Depends(get_db)) -> dict:
    if not db.get(Lead, lead_id):
        raise HTTPException(status_code=404, detail="Lead not found")
    row = CallLog(lead_id=lead_id, disposition="mock", placed=False)
    db.add(row)
    db.commit()
    return {"id": row.id, "placed": False, "provider_called": False}


@app.get("/api/whatsapp")
def whatsapp(_user: User = Depends(current_user), db: Session = Depends(get_db)) -> dict:
    rows = db.query(WaDraft).all()
    return {"items": [{"id": row.id, "lead_id": row.lead_id, "body": row.body, "status": row.status, "sent": False} for row in rows], "live_send": False}


@app.post("/api/whatsapp/drafts")
def wa_draft(body: WaIn, _user: User = Depends(current_user), db: Session = Depends(get_db)) -> dict:
    row = WaDraft(lead_id=body.lead_id, body=body.body, status="pending", sent=False)
    db.add(row)
    db.commit()
    db.refresh(row)
    return {"id": row.id, "status": row.status, "sent": False}


@app.post("/api/whatsapp/{draft_id}/review")
def wa_review(draft_id: str, decision: str, _user: User = Depends(current_user), db: Session = Depends(get_db)) -> dict:
    row = db.get(WaDraft, draft_id)
    if not row:
        raise HTTPException(status_code=404, detail="Draft not found")
    row.status = "approved" if decision == "approve" else "rejected"
    row.sent = False
    db.commit()
    return {"id": row.id, "status": row.status, "sent": False}


@app.get("/api/finance")
def finance(_user: User = Depends(current_user), db: Session = Depends(get_db)) -> dict:
    rows = db.query(Expense).all()
    approved = [row for row in rows if row.status == "approved"]
    return {
        "expenses": [{"id": row.id, "category": row.category, "amount": row.amount, "note": row.note, "status": row.status, "paid": False} for row in rows],
        "operating_expenses": sum(row.amount for row in approved) if approved else None,
        "operating_expenses_available": bool(approved),
        "payments": False,
    }


@app.post("/api/finance/expenses")
def add_expense(body: ExpenseIn, _user: User = Depends(current_user), db: Session = Depends(get_db)) -> dict:
    row = Expense(category=body.category, amount=body.amount, note=body.note, status="pending", paid=False)
    db.add(row)
    db.commit()
    db.refresh(row)
    return {"id": row.id, "status": row.status, "paid": False}


@app.post("/api/finance/expenses/{expense_id}/review")
def review_expense(expense_id: str, decision: str, _user: User = Depends(current_user), db: Session = Depends(get_db)) -> dict:
    row = db.get(Expense, expense_id)
    if not row:
        raise HTTPException(status_code=404, detail="Expense not found")
    row.status = "approved" if decision == "approve" else "rejected"
    row.paid = False
    db.commit()
    return {"id": row.id, "status": row.status, "paid": False}


@app.get("/api/meta/status")
def get_meta_status(_user: User = Depends(current_user)) -> dict:
    return meta_status()


@app.get("/api/meta/history")
def meta_history(_user: User = Depends(current_user), db: Session = Depends(get_db)) -> dict:
    rows = db.query(MetaEvent).order_by(MetaEvent.created_at.desc()).limit(100).all()
    return {"items": [{"id": row.id, "event_key": row.event_key, "leadgen_id": row.leadgen_id, "platform": row.platform, "status": row.status, "error": row.error} for row in rows]}


@app.post("/api/meta/test-lead")
def test_lead(body: TestLeadIn, _user: User = Depends(current_user), db: Session = Depends(get_db)) -> dict:
    if not settings.meta_test_ingest:
        raise HTTPException(status_code=403, detail="Test ingest is disabled")
    event = {
        "leadgen_id": body.leadgen_id,
        "campaign_ext_id": body.campaign_ext_id,
        "adset_id": body.adset_id,
        "ad_id": body.ad_id,
        "platform": body.platform,
        "payload": {"test": True},
    }
    fields = {
        "full_name": body.full_name,
        "phone": body.phone,
        "email": body.email,
        "city": body.city,
        "product": body.product,
        "loan_amount": str(body.loan_amount),
        "monthly_income": str(body.monthly_income),
    }
    data = lead_from_fields(fields, event)
    row = upsert_meta_lead(db, data)
    db.add(MetaEvent(event_key=f"test:{body.leadgen_id}", leadgen_id=body.leadgen_id, platform=body.platform, status="lead_created", payload={"test": True}))
    db.commit()
    db.refresh(row)
    return lead_out(row)


def _verify(request: Request) -> PlainTextResponse:
    params = request.query_params
    try:
        challenge = verify_webhook(params.get("hub.mode"), params.get("hub.verify_token"), params.get("hub.challenge"))
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    return PlainTextResponse(challenge)


async def _ingest(platform: str, request: Request, db: Session) -> dict:
    raw = await request.body()
    if not valid_signature(raw, request.headers.get("X-Hub-Signature-256")):
        raise HTTPException(status_code=403, detail="Meta signature validation failed")
    try:
        payload = json.loads(raw.decode("utf-8") or "{}")
    except Exception as exc:
        raise HTTPException(status_code=400, detail="Webhook payload must be JSON") from exc
    if not isinstance(payload, dict):
        raise HTTPException(status_code=400, detail="Webhook payload must be an object")
    return store_webhook(db, platform, payload)


@app.get("/api/public/meta/facebook")
def verify_facebook(request: Request) -> PlainTextResponse:
    return _verify(request)


@app.get("/api/public/meta/instagram")
def verify_instagram(request: Request) -> PlainTextResponse:
    return _verify(request)


@app.post("/api/public/meta/facebook")
async def ingest_facebook(request: Request, db: Session = Depends(get_db)) -> dict:
    return await _ingest("facebook", request, db)


@app.post("/api/public/meta/instagram")
async def ingest_instagram(request: Request, db: Session = Depends(get_db)) -> dict:
    return await _ingest("instagram", request, db)
