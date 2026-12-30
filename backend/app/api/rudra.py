"""RUDRA AI operations desk. Admin only. External send, call and payment stay blocked."""

from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models import RudraApproval, RudraAudit, RudraTask, User
from app.services.rudra_finance import finance_snapshot
from app.services.rudra_metrics import live_metrics
from app.services.rudra_orchestrator import (
    MODES,
    approval_out,
    audit,
    create_command,
    decide_approval,
    execute_task,
    settings_row,
    task_out,
)

router = APIRouter(prefix="/api/rudra", tags=["rudra"])

ADMIN_ROLES = {"admin", "ceo", "super_admin"}

MODULES = [
    {"id": "overview", "title": "Overview", "path": "/dashboard/rudra", "status": "ready"},
    {"id": "direct-business", "title": "Direct Business AI", "path": "/dashboard/rudra/direct-business", "status": "not_started"},
    {"id": "telecalling", "title": "Telecalling", "path": "/dashboard/rudra/telecalling", "status": "not_started"},
    {"id": "verification", "title": "Verification & Backend", "path": "/dashboard/rudra/verification", "status": "not_started"},
    {"id": "partner-growth", "title": "Partner Growth AI", "path": "/dashboard/rudra/partner-growth", "status": "not_started"},
    {"id": "onboarding", "title": "Partner Onboarding", "path": "/dashboard/rudra/onboarding", "status": "not_started"},
    {"id": "campaigns", "title": "Campaign Manager", "path": "/dashboard/rudra/campaigns", "status": "not_started"},
    {"id": "marketing", "title": "Marketing & Social Media", "path": "/dashboard/rudra/marketing", "status": "not_started"},
    {"id": "analytics", "title": "Analytics & Reports", "path": "/dashboard/rudra/analytics", "status": "ready"},
    {"id": "approvals", "title": "Approval Centre", "path": "/dashboard/rudra/approvals", "status": "ready"},
    {"id": "settings", "title": "Settings & Integrations", "path": "/dashboard/rudra/settings", "status": "ready"},
]

CHANNELS = [
    {
        "id": "rudra_direct",
        "title": "RUDRA Direct Business",
        "owner": "RUDRA telecalling, verification and backend team",
        "note": "Counted only when the case lead source is marked RUDRA.",
    },
    {
        "id": "human_direct",
        "title": "Human Direct Sales",
        "owner": "ZSM, ASM and Sales Managers",
        "note": "Counted when the case lead source is Self, Direct or Sales.",
    },
    {
        "id": "dsa_partner",
        "title": "DSA & Partner Distribution",
        "owner": "DSA Support Executives",
        "note": "Counted for connector and partner-owned files.",
    },
]

AGENTS = [
    {"id": "campaign", "title": "Campaign Agent"},
    {"id": "lead", "title": "Lead Agent"},
    {"id": "calling", "title": "Calling Agent"},
    {"id": "loan", "title": "Loan Processing Agent"},
    {"id": "document", "title": "Document Agent"},
    {"id": "lender", "title": "Lender Matching Agent"},
    {"id": "login", "title": "Login Desk Agent"},
    {"id": "approval", "title": "Approval Agent"},
    {"id": "finance", "title": "Finance Agent"},
    {"id": "mis", "title": "MIS Agent"},
]


def require_admin(user: User = Depends(get_current_user)) -> User:
    if user.role not in ADMIN_ROLES:
        raise HTTPException(status_code=403, detail="Admin only")
    return user


class CommandIn(BaseModel):
    command: str = Field(min_length=3, max_length=500)


class DecisionIn(BaseModel):
    decision: str = Field(min_length=6, max_length=20)
    reason: str | None = Field(default=None, max_length=500)


class SettingsIn(BaseModel):
    mode: str | None = None
    paused: bool | None = None


def _agent_status(db: Session, agent_id: str) -> dict:
    latest = (
        db.query(RudraTask)
        .filter(RudraTask.agent_id == agent_id)
        .order_by(RudraTask.created_at.desc())
        .first()
    )
    if not latest:
        return {"status": "idle", "progress": 0, "task_id": None}
    progress = {"queued": 10, "awaiting_approval": 25, "running": 60, "paused": 40, "completed": 100, "failed": 100, "rejected": 100, "cancelled": 100}.get(latest.status, 0)
    return {"status": latest.status, "progress": progress, "task_id": str(latest.id)}


@router.get("/health")
def health(_admin: User = Depends(require_admin), _db: Session = Depends(get_db)) -> dict[str, str]:
    return {"status": "ok", "module": "rudra", "phase": "2"}


@router.get("/overview")
def overview(admin: User = Depends(require_admin), db: Session = Depends(get_db)) -> dict:
    control = settings_row(db)
    metrics = live_metrics(db)
    pending = db.query(RudraApproval).filter(RudraApproval.status == "pending").count()
    tasks = db.query(RudraTask).order_by(RudraTask.created_at.desc()).limit(8).all()
    activity = db.query(RudraAudit).order_by(RudraAudit.created_at.desc()).limit(12).all()
    db.commit()
    return {
        "phase": 2,
        "name": "RUDRA AI",
        "status": "paused" if control.paused else control.mode,
        "mode": control.mode,
        "paused": control.paused,
        "autonomous": False,
        "simulation": control.mode == "simulation",
        "live_business_data": True,
        "external_actions_enabled": False,
        "viewer": {"role": admin.role, "name": admin.full_name},
        "modules": MODULES,
        "channels": [
            {**channel, **metrics["channels"].get(channel["id"], {"cases": 0, "disbursed_amount": 0})}
            for channel in CHANNELS
        ],
        "metrics": metrics,
        "approvals_pending": pending,
        "agents": [{**agent, **_agent_status(db, agent["id"])} for agent in AGENTS],
        "tasks": [task_out(task) for task in tasks],
        "activity": [
            {
                "id": str(row.id),
                "action": row.action,
                "entity_type": row.entity_type,
                "detail": row.detail or {},
                "created_at": row.created_at.isoformat() if row.created_at else None,
            }
            for row in activity
        ],
        "cost_units": 0,
    }


@router.post("/commands")
def post_command(body: CommandIn, admin: User = Depends(require_admin), db: Session = Depends(get_db)) -> dict:
    task = create_command(db, admin, body.command)
    db.commit()
    db.refresh(task)
    return task_out(task)


@router.get("/tasks")
def list_tasks(_admin: User = Depends(require_admin), db: Session = Depends(get_db)) -> dict:
    rows = db.query(RudraTask).order_by(RudraTask.created_at.desc()).limit(50).all()
    return {"tasks": [task_out(row) for row in rows]}


@router.post("/tasks/{task_id}/run")
def run_task(task_id: UUID, admin: User = Depends(require_admin), db: Session = Depends(get_db)) -> dict:
    task = db.query(RudraTask).filter(RudraTask.id == task_id).first()
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    execute_task(db, task, admin)
    db.commit()
    db.refresh(task)
    return task_out(task)


@router.post("/tasks/{task_id}/retry")
def retry_task(task_id: UUID, admin: User = Depends(require_admin), db: Session = Depends(get_db)) -> dict:
    task = db.query(RudraTask).filter(RudraTask.id == task_id).first()
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    if task.status not in {"failed", "paused"}:
        raise HTTPException(status_code=400, detail="Only failed or paused tasks can retry")
    task.retry_count = int(task.retry_count or 0) + 1
    execute_task(db, task, admin)
    db.commit()
    db.refresh(task)
    return task_out(task)


@router.get("/approvals")
def list_approvals(_admin: User = Depends(require_admin), db: Session = Depends(get_db)) -> dict:
    rows = db.query(RudraApproval).order_by(RudraApproval.created_at.desc()).limit(50).all()
    return {"approvals": [approval_out(row) for row in rows]}


@router.post("/approvals/{approval_id}")
def post_approval(approval_id: UUID, body: DecisionIn, admin: User = Depends(require_admin), db: Session = Depends(get_db)) -> dict:
    try:
        row = decide_approval(db, admin, approval_id, body.decision, body.reason)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    db.commit()
    db.refresh(row)
    return approval_out(row)


@router.get("/settings")
def get_settings(_admin: User = Depends(require_admin), db: Session = Depends(get_db)) -> dict:
    row = settings_row(db)
    db.commit()
    return {"mode": row.mode, "paused": row.paused, "modes": sorted(MODES), "external_actions_enabled": False}


@router.post("/settings")
def post_settings(body: SettingsIn, admin: User = Depends(require_admin), db: Session = Depends(get_db)) -> dict:
    row = settings_row(db)
    if body.mode is not None:
        if body.mode not in MODES:
            raise HTTPException(status_code=400, detail="Unknown mode")
        row.mode = body.mode
    if body.paused is not None:
        row.paused = body.paused
    row.updated_by = admin.id
    audit(db, admin, "settings_updated", "settings", "1", {"mode": row.mode, "paused": row.paused})
    db.commit()
    return {"mode": row.mode, "paused": row.paused, "external_actions_enabled": False}


@router.get("/finance")
def get_finance(_admin: User = Depends(require_admin), db: Session = Depends(get_db)) -> dict:
    return finance_snapshot(db)


@router.get("/audit")
def get_audit(_admin: User = Depends(require_admin), db: Session = Depends(get_db)) -> dict:
    rows = db.query(RudraAudit).order_by(RudraAudit.created_at.desc()).limit(50).all()
    return {
        "events": [
            {
                "id": str(row.id),
                "action": row.action,
                "entity_type": row.entity_type,
                "entity_id": row.entity_id,
                "detail": row.detail or {},
                "created_at": row.created_at.isoformat() if row.created_at else None,
            }
            for row in rows
        ]
    }
