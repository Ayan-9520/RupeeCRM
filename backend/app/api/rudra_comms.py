"""RUDRA telecalling desk, WhatsApp workflow and disabled provider adapters."""

from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models import User
from app.services.rudra_adapters import adapters_status
from app.services.rudra_calling import assign_caller, desk as calling_desk, mock_session, place_call_blocked, save_disposition
from app.services.rudra_whatsapp import copy_message, desk as whatsapp_desk, draft_message, review_message, review_template, save_template, send_blocked

router = APIRouter(tags=["rudra-comms"])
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


class AssignIn(BaseModel):
    caller_user_id: UUID


class DispositionIn(BaseModel):
    disposition: str
    note: str = ""
    callback_at: str | None = None


class TemplateIn(BaseModel):
    kind: str = "product"
    product: str = ""
    title: str
    body: str


class ReviewIn(BaseModel):
    decision: str


class DraftIn(BaseModel):
    lead_id: str | None = None
    template_id: str | None = None
    kind: str = "manual"
    body: str = ""


@router.get("/api/rudra/adapters")
def get_adapters(_admin: User = Depends(require_admin)) -> dict:
    return adapters_status()


@router.get("/api/rudra/telecalling")
def get_telecalling(_admin: User = Depends(require_admin), db: Session = Depends(get_db)) -> dict:
    return calling_desk(db)


@router.post("/api/rudra/telecalling/{lead_id}/assign")
def post_assign(lead_id: UUID, body: AssignIn, admin: User = Depends(require_admin), db: Session = Depends(get_db)) -> dict:
    try:
        return assign_caller(db, admin, lead_id, body.caller_user_id)
    except (ValueError, PermissionError, KeyError) as exc:
        raise _http(exc) from exc


@router.post("/api/rudra/telecalling/{lead_id}/disposition")
def post_disposition(lead_id: UUID, body: DispositionIn, admin: User = Depends(require_admin), db: Session = Depends(get_db)) -> dict:
    try:
        return save_disposition(db, admin, lead_id, body.model_dump())
    except (ValueError, PermissionError, KeyError) as exc:
        raise _http(exc) from exc


@router.post("/api/rudra/telecalling/{lead_id}/mock")
def post_mock(lead_id: UUID, admin: User = Depends(require_admin), db: Session = Depends(get_db)) -> dict:
    try:
        return mock_session(db, admin, lead_id)
    except (ValueError, PermissionError, KeyError) as exc:
        raise _http(exc) from exc


@router.post("/api/rudra/telecalling/{lead_id}/call")
def post_call(lead_id: UUID, _admin: User = Depends(require_admin)) -> dict:
    try:
        return place_call_blocked()
    except PermissionError as exc:
        raise _http(exc) from exc


@router.get("/api/rudra/whatsapp")
def get_whatsapp(_admin: User = Depends(require_admin), db: Session = Depends(get_db)) -> dict:
    return whatsapp_desk(db)


@router.post("/api/rudra/whatsapp/templates")
def post_template(body: TemplateIn, admin: User = Depends(require_admin), db: Session = Depends(get_db)) -> dict:
    try:
        return save_template(db, admin, body.model_dump())
    except (ValueError, PermissionError) as exc:
        raise _http(exc) from exc


@router.post("/api/rudra/whatsapp/templates/{template_id}/review")
def post_template_review(template_id: UUID, body: ReviewIn, admin: User = Depends(require_admin), db: Session = Depends(get_db)) -> dict:
    try:
        return review_template(db, admin, template_id, body.decision)
    except (ValueError, PermissionError, KeyError) as exc:
        raise _http(exc) from exc


@router.post("/api/rudra/whatsapp/drafts")
def post_draft(body: DraftIn, admin: User = Depends(require_admin), db: Session = Depends(get_db)) -> dict:
    try:
        return draft_message(db, admin, body.model_dump())
    except (ValueError, PermissionError, KeyError) as exc:
        raise _http(exc) from exc


@router.post("/api/rudra/whatsapp/messages/{message_id}/review")
def post_message_review(message_id: UUID, body: ReviewIn, admin: User = Depends(require_admin), db: Session = Depends(get_db)) -> dict:
    try:
        return review_message(db, admin, message_id, body.decision)
    except (ValueError, PermissionError, KeyError) as exc:
        raise _http(exc) from exc


@router.post("/api/rudra/whatsapp/messages/{message_id}/copy")
def post_copy(message_id: UUID, admin: User = Depends(require_admin), db: Session = Depends(get_db)) -> dict:
    try:
        return copy_message(db, admin, message_id)
    except (ValueError, PermissionError, KeyError) as exc:
        raise _http(exc) from exc


@router.post("/api/rudra/whatsapp/messages/{message_id}/send")
def post_send(message_id: UUID, _admin: User = Depends(require_admin)) -> dict:
    try:
        return send_blocked()
    except PermissionError as exc:
        raise _http(exc) from exc
