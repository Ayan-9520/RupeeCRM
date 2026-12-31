"""DSA Growth overlay on the existing partner CRM. Outreach and payouts stay disabled."""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone
from typing import Any

from sqlalchemy.orm import Session

from app.models import Lead, LeadPurchase, LoanCase, PartnerApplication, PayoutRequest, RudraApproval, RudraPartnerOps, User
from app.services.leads import mask_phone
from app.services.rudra_channels import lead_channel, stored_or_computed
from app.services.rudra_orchestrator import audit, read_settings

CHECKLIST = (
    "enquiry_logged",
    "registration_received",
    "kyc_reviewed",
    "agreement_signed",
    "product_training",
    "assessment_passed",
    "activation_ready",
)
SUPPORT = (
    {"title": "How a partner login is created", "body": "Admin approval on Partner Applications creates the DSA login. RUDRA does not send outreach."},
    {"title": "Lead submission", "body": "Approved partners submit leads in the existing CRM. Those files stay on the DSA channel."},
    {"title": "Payouts", "body": "Payout requests stay pending until a human reviews them. This desk does not pay anyone."},
)


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def require_writable(db: Session) -> None:
    if read_settings(db).paused:
        raise PermissionError("Emergency pause is on. DSA workflow changes are stopped.")


def ops_for(db: Session, application_id: uuid.UUID) -> RudraPartnerOps:
    row = db.query(RudraPartnerOps).filter(RudraPartnerOps.application_id == application_id).first()
    if row:
        return row
    row = RudraPartnerOps(application_id=application_id, checklist={key: False for key in CHECKLIST})
    db.add(row)
    db.flush()
    return row


def application_out(db: Session, app: PartnerApplication) -> dict[str, Any]:
    ops = ops_for(db, app.id)
    checklist = {key: bool((ops.checklist or {}).get(key)) for key in CHECKLIST}
    done = sum(1 for value in checklist.values() if value)
    return {
        "id": str(app.id),
        "full_name": app.full_name,
        "masked_phone": mask_phone(app.phone),
        "email": app.email,
        "city": app.city,
        "status": app.status,
        "dsa_id": app.generated_dsa_id,
        "checklist": checklist,
        "checklist_done": done,
        "checklist_total": len(CHECKLIST),
        "agreement_status": ops.agreement_status,
        "training_status": ops.training_status,
        "assessment_score": ops.assessment_score,
        "activation_requested": ops.activation_requested,
        "support_note": ops.support_note,
        "ready_for_activation": done >= 6 and ops.agreement_status == "signed" and (ops.assessment_score or 0) >= 60,
    }


def save_ops(db: Session, actor: User, application_id: uuid.UUID, body: dict[str, Any]) -> dict[str, Any]:
    require_writable(db)
    app = db.get(PartnerApplication, application_id)
    if not app:
        raise KeyError("Partner application not found")
    ops = ops_for(db, app.id)
    if "checklist" in body and isinstance(body["checklist"], dict):
        current = dict(ops.checklist or {})
        for key in CHECKLIST:
            if key in body["checklist"]:
                current[key] = bool(body["checklist"][key])
        ops.checklist = current
    if body.get("agreement_status"):
        ops.agreement_status = str(body["agreement_status"])[:40]
    if body.get("training_status"):
        ops.training_status = str(body["training_status"])[:40]
    if body.get("assessment_score") is not None:
        ops.assessment_score = int(body["assessment_score"])
    if "support_note" in body:
        ops.support_note = str(body.get("support_note") or "")[:1000]
    audit(db, actor, "rudra_partner_ops", "partner_application", str(app.id), {"status": app.status})
    db.commit()
    db.refresh(app)
    return application_out(db, app)


def request_activation(db: Session, actor: User, application_id: uuid.UUID) -> dict[str, Any]:
    require_writable(db)
    app = db.get(PartnerApplication, application_id)
    if not app:
        raise KeyError("Partner application not found")
    out = application_out(db, app)
    if not out["ready_for_activation"]:
        raise ValueError("Complete KYC, agreement, training and assessment before activation review")
    ops = ops_for(db, app.id)
    ops.activation_requested = True
    db.add(
        RudraApproval(
            action_type="partner_activation",
            title=f"Review DSA activation for {app.full_name}",
            status="pending",
            reason="Activation stays on the existing Partner Applications screen. No outreach is sent.",
            requested_by=actor.id,
            execution_result={"application_id": str(app.id), "outreach": False, "login_created": False},
        )
    )
    audit(db, actor, "rudra_partner_activation_request", "partner_application", str(app.id), {"outreach": False})
    db.commit()
    return application_out(db, app)


def request_payout_review(db: Session, actor: User, payout_id: uuid.UUID) -> dict[str, Any]:
    require_writable(db)
    row = db.get(PayoutRequest, payout_id)
    if not row:
        raise KeyError("Payout request not found")
    db.add(
        RudraApproval(
            action_type="payout_review",
            title=f"Review payout request {row.amount}",
            status="pending",
            reason="Payout approval is recorded only. No payment is executed.",
            requested_by=actor.id,
            execution_result={"payout_id": str(row.id), "paid": False},
        )
    )
    audit(db, actor, "rudra_payout_review", "payout_request", str(row.id), {"paid": False})
    db.commit()
    return {"id": str(row.id), "status": row.status, "paid": False, "amount": float(row.amount)}


def _dsa_leads(db: Session) -> list[Lead]:
    rows = []
    for lead in db.query(Lead).all():
        channel = stored_or_computed(lead.business_channel, lead_channel(lead.source))
        if channel == "dsa_partner":
            rows.append(lead)
    return rows


def dashboard(db: Session) -> dict[str, Any]:
    apps = db.query(PartnerApplication).order_by(PartnerApplication.created_at.desc()).all()
    partners = [application_out(db, app) for app in apps]
    db.commit()
    dsa_users = db.query(User).filter(User.role == "dsa").all()
    cutoff = utcnow() - timedelta(days=45)
    active = 0
    performance = []
    for user in dsa_users:
        cases = db.query(LoanCase).filter(LoanCase.partner_user_id == user.id).all()
        recent = [case for case in cases if case.updated_at and (case.updated_at if case.updated_at.tzinfo else case.updated_at.replace(tzinfo=timezone.utc)) >= cutoff]
        if recent:
            active += 1
        disbursed = [case for case in cases if case.stage in {"disbursed", "disbursed_confirmed", "collected"}]
        payable = sum(float(case.sanctioned_amount or case.loan_amount or 0) * float(case.payable_percent or 0) / 100 for case in disbursed)
        performance.append(
            {
                "user_id": str(user.id),
                "name": user.full_name,
                "dsa_id": user.dsa_id,
                "cases": len(cases),
                "disbursed": len(disbursed),
                "active": bool(recent),
                "estimated_payable": round(payable, 2),
            }
        )
    dsa_cases = db.query(LoanCase).filter(LoanCase.business_channel == "dsa_partner").all()
    payouts = db.query(PayoutRequest).order_by(PayoutRequest.created_at.desc()).limit(20).all()
    paid = sum(float(row.amount) for row in payouts if row.status in {"approved", "paid", "settled"})
    pending_payouts = [row for row in payouts if row.status == "pending"]
    purchases = db.query(LeadPurchase).count()
    return {
        "enquiries": partners,
        "pending": sum(1 for item in partners if item["status"] == "pending"),
        "approved": sum(1 for item in partners if item["status"] == "approved"),
        "rejected": sum(1 for item in partners if item["status"] == "rejected"),
        "dsa_leads": len(_dsa_leads(db)),
        "dsa_cases": len(dsa_cases),
        "active_partners": active,
        "inactive_partners": max(0, len(dsa_users) - active),
        "performance": performance,
        "purchases": purchases,
        "payouts": [
            {"id": str(row.id), "amount": float(row.amount), "status": row.status, "paid": False}
            for row in payouts
        ],
        "pending_payouts": len(pending_payouts),
        "commission": {
            "estimated_payable": round(sum(item["estimated_payable"] for item in performance), 2),
            "recorded_payouts": round(paid, 2),
            "reconciled": False,
            "note": "Figures are stored estimates. No payout is executed from this desk.",
        },
        "support": list(SUPPORT),
        "outreach_enabled": False,
        "note": "DSA Growth reuses Partner Applications, academy progress entered by staff, and existing cases. External partner outreach stays off.",
        "links": {"partners": "/dashboard/admin/partners", "learn": "/dashboard/learn"},
    }


def onboarding(db: Session) -> dict[str, Any]:
    data = dashboard(db)
    queue = [item for item in data["enquiries"] if item["status"] in {"pending", "under_review"} or not item["ready_for_activation"]]
    return {
        "checklist": list(CHECKLIST),
        "queue": queue,
        "support": data["support"],
        "outreach_enabled": False,
        "activation_path": "/dashboard/admin/partners",
        "note": "Onboarding tracks checklist, agreement, training and assessment. Login creation stays on Partner Applications.",
    }
