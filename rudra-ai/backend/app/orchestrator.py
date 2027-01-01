from __future__ import annotations

from sqlalchemy.orm import Session

from app.models import Approval, Audit, Lead, Setting, Task

INTENTS = (
    ("direct_report", ("direct business", "performance report"), "mis", "rudra_direct", False, "internal_report"),
    ("lead_conversion", ("lead conversion", "analyze lead", "analyse lead"), "lead", "company", False, "internal_report"),
    ("dsa_campaign", ("dsa onboarding", "onboarding campaign", "dsa campaign"), "campaign", "dsa_partner", True, "campaign_spend"),
    ("pending_docs", ("pending document", "identify pending"), "document", "company", False, "internal_report"),
    ("monthly_mis", ("monthly mis", "generate mis", "mis report"), "mis", "company", False, "internal_report"),
    ("payout_recon", ("payout reconciliation", "reconcile payout"), "finance", "company", False, "internal_report"),
    ("campaign_review", ("campaign performance", "review campaign"), "campaign", "company", False, "internal_report"),
    ("exception_scan", ("exception scan", "scan business exceptions", "scan exceptions"), "mis", "company", False, "internal_report"),
)
RESTRICTED_WORDS = ("spend", "pay ", "payment", "payout release", "send whatsapp", "place call", "submit to lender", "external")
MODES = {"manual", "simulation", "supervised", "approved"}


def audit(db: Session, action: str, detail: dict | None = None) -> None:
    db.add(Audit(action=action, detail=detail or {}))


def settings_row(db: Session) -> Setting:
    row = db.get(Setting, 1)
    if row:
        return row
    row = Setting(id=1, mode="supervised", paused=False)
    db.add(row)
    db.commit()
    db.refresh(row)
    return row


def interpret(command: str) -> dict:
    text = (command or "").strip().lower()
    for intent, needles, agent, channel, restricted, action in INTENTS:
        if any(needle in text for needle in needles):
            return {
                "intent": intent,
                "agent_id": agent,
                "channel": channel,
                "requires_approval": restricted or any(word in text for word in RESTRICTED_WORDS),
                "action_type": action,
            }
    restricted = any(word in text for word in RESTRICTED_WORDS)
    return {
        "intent": "unknown",
        "agent_id": "approval" if restricted else "mis",
        "channel": "company",
        "requires_approval": restricted,
        "action_type": "sensitive_operation" if restricted else "internal_report",
    }


def run_intent(db: Session, intent: str) -> dict:
    leads = db.query(Lead).all()
    if intent == "monthly_mis":
        return {"kind": "monthly_mis", "leads": len(leads), "qualified": sum(1 for row in leads if row.score == "hot")}
    if intent == "lead_conversion":
        return {"kind": "lead_conversion", "received": sum(1 for row in leads if row.stage == "received"), "assigned": sum(1 for row in leads if row.assigned_to)}
    if intent == "campaign_review":
        return {"kind": "campaign_review", "meta_leads": sum(1 for row in leads if row.source == "meta")}
    if intent == "pending_docs":
        return {"kind": "pending_docs", "open": sum(1 for row in leads if row.stage in {"received", "assigned"})}
    if intent == "exception_scan":
        return {"kind": "exception_scan", "opt_out": sum(1 for row in leads if row.opt_out), "no_consent": sum(1 for row in leads if not row.consent)}
    if intent == "direct_report":
        return {"kind": "direct_report", "meta_leads": len(leads)}
    if intent == "payout_recon":
        return {"kind": "payout_recon", "paid": False, "reason": "Payments stay blocked."}
    if intent == "dsa_campaign":
        return {"kind": "dsa_campaign", "blocked": True, "reason": "Campaign spend stays blocked until approval."}
    return {"kind": intent, "leads": len(leads)}


def enqueue(db: Session, command: str) -> Task:
    parsed = interpret(command)
    task = Task(command_text=command, intent=parsed["intent"], status="queued", result={"parsed": parsed})
    db.add(task)
    db.flush()
    settings = settings_row(db)
    if settings.paused:
        task.status = "paused"
        task.result = {"parsed": parsed, "reason": "RUDRA is paused."}
    elif parsed["requires_approval"]:
        task.status = "awaiting_approval"
        db.add(Approval(task_id=task.id, title=command, status="pending"))
    elif settings.mode == "manual":
        task.status = "awaiting_approval"
        db.add(Approval(task_id=task.id, title=command, status="pending"))
    else:
        task.status = "completed"
        task.result = {"parsed": parsed, "output": run_intent(db, parsed["intent"])}
    audit(db, "command", {"intent": parsed["intent"], "status": task.status})
    db.commit()
    db.refresh(task)
    return task
