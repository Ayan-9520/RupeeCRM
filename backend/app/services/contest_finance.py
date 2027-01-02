"""Contest finance actuals, planning assumptions, and scenario simulation. No payments."""

from __future__ import annotations

from sqlalchemy.orm import Session

from app.models import ContestProgress, ContestWinner, LoanCase, PartnerContest
from app.services.contest_engine import slabs_for
from app.services.loan_cases import disbursed_base

DEFAULT_ASSUMPTIONS = {
    "secured": {
        "budget_rule": "percent_of_gross_lender_payout",
        "budget_percent": 2.25,
        "budget_cap": 0,
        "gst_percent": 18,
        "dsa_payout_percent": 95,
        "marketing_amount": 0,
        "operating_amount": 0,
        "notes": "Draft planning assumption: secured contest budget cap of 2.25% of gross lender payout revenue.",
    },
    "used_car": {
        "budget_rule": "fixed_including_gst",
        "budget_percent": 0,
        "budget_cap": 2000000,
        "gst_percent": 18,
        "dsa_payout_percent": 95,
        "marketing_amount": 0,
        "operating_amount": 0,
        "notes": "Draft planning assumption: used-car contest budget scenario of ₹20 lakh including applicable GST.",
    },
}


def assumptions_for(contest: PartnerContest) -> dict:
    stored = ((contest.rules or {}).get("finance") or {}) if isinstance(contest.rules, dict) else {}
    base = dict(DEFAULT_ASSUMPTIONS.get(contest.category or "", DEFAULT_ASSUMPTIONS["secured"]))
    if isinstance(stored, dict):
        base.update({key: stored[key] for key in stored})
    return base


def _product_match(contest: PartnerContest, case: LoanCase) -> bool:
    products = [str(item).strip().lower() for item in (contest.products or []) if str(item).strip()]
    name = str(case.loan_type or "").strip().lower()
    if not products:
        return True
    return any(token in name or name in token for token in products)


def actuals_for(db: Session, contest: PartnerContest) -> dict:
    progress = db.query(ContestProgress).filter(ContestProgress.contest_id == contest.id).all()
    winners = db.query(ContestWinner).filter(ContestWinner.contest_id == contest.id).all()
    eligible = round(sum(float(row.disbursed_amount or 0) for row in progress), 2)
    cases = [row for row in db.query(LoanCase).all() if _product_match(contest, row)]
    gross = 0.0
    received = 0.0
    dsa_payout = 0.0
    for case in cases:
        disbursed = disbursed_base(case)
        if disbursed <= 0:
            continue
        commission = float(case.invoice_amount or 0) or round(disbursed * float(case.receivable_percent or 0) / 100, 2)
        collected = float(case.collected_amount or 0)
        payout = round(commission * float(case.payable_percent or 0) / 100, 2)
        gross += commission
        received += collected
        dsa_payout += payout
    pending = [row for row in winners if row.status == "pending"]
    approved = [row for row in winners if row.status == "approved"]
    liability = round(sum(float(row.reward_cost or 0) for row in pending + approved), 2)
    approved_spend = round(sum(float(row.approved_budget or row.reward_cost or 0) for row in approved if row.finance_approved), 2)
    travel = round(sum(float(row.approved_budget or row.reward_cost or 0) for row in approved if (row.destination or "").lower() not in {"gift voucher", "voucher"}), 2)
    vouchers = round(sum(float(row.approved_budget or row.reward_cost or 0) for row in approved if "voucher" in (row.destination or row.entitlement or "").lower()), 2)
    assumptions = assumptions_for(contest)
    gst = round(approved_spend * float(assumptions.get("gst_percent") or 0) / 100, 2)
    marketing = float(assumptions.get("marketing_amount") or 0)
    operating = float(assumptions.get("operating_amount") or 0)
    retained = round(received - dsa_payout, 2)
    expenditure = round(approved_spend + gst + marketing + operating, 2)
    profit = round(retained - expenditure, 2)
    budget = float(contest.budget_amount or 0)
    planned_cap = float(assumptions.get("budget_cap") or 0)
    if assumptions.get("budget_rule") == "percent_of_gross_lender_payout":
        planned_cap = round(gross * float(assumptions.get("budget_percent") or 0) / 100, 2)
    utilization = round((liability / budget) * 100, 2) if budget else 0
    qualifiers = len([row for row in progress if row.status == "qualified"])
    return {
        "contest_id": str(contest.id),
        "title": contest.title,
        "category": contest.category,
        "eligible_disbursal": eligible,
        "gross_lender_commission": round(gross, 2),
        "commission_received": round(received, 2),
        "dsa_payout": round(dsa_payout, 2),
        "retained_revenue": retained,
        "reward_liability": liability,
        "approved_reward_expenditure": approved_spend,
        "travel_expenditure": travel,
        "voucher_expenditure": vouchers,
        "taxes": gst,
        "marketing_expenditure": marketing,
        "operating_expenditure": operating,
        "profitability": profit,
        "budget_amount": budget,
        "planned_budget_cap": planned_cap,
        "budget_utilization": utilization,
        "cost_per_qualifier": round(liability / qualifiers, 2) if qualifiers else 0,
        "qualifiers": qualifiers,
        "over_budget": bool(budget and liability > budget) or bool(planned_cap and liability > planned_cap),
        "negative_profit": profit < 0,
        "assumptions": assumptions,
        "payments_enabled": False,
        "travel_booking_enabled": False,
    }


def simulate(contest: PartnerContest, body: dict) -> dict:
    assumptions = assumptions_for(contest)
    qualifiers = max(0, int(body.get("qualifiers") or 0))
    reward_cost = float(body.get("reward_cost") or 0)
    if not reward_cost:
        reward_cost = 30000
    business = float(body.get("business_volume") or 0)
    payout_percent = float(body.get("lender_payout_percent") or 1.4)
    dsa_percent = float(body.get("dsa_payout_percent") or assumptions.get("dsa_payout_percent") or 95)
    marketing = float(body.get("marketing_amount") or assumptions.get("marketing_amount") or 0)
    operating = float(body.get("operating_amount") or assumptions.get("operating_amount") or 0)
    gst_percent = float(assumptions.get("gst_percent") or 18)
    gross = round(business * payout_percent / 100, 2)
    dsa = round(gross * dsa_percent / 100, 2)
    retained = round(gross - dsa, 2)
    rewards = round(qualifiers * reward_cost, 2)
    taxes = round(rewards * gst_percent / 100, 2)
    expenditure = round(rewards + taxes + marketing + operating, 2)
    profit = round(retained - expenditure, 2)
    cap = float(contest.budget_amount or 0)
    if assumptions.get("budget_rule") == "percent_of_gross_lender_payout":
        cap = round(gross * float(assumptions.get("budget_percent") or 0) / 100, 2) or cap
    elif assumptions.get("budget_cap"):
        cap = float(assumptions.get("budget_cap") or cap)
    return {
        "qualifiers": qualifiers,
        "business_volume": business,
        "gross_lender_commission": gross,
        "dsa_payout": dsa,
        "retained_revenue": retained,
        "reward_expenditure": rewards,
        "taxes": taxes,
        "marketing_expenditure": marketing,
        "operating_expenditure": operating,
        "estimated_profitability": profit,
        "planned_budget_cap": cap,
        "over_budget": bool(cap and rewards > cap),
        "negative_profit": profit < 0,
        "planning_only": True,
        "payments_enabled": False,
    }


def finance_dashboard(db: Session) -> dict:
    contests = db.query(PartnerContest).order_by(PartnerContest.created_at.asc()).all()
    items = [actuals_for(db, contest) for contest in contests]
    return {
        "items": items,
        "over_budget": any(row["over_budget"] for row in items),
        "negative_profit": any(row["negative_profit"] for row in items),
        "payments_enabled": False,
        "travel_booking_enabled": False,
        "assumptions_are_planning_only": True,
    }
