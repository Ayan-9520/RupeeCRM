"""Contest and Rewards command centre for authorized administrators."""

from __future__ import annotations

import csv
import io
from datetime import datetime, timezone
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models import ContestChannelSetting, ContestDeliveryLog, ContestEvent, ContestProgress, ContestWinner, PartnerContest, User
from app.services.contest_engine import ADMIN_ROLES, command_centre, contest_payload, ensure_defaults, recompute_all, recompute_contest, slabs_for
from app.services.contest_notify import channel_map, emit_event, retry_delivery

router = APIRouter(prefix="/api/contest-centre", tags=["contest-centre"])


class WinnerDecision(BaseModel):
    status: str
    notes: str = ""


class ChannelPatch(BaseModel):
    enabled: bool | None = None


def require_admin(user: User = Depends(get_current_user)) -> User:
    if user.role not in ADMIN_ROLES:
        raise HTTPException(status_code=403, detail="Admin only")
    return user


@router.get("/overview")
def overview(db: Session = Depends(get_db), user: User = Depends(require_admin)) -> dict:
    ensure_defaults(db)
    recompute_all(db, notify=False)
    return command_centre(db)


@router.post("/recompute")
def recompute(db: Session = Depends(get_db), user: User = Depends(require_admin)) -> dict:
    recompute_all(db, notify=True)
    return command_centre(db)


@router.get("/matrix")
def matrix(contest_id: UUID | None = None, db: Session = Depends(get_db), user: User = Depends(require_admin)) -> dict:
    ensure_defaults(db)
    query = db.query(PartnerContest)
    if contest_id:
        query = query.filter(PartnerContest.id == contest_id)
    contests = query.all()
    items = []
    for contest in contests:
        recompute_contest(db, contest, notify=False)
        progress = db.query(ContestProgress).filter(ContestProgress.contest_id == contest.id).order_by(ContestProgress.rank.asc()).all()
        users = {row.id: row for row in db.query(User).filter(User.id.in_([item.user_id for item in progress] or [])).all()} if progress else {}
        slabs = {slab.id: slab for slab in slabs_for(db, contest.id)}
        items.append(
            {
                "contest": contest_payload(db, contest, include_draft_rules=True),
                "rows": [
                    {
                        "rank": row.rank,
                        "name": (users.get(row.user_id).full_name if users.get(row.user_id) else "") or "Partner",
                        "dsa_id": (users.get(row.user_id).dsa_id if users.get(row.user_id) else "") or "",
                        "disbursed_amount": float(row.disbursed_amount or 0),
                        "qualified_files": row.qualified_files,
                        "pending_pdd_files": row.pending_pdd_files,
                        "status": row.status,
                        "badges": row.badges or [],
                        "reward": slabs.get(row.current_slab_id).reward_title if slabs.get(row.current_slab_id) else "",
                        "destination": slabs.get(row.current_slab_id).reward_destination if slabs.get(row.current_slab_id) else "",
                    }
                    for row in progress
                ],
            }
        )
    db.commit()
    return {"items": items}


@router.get("/leaderboard")
def leaderboard(contest_id: UUID | None = None, db: Session = Depends(get_db), user: User = Depends(require_admin)) -> dict:
    ensure_defaults(db)
    query = db.query(PartnerContest)
    if contest_id:
        query = query.filter(PartnerContest.id == contest_id)
    items = []
    for contest in query.all():
        recompute_contest(db, contest, notify=False)
        progress = db.query(ContestProgress).filter(ContestProgress.contest_id == contest.id).order_by(ContestProgress.rank.asc()).all()
        users = {row.id: row for row in db.query(User).filter(User.id.in_([item.user_id for item in progress] or [])).all()} if progress else {}
        items.append(
            {
                "contest_id": str(contest.id),
                "title": contest.title,
                "status": contest.status,
                "rows": [
                    {
                        "rank": row.rank,
                        "name": (users.get(row.user_id).full_name if users.get(row.user_id) else "") or "Partner",
                        "dsa_id": (users.get(row.user_id).dsa_id if users.get(row.user_id) else "") or "",
                        "disbursed_amount": float(row.disbursed_amount or 0),
                        "status": row.status,
                    }
                    for row in progress
                ],
            }
        )
    db.commit()
    return {"items": items}


@router.get("/winners")
def winners(db: Session = Depends(get_db), user: User = Depends(require_admin)) -> dict:
    rows = db.query(ContestWinner).order_by(ContestWinner.created_at.desc()).all()
    users = {row.id: row for row in db.query(User).filter(User.id.in_([item.user_id for item in rows] or [])).all()} if rows else {}
    contests = {row.id: row for row in db.query(PartnerContest).all()}
    return {
        "items": [
            {
                "id": str(row.id),
                "contest_id": str(row.contest_id),
                "contest": contests.get(row.contest_id).title if contests.get(row.contest_id) else "",
                "name": (users.get(row.user_id).full_name if users.get(row.user_id) else "") or "Partner",
                "dsa_id": (users.get(row.user_id).dsa_id if users.get(row.user_id) else "") or "",
                "status": row.status,
                "reward_cost": float(row.reward_cost or 0),
                "notes": row.notes,
            }
            for row in rows
        ]
    }


@router.post("/winners/{winner_id}")
def decide_winner(
    winner_id: UUID,
    body: WinnerDecision,
    db: Session = Depends(get_db),
    user: User = Depends(require_admin),
) -> dict:
    row = db.query(ContestWinner).filter(ContestWinner.id == winner_id).first()
    if not row:
        raise HTTPException(status_code=404, detail="Winner record not found")
    if body.status not in {"approved", "rejected", "pending"}:
        raise HTTPException(status_code=400, detail="Status must be approved, rejected or pending")
    contest = db.query(PartnerContest).filter(PartnerContest.id == row.contest_id).first()
    if contest and contest.status != "published" and body.status == "approved":
        raise HTTPException(status_code=400, detail="Publish the contest before approving winners")
    row.status = body.status
    row.notes = body.notes
    row.decided_by = user.id
    row.decided_at = datetime.now(timezone.utc)
    partner = db.query(User).filter(User.id == row.user_id).first()
    emit_event(
        db,
        contest_id=row.contest_id,
        partner=partner,
        event_key="winner_announcement",
        values={"name": partner.full_name if partner else "Partner", "contest": contest.title if contest else "", "status": body.status},
    )
    db.commit()
    return {"id": str(row.id), "status": row.status}


@router.get("/notifications")
def notifications(db: Session = Depends(get_db), user: User = Depends(require_admin)) -> dict:
    events = db.query(ContestEvent).order_by(ContestEvent.created_at.desc()).limit(80).all()
    logs = db.query(ContestDeliveryLog).order_by(ContestDeliveryLog.created_at.desc()).limit(200).all()
    channels = channel_map(db)
    db.commit()
    return {
        "channels": [
            {
                "channel": row.channel,
                "enabled": row.enabled,
                "live": row.live,
                "provider": row.provider,
                "notes": row.notes,
            }
            for row in channels.values()
        ],
        "events": [
            {"id": str(row.id), "event_key": row.event_key, "title": row.title, "body": row.body, "created_at": row.created_at.isoformat() if row.created_at else ""}
            for row in events
        ],
        "deliveries": [
            {
                "id": str(row.id),
                "event_id": str(row.event_id),
                "channel": row.channel,
                "status": row.status,
                "attempts": row.attempts,
                "last_error": row.last_error,
            }
            for row in logs
        ],
    }


@router.post("/notifications/{log_id}/retry")
def retry(log_id: UUID, db: Session = Depends(get_db), user: User = Depends(require_admin)) -> dict:
    row = db.query(ContestDeliveryLog).filter(ContestDeliveryLog.id == log_id).first()
    if not row:
        raise HTTPException(status_code=404, detail="Delivery log not found")
    retry_delivery(db, row)
    db.commit()
    return {"id": str(row.id), "status": row.status, "attempts": row.attempts, "last_error": row.last_error}


@router.put("/channels/{channel}")
def update_channel(channel: str, body: ChannelPatch, db: Session = Depends(get_db), user: User = Depends(require_admin)) -> dict:
    row = db.query(ContestChannelSetting).filter(ContestChannelSetting.channel == channel).first()
    if not row:
        raise HTTPException(status_code=404, detail="Channel not found")
    if channel != "in_app" and body.enabled:
        raise HTTPException(status_code=400, detail="External contest channels stay disabled until an authorized provider is configured")
    if body.enabled is not None:
        row.enabled = body.enabled
    row.live = False if channel != "in_app" else row.live
    db.commit()
    return {"channel": row.channel, "enabled": row.enabled, "live": row.live}


@router.get("/reports")
def reports(db: Session = Depends(get_db), user: User = Depends(require_admin)) -> dict:
    overview_data = command_centre(db)
    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "summary": overview_data,
        "export": "/api/contest-centre/reports.csv",
    }


@router.get("/reports.csv")
def reports_csv(db: Session = Depends(get_db), user: User = Depends(require_admin)):
    ensure_defaults(db)
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(["contest", "status", "dsa", "name", "rank", "disbursed", "files", "pending_pdd", "qualification", "reward_status"])
    contests = {row.id: row for row in db.query(PartnerContest).all()}
    users = {row.id: row for row in db.query(User).all()}
    for row in db.query(ContestProgress).order_by(ContestProgress.contest_id, ContestProgress.rank).all():
        contest = contests.get(row.contest_id)
        partner = users.get(row.user_id)
        writer.writerow(
            [
                contest.title if contest else "",
                contest.status if contest else "",
                partner.dsa_id if partner else "",
                partner.full_name if partner else "",
                row.rank,
                float(row.disbursed_amount or 0),
                row.qualified_files,
                row.pending_pdd_files,
                float(row.qualification_percent or 0),
                row.status,
            ]
        )
    buffer.seek(0)
    return StreamingResponse(iter([buffer.getvalue()]), media_type="text/csv", headers={"Content-Disposition": "attachment; filename=contest-mis.csv"})
