"""Live RUDRA dashboard figures from existing CRM tables. No invented totals."""

from __future__ import annotations

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models import CustomerDocument, Lead, LeadPurchase, LoanCase, PayoutRequest
from app.services.rudra_finance import finance_snapshot

CLOSED_CASE_STAGES = {"cancelled", "rejected"}
DISBURSED_STAGES = {"disbursed", "disbursed_confirmed", "disbursed_hold", "collected", "partially_collected"}
LOGIN_STAGES = {"logged_in", "sanctioned", *DISBURSED_STAGES}
QUALIFIED_SCORES = {"warm", "hot"}
QUALIFIED_STAGES = {"contacted", "docs_collected", "bank_submitted", "sanctioned", "disbursed"}


def _count(query) -> int:
    return int(query.scalar() or 0)


def _calls_completed(db: Session) -> int:
    total = 0
    for (notes,) in db.query(LeadPurchase.notes).all():
        if any(isinstance(note, dict) and note.get("kind") == "disposition" for note in (notes or [])):
            total += 1
    return total


def channel_bucket(lead_source: str | None, partner_user_id) -> str:
    source = (lead_source or "").strip().lower()
    if "rudra" in source:
        return "rudra_direct"
    if source in {"self", "self business", "direct", "sales", "human", "zsm", "asm"}:
        return "human_direct"
    if partner_user_id or source in {"connector", "dsa", "partner", ""}:
        return "dsa_partner"
    return "unattributed"


def live_metrics(db: Session) -> dict:
    total_leads = _count(db.query(func.count(Lead.id)))
    qualified_leads = _count(db.query(func.count(Lead.id)).filter(Lead.score.in_(tuple(QUALIFIED_SCORES))))
    if qualified_leads == 0:
        qualified_leads = _count(
            db.query(func.count(LeadPurchase.id)).filter(LeadPurchase.pipeline_stage.in_(tuple(QUALIFIED_STAGES)))
        )
        qualified_basis = "purchase pipeline contacted or later"
    else:
        qualified_basis = "lead score warm or hot"

    active_cases = _count(
        db.query(func.count(LoanCase.id)).filter(LoanCase.stage.notin_(tuple(CLOSED_CASE_STAGES | {"draft"})))
    )
    logins = _count(db.query(func.count(LoanCase.id)).filter(LoanCase.stage.in_(tuple(LOGIN_STAGES))))
    disbursed_cases = db.query(LoanCase).filter(LoanCase.stage.in_(tuple(DISBURSED_STAGES))).all()
    disbursement_amount = float(sum(float(row.sanctioned_amount or row.loan_amount or 0) for row in disbursed_cases))
    pending_documents = _count(
        db.query(func.count(CustomerDocument.id)).filter(CustomerDocument.status.in_(("pending", "rejected", "missing")))
    )
    finance = finance_snapshot(db)

    channels = {
        "rudra_direct": {"cases": 0, "disbursed_amount": 0.0},
        "human_direct": {"cases": 0, "disbursed_amount": 0.0},
        "dsa_partner": {"cases": 0, "disbursed_amount": 0.0},
        "unattributed": {"cases": 0, "disbursed_amount": 0.0},
    }
    for case in db.query(LoanCase).all():
        bucket = channel_bucket(case.lead_source, case.partner_user_id)
        channels[bucket]["cases"] += 1
        if case.stage in DISBURSED_STAGES:
            channels[bucket]["disbursed_amount"] += float(case.sanctioned_amount or case.loan_amount or 0)

    return {
        "connected": True,
        "note": "Figures come from current CRM leads, call notes, cases, documents and payouts.",
        "total_leads": total_leads,
        "qualified_leads": qualified_leads,
        "qualified_basis": qualified_basis,
        "calls_completed": _calls_completed(db),
        "active_cases": active_cases,
        "logins": logins,
        "disbursements": len(disbursed_cases),
        "disbursement_amount": disbursement_amount,
        "pending_documents": pending_documents,
        "commission_revenue": finance["commission_revenue"],
        "dsa_payouts": finance["dsa_payouts"],
        "retained_revenue": finance["retained_revenue"],
        "operating_expenses": finance["operating_expenses"],
        "profitability": finance["profitability"],
        "channels": channels,
        "payout_pending": _count(db.query(func.count(PayoutRequest.id)).filter(PayoutRequest.status == "pending")),
    }
