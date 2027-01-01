"""Mobile-safe employee desk. Record access follows CRM role, department, and assignment."""

from __future__ import annotations

from datetime import datetime, timezone
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.customer_activity import _bank_out, _followup_out, _profile
from app.api.customer_documents import STATUSES, _event, _out
from app.api.deps import get_current_user
from app.api.purchases import DISPOSITIONS, _purchase_out, caller_may_see
from app.db.session import get_db
from app.models import (
    CustomerBankLogin,
    CustomerDocument,
    CustomerFollowup,
    CustomerTask,
    Lead,
    LeadPurchase,
    LoanCase,
    User,
)
from app.services.loan_cases import _visible, serialize, sync_case_for_purchase

router = APIRouter(prefix="/api/employee", tags=["employee-desk"])
EMPLOYEE_ROLES = {"caller", "coordinator"}
ADMIN_ROLES = {"admin", "ceo", "super_admin"}


def require_employee(user: User = Depends(get_current_user)) -> User:
    if user.role not in EMPLOYEE_ROLES:
        raise HTTPException(status_code=403, detail="Employee desk is not on this login")
    return user


def desk_name(user: User) -> str:
    if user.role == "caller":
        return "Telecalling"
    dept = (user.department or "").upper()
    if user.finance_level == "rm":
        return "Relationship manager"
    if user.finance_level:
        return "Finance"
    if dept == "SALES":
        return "Sales"
    if dept == "OPS":
        return "Loan processing"
    if dept == "HR":
        return "HR"
    if dept == "ACC":
        return "Finance"
    if dept == "ITM":
        return "Management"
    if dept == "BACKEND":
        return "Backend operations"
    if dept == "LOGIN":
        return "Login desk"
    return "Employee"


def _lead_query(db: Session, user: User):
    query = db.query(LeadPurchase)
    if user.role == "caller":
        return query.filter(LeadPurchase.assigned_caller_id == user.id)
    if user.finance_level == "rm":
        partner_ids = db.query(User.id).filter(User.role.in_(("dsa", "affiliate")), (User.rm1_user_id == user.id) | (User.rm2_user_id == user.id))
        return query.filter(LeadPurchase.buyer_user_id.in_(partner_ids))
    if (user.department or "").upper() == "SALES":
        team = db.query(User.id).filter(User.reports_to_user_id == user.id)
        return query.filter((LeadPurchase.buyer_user_id == user.id) | (LeadPurchase.buyer_user_id.in_(team)))
    if (user.department or "").upper() in {"OPS", "BACKEND", "LOGIN"}:
        return query
    if user.finance_level:
        return query.filter(LeadPurchase.pipeline_stage.in_(("sanctioned", "disbursed")))
    return query.filter(LeadPurchase.id.is_(None))


def _can_open_purchase(db: Session, user: User, purchase: LeadPurchase) -> bool:
    if user.role == "caller":
        return caller_may_see(db, user, purchase)
    return _lead_query(db, user).filter(LeadPurchase.id == purchase.id).first() is not None


@router.get("/dashboard")
def employee_dashboard(db: Session = Depends(get_db), user: User = Depends(require_employee)) -> dict:
    leads = _lead_query(db, user).all()
    cases = []
    if user.role == "coordinator":
        cases = _visible(db, user).all()
    pending_docs = 0
    purchase_ids = [row.id for row in leads]
    if purchase_ids:
        pending_docs = (
            db.query(CustomerDocument)
            .filter(CustomerDocument.lead_purchase_id.in_(purchase_ids), CustomerDocument.status.in_(("pending", "rejected", "query")))
            .count()
        )
    tasks = db.query(CustomerTask).filter(CustomerTask.assigned_user_id == user.id, CustomerTask.status != "done").count()
    partners = []
    if user.finance_level == "rm" or (user.department or "").upper() == "SALES":
        partner_rows = db.query(User).filter(User.role.in_(("dsa", "affiliate")), (User.rm1_user_id == user.id) | (User.reports_to_user_id == user.id)).all()
        partners = [{"id": str(row.id), "name": row.full_name, "dsa_id": row.dsa_id} for row in partner_rows]
    team = []
    if (user.department or "").upper() in {"SALES", "ITM"} or user.finance_level in {"manager", "business_head"}:
        team_rows = db.query(User).filter(User.reports_to_user_id == user.id, User.is_active.is_(True)).all()
        team = [{"id": str(row.id), "name": row.full_name, "role": row.role, "department": row.department} for row in team_rows]
    monthly_target = float(user.monthly_target_inr or 0)
    disbursed_business = sum(float(row.deal_value or 0) for row in leads if row.pipeline_stage == "disbursed" or row.converted)
    target_assigned = monthly_target > 0
    return {
        "desk": desk_name(user),
        "department": user.department,
        "finance_level": user.finance_level,
        "assigned_leads": len(leads),
        "active_leads": sum(1 for row in leads if row.pipeline_stage in {"new", "contacted", "docs_collected", "bank_submitted"}),
        "assigned_cases": len(cases),
        "pending_documents": pending_docs,
        "open_tasks": tasks,
        "monthly_target": monthly_target,
        "login_target": float(user.monthly_login_target_inr or 0),
        "disbursed_business": round(disbursed_business, 2),
        "target_assigned": target_assigned,
        "target_achievement": round((disbursed_business / monthly_target) * 100, 1) if target_assigned else None,
        "partners": partners,
        "team": team,
        "admin_access": False,
    }


@router.get("/leads")
def employee_leads(db: Session = Depends(get_db), user: User = Depends(require_employee)) -> dict:
    rows = _lead_query(db, user).order_by(LeadPurchase.created_at.desc()).limit(300).all()
    return {"items": [_purchase_out(db, row).model_dump() for row in rows], "total": len(rows)}


@router.get("/leads/{purchase_id}")
def employee_lead(purchase_id: UUID, db: Session = Depends(get_db), user: User = Depends(require_employee)) -> dict:
    purchase = db.query(LeadPurchase).filter(LeadPurchase.id == purchase_id).first()
    if not purchase or not _can_open_purchase(db, user, purchase):
        raise HTTPException(status_code=404, detail="Lead not found")
    return _purchase_out(db, purchase).model_dump()


@router.get("/cases")
def employee_cases(db: Session = Depends(get_db), user: User = Depends(require_employee)) -> dict:
    if user.role == "caller":
        purchases = _lead_query(db, user).all()
        items = []
        for purchase in purchases:
            lead = db.query(Lead).filter(Lead.id == purchase.lead_id).first()
            items.append(
                {
                    "id": str(purchase.id),
                    "lead_purchase_id": str(purchase.id),
                    "client_name": lead.applicant_name if lead else "Lead",
                    "loan_type": (lead.product_subtype or lead.loan_type) if lead else "",
                    "stage": purchase.pipeline_stage,
                    "stage_label": purchase.pipeline_stage,
                }
            )
        return {"items": items, "total": len(items)}
    rows = _visible(db, user).limit(300).all()
    return {"items": [serialize(row) for row in rows], "total": len(rows)}


@router.get("/cases/{case_id}")
def employee_case(case_id: UUID, db: Session = Depends(get_db), user: User = Depends(require_employee)) -> dict:
    if user.role == "coordinator":
        row = _visible(db, user).filter(LoanCase.id == case_id).first()
        if row:
            return serialize(row)
    purchase = db.query(LeadPurchase).filter(LeadPurchase.id == case_id).first()
    if purchase and _can_open_purchase(db, user, purchase):
        lead = db.query(Lead).filter(Lead.id == purchase.lead_id).first()
        return {
            "id": str(purchase.id),
            "lead_purchase_id": str(purchase.id),
            "client_name": lead.applicant_name if lead else "Lead",
            "loan_type": (lead.product_subtype or lead.loan_type) if lead else "",
            "stage": purchase.pipeline_stage,
            "stage_label": purchase.pipeline_stage,
            "loan_amount": float(lead.loan_amount or 0) if lead else 0,
        }
    raise HTTPException(status_code=404, detail="Case not found")


@router.get("/tasks")
def employee_tasks(db: Session = Depends(get_db), user: User = Depends(require_employee)) -> dict:
    rows = (
        db.query(CustomerTask)
        .filter(CustomerTask.assigned_user_id == user.id)
        .order_by(CustomerTask.created_at.desc())
        .limit(200)
        .all()
    )
    if user.role == "coordinator" and (user.department or "").upper() in {"OPS", "BACKEND"}:
        extra = db.query(CustomerTask).filter(CustomerTask.status != "done").limit(100).all()
        seen = {row.id for row in rows}
        rows.extend([row for row in extra if row.id not in seen])
    return {
        "items": [
            {
                "id": str(row.id),
                "title": row.title,
                "status": row.status,
                "due_at": row.due_at.isoformat() if row.due_at else "",
                "lead_purchase_id": str(row.lead_purchase_id),
            }
            for row in rows
        ]
    }


@router.get("/documents/{purchase_id}")
def employee_documents(purchase_id: UUID, db: Session = Depends(get_db), user: User = Depends(require_employee)) -> dict:
    purchase = db.query(LeadPurchase).filter(LeadPurchase.id == purchase_id).first()
    if not purchase or not _can_open_purchase(db, user, purchase):
        raise HTTPException(status_code=404, detail="Lead not found")
    rows = db.query(CustomerDocument).filter(CustomerDocument.lead_purchase_id == purchase.id).all()
    return {
        "documents": [
            {"id": str(row.id), "doc_slug": row.doc_slug, "doc_label": row.doc_label, "status": row.status}
            for row in rows
        ]
    }


class FollowupIn(BaseModel):
    discussion_notes: str = ""
    note_type: str = "call"
    followup_date: str | None = None
    followup_time: str | None = None
    priority: str = "medium"


class DispositionIn(BaseModel):
    disposition: str
    next_followup_at: datetime | None = None
    notes_text: str = ""


class DocumentReviewIn(BaseModel):
    status: str
    verification_notes: str = ""


class BankLoginIn(BaseModel):
    bank_name: str = ""
    product: str = ""
    login_status: str = "logged_in"
    login_amount: float | None = None


class TaskPatchIn(BaseModel):
    status: str = Field(min_length=2, max_length=20)


class StageIn(BaseModel):
    pipeline_stage: str
    deal_value: float | None = None


def _owned_purchase(db: Session, user: User, purchase_id: UUID) -> LeadPurchase:
    purchase = db.query(LeadPurchase).filter(LeadPurchase.id == purchase_id).first()
    if not purchase or not _can_open_purchase(db, user, purchase):
        raise HTTPException(status_code=404, detail="Lead not found")
    return purchase


def _can_review_docs(user: User) -> bool:
    return user.role == "coordinator" and (user.department or "").upper() in {"OPS", "BACKEND", "LOGIN"}


def _can_login_lender(user: User) -> bool:
    return user.role == "coordinator" and (
        (user.department or "").upper() in {"OPS", "LOGIN", "BACKEND"} or bool(user.finance_level)
    )


@router.get("/call-queue")
def employee_call_queue(db: Session = Depends(get_db), user: User = Depends(require_employee)) -> dict:
    rows = _lead_query(db, user).filter(LeadPurchase.pipeline_stage.in_(("new", "contacted"))).order_by(LeadPurchase.created_at.desc()).limit(200).all()
    items = []
    for purchase in rows:
        lead = db.query(Lead).filter(Lead.id == purchase.lead_id).first()
        items.append(
            {
                "id": str(purchase.id),
                "applicant": lead.applicant_name if lead else "Lead",
                "city": lead.city if lead else "",
                "product": (lead.product_subtype or lead.loan_type) if lead else "",
                "stage": purchase.pipeline_stage,
                "next_followup_at": purchase.next_followup_at.isoformat() if purchase.next_followup_at else "",
            }
        )
    return {"items": items, "live_calling": False, "note": "This queue records dispositions only. No automated call is placed."}


@router.get("/followups")
def employee_followups(db: Session = Depends(get_db), user: User = Depends(require_employee)) -> dict:
    purchase_ids = [row.id for row in _lead_query(db, user).all()]
    if not purchase_ids:
        return {"items": []}
    rows = (
        db.query(CustomerFollowup)
        .filter(CustomerFollowup.lead_purchase_id.in_(purchase_ids), CustomerFollowup.completed.is_(False))
        .order_by(CustomerFollowup.created_at.desc())
        .limit(200)
        .all()
    )
    return {"items": [_followup_out(row) for row in rows]}


@router.get("/leads/{purchase_id}/followups")
def employee_lead_followups(purchase_id: UUID, db: Session = Depends(get_db), user: User = Depends(require_employee)) -> dict:
    purchase = _owned_purchase(db, user, purchase_id)
    rows = db.query(CustomerFollowup).filter(CustomerFollowup.lead_purchase_id == purchase.id).order_by(CustomerFollowup.created_at.desc()).all()
    return {"rows": [_followup_out(row) for row in rows]}


@router.post("/leads/{purchase_id}/followups")
def employee_add_followup(
    purchase_id: UUID,
    body: FollowupIn,
    db: Session = Depends(get_db),
    user: User = Depends(require_employee),
) -> dict:
    purchase = _owned_purchase(db, user, purchase_id)
    notes = (body.discussion_notes or "").strip()
    if not notes and not body.followup_date:
        raise HTTPException(status_code=400, detail="Add notes or a follow-up date")
    profile = _profile(db, purchase)
    row = CustomerFollowup(
        customer_profile_id=profile.id,
        lead_purchase_id=purchase.id,
        lead_id=profile.lead_id,
        dsa_id=purchase.buyer_user_id,
        assigned_user_id=user.id,
        note_type=body.note_type if body.note_type in {"call", "whatsapp", "meeting", "email", "other"} else "call",
        followup_date=body.followup_date,
        followup_time=body.followup_time,
        priority=body.priority if body.priority in {"low", "medium", "high"} else "medium",
        discussion_notes=notes[:4000] or None,
        completed=False,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return _followup_out(row)


@router.post("/leads/{purchase_id}/disposition")
def employee_disposition(
    purchase_id: UUID,
    body: DispositionIn,
    db: Session = Depends(get_db),
    user: User = Depends(require_employee),
) -> dict:
    purchase = _owned_purchase(db, user, purchase_id)
    code = body.disposition.strip().lower()
    spec = DISPOSITIONS.get(code)
    if spec is None:
        raise HTTPException(status_code=400, detail="Invalid disposition")
    if user.role == "caller" and purchase.pipeline_stage not in {"new", "contacted"}:
        raise HTTPException(status_code=403, detail="This file has left the call desk")
    if code == "callback" and body.next_followup_at is None:
        raise HTTPException(status_code=400, detail="Callback needs a follow-up time")
    label, target = spec
    notes = list(purchase.notes or [])
    notes.append(
        {
            "at": datetime.now(timezone.utc).isoformat(),
            "text": f"Disposition: {label}" + (f" · {body.notes_text.strip()}" if body.notes_text.strip() else ""),
            "by": user.email,
            "kind": "disposition",
            "code": code,
        }
    )
    purchase.notes = notes
    if body.next_followup_at:
        purchase.next_followup_at = body.next_followup_at
    if user.role == "caller" and target in {None, "contacted", "rejected"} and target:
        purchase.pipeline_stage = target
    db.commit()
    return _purchase_out(db, purchase).model_dump()


@router.get("/leads/{purchase_id}/bank-logins")
def employee_bank_logins(purchase_id: UUID, db: Session = Depends(get_db), user: User = Depends(require_employee)) -> dict:
    purchase = _owned_purchase(db, user, purchase_id)
    rows = db.query(CustomerBankLogin).filter(CustomerBankLogin.lead_purchase_id == purchase.id).order_by(CustomerBankLogin.created_at).all()
    return {"rows": [_bank_out(row) for row in rows]}


@router.post("/leads/{purchase_id}/bank-logins")
def employee_add_bank_login(
    purchase_id: UUID,
    body: BankLoginIn,
    db: Session = Depends(get_db),
    user: User = Depends(require_employee),
) -> dict:
    if not _can_login_lender(user):
        raise HTTPException(status_code=403, detail="Lender login is limited to processing desks")
    purchase = _owned_purchase(db, user, purchase_id)
    profile = _profile(db, purchase)
    row = CustomerBankLogin(
        customer_profile_id=profile.id,
        lead_purchase_id=purchase.id,
        lead_id=profile.lead_id,
        dsa_id=purchase.buyer_user_id,
        bank_name=body.bank_name[:120] or None,
        product=body.product[:120] or None,
        login_status=body.login_status if body.login_status else "logged_in",
        login_amount=body.login_amount,
        login_date=datetime.now(timezone.utc).date().isoformat(),
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return _bank_out(row)


@router.patch("/documents/{document_id}")
def employee_review_document(
    document_id: UUID,
    body: DocumentReviewIn,
    db: Session = Depends(get_db),
    user: User = Depends(require_employee),
) -> dict:
    if not _can_review_docs(user):
        raise HTTPException(status_code=403, detail="Document review is limited to processing desks")
    row = db.query(CustomerDocument).filter(CustomerDocument.id == document_id).first()
    if not row:
        raise HTTPException(status_code=404, detail="Document not found")
    _owned_purchase(db, user, row.lead_purchase_id)
    status = body.status.strip()
    if status not in STATUSES:
        raise HTTPException(status_code=400, detail="Invalid document status")
    row.status = status
    row.verification_notes = (body.verification_notes or "")[:2000] or None
    if status == "verified":
        row.verified_by = user.id
        row.verified_at = datetime.now(timezone.utc)
    _event(db, row, user, "reviewed", row.verification_notes)
    db.commit()
    db.refresh(row)
    return _out(row)


@router.patch("/tasks/{task_id}")
def employee_patch_task(
    task_id: UUID,
    body: TaskPatchIn,
    db: Session = Depends(get_db),
    user: User = Depends(require_employee),
) -> dict:
    row = db.query(CustomerTask).filter(CustomerTask.id == task_id).first()
    if not row:
        raise HTTPException(status_code=404, detail="Task not found")
    if row.assigned_user_id != user.id and (user.department or "").upper() not in {"OPS", "BACKEND"}:
        raise HTTPException(status_code=404, detail="Task not found")
    if body.status not in {"pending", "in_progress", "done"}:
        raise HTTPException(status_code=400, detail="Invalid task status")
    row.status = body.status
    if body.status == "done":
        row.completed_at = datetime.now(timezone.utc)
    db.commit()
    return {"id": str(row.id), "status": row.status}


SIMULATED_STAGES = {"docs_collected", "bank_submitted", "sanctioned", "disbursed", "rejected"}


@router.post("/leads/{purchase_id}/stage")
def employee_simulated_stage(
    purchase_id: UUID,
    body: StageIn,
    db: Session = Depends(get_db),
    user: User = Depends(require_employee),
) -> dict:
    if not _can_login_lender(user):
        raise HTTPException(status_code=403, detail="Loan stage changes stay with the processing desk")
    stage = body.pipeline_stage.strip()
    if stage not in SIMULATED_STAGES:
        raise HTTPException(status_code=400, detail="Unsupported simulated stage")
    purchase = _owned_purchase(db, user, purchase_id)
    notes = list(purchase.notes or [])
    notes.append(
        {
            "at": datetime.now(timezone.utc).isoformat(),
            "text": f"Simulated stage: {purchase.pipeline_stage} → {stage}. No lender submission.",
            "by": user.email,
            "kind": "stage",
            "simulated": True,
        }
    )
    purchase.notes = notes
    purchase.pipeline_stage = stage
    if stage == "disbursed":
        purchase.converted = True
        if body.deal_value is not None:
            purchase.deal_value = body.deal_value
        elif purchase.deal_value is None:
            lead = db.query(Lead).filter(Lead.id == purchase.lead_id).first()
            purchase.deal_value = float(lead.loan_amount or 0) if lead else 0
    if stage == "rejected":
        purchase.converted = False
    sync_case_for_purchase(db, purchase)
    db.commit()
    return _purchase_out(db, purchase).model_dump()


@router.get("/partners")
def employee_partners(db: Session = Depends(get_db), user: User = Depends(require_employee)) -> dict:
    if not (user.finance_level == "rm" or (user.department or "").upper() in {"SALES", "ITM"}):
        raise HTTPException(status_code=403, detail="Assigned DSA management is not on this desk")
    rows = db.query(User).filter(User.role.in_(("dsa", "affiliate")), User.is_active.is_(True)).all()
    items = []
    for row in rows:
        if user.finance_level == "rm" and row.rm1_user_id != user.id and row.rm2_user_id != user.id:
            continue
        if (user.department or "").upper() == "SALES" and row.reports_to_user_id != user.id and row.rm1_user_id != user.id:
            continue
        items.append({"id": str(row.id), "name": row.full_name, "dsa_id": row.dsa_id, "email": row.email, "city": ""})
    return {"items": items}


@router.get("/performance")
def employee_performance(db: Session = Depends(get_db), user: User = Depends(require_employee)) -> dict:
    leads = _lead_query(db, user).all()
    disbursed = [row for row in leads if row.pipeline_stage == "disbursed" or row.converted]
    team = []
    if (user.department or "").upper() in {"SALES", "ITM"} or user.finance_level in {"manager", "business_head"}:
        members = db.query(User).filter(User.reports_to_user_id == user.id, User.is_active.is_(True)).all()
        for member in members:
            member_leads = _lead_query(db, member).all() if member.role in EMPLOYEE_ROLES else []
            team.append(
                {
                    "id": str(member.id),
                    "name": member.full_name,
                    "assigned_leads": len(member_leads),
                    "disbursed": sum(1 for row in member_leads if row.pipeline_stage == "disbursed" or row.converted),
                }
            )
    return {
        "assigned_leads": len(leads),
        "disbursed": len(disbursed),
        "monthly_target": float(user.monthly_target_inr or 0),
        "login_target": float(user.monthly_login_target_inr or 0),
        "target_assigned": float(user.monthly_target_inr or 0) > 0,
        "target_achievement": (
            round((sum(float(row.deal_value or 0) for row in disbursed) / float(user.monthly_target_inr)) * 100, 1)
            if float(user.monthly_target_inr or 0) > 0
            else None
        ),
        "team": team,
        "team_visible": bool(team),
    }
