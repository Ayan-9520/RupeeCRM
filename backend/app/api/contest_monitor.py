"""Department-authorized contest monitoring. No budget, reward cost, or admin controls."""

from __future__ import annotations

from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models import ContestEvent, ContestProgress, LeadPurchase, MarketingAsset, PartnerContest, User
from app.services.contest_engine import (
    ADMIN_ROLES,
    LIVE_STATUSES,
    PARTNER_ROLES,
    ensure_defaults,
    matrix_row,
    near_band,
    recompute_contest,
    slabs_for,
)
from app.services.loan_cases import _visible

router = APIRouter(prefix="/api/contest-monitor", tags=["contest-monitor"])
STAFF_ROLES = {"caller", "coordinator"} | ADMIN_ROLES
FOLLOWUP_LEVELS = {"rm", "manager", "business_head"}


def can_follow_up(user: User) -> bool:
    return user.role in ADMIN_ROLES or user.finance_level in FOLLOWUP_LEVELS


class FollowupIn(BaseModel):
    contest_id: str
    partner_id: str
    title: str = Field(min_length=3, max_length=200)
    note: str = Field(default="", max_length=500)
    due_on: str = ""


def require_monitor(user: User = Depends(get_current_user)) -> User:
    if user.role not in STAFF_ROLES:
        raise HTTPException(status_code=403, detail="Contest monitoring is not on this login")
    if user.role in ADMIN_ROLES:
        return user
    if (user.department or "").upper() == "HR" or user.finance_level == "accounts":
        raise HTTPException(status_code=403, detail="Contest monitoring is not on this desk")
    return user


def assigned_partner_ids(db: Session, user: User) -> set:
    if user.role in ADMIN_ROLES or (user.department or "").upper() == "ITM":
        return {row.id for row in db.query(User).filter(User.role.in_(tuple(PARTNER_ROLES)), User.is_active.is_(True)).all()}
    if user.finance_level == "rm":
        return {
            row.id
            for row in db.query(User).filter(
                User.role.in_(tuple(PARTNER_ROLES)),
                (User.rm1_user_id == user.id) | (User.rm2_user_id == user.id),
            )
        }
    if user.finance_level in {"manager", "business_head"}:
        team = [row.id for row in db.query(User).filter(User.reports_to_user_id == user.id).all()]
        return {
            row.id
            for row in db.query(User).filter(
                User.role.in_(tuple(PARTNER_ROLES)),
                (User.rm1_user_id.in_(team or [user.id])) | (User.reports_to_user_id == user.id),
            )
        }
    if (user.department or "").upper() == "SALES":
        return {
            row.id
            for row in db.query(User).filter(
                User.role.in_(tuple(PARTNER_ROLES)),
                (User.reports_to_user_id == user.id) | (User.rm1_user_id == user.id),
            )
        }
    if user.role == "caller":
        buyer_ids = {
            row.buyer_user_id
            for row in db.query(LeadPurchase).filter(LeadPurchase.assigned_caller_id == user.id).all()
            if row.buyer_user_id
        }
        return buyer_ids
    if (user.department or "").upper() in {"OPS", "BACKEND", "LOGIN"}:
        partner_ids = set()
        for case in _visible(db, user).all():
            if case.partner_user_id:
                partner_ids.add(case.partner_user_id)
        return partner_ids
    return set()


def _safe_row(item: dict) -> dict:
    hidden = {"reward_cost", "counted", "excluded", "approval_status", "budget_amount", "commission"}
    return {key: value for key, value in item.items() if key not in hidden}


@router.get("")
def monitor(db: Session = Depends(get_db), user: User = Depends(require_monitor)) -> dict:
    ensure_defaults(db)
    partner_ids = assigned_partner_ids(db, user)
    contests = (
        db.query(PartnerContest)
        .filter(PartnerContest.status.in_(tuple(LIVE_STATUSES)))
        .order_by(PartnerContest.created_at.asc())
        .all()
    )
    for contest in contests:
        recompute_contest(db, contest, notify=False)
    db.commit()
    partners = {row.id: row for row in db.query(User).filter(User.id.in_(list(partner_ids) or [uuid4()])).all()}
    items = []
    for contest in contests:
        slabs = {slab.id: slab for slab in slabs_for(db, contest.id)}
        rows = db.query(ContestProgress).filter(ContestProgress.contest_id == contest.id).all()
        for row in rows:
            if row.user_id not in partner_ids:
                continue
            payload = _safe_row(matrix_row(db, contest, row, partners.get(row.user_id), slabs, None, ""))
            payload["near_band"] = near_band(float(row.qualification_percent or 0), row.status)
            items.append(payload)
    followups = (
        db.query(ContestEvent)
        .filter(ContestEvent.event_key == "rm_followup")
        .order_by(ContestEvent.created_at.desc())
        .limit(100)
        .all()
    )
    followup_items = []
    for row in followups:
        payload = row.payload or {}
        if user.role not in ADMIN_ROLES and str(payload.get("owner_id") or "") != str(user.id) and row.user_id not in partner_ids:
            continue
        followup_items.append(
            {
                "id": str(row.id),
                "contest_id": str(row.contest_id),
                "partner_id": str(row.user_id) if row.user_id else "",
                "title": row.title,
                "note": row.body,
                "status": payload.get("status") or "open",
                "due_on": payload.get("due_on") or "",
            }
        )
    marketing = [
        {"id": str(row.id), "title": row.title, "kind": row.kind, "body": row.body}
        for row in db.query(MarketingAsset).filter(MarketingAsset.approved.is_(True), MarketingAsset.product == "contest").all()
    ]
    near = [row for row in items if row.get("near_band")]
    pending = [row for row in items if int(row.get("pending_pdd_files") or 0) > 0]
    alerts = []
    for row in near:
        alerts.append({"kind": "near", "title": f"{row.get('name')} is near qualification", "partner_id": row.get("user_id")})
    for row in pending:
        alerts.append({"kind": "pdd", "title": f"{row.get('name')} has pending PDD", "partner_id": row.get("user_id")})
    return {
        "desk": "admin" if user.role in ADMIN_ROLES else (user.finance_level or user.department or user.role),
        "can_follow_up": can_follow_up(user),
        "contests": [{"id": str(row.id), "title": row.title, "start_on": row.start_on, "end_on": row.end_on} for row in contests],
        "partners": items,
        "near": near,
        "pending_pdd": pending,
        "alerts": alerts,
        "followups": followup_items,
        "marketing": marketing,
        "team": {
            "assigned": len(partner_ids),
            "tracked": len(items),
            "qualified": len([row for row in items if row.get("status") == "qualified"]),
            "near": len(near),
            "pending_pdd": len(pending),
        },
        "published": len(contests),
        "message": "" if contests else "No published contests",
    }


@router.post("/followups")
def create_followup(body: FollowupIn, db: Session = Depends(get_db), user: User = Depends(require_monitor)) -> dict:
    if not can_follow_up(user):
        raise HTTPException(status_code=403, detail="Follow-up tasks are not on this desk")
    partner_ids = assigned_partner_ids(db, user)
    try:
        contest_id = UUID(body.contest_id)
        partner_id = UUID(body.partner_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail="Invalid contest or partner") from exc
    contest = db.query(PartnerContest).filter(PartnerContest.id == contest_id).first()
    if not contest or contest.status not in LIVE_STATUSES:
        raise HTTPException(status_code=404, detail="Contest not found")
    if partner_id not in partner_ids and user.role not in ADMIN_ROLES:
        raise HTTPException(status_code=403, detail="This DSA is not assigned to you")
    event = ContestEvent(
        id=uuid4(),
        contest_id=contest.id,
        user_id=partner_id,
        event_key="rm_followup",
        title=body.title.strip(),
        body=body.note.strip(),
        payload={"owner_id": str(user.id), "status": "open", "due_on": body.due_on},
    )
    db.add(event)
    db.commit()
    return {"id": str(event.id), "status": "open"}


@router.post("/followups/{followup_id}/done")
def close_followup(followup_id: UUID, db: Session = Depends(get_db), user: User = Depends(require_monitor)) -> dict:
    row = db.query(ContestEvent).filter(ContestEvent.id == followup_id, ContestEvent.event_key == "rm_followup").first()
    if not row:
        raise HTTPException(status_code=404, detail="Follow-up not found")
    payload = dict(row.payload or {})
    if user.role not in ADMIN_ROLES and str(payload.get("owner_id") or "") != str(user.id):
        raise HTTPException(status_code=403, detail="This follow-up is not on your desk")
    payload["status"] = "done"
    row.payload = payload
    db.commit()
    return {"id": str(row.id), "status": "done"}
