"""RUDRA Direct Business and DSA Business workflow APIs."""

from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models import User
from app.services.rudra_direct import advance, dashboard as direct_dashboard, escalate, review_file, start_file
from app.services.rudra_dsa import dashboard as dsa_dashboard, onboarding, request_activation, request_payout_review, save_ops

router = APIRouter(tags=["rudra-workflows"])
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


class StartIn(BaseModel):
    lead_id: UUID


class AdvanceIn(BaseModel):
    stage: str | None = None
    owner_user_id: UUID | None = None
    eligibility_done: bool | None = None
    documents_done: bool | None = None
    matching_done: bool | None = None
    case_id: UUID | None = None
    revenue_amount: float | None = None


class ReviewIn(BaseModel):
    decision: str
    note: str = ""


class EscalateIn(BaseModel):
    note: str = "Escalated for review"


class PartnerOpsIn(BaseModel):
    checklist: dict[str, bool] | None = None
    agreement_status: str | None = None
    training_status: str | None = None
    assessment_score: int | None = None
    support_note: str | None = None


@router.get("/api/rudra/direct")
def get_direct(_admin: User = Depends(require_admin), db: Session = Depends(get_db)) -> dict:
    return direct_dashboard(db)


@router.post("/api/rudra/direct")
def post_direct(body: StartIn, admin: User = Depends(require_admin), db: Session = Depends(get_db)) -> dict:
    try:
        return start_file(db, admin, body.lead_id)
    except (ValueError, PermissionError, KeyError) as exc:
        raise _http(exc) from exc


@router.post("/api/rudra/direct/{file_id}/advance")
def post_advance(file_id: UUID, body: AdvanceIn, admin: User = Depends(require_admin), db: Session = Depends(get_db)) -> dict:
    try:
        return advance(db, admin, file_id, body.model_dump())
    except (ValueError, PermissionError, KeyError) as exc:
        raise _http(exc) from exc


@router.post("/api/rudra/direct/{file_id}/review")
def post_review(file_id: UUID, body: ReviewIn, admin: User = Depends(require_admin), db: Session = Depends(get_db)) -> dict:
    try:
        return review_file(db, admin, file_id, body.decision, body.note)
    except (ValueError, PermissionError, KeyError) as exc:
        raise _http(exc) from exc


@router.post("/api/rudra/direct/{file_id}/escalate")
def post_escalate(file_id: UUID, body: EscalateIn, admin: User = Depends(require_admin), db: Session = Depends(get_db)) -> dict:
    try:
        return escalate(db, admin, file_id, body.note)
    except (ValueError, PermissionError, KeyError) as exc:
        raise _http(exc) from exc


@router.get("/api/rudra/dsa")
def get_dsa(_admin: User = Depends(require_admin), db: Session = Depends(get_db)) -> dict:
    return dsa_dashboard(db)


@router.get("/api/rudra/onboarding")
def get_onboarding(_admin: User = Depends(require_admin), db: Session = Depends(get_db)) -> dict:
    return onboarding(db)


@router.patch("/api/rudra/dsa/{application_id}")
def patch_dsa(application_id: UUID, body: PartnerOpsIn, admin: User = Depends(require_admin), db: Session = Depends(get_db)) -> dict:
    try:
        return save_ops(db, admin, application_id, body.model_dump())
    except (ValueError, PermissionError, KeyError) as exc:
        raise _http(exc) from exc


@router.post("/api/rudra/dsa/{application_id}/activation")
def post_activation(application_id: UUID, admin: User = Depends(require_admin), db: Session = Depends(get_db)) -> dict:
    try:
        return request_activation(db, admin, application_id)
    except (ValueError, PermissionError, KeyError) as exc:
        raise _http(exc) from exc


@router.post("/api/rudra/dsa/payouts/{payout_id}/review")
def post_payout_review(payout_id: UUID, admin: User = Depends(require_admin), db: Session = Depends(get_db)) -> dict:
    try:
        return request_payout_review(db, admin, payout_id)
    except (ValueError, PermissionError, KeyError) as exc:
        raise _http(exc) from exc
