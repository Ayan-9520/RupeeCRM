"""RUDRA AI operations desk. Admin only. External send, call and payment stay blocked."""

from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.rate_limit import check_rate_limit
from app.db.session import get_db
from app.models import RudraAgent, RudraApproval, RudraAudit, RudraHandoff, RudraSchedule, RudraTask, User
from app.services.rudra_finance import finance_snapshot
from app.services.rudra_intelligence import exceptions, recommendations
from app.services.rudra_metrics import live_metrics
from app.services.rudra_orchestrator import (
    MODES,
    approval_out,
    audit,
    create_command,
    decide_approval,
    read_settings,
    settings_row,
    task_out,
    MAX_RETRIES,
)
from app.services.rudra_local_ai import local_ai_status
from app.services.rudra_queue import dispatch_task, enqueue_or_run, queue_status

router = APIRouter(prefix="/api/rudra", tags=["rudra"])

ADMIN_ROLES = {"admin", "ceo", "super_admin"}

MODULES = [
    {"id": "overview", "title": "Overview", "path": "/dashboard/rudra", "status": "ready"},
    {"id": "direct-business", "title": "Direct Business AI", "path": "/dashboard/rudra/direct-business", "status": "live"},
    {"id": "telecalling", "title": "Telecalling", "path": "/dashboard/rudra/telecalling", "status": "live"},
    {"id": "verification", "title": "Verification & Backend", "path": "/dashboard/rudra/verification", "status": "not_started"},
    {"id": "partner-growth", "title": "Partner Growth AI", "path": "/dashboard/rudra/partner-growth", "status": "live"},
    {"id": "onboarding", "title": "Partner Onboarding", "path": "/dashboard/rudra/onboarding", "status": "live"},
    {"id": "campaigns", "title": "Campaign Manager", "path": "/dashboard/rudra/campaigns", "status": "live"},
    {"id": "marketing", "title": "Marketing & Social Media", "path": "/dashboard/rudra/marketing", "status": "live"},
    {"id": "leads", "title": "Lead Desk", "path": "/dashboard/rudra/leads", "status": "live"},
    {"id": "knowledge", "title": "Knowledge Engine", "path": "/dashboard/rudra/knowledge", "status": "live"},
    {"id": "conversations", "title": "Conversations", "path": "/dashboard/rudra/conversations", "status": "live"},
    {"id": "eligibility", "title": "Eligibility Calculators", "path": "/dashboard/rudra/eligibility", "status": "live"},
    {"id": "documents", "title": "Document Intelligence", "path": "/dashboard/rudra/documents", "status": "live"},
    {"id": "lenders", "title": "Lender Matching", "path": "/dashboard/rudra/lenders", "status": "live"},
    {"id": "analytics", "title": "Analytics & Reports", "path": "/dashboard/rudra/analytics", "status": "live"},
    {"id": "approvals", "title": "Approval Centre", "path": "/dashboard/rudra/approvals", "status": "ready"},
    {"id": "settings", "title": "Settings & Integrations", "path": "/dashboard/rudra/settings", "status": "live"},
]

CHANNELS = [
    {
        "id": "rudra_direct",
        "title": "RUDRA Direct Business",
        "owner": "RUDRA telecalling, verification and backend team",
        "note": "Counted from the stored business channel when the source is marked RUDRA.",
    },
    {
        "id": "human_direct",
        "title": "Human Direct Sales",
        "owner": "ZSM, ASM and Sales Managers",
        "note": "Counted from the stored business channel for Self, Direct or Sales files.",
    },
    {
        "id": "dsa_partner",
        "title": "DSA & Partner Distribution",
        "owner": "DSA Support Executives",
        "note": "Counted from the stored business channel for connector and partner-owned files.",
    },
    {
        "id": "unclassified",
        "title": "Unclassified",
        "owner": "Needs verified attribution",
        "note": "Historical or incomplete files stay here until a source is confirmed. They are not treated as DSA business.",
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
    registered = db.query(RudraAgent).filter(RudraAgent.id == agent_id).first()
    latest = (
        db.query(RudraTask)
        .filter(RudraTask.agent_id == agent_id)
        .order_by(RudraTask.created_at.desc())
        .first()
    )
    status = registered.status if registered else "idle"
    enabled = bool(registered.enabled) if registered else True
    if not latest:
        return {"status": status, "progress": 0, "task_id": None, "enabled": enabled}
    progress = {"queued": 10, "awaiting_approval": 25, "running": 60, "paused": 40, "completed": 100, "failed": 100, "rejected": 100, "cancelled": 100}.get(latest.status, 0)
    return {"status": latest.status, "progress": progress, "task_id": str(latest.id), "enabled": enabled}


@router.get("/health")
def health(_admin: User = Depends(require_admin), _db: Session = Depends(get_db)) -> dict[str, str]:
    engine = queue_status()
    return {"status": "ok", "module": "rudra", "phase": "2", "queue": engine["backend"]}


@router.get("/overview")
def overview(admin: User = Depends(require_admin), db: Session = Depends(get_db)) -> dict:
    control = read_settings(db)
    metrics = live_metrics(db)
    pending = db.query(RudraApproval).filter(RudraApproval.status == "pending").count()
    tasks = db.query(RudraTask).order_by(RudraTask.created_at.desc()).limit(8).all()
    activity = db.query(RudraAudit).order_by(RudraAudit.created_at.desc()).limit(12).all()
    handoffs = db.query(RudraHandoff).order_by(RudraHandoff.created_at.desc()).limit(8).all()
    schedules = db.query(RudraSchedule).order_by(RudraSchedule.name.asc()).all()
    queued = db.query(RudraTask).filter(RudraTask.status.in_(("queued", "running"))).count()
    return {
        "phase": 9,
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
        "engine": {**queue_status(), "queued": queued},
        "intelligence": local_ai_status(),
        "recommendations": recommendations(db, metrics),
        "exceptions": exceptions(db, metrics),
        "finance": finance_snapshot(db),
        "handoffs": [
            {
                "id": str(row.id),
                "from_task_id": str(row.from_task_id),
                "to_task_id": str(row.to_task_id),
                "from_agent": row.from_agent,
                "to_agent": row.to_agent,
                "reason": row.reason,
                "created_at": row.created_at.isoformat() if row.created_at else None,
            }
            for row in handoffs
        ],
        "schedules": [
            {
                "id": str(row.id),
                "name": row.name,
                "intent": row.intent,
                "command_text": row.command_text,
                "interval_minutes": row.interval_minutes,
                "enabled": row.enabled,
                "last_run_at": row.last_run_at.isoformat() if row.last_run_at else None,
                "next_run_at": row.next_run_at.isoformat() if row.next_run_at else None,
            }
            for row in schedules
        ],
    }


@router.post("/commands")
def post_command(body: CommandIn, request: Request, admin: User = Depends(require_admin), db: Session = Depends(get_db)) -> dict:
    check_rate_limit(request, limit=30, window_sec=60, scope="rudra_command")
    try:
        task = create_command(db, admin, body.command)
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    db.commit()
    db.refresh(task)
    if task.status == "queued":
        enqueue_or_run(db, task, admin)
        db.commit()
        db.refresh(task)
    return task_out(task)


@router.get("/tasks")
def list_tasks(_admin: User = Depends(require_admin), db: Session = Depends(get_db)) -> dict:
    rows = db.query(RudraTask).order_by(RudraTask.created_at.desc()).limit(50).all()
    return {"tasks": [task_out(row) for row in rows]}


@router.get("/tasks/{task_id}")
def get_task(task_id: UUID, _admin: User = Depends(require_admin), db: Session = Depends(get_db)) -> dict:
    task = db.query(RudraTask).filter(RudraTask.id == task_id).first()
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    return task_out(task)


@router.post("/tasks/{task_id}/run")
def run_task(task_id: UUID, request: Request, admin: User = Depends(require_admin), db: Session = Depends(get_db)) -> dict:
    check_rate_limit(request, limit=30, window_sec=60, scope="rudra_run")
    task = db.query(RudraTask).filter(RudraTask.id == task_id).first()
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    try:
        dispatch_task(db, task, admin)
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    db.commit()
    db.refresh(task)
    if task.status == "queued":
        enqueue_or_run(db, task, admin)
        db.commit()
        db.refresh(task)
    return task_out(task)


@router.post("/tasks/{task_id}/retry")
def retry_task(task_id: UUID, request: Request, admin: User = Depends(require_admin), db: Session = Depends(get_db)) -> dict:
    check_rate_limit(request, limit=20, window_sec=60, scope="rudra_retry")
    task = db.query(RudraTask).filter(RudraTask.id == task_id).first()
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    if task.status not in {"failed", "paused"}:
        raise HTTPException(status_code=400, detail="Only failed or paused tasks can retry")
    if int(task.retry_count or 0) >= MAX_RETRIES:
        raise HTTPException(status_code=400, detail="Retry limit reached")
    task.retry_count = int(task.retry_count or 0) + 1
    try:
        dispatch_task(db, task, admin)
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    db.commit()
    db.refresh(task)
    if task.status == "queued":
        enqueue_or_run(db, task, admin)
        db.commit()
        db.refresh(task)
    return task_out(task)


@router.get("/approvals")
def list_approvals(_admin: User = Depends(require_admin), db: Session = Depends(get_db)) -> dict:
    rows = db.query(RudraApproval).order_by(RudraApproval.created_at.desc()).limit(50).all()
    return {"approvals": [approval_out(row) for row in rows]}


@router.post("/approvals/{approval_id}")
def post_approval(approval_id: UUID, body: DecisionIn, request: Request, admin: User = Depends(require_admin), db: Session = Depends(get_db)) -> dict:
    check_rate_limit(request, limit=30, window_sec=60, scope="rudra_approval")
    try:
        row = decide_approval(db, admin, approval_id, body.decision, body.reason)
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    db.commit()
    db.refresh(row)
    if row.task_id:
        task = db.query(RudraTask).filter(RudraTask.id == row.task_id).first()
        if task and task.status == "queued":
            enqueue_or_run(db, task, admin)
            db.commit()
            db.refresh(task)
            db.refresh(row)
            row.execution_result = {**(row.execution_result or {}), "task_status": task.status}
            db.commit()
            db.refresh(row)
    return approval_out(row)


@router.get("/settings")
def get_settings(_admin: User = Depends(require_admin), db: Session = Depends(get_db)) -> dict:
    row = read_settings(db)
    return {"mode": row.mode, "paused": row.paused, "modes": sorted(MODES), "external_actions_enabled": False}


@router.post("/settings")
def post_settings(body: SettingsIn, request: Request, admin: User = Depends(require_admin), db: Session = Depends(get_db)) -> dict:
    check_rate_limit(request, limit=20, window_sec=60, scope="rudra_settings")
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
