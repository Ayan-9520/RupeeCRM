"""Deterministic RUDRA finance figures. AI text is never used for these totals."""

from __future__ import annotations

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models import LoanCase, PayoutRequest, RudraCampaignExpense, RudraClawback, RudraExpense

DISBURSED_STAGES = {"disbursed", "disbursed_confirmed", "disbursed_hold", "collected", "partially_collected"}


def _money(value) -> float:
    return round(float(value or 0), 2)


def finance_snapshot(db: Session) -> dict:
    disbursed = LoanCase.stage.in_(tuple(DISBURSED_STAGES))
    commission_revenue = _money(db.query(func.coalesce(func.sum(LoanCase.collected_amount), 0)).filter(disbursed).scalar())
    invoice_raised = _money(db.query(func.coalesce(func.sum(LoanCase.invoice_amount), 0)).filter(disbursed).scalar())
    dsa_payouts = _money(
        db.query(
            func.coalesce(
                func.sum(func.coalesce(PayoutRequest.paid_amount, PayoutRequest.net_payable, PayoutRequest.amount)),
                0,
            )
        )
        .filter(PayoutRequest.status == "paid")
        .scalar()
    )
    pending_payouts = _money(
        db.query(func.coalesce(func.sum(func.coalesce(PayoutRequest.net_payable, PayoutRequest.amount)), 0))
        .filter(PayoutRequest.status == "pending")
        .scalar()
    )
    retained = _money(commission_revenue - dsa_payouts)
    campaign_total = db.query(func.coalesce(func.sum(RudraCampaignExpense.amount), 0)).scalar()
    campaign_expenses = _money(campaign_total) if campaign_total else None
    approved_ops = db.query(func.coalesce(func.sum(RudraExpense.amount), 0)).filter(RudraExpense.status == "approved").scalar()
    clawbacks = _money(db.query(func.coalesce(func.sum(RudraClawback.amount), 0)).filter(RudraClawback.status.in_(("open", "applied"))).scalar())
    operating_expenses = _money(approved_ops) if approved_ops else None
    profit = None
    if operating_expenses is not None or campaign_expenses is not None:
        profit = _money(retained - (operating_expenses or 0) - (campaign_expenses or 0) - clawbacks)
    return {
        "commission_revenue": commission_revenue,
        "invoice_raised": invoice_raised,
        "dsa_payouts": dsa_payouts,
        "pending_payouts": pending_payouts,
        "retained_revenue": retained,
        "operating_expenses": operating_expenses,
        "operating_expenses_status": "manual" if operating_expenses is not None else "unavailable",
        "campaign_expenses": campaign_expenses,
        "campaign_expenses_status": "manual" if campaign_expenses else "unavailable",
        "clawbacks": clawbacks,
        "profitability": profit,
        "profitability_status": "manual" if profit is not None else "unavailable",
        "payments_executed": False,
        "note": "Commission uses collected case amounts. Payouts use paid requests. Campaign spend is shown only after a manual expense is stored. Operating expenses appear after an approved ledger entry. No payment is executed.",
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
