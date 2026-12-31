"""RUDRA Direct Business workflow on existing leads and cases. No external submission."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any

from sqlalchemy.orm import Session

from app.models import Lead, LoanCase, RudraDirectEvent, RudraDirectFile, RudraDirectTask, RudraLeadOps, User
from app.services.leads import mask_phone
from app.services.rudra_channels import stored_or_computed, lead_channel
from app.services.rudra_documents import completeness
from app.services.rudra_leads import classify_product, ops_for
from app.services.rudra_orchestrator import audit, read_settings

STAGES = (
    "received",
    "consent_verified",
    "assigned",
    "contacted",
    "qualified",
    "eligibility",
    "documents",
    "matching",
    "login_prepared",
    "human_review",
    "tracking",
    "disbursed",
    "revenue",
)
NEXT = {STAGES[i]: STAGES[i + 1] for i in range(len(STAGES) - 1)}
TASKS = {
    "received": "Verify customer consent",
    "consent_verified": "Assign an owner",
    "assigned": "Contact the customer",
    "contacted": "Qualify the enquiry",
    "qualified": "Run preliminary eligibility",
    "eligibility": "Collect required documents",
    "documents": "Run preliminary lender matching",
    "matching": "Prepare the login file",
    "login_prepared": "Send the file for human review",
    "human_review": "Track the application internally",
    "tracking": "Record disbursement from the CRM case",
    "disbursed": "Record revenue internally",
}
DISBURSED = {"disbursed", "disbursed_confirmed", "collected"}
STALE_DAYS = 7


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def require_writable(db: Session) -> None:
    if read_settings(db).paused:
        raise PermissionError("Emergency pause is on. Direct Business changes are stopped.")


def _channel(lead: Lead) -> str:
    return stored_or_computed(lead.business_channel, lead_channel(lead.source))


def _event(db: Session, row: RudraDirectFile, actor: User | None, action: str, from_stage: str, to_stage: str, detail: dict | None = None) -> None:
    db.add(
        RudraDirectEvent(
            file_id=row.id,
            action=action,
            from_stage=from_stage,
            to_stage=to_stage,
            detail=detail or {},
            actor_user_id=actor.id if actor else None,
        )
    )


def _task(db: Session, row: RudraDirectFile, stage: str) -> None:
    title = TASKS.get(stage)
    if not title:
        return
    db.add(RudraDirectTask(file_id=row.id, title=title, stage=stage, owner_user_id=row.owner_user_id))


def file_out(db: Session, row: RudraDirectFile) -> dict[str, Any]:
    lead = db.get(Lead, row.lead_id)
    ops = db.query(RudraLeadOps).filter(RudraLeadOps.lead_id == row.lead_id).first()
    case = db.get(LoanCase, row.case_id) if row.case_id else None
    age = 0
    if row.stage_changed_at:
        stamp = row.stage_changed_at if row.stage_changed_at.tzinfo else row.stage_changed_at.replace(tzinfo=timezone.utc)
        age = max(0, (utcnow() - stamp).days)
    pending = db.query(RudraDirectTask).filter(RudraDirectTask.file_id == row.id, RudraDirectTask.status == "pending").count()
    return {
        "id": str(row.id),
        "lead_id": str(row.lead_id),
        "applicant_name": lead.applicant_name if lead else "",
        "masked_phone": mask_phone(lead.full_phone) if lead else "",
        "city": lead.city if lead else "",
        "product": row.product,
        "stage": row.stage,
        "next_stage": NEXT.get(row.stage),
        "owner_user_id": str(row.owner_user_id) if row.owner_user_id else None,
        "consent": bool(ops.consent) if ops else False,
        "case_id": str(row.case_id) if row.case_id else None,
        "case_stage": case.stage if case else None,
        "eligibility_done": row.eligibility_done,
        "documents_done": row.documents_done,
        "matching_done": row.matching_done,
        "login_prepared": row.login_prepared,
        "human_review": row.human_review,
        "external_submitted": False,
        "revenue_amount": row.revenue_amount,
        "exception": row.exception or age >= STALE_DAYS,
        "exception_note": row.exception_note or ("Stage is older than 7 days" if age >= STALE_DAYS else ""),
        "pending_tasks": pending,
        "age_days": age,
        "channel": "rudra_direct",
    }


def start_file(db: Session, actor: User, lead_id: uuid.UUID) -> dict[str, Any]:
    require_writable(db)
    lead = db.get(Lead, lead_id)
    if not lead:
        raise KeyError("Lead not found")
    if _channel(lead) != "rudra_direct" and not str(lead.source or "").startswith("rudra"):
        raise ValueError("Only RUDRA Direct leads can enter this workflow. Unclassified files stay unclassified.")
    existing = db.query(RudraDirectFile).filter(RudraDirectFile.lead_id == lead.id).first()
    if existing:
        return file_out(db, existing)
    ops_for(db, lead)
    row = RudraDirectFile(lead_id=lead.id, product=classify_product(lead), owner_user_id=actor.id, stage="received")
    db.add(row)
    db.flush()
    _event(db, row, actor, "started", "", "received")
    _task(db, row, "received")
    audit(db, actor, "rudra_direct_start", "rudra_direct_file", str(row.id), {"lead_id": str(lead.id)})
    db.commit()
    db.refresh(row)
    return file_out(db, row)


def _validate(db: Session, row: RudraDirectFile, target: str) -> None:
    lead = db.get(Lead, row.lead_id)
    ops = db.query(RudraLeadOps).filter(RudraLeadOps.lead_id == row.lead_id).first()
    if target == "consent_verified" and not (ops and ops.consent):
        raise ValueError("Consent must be recorded before this stage")
    if target == "assigned" and not (ops and ops.assigned_user_id) and not row.owner_user_id:
        raise ValueError("Assign an owner before this stage")
    if target == "eligibility" and not row.eligibility_done:
        raise ValueError("Mark preliminary eligibility before this stage")
    if target == "documents":
        check = completeness(db, row.product, row.lead_id)
        if not row.documents_done and not check["complete"]:
            raise ValueError("Collect required documents or mark documents complete")
    if target == "matching" and not row.matching_done:
        raise ValueError("Run or confirm preliminary lender matching first")
    if target == "login_prepared":
        row.login_prepared = True
        row.external_submitted = False
    if target == "tracking" and row.human_review != "approved":
        raise ValueError("Human review must approve the login file first")
    if target == "disbursed":
        case = db.get(LoanCase, row.case_id) if row.case_id else None
        if not case or case.stage not in DISBURSED:
            raise ValueError("Link a disbursed CRM case before this stage")
    if target == "revenue" and row.revenue_amount <= 0:
        raise ValueError("Record an internal revenue amount first")
    _ = lead


def advance(db: Session, actor: User, file_id: uuid.UUID, body: dict[str, Any] | None = None) -> dict[str, Any]:
    require_writable(db)
    row = db.get(RudraDirectFile, file_id)
    if not row:
        raise KeyError("Direct file not found")
    body = body or {}
    if body.get("owner_user_id"):
        row.owner_user_id = uuid.UUID(str(body["owner_user_id"]))
        ops = db.query(RudraLeadOps).filter(RudraLeadOps.lead_id == row.lead_id).first()
        if ops:
            ops.assigned_user_id = row.owner_user_id
    if body.get("eligibility_done"):
        row.eligibility_done = True
    if body.get("documents_done"):
        row.documents_done = True
    if body.get("matching_done"):
        row.matching_done = True
    if body.get("case_id"):
        row.case_id = uuid.UUID(str(body["case_id"]))
    if body.get("revenue_amount") is not None:
        row.revenue_amount = float(body["revenue_amount"] or 0)
    target = str(body.get("stage") or NEXT.get(row.stage) or "")
    if not target:
        raise ValueError("This file is already at the last stage")
    if target != NEXT.get(row.stage):
        raise ValueError("Stages must move one step at a time")
    _validate(db, row, target)
    previous = row.stage
    row.stage = target
    row.stage_changed_at = utcnow()
    row.external_submitted = False
    db.query(RudraDirectTask).filter(RudraDirectTask.file_id == row.id, RudraDirectTask.stage == previous, RudraDirectTask.status == "pending").update({"status": "done"})
    _event(db, row, actor, "advanced", previous, target)
    _task(db, row, target)
    audit(db, actor, "rudra_direct_advance", "rudra_direct_file", str(row.id), {"stage": target})
    db.commit()
    db.refresh(row)
    return file_out(db, row)


def review_file(db: Session, actor: User, file_id: uuid.UUID, decision: str, note: str = "") -> dict[str, Any]:
    require_writable(db)
    if decision not in {"approved", "rejected"}:
        raise ValueError("Review must be approved or rejected")
    row = db.get(RudraDirectFile, file_id)
    if not row:
        raise KeyError("Direct file not found")
    if row.stage != "human_review":
        raise ValueError("Human review is only available at the review stage")
    row.human_review = decision
    row.external_submitted = False
    if decision == "rejected":
        row.exception = True
        row.exception_note = (note or "Human review rejected the login file")[:500]
    _event(db, row, actor, "reviewed", row.stage, row.stage, {"decision": decision, "note": note})
    audit(db, actor, "rudra_direct_review", "rudra_direct_file", str(row.id), {"decision": decision})
    db.commit()
    db.refresh(row)
    return file_out(db, row)


def escalate(db: Session, actor: User, file_id: uuid.UUID, note: str) -> dict[str, Any]:
    require_writable(db)
    row = db.get(RudraDirectFile, file_id)
    if not row:
        raise KeyError("Direct file not found")
    row.exception = True
    row.exception_note = (note or "Escalated for review")[:500]
    _event(db, row, actor, "escalated", row.stage, row.stage, {"note": row.exception_note})
    db.commit()
    db.refresh(row)
    return file_out(db, row)


def dashboard(db: Session) -> dict[str, Any]:
    leads = [lead for lead in db.query(Lead).order_by(Lead.created_at.desc()).limit(200).all() if _channel(lead) == "rudra_direct" or str(lead.source or "").startswith("rudra")]
    files = db.query(RudraDirectFile).order_by(RudraDirectFile.updated_at.desc()).all()
    started = {row.lead_id for row in files}
    counts = {stage: 0 for stage in STAGES}
    revenue = 0.0
    disbursed = 0
    exceptions = []
    out_files = []
    for row in files:
        counts[row.stage] = counts.get(row.stage, 0) + 1
        item = file_out(db, row)
        out_files.append(item)
        revenue += float(row.revenue_amount or 0)
        if row.stage in {"disbursed", "revenue"}:
            disbursed += 1
        if item["exception"]:
            exceptions.append({"id": item["id"], "title": f"{item['applicant_name']} · {item['exception_note'] or item['stage']}"})
    open_leads = [
        {
            "id": str(lead.id),
            "applicant_name": lead.applicant_name,
            "masked_phone": mask_phone(lead.full_phone),
            "city": lead.city,
            "source": lead.source,
            "started": lead.id in started,
        }
        for lead in leads
    ]
    total = len(files) or 1
    return {
        "channel": "rudra_direct",
        "stages": [{"id": stage, "count": counts.get(stage, 0)} for stage in STAGES],
        "files": out_files,
        "open_leads": open_leads,
        "alerts": exceptions,
        "analytics": {
            "files": len(files),
            "disbursed": disbursed,
            "revenue_recorded": round(revenue, 2),
            "conversion_percent": round((disbursed / total) * 100, 1) if files else 0,
            "external_submitted": 0,
        },
        "note": "Direct Business uses RUDRA-owned leads only. Login files stay internal until a human reviews them. Nothing is submitted to a lender from this desk.",
    }
