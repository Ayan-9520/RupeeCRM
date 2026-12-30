"""RUDRA command interpretation, task queue, approvals and internal execution."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.models import CustomerDocument, Lead, LeadPurchase, RudraApproval, RudraAudit, RudraSettings, RudraTask, User
from app.services.rudra_finance import finance_snapshot, reconcile_payouts
from app.services.rudra_metrics import live_metrics

MODES = {"manual", "simulation", "supervised", "approved"}
RESTRICTED_WORDS = ("spend", "pay ", "payment", "payout release", "send whatsapp", "place call", "submit to lender", "external")

INTENTS = (
    ("direct_report", ("direct business", "performance report"), "mis", "rudra_direct", False, "internal_report"),
    ("lead_conversion", ("lead conversion", "analyze lead", "analyse lead"), "lead", "company", False, "internal_report"),
    ("dsa_campaign", ("dsa onboarding", "onboarding campaign", "dsa campaign"), "campaign", "dsa_partner", True, "campaign_spend"),
    ("pending_docs", ("pending document", "identify pending"), "document", "company", False, "internal_report"),
    ("monthly_mis", ("monthly mis", "generate mis", "mis report"), "mis", "company", False, "internal_report"),
    ("payout_recon", ("payout reconciliation", "reconcile payout"), "finance", "company", False, "internal_report"),
    ("campaign_review", ("campaign performance", "review campaign"), "campaign", "company", False, "internal_report"),
)


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def audit(db: Session, actor: User | None, action: str, entity_type: str | None = None, entity_id: str | None = None, detail: dict | None = None) -> None:
    db.add(
        RudraAudit(
            actor_user_id=actor.id if actor else None,
            action=action,
            entity_type=entity_type,
            entity_id=entity_id,
            detail=detail or {},
        )
    )


def settings_row(db: Session) -> RudraSettings:
    row = db.query(RudraSettings).filter(RudraSettings.id == 1).first()
    if row:
        return row
    row = RudraSettings(id=1, mode="supervised", paused=False)
    db.add(row)
    db.flush()
    return row


def interpret(command: str) -> dict:
    text = " ".join(command.lower().split())
    for intent, needles, agent, channel, restricted, action in INTENTS:
        if any(needle in text for needle in needles):
            return {
                "intent": intent,
                "agent_id": agent,
                "channel": channel,
                "requires_approval": restricted or any(word in text for word in RESTRICTED_WORDS),
                "action_type": action if not restricted else action,
            }
    restricted = any(word in text for word in RESTRICTED_WORDS)
    return {
        "intent": "unknown",
        "agent_id": "approval" if restricted else "mis",
        "channel": "company",
        "requires_approval": restricted,
        "action_type": "sensitive_operation" if restricted else "internal_report",
    }


def task_out(task: RudraTask) -> dict:
    return {
        "id": str(task.id),
        "command_text": task.command_text,
        "intent": task.intent,
        "agent_id": task.agent_id,
        "channel": task.channel,
        "status": task.status,
        "requires_approval": task.requires_approval,
        "approval_id": str(task.approval_id) if task.approval_id else None,
        "result": task.result or {},
        "error": task.error,
        "retry_count": task.retry_count,
        "cost_units": float(task.cost_units or 0),
        "created_at": task.created_at.isoformat() if task.created_at else None,
        "finished_at": task.finished_at.isoformat() if task.finished_at else None,
    }


def approval_out(row: RudraApproval) -> dict:
    return {
        "id": str(row.id),
        "task_id": str(row.task_id) if row.task_id else None,
        "action_type": row.action_type,
        "title": row.title,
        "status": row.status,
        "reason": row.reason,
        "requested_by": str(row.requested_by) if row.requested_by else None,
        "decided_by": str(row.decided_by) if row.decided_by else None,
        "decided_at": row.decided_at.isoformat() if row.decided_at else None,
        "execution_result": row.execution_result or {},
        "created_at": row.created_at.isoformat() if row.created_at else None,
    }


def _run_intent(db: Session, task: RudraTask) -> dict:
    metrics = live_metrics(db)
    if task.intent == "direct_report":
        channel = metrics["channels"]["rudra_direct"]
        return {
            "title": "Direct business performance",
            "channel": "rudra_direct",
            "cases": channel["cases"],
            "disbursed_amount": channel["disbursed_amount"],
            "note": "Only cases whose lead source is marked RUDRA are counted on this channel.",
        }
    if task.intent == "lead_conversion":
        purchases = db.query(LeadPurchase).count()
        converted = db.query(LeadPurchase).filter(LeadPurchase.converted.is_(True)).count()
        return {
            "title": "Lead conversion",
            "total_leads": metrics["total_leads"],
            "qualified_leads": metrics["qualified_leads"],
            "purchases": purchases,
            "converted": converted,
            "conversion_rate": round((converted / purchases) * 100, 2) if purchases else 0,
        }
    if task.intent == "pending_docs":
        rows = (
            db.query(CustomerDocument)
            .filter(CustomerDocument.status.in_(("pending", "rejected", "missing")))
            .limit(20)
            .all()
        )
        return {
            "title": "Pending documents",
            "count": metrics["pending_documents"],
            "items": [{"label": row.doc_label, "status": row.status} for row in rows],
        }
    if task.intent == "monthly_mis":
        finance = finance_snapshot(db)
        return {"title": "Monthly MIS", "metrics": metrics, "finance": finance, "calculation": "deterministic"}
    if task.intent == "payout_recon":
        return reconcile_payouts(db)
    if task.intent == "campaign_review":
        return {
            "title": "Campaign performance",
            "status": "unavailable",
            "note": "Campaign spend is not stored in CRM yet. No campaign total was invented.",
        }
    if task.intent == "dsa_campaign":
        return {
            "title": "DSA onboarding campaign draft",
            "status": "held",
            "note": "Draft only. No message was sent and no spend was started.",
        }
    leads = db.query(Lead).count()
    return {"title": "Unrecognised command", "note": "No matching RUDRA intent. No CRM record was changed.", "total_leads": leads}


def execute_task(db: Session, task: RudraTask, actor: User) -> RudraTask:
    control = settings_row(db)
    if control.paused:
        task.status = "paused"
        task.error = "Emergency pause is on"
        audit(db, actor, "task_paused", "task", str(task.id))
        return task
    if task.requires_approval:
        approval = db.query(RudraApproval).filter(RudraApproval.id == task.approval_id).first() if task.approval_id else None
        if not approval or approval.status != "approved":
            task.status = "awaiting_approval"
            task.error = "Restricted action needs backend approval"
            return task
    task.status = "running"
    task.started_at = utcnow()
    task.error = None
    try:
        result = _run_intent(db, task)
        if control.mode == "simulation":
            result = {**result, "simulation": True, "note": (result.get("note") or "") + " Simulation mode: no external action."}
        task.result = result
        task.status = "completed"
        task.finished_at = utcnow()
        task.cost_units = 0
        audit(db, actor, "task_completed", "task", str(task.id), {"intent": task.intent, "mode": control.mode})
    except Exception as exc:  # noqa: BLE001
        task.status = "failed"
        task.error = str(exc)
        task.finished_at = utcnow()
        audit(db, actor, "task_failed", "task", str(task.id), {"error": str(exc)})
    return task


def create_command(db: Session, actor: User, command: str) -> RudraTask:
    parsed = interpret(command)
    control = settings_row(db)
    task = RudraTask(
        id=uuid.uuid4(),
        command_text=command.strip(),
        intent=parsed["intent"],
        agent_id=parsed["agent_id"],
        channel=parsed["channel"],
        status="queued",
        requires_approval=parsed["requires_approval"],
        created_by=actor.id,
        result={},
    )
    db.add(task)
    db.flush()
    audit(db, actor, "command_created", "task", str(task.id), {"intent": task.intent, "mode": control.mode})
    if task.requires_approval:
        approval = RudraApproval(
            id=uuid.uuid4(),
            task_id=task.id,
            action_type=parsed["action_type"],
            title=command.strip()[:200],
            status="pending",
            requested_by=actor.id,
        )
        db.add(approval)
        db.flush()
        task.approval_id = approval.id
        task.status = "awaiting_approval"
        audit(db, actor, "approval_requested", "approval", str(approval.id), {"action_type": approval.action_type})
        return task
    if control.paused:
        task.status = "paused"
        task.error = "Emergency pause is on"
        return task
    if control.mode == "manual":
        return task
    return execute_task(db, task, actor)


def decide_approval(db: Session, actor: User, approval_id: uuid.UUID, decision: str, reason: str | None) -> RudraApproval:
    row = db.query(RudraApproval).filter(RudraApproval.id == approval_id).first()
    if not row:
        raise ValueError("Approval not found")
    if row.status != "pending":
        raise ValueError("Approval is already closed")
    if decision not in {"approved", "rejected", "cancelled"}:
        raise ValueError("Decision must be approved, rejected or cancelled")
    row.status = decision
    row.reason = (reason or "").strip() or None
    row.decided_by = actor.id
    row.decided_at = utcnow()
    task = db.query(RudraTask).filter(RudraTask.id == row.task_id).first() if row.task_id else None
    if decision == "approved" and task:
        execute_task(db, task, actor)
        row.execution_result = {
            "task_status": task.status,
            "external_action": False,
            "note": "Approval recorded. External send, call and payment stay blocked.",
        }
    elif task and decision in {"rejected", "cancelled"}:
        task.status = decision
        task.finished_at = utcnow()
        row.execution_result = {"task_status": task.status, "external_action": False}
    audit(db, actor, f"approval_{decision}", "approval", str(row.id), {"reason": row.reason})
    return row
