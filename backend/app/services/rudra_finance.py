"""Deterministic RUDRA finance figures. AI text is never used for these totals."""

from __future__ import annotations

from sqlalchemy.orm import Session

from app.models import LoanCase, PayoutRequest

DISBURSED_STAGES = {"disbursed", "disbursed_confirmed", "disbursed_hold", "collected", "partially_collected"}


def _money(value) -> float:
    return round(float(value or 0), 2)


def finance_snapshot(db: Session) -> dict:
    cases = db.query(LoanCase).filter(LoanCase.stage.in_(tuple(DISBURSED_STAGES))).all()
    commission_revenue = _money(sum(_money(case.collected_amount) for case in cases))
    invoice_raised = _money(sum(_money(case.invoice_amount) for case in cases))
    paid_rows = db.query(PayoutRequest).filter(PayoutRequest.status == "paid").all()
    dsa_payouts = _money(sum(_money(row.paid_amount if row.paid_amount is not None else row.net_payable or row.amount) for row in paid_rows))
    pending_payouts = _money(
        sum(_money(row.net_payable if row.net_payable is not None else row.amount) for row in db.query(PayoutRequest).filter(PayoutRequest.status == "pending").all())
    )
    retained = _money(commission_revenue - dsa_payouts)
    return {
        "commission_revenue": commission_revenue,
        "invoice_raised": invoice_raised,
        "dsa_payouts": dsa_payouts,
        "pending_payouts": pending_payouts,
        "retained_revenue": retained,
        "operating_expenses": None,
        "operating_expenses_status": "unavailable",
        "campaign_expenses": None,
        "campaign_expenses_status": "unavailable",
        "profitability": None,
        "profitability_status": "unavailable",
        "note": "Commission uses collected case amounts. Payouts use paid requests. Expenses are not stored in CRM yet.",
    }


def reconcile_payouts(db: Session) -> dict:
    snap = finance_snapshot(db)
    return {
        "kind": "payout_reconciliation",
        "paid_total": snap["dsa_payouts"],
        "pending_total": snap["pending_payouts"],
        "commission_collected": snap["commission_revenue"],
        "retained_after_paid_payouts": snap["retained_revenue"],
        "calculation": "deterministic",
    }
