"""Partner and employee support tickets. Users see only their own tickets."""

from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models import NotificationPreference, SupportTicket, User

router = APIRouter(prefix="/api/support", tags=["support"])
ADMIN_ROLES = {"admin", "ceo", "super_admin"}


class TicketIn(BaseModel):
    subject: str = Field(min_length=3, max_length=200)
    body: str = Field(min_length=3, max_length=4000)


class PrefsIn(BaseModel):
    leads: bool = True
    cases: bool = True
    payouts: bool = True
    contests: bool = True
    marketing: bool = False


def _ticket_out(row: SupportTicket) -> dict:
    return {
        "id": str(row.id),
        "subject": row.subject,
        "body": row.body,
        "status": row.status,
        "created_at": row.created_at.isoformat() if row.created_at else "",
    }


def _prefs(db: Session, user: User) -> NotificationPreference:
    row = db.query(NotificationPreference).filter(NotificationPreference.user_id == user.id).first()
    if row:
        return row
    row = NotificationPreference(user_id=user.id)
    db.add(row)
    db.commit()
    db.refresh(row)
    return row


@router.get("/tickets")
def list_tickets(db: Session = Depends(get_db), user: User = Depends(get_current_user)) -> dict:
    query = db.query(SupportTicket)
    if user.role not in ADMIN_ROLES:
        query = query.filter(SupportTicket.user_id == user.id)
    rows = query.order_by(SupportTicket.created_at.desc()).limit(100).all()
    return {"items": [_ticket_out(row) for row in rows]}


@router.post("/tickets")
def create_ticket(body: TicketIn, db: Session = Depends(get_db), user: User = Depends(get_current_user)) -> dict:
    row = SupportTicket(user_id=user.id, subject=body.subject.strip(), body=body.body.strip())
    db.add(row)
    db.commit()
    db.refresh(row)
    return _ticket_out(row)


@router.get("/tickets/{ticket_id}")
def read_ticket(ticket_id: UUID, db: Session = Depends(get_db), user: User = Depends(get_current_user)) -> dict:
    row = db.query(SupportTicket).filter(SupportTicket.id == ticket_id).first()
    if not row or (user.role not in ADMIN_ROLES and row.user_id != user.id):
        raise HTTPException(status_code=404, detail="Ticket not found")
    return _ticket_out(row)


@router.get("/notification-preferences")
def get_prefs(db: Session = Depends(get_db), user: User = Depends(get_current_user)) -> dict:
    row = _prefs(db, user)
    return {
        "leads": row.leads,
        "cases": row.cases,
        "payouts": row.payouts,
        "contests": row.contests,
        "marketing": row.marketing,
    }


@router.put("/notification-preferences")
def save_prefs(body: PrefsIn, db: Session = Depends(get_db), user: User = Depends(get_current_user)) -> dict:
    row = _prefs(db, user)
    row.leads = body.leads
    row.cases = body.cases
    row.payouts = body.payouts
    row.contests = body.contests
    row.marketing = body.marketing
    db.commit()
    return get_prefs(db, user)
