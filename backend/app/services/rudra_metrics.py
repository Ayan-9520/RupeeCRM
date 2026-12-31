"""Live RUDRA dashboard figures from existing CRM tables. No invented totals."""

from __future__ import annotations

from sqlalchemy import func, text
from sqlalchemy.orm import Session

from app.models import CustomerDocument, Lead, LeadPurchase, LoanCase, PayoutRequest
from app.services.rudra_channels import channel_bucket, lead_channel, stored_or_computed
from app.services.rudra_finance import finance_snapshot

CLOSED_CASE_STAGES = {"cancelled", "rejected"}
DISBURSED_STAGES = {"disbursed", "disbursed_confirmed", "disbursed_hold", "collected", "partially_collected"}
LOGIN_STAGES = {"logged_in", "sanctioned", *DISBURSED_STAGES}
QUALIFIED_SCORES = {"warm", "hot"}
QUALIFIED_STAGES = {"contacted", "docs_collected", "bank_submitted", "sanctioned", "disbursed"}


def _count(query) -> int:
    return int(query.scalar() or 0)


def _calls_completed(db: Session) -> int:
    total = db.execute(
        text(
            """
            SELECT COUNT(*)
            FROM lead_purchases
            WHERE EXISTS (
                SELECT 1
                FROM jsonb_array_elements(COALESCE(notes, '[]'::jsonb)) AS note
                WHERE note->>'kind' = 'disposition'
            )
            """
        )
    ).scalar()
    return int(total or 0)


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
    disbursed_filter = LoanCase.stage.in_(tuple(DISBURSED_STAGES))
    disbursements = _count(db.query(func.count(LoanCase.id)).filter(disbursed_filter))
    disbursement_amount = float(
        db.query(func.coalesce(func.sum(func.coalesce(LoanCase.sanctioned_amount, LoanCase.loan_amount)), 0))
        .filter(disbursed_filter)
        .scalar()
        or 0
    )
    pending_documents = _count(
        db.query(func.count(CustomerDocument.id)).filter(CustomerDocument.status.in_(("pending", "rejected", "missing")))
    )
    finance = finance_snapshot(db)

    channels = {
        "rudra_direct": {"cases": 0, "disbursed_amount": 0.0, "leads": 0},
        "human_direct": {"cases": 0, "disbursed_amount": 0.0, "leads": 0},
        "dsa_partner": {"cases": 0, "disbursed_amount": 0.0, "leads": 0},
        "unclassified": {"cases": 0, "disbursed_amount": 0.0, "leads": 0},
    }
    case_amount = func.coalesce(func.nullif(LoanCase.sanctioned_amount, 0), LoanCase.loan_amount, 0)
    for stored, lead_source, partner_user_id, stage, cases, amount in (
        db.query(
            LoanCase.business_channel,
            LoanCase.lead_source,
            LoanCase.partner_user_id,
            LoanCase.stage,
            func.count(LoanCase.id),
            func.coalesce(func.sum(case_amount), 0),
        )
        .group_by(LoanCase.business_channel, LoanCase.lead_source, LoanCase.partner_user_id, LoanCase.stage)
        .all()
    ):
        bucket = stored_or_computed(stored, channel_bucket(lead_source, partner_user_id))
        channels[bucket]["cases"] += int(cases or 0)
        if stage in DISBURSED_STAGES:
            channels[bucket]["disbursed_amount"] += float(amount or 0)
    for stored, source, leads in (
        db.query(Lead.business_channel, Lead.source, func.count(Lead.id)).group_by(Lead.business_channel, Lead.source).all()
    ):
        bucket = stored_or_computed(stored, lead_channel(source))
        channels[bucket]["leads"] += int(leads or 0)

    return {
        "connected": True,
        "note": "Figures come from current CRM leads, call notes, cases, documents and payouts.",
        "total_leads": total_leads,
        "qualified_leads": qualified_leads,
        "qualified_basis": qualified_basis,
        "calls_completed": _calls_completed(db),
        "active_cases": active_cases,
        "logins": logins,
        "disbursements": disbursements,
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
