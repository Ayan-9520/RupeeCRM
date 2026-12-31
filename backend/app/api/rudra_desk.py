"""RUDRA lead desk, knowledge engine, conversation memory and public chatbot."""

from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, File, HTTPException, Query, Request, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.rate_limit import check_rate_limit
from app.db.session import get_db
from app.models import User
from app.services.rudra_chat import add_manual_note, chat, conversation_detail, list_conversations
from app.services.rudra_knowledge import list_articles, publish_article, save_article, search_published, versions
from app.services.rudra_leads import (
    add_task,
    assign_lead,
    create_manual,
    history,
    import_file,
    list_desk,
    set_consent,
    set_followup,
)

router = APIRouter(tags=["rudra-desk"])
public_router = APIRouter(prefix="/api/public/rudra-chat", tags=["rudra-chat"])
ADMIN_ROLES = {"admin", "ceo", "super_admin"}


def require_admin(user: User = Depends(get_current_user)) -> User:
    if user.role not in ADMIN_ROLES:
        raise HTTPException(status_code=403, detail="Admin only")
    return user


def _http(exc: Exception) -> HTTPException:
    if isinstance(exc, PermissionError):
        return HTTPException(status_code=409, detail=str(exc))
    if isinstance(exc, KeyError):
        return HTTPException(status_code=404, detail=str(exc))
    return HTTPException(status_code=400, detail=str(exc))


class LeadIn(BaseModel):
    applicant_name: str = "Manual Lead"
    full_phone: str
    email: str | None = None
    city: str = "Unknown"
    state: str | None = None
    loan_amount: float = 0
    monthly_income: float | None = None
    employment_type: str | None = None
    product: str = "lap"
    source: str = "rudra_manual"
    consent: bool = False


class AssignIn(BaseModel):
    user_id: UUID
    reassign: bool = False


class FollowupIn(BaseModel):
    followup_at: str


class ConsentIn(BaseModel):
    consent: bool = True
    opt_out: bool = False
    reason: str = ""


class TaskIn(BaseModel):
    title: str = Field(min_length=3, max_length=200)
    assigned_user_id: UUID | None = None


class KnowledgeIn(BaseModel):
    product: str = "lap"
    category: str = "faq"
    title: str
    body: str
    tags: list[str] = []
    source_ref: str = ""
    effective_from: str | None = None
    effective_to: str | None = None


class ChatIn(BaseModel):
    message: str = Field(min_length=2, max_length=1000)
    conversation_id: str | None = None
    language: str = "en"
    phone: str | None = None
    consent: bool = False
    product: str | None = None
    name: str | None = None
    city: str | None = None
    amount: float | None = None
    rate: float | None = None
    months: int | None = None
    monthly_income: float | None = None


class NoteIn(BaseModel):
    channel: str = "manual"
    note: str = Field(min_length=2, max_length=1000)


@router.get("/api/rudra/leads")
def get_leads(q: str | None = Query(default=None), _admin: User = Depends(require_admin), db: Session = Depends(get_db)) -> dict:
    return list_desk(db, q)


@router.post("/api/rudra/leads")
def post_lead(body: LeadIn, admin: User = Depends(require_admin), db: Session = Depends(get_db)) -> dict:
    try:
        return create_manual(db, admin, body.model_dump())
    except (ValueError, PermissionError) as exc:
        raise _http(exc) from exc


@router.post("/api/rudra/leads/import")
async def post_import(admin: User = Depends(require_admin), db: Session = Depends(get_db), file: UploadFile = File(...)) -> dict:
    try:
        return import_file(db, admin, file.filename or "leads.csv", await file.read())
    except (ValueError, PermissionError) as exc:
        raise _http(exc) from exc


@router.post("/api/rudra/leads/{lead_id}/assign")
def post_assign(lead_id: UUID, body: AssignIn, admin: User = Depends(require_admin), db: Session = Depends(get_db)) -> dict:
    try:
        return assign_lead(db, admin, lead_id, body.user_id, body.reassign)
    except (ValueError, PermissionError, KeyError) as exc:
        raise _http(exc) from exc


@router.post("/api/rudra/leads/{lead_id}/followup")
def post_followup(lead_id: UUID, body: FollowupIn, admin: User = Depends(require_admin), db: Session = Depends(get_db)) -> dict:
    try:
        return set_followup(db, admin, lead_id, body.followup_at)
    except (ValueError, PermissionError, KeyError) as exc:
        raise _http(exc) from exc


@router.post("/api/rudra/leads/{lead_id}/consent")
def post_consent(lead_id: UUID, body: ConsentIn, admin: User = Depends(require_admin), db: Session = Depends(get_db)) -> dict:
    try:
        return set_consent(db, admin, lead_id, body.consent, body.opt_out, body.reason)
    except (ValueError, PermissionError, KeyError) as exc:
        raise _http(exc) from exc


@router.post("/api/rudra/leads/{lead_id}/tasks")
def post_task(lead_id: UUID, body: TaskIn, admin: User = Depends(require_admin), db: Session = Depends(get_db)) -> dict:
    try:
        return add_task(db, admin, lead_id, body.title, body.assigned_user_id)
    except (ValueError, PermissionError, KeyError) as exc:
        raise _http(exc) from exc


@router.get("/api/rudra/leads/{lead_id}/history")
def get_history(lead_id: UUID, _admin: User = Depends(require_admin), db: Session = Depends(get_db)) -> dict:
    return history(db, lead_id)


@router.get("/api/rudra/knowledge")
def get_knowledge(product: str | None = None, status: str | None = None, _admin: User = Depends(require_admin), db: Session = Depends(get_db)) -> dict:
    return list_articles(db, product, status)


@router.post("/api/rudra/knowledge")
def post_knowledge(body: KnowledgeIn, admin: User = Depends(require_admin), db: Session = Depends(get_db)) -> dict:
    try:
        return save_article(db, admin, body.model_dump())
    except (ValueError, PermissionError) as exc:
        raise _http(exc) from exc


@router.patch("/api/rudra/knowledge/{article_id}")
def patch_knowledge(article_id: UUID, body: KnowledgeIn, admin: User = Depends(require_admin), db: Session = Depends(get_db)) -> dict:
    try:
        return save_article(db, admin, body.model_dump(), article_id)
    except (ValueError, PermissionError, KeyError) as exc:
        raise _http(exc) from exc


@router.post("/api/rudra/knowledge/{article_id}/publish")
def post_publish(article_id: UUID, admin: User = Depends(require_admin), db: Session = Depends(get_db)) -> dict:
    try:
        return publish_article(db, admin, article_id)
    except (ValueError, PermissionError, KeyError) as exc:
        raise _http(exc) from exc


@router.get("/api/rudra/knowledge/{article_id}/versions")
def get_versions(article_id: UUID, _admin: User = Depends(require_admin), db: Session = Depends(get_db)) -> dict:
    return {"versions": versions(db, article_id)}


@router.get("/api/rudra/knowledge-search")
def get_search(q: str = "", product: str | None = None, _admin: User = Depends(require_admin), db: Session = Depends(get_db)) -> dict:
    return {"results": search_published(db, q, product)}


@router.get("/api/rudra/conversations")
def get_conversations(_admin: User = Depends(require_admin), db: Session = Depends(get_db)) -> dict:
    return list_conversations(db)


@router.get("/api/rudra/conversations/{conversation_id}")
def get_conversation(conversation_id: UUID, _admin: User = Depends(require_admin), db: Session = Depends(get_db)) -> dict:
    try:
        return conversation_detail(db, conversation_id)
    except KeyError as exc:
        raise _http(exc) from exc


@router.post("/api/rudra/conversations/{conversation_id}/notes")
def post_note(conversation_id: UUID, body: NoteIn, _admin: User = Depends(require_admin), db: Session = Depends(get_db)) -> dict:
    try:
        return add_manual_note(db, conversation_id, body.channel, body.note)
    except (ValueError, KeyError) as exc:
        raise _http(exc) from exc


@router.post("/api/rudra/chat")
def admin_chat(body: ChatIn, _admin: User = Depends(require_admin), db: Session = Depends(get_db)) -> dict:
    try:
        return chat(db, body.model_dump())
    except ValueError as exc:
        raise _http(exc) from exc


@public_router.post("")
def public_chat(body: ChatIn, request: Request, db: Session = Depends(get_db)) -> dict:
    check_rate_limit(request, limit=30, window_sec=60, scope="rudra_chat")
    try:
        return chat(db, body.model_dump())
    except ValueError as exc:
        raise _http(exc) from exc
