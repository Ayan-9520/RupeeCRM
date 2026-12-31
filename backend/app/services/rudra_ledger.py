"""Manual expense ledger, budgets, clawbacks and profitability. No payments."""

from __future__ import annotations

import csv
import io
import uuid
from datetime import date, datetime
from typing import Any

from openpyxl import load_workbook
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models import LoanCase, RudraBudget, RudraCampaign, RudraCampaignExpense, RudraClawback, RudraExpense, User
from app.services.rudra_channels import channel_bucket, stored_or_computed
from app.services.rudra_finance import DISBURSED_STAGES, _money, finance_snapshot, reconcile_payouts
from app.services.rudra_orchestrator import audit, read_settings

CATEGORIES = ("marketing", "salary", "calling", "whatsapp", "verification", "ai_infra", "other", "campaign")
CHANNELS = {"rudra_direct", "human_direct", "dsa_partner", "unclassified"}


def require_writable(db: Session) -> None:
    if read_settings(db).paused:
        raise PermissionError("Emergency pause is on. Finance changes are stopped.")


def expense_out(row: RudraExpense) -> dict[str, Any]:
    return {
        "id": str(row.id),
        "category": row.category,
        "amount": _money(row.amount),
        "spent_on": row.spent_on.isoformat(),
        "channel": row.channel,
        "product": row.product,
        "campaign_id": str(row.campaign_id) if row.campaign_id else None,
        "note": row.note,
        "status": row.status,
        "data_origin": row.data_origin,
        "paid": False,
    }


def save_expense(db: Session, actor: User, body: dict[str, Any], origin: str = "manual") -> dict[str, Any]:
    require_writable(db)
    category = str(body.get("category") or "other")
    if category not in CATEGORIES:
        raise ValueError("Unknown expense category")
    amount = float(body.get("amount") or 0)
    if amount <= 0:
        raise ValueError("Amount must be greater than zero")
    spent = body.get("spent_on") or date.today().isoformat()
    channel = str(body.get("channel") or "unclassified")
    if channel not in CHANNELS:
        channel = "unclassified"
    campaign_id = uuid.UUID(str(body["campaign_id"])) if body.get("campaign_id") else None
    row = RudraExpense(
        category=category,
        amount=amount,
        spent_on=date.fromisoformat(str(spent)[:10]),
        channel=channel,
        product=str(body.get("product") or "")[:40],
        campaign_id=campaign_id,
        note=str(body.get("note") or "")[:240],
        status="pending",
        data_origin=origin,
        created_by=actor.id,
    )
    db.add(row)
    db.flush()
    audit(db, actor, "rudra_expense_save", "rudra_expense", str(row.id), {"amount": amount, "paid": False})
    db.commit()
    db.refresh(row)
    return expense_out(row)


def review_expense(db: Session, actor: User, expense_id: uuid.UUID, decision: str) -> dict[str, Any]:
    require_writable(db)
    if decision not in {"approved", "rejected"}:
        raise ValueError("Decision must be approved or rejected")
    row = db.get(RudraExpense, expense_id)
    if not row:
        raise KeyError("Expense not found")
    row.status = decision
    row.reviewed_by = actor.id
    audit(db, actor, "rudra_expense_review", "rudra_expense", str(row.id), {"decision": decision, "paid": False})
    db.commit()
    db.refresh(row)
    return expense_out(row)


def import_expenses(db: Session, actor: User, filename: str, data: bytes) -> dict[str, Any]:
    require_writable(db)
    rows: list[dict[str, Any]] = []
    name = (filename or "").lower()
    if name.endswith(".xlsx"):
        book = load_workbook(io.BytesIO(data), read_only=True, data_only=True)
        sheet = book.active
        headers = [str(cell or "").strip().lower() for cell in next(sheet.iter_rows(values_only=True))]
        for values in sheet.iter_rows(min_row=2, values_only=True):
            rows.append({headers[i]: values[i] for i in range(min(len(headers), len(values)))})
    else:
        text = data.decode("utf-8-sig")
        rows = list(csv.DictReader(io.StringIO(text)))
    created = []
    rejected = []
    for index, row in enumerate(rows, start=2):
        try:
            created.append(
                save_expense(
                    db,
                    actor,
                    {
                        "category": row.get("category") or "other",
                        "amount": row.get("amount"),
                        "spent_on": row.get("spent_on") or row.get("date"),
                        "channel": row.get("channel") or "unclassified",
                        "product": row.get("product") or "",
                        "note": row.get("note") or "",
                    },
                    origin="csv",
                )
            )
        except Exception as exc:
            rejected.append({"row": index, "reason": str(exc)})
    return {"created": len(created), "rejected": rejected, "paid": False}


def save_clawback(db: Session, actor: User, body: dict[str, Any]) -> dict[str, Any]:
    require_writable(db)
    amount = float(body.get("amount") or 0)
    if amount <= 0:
        raise ValueError("Clawback amount must be greater than zero")
    row = RudraClawback(
        case_id=uuid.UUID(str(body["case_id"])) if body.get("case_id") else None,
        amount=amount,
        reason=str(body.get("reason") or "")[:240],
        status="open",
        created_by=actor.id,
    )
    db.add(row)
    audit(db, actor, "rudra_clawback", "rudra_clawback", None, {"amount": amount, "paid": False})
    db.commit()
    db.refresh(row)
    return {"id": str(row.id), "amount": _money(row.amount), "reason": row.reason, "status": row.status, "paid": False}


def save_budget(db: Session, actor: User, body: dict[str, Any]) -> dict[str, Any]:
    require_writable(db)
    period = str(body.get("period") or datetime.utcnow().strftime("%Y-%m"))
    category = str(body.get("category") or "other")
    amount = float(body.get("amount") or 0)
    row = db.query(RudraBudget).filter(RudraBudget.period == period, RudraBudget.category == category).first()
    if not row:
        row = RudraBudget(period=period, category=category, amount=amount)
        db.add(row)
    else:
        row.amount = amount
    audit(db, actor, "rudra_budget", "rudra_budget", None, {"period": period, "category": category})
    db.commit()
    db.refresh(row)
    return {"id": str(row.id), "period": row.period, "category": row.category, "amount": _money(row.amount)}


def _approved(db: Session) -> list[RudraExpense]:
    return db.query(RudraExpense).filter(RudraExpense.status == "approved").all()


def profitability(db: Session) -> dict[str, Any]:
    snap = finance_snapshot(db)
    expenses = _approved(db)
    by_channel: dict[str, dict[str, float]] = {key: {"revenue": 0.0, "expenses": 0.0} for key in CHANNELS}
    by_product: dict[str, dict[str, float]] = {}
    for case in db.query(LoanCase).all():
        channel = stored_or_computed(case.business_channel, channel_bucket(case.lead_source, case.partner_user_id))
        product = (case.loan_type or "unknown").lower()
        by_product.setdefault(product, {"revenue": 0.0, "expenses": 0.0})
        if case.stage in DISBURSED_STAGES:
            amount = float(case.collected_amount or 0)
            by_channel[channel]["revenue"] += amount
            by_product[product]["revenue"] += amount
    for row in expenses:
        by_channel.setdefault(row.channel, {"revenue": 0.0, "expenses": 0.0})
        by_channel[row.channel]["expenses"] += float(row.amount)
        if row.product:
            by_product.setdefault(row.product, {"revenue": 0.0, "expenses": 0.0})
            by_product[row.product]["expenses"] += float(row.amount)
    campaigns = []
    for campaign in db.query(RudraCampaign).all():
        spend = float(db.query(func.coalesce(func.sum(RudraCampaignExpense.amount), 0)).filter(RudraCampaignExpense.campaign_id == campaign.id).scalar() or 0)
        extra = sum(float(row.amount) for row in expenses if row.campaign_id == campaign.id)
        campaigns.append({"id": str(campaign.id), "name": campaign.name, "spend": _money(spend + extra), "revenue": None, "note": "Campaign revenue stays unavailable until attributed collections are stored."})
    budgets = []
    for row in db.query(RudraBudget).all():
        used = sum(float(item.amount) for item in expenses if item.category == row.category and item.spent_on.strftime("%Y-%m") == row.period)
        budgets.append({"period": row.period, "category": row.category, "budget": _money(row.amount), "used": _money(used), "utilization_percent": round((used / row.amount) * 100, 1) if row.amount else None})
    return {
        "snapshot": snap,
        "channels": [{"channel": key, "revenue": _money(val["revenue"]), "expenses": _money(val["expenses"]), "profit": _money(val["revenue"] - val["expenses"])} for key, val in by_channel.items()],
        "products": [{"product": key, "revenue": _money(val["revenue"]), "expenses": _money(val["expenses"]), "profit": _money(val["revenue"] - val["expenses"])} for key, val in by_product.items()],
        "campaigns": campaigns,
        "budgets": budgets,
        "payout_reconciliation": reconcile_payouts(db),
        "revenue_reconciliation": {
            "invoice_raised": snap["invoice_raised"],
            "collected": snap["commission_revenue"],
            "difference": _money(snap["invoice_raised"] - snap["commission_revenue"]),
        },
        "clawbacks": [{"id": str(row.id), "amount": _money(row.amount), "reason": row.reason, "status": row.status} for row in db.query(RudraClawback).all()],
        "payments_executed": False,
    }


def ledger(db: Session) -> dict[str, Any]:
    rows = db.query(RudraExpense).order_by(RudraExpense.created_at.desc()).limit(100).all()
    return {
        "expenses": [expense_out(row) for row in rows],
        "pending": sum(1 for row in rows if row.status == "pending"),
        "categories": list(CATEGORIES),
        "profitability": profitability(db),
        "note": "Manual and CSV expenses stay pending until approved. Approval does not pay anyone.",
    }
