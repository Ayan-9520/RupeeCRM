"""Admin lender policy matching. Uses stored verified policy only. No final credit decision."""

from __future__ import annotations

import uuid
from datetime import date, datetime
from typing import Any

from sqlalchemy.orm import Session

from app.models import Lender, LoanCase, RudraLenderPolicy, RudraMatchRun, User
from app.services.rudra_eligibility import emi_amount, get_policy
from app.services.rudra_orchestrator import audit, read_settings

DISCLAIMER = "Preliminary lender match only. Staff must review. This is not a credit decision."
APPROVED_STAGES = {"sanctioned", "disbursed", "disbursed_confirmed", "collected"}
REJECTED_MARKERS = ("reject", "declin", "fail")


def require_writable(db: Session) -> None:
    if read_settings(db).paused:
        raise PermissionError("Emergency pause is on. Lender policy changes are stopped.")


def _parse_date(value: str | None) -> date | None:
    if not value:
        return None
    return date.fromisoformat(value[:10])


def policy_out(row: RudraLenderPolicy) -> dict[str, Any]:
    expired = bool(row.effective_to and row.effective_to < date.today() and row.status == "published")
    return {
        "id": str(row.id),
        "lender_id": str(row.lender_id) if row.lender_id else None,
        "lender_name": row.lender_name,
        "product": row.product,
        "min_amount": row.min_amount,
        "max_amount": row.max_amount,
        "rate_min": row.rate_min,
        "rate_max": row.rate_max,
        "tenure_min": row.tenure_min,
        "tenure_max": row.tenure_max,
        "max_ltv": row.max_ltv,
        "max_foir": row.max_foir,
        "min_income": row.min_income,
        "max_vehicle_age": row.max_vehicle_age,
        "property_types": row.property_types,
        "documents": row.documents,
        "cities": row.cities,
        "payout_note": row.payout_note,
        "tat_days": row.tat_days,
        "source_ref": row.source_ref,
        "status": row.status,
        "effective_from": row.effective_from.isoformat() if row.effective_from else None,
        "effective_to": row.effective_to.isoformat() if row.effective_to else None,
        "expired": expired,
    }


def list_policies(db: Session) -> dict[str, Any]:
    rows = db.query(RudraLenderPolicy).order_by(RudraLenderPolicy.updated_at.desc()).all()
    masters = [{"id": str(row.id), "name": row.name, "code": row.code, "active": row.active} for row in db.query(Lender).order_by(Lender.name.asc()).all()]
    return {
        "policies": [policy_out(row) for row in rows],
        "lender_master": masters,
        "note": "Matching uses published policy entered by authorized staff. Drafts stay unused.",
    }


def save_policy(db: Session, actor: User, body: dict[str, Any], policy_id: uuid.UUID | None = None) -> dict[str, Any]:
    require_writable(db)
    name = str(body.get("lender_name") or "").strip()
    if len(name) < 2:
        raise ValueError("Lender name is required")
    product = str(body.get("product") or "lap")
    if product not in {"lap", "used_car"}:
        raise ValueError("Product must be lap or used_car")
    row = db.get(RudraLenderPolicy, policy_id) if policy_id else None
    if policy_id and not row:
        raise KeyError("Policy not found")
    if not row:
        row = RudraLenderPolicy(lender_name=name, product=product, created_by=actor.id, status="draft")
        db.add(row)
    row.lender_name = name
    row.product = product
    lender_id = body.get("lender_id")
    row.lender_id = uuid.UUID(str(lender_id)) if lender_id else None
    for field in ("min_amount", "max_amount", "rate_min", "rate_max", "max_ltv", "max_foir", "min_income"):
        if field in body and body[field] is not None:
            setattr(row, field, float(body[field] or 0))
    for field in ("tenure_min", "tenure_max", "max_vehicle_age", "tat_days"):
        if field in body and body[field] is not None:
            setattr(row, field, int(body[field] or 0))
    for field in ("property_types", "documents", "cities"):
        if field in body and body[field] is not None:
            value = body[field]
            row_value = value if isinstance(value, list) else [part.strip() for part in str(value).split(",") if part.strip()]
            setattr(row, field, row_value)
    row.payout_note = str(body.get("payout_note") or row.payout_note or "")[:1000]
    row.source_ref = str(body.get("source_ref") or row.source_ref or "")[:240]
    row.effective_from = _parse_date(body.get("effective_from")) if "effective_from" in body else row.effective_from
    row.effective_to = _parse_date(body.get("effective_to")) if "effective_to" in body else row.effective_to
    if row.status == "published":
        row.status = "draft"
    db.flush()
    audit(db, actor, "rudra_lender_policy_save", "rudra_lender_policy", str(row.id), {"lender_name": name})
    db.commit()
    db.refresh(row)
    return policy_out(row)


def publish_policy(db: Session, actor: User, policy_id: uuid.UUID) -> dict[str, Any]:
    require_writable(db)
    row = db.get(RudraLenderPolicy, policy_id)
    if not row:
        raise KeyError("Policy not found")
    if not str(row.source_ref or "").strip():
        raise ValueError("A source reference is required before publishing")
    row.status = "published"
    audit(db, actor, "rudra_lender_policy_publish", "rudra_lender_policy", str(row.id), {"source_ref": row.source_ref})
    db.commit()
    db.refresh(row)
    return policy_out(row)


def _active_policies(db: Session, product: str) -> list[RudraLenderPolicy]:
    today = date.today()
    rows = db.query(RudraLenderPolicy).filter(RudraLenderPolicy.product == product, RudraLenderPolicy.status == "published").all()
    active = []
    for row in rows:
        if row.effective_from and row.effective_from > today:
            continue
        if row.effective_to and row.effective_to < today:
            continue
        active.append(row)
    return active


def _match_one(row: RudraLenderPolicy, body: dict[str, Any], foir: float | None, ltv: float | None) -> dict[str, Any]:
    reasons: list[str] = []
    mismatches: list[str] = []
    amount = float(body.get("amount") or 0)
    income = float(body.get("monthly_income") or 0)
    tenure = int(body.get("months") or 0)
    city = str(body.get("city") or "").strip().lower()
    vehicle_age = int(body.get("vehicle_age") or 0)
    property_type = str(body.get("property_type") or "").strip().lower()

    if row.min_amount and amount < row.min_amount:
        mismatches.append(f"Amount is below {row.min_amount:.0f}")
    elif row.max_amount and amount > row.max_amount:
        mismatches.append(f"Amount is above {row.max_amount:.0f}")
    else:
        reasons.append("Amount is inside the stored range")

    if row.min_income and income < row.min_income:
        mismatches.append(f"Income is below {row.min_income:.0f}")
    elif income:
        reasons.append("Income meets the stored minimum")

    if tenure and row.tenure_min and tenure < row.tenure_min:
        mismatches.append(f"Tenure is below {row.tenure_min} months")
    elif tenure and row.tenure_max and tenure > row.tenure_max:
        mismatches.append(f"Tenure is above {row.tenure_max} months")
    elif tenure:
        reasons.append("Tenure is inside the stored range")

    if foir is not None and row.max_foir:
        if foir > row.max_foir:
            mismatches.append(f"FOIR {foir}% is above {row.max_foir}%")
        else:
            reasons.append(f"FOIR {foir}% is within {row.max_foir}%")

    if ltv is not None and row.max_ltv:
        if ltv > row.max_ltv:
            mismatches.append(f"LTV {ltv}% is above {row.max_ltv}%")
        else:
            reasons.append(f"LTV {ltv}% is within {row.max_ltv}%")

    cities = [str(item).strip().lower() for item in (row.cities or []) if str(item).strip()]
    if cities and city and city not in cities:
        mismatches.append("City is outside stored serviceability")
    elif cities and city:
        reasons.append("City is serviceable")

    if row.product == "used_car" and row.max_vehicle_age and vehicle_age > row.max_vehicle_age:
        mismatches.append(f"Vehicle age is above {row.max_vehicle_age} years")
    elif row.product == "used_car" and vehicle_age:
        reasons.append("Vehicle age is acceptable")

    types = [str(item).strip().lower() for item in (row.property_types or []) if str(item).strip()]
    if row.product == "lap" and types and property_type and property_type not in types:
        mismatches.append("Property type is not in stored policy")
    elif row.product == "lap" and types and property_type:
        reasons.append("Property type is allowed")

    matched = not mismatches
    return {
        "policy_id": str(row.id),
        "lender_name": row.lender_name,
        "matched": matched,
        "decision": "review" if matched else "mismatch",
        "reasons": reasons,
        "mismatches": mismatches,
        "rate_range": [row.rate_min, row.rate_max],
        "tat_days": row.tat_days,
        "documents": row.documents,
        "payout_note": row.payout_note,
        "source_ref": row.source_ref,
        "final_decision": False,
    }


def match_lenders(db: Session, actor: User | None, body: dict[str, Any]) -> dict[str, Any]:
    product = str(body.get("product") or "lap")
    if product not in {"lap", "used_car"}:
        raise ValueError("Product must be lap or used_car")
    calc = get_policy(db, product)
    amount = float(body.get("amount") or 0)
    income = float(body.get("monthly_income") or 0)
    existing_emi = float(body.get("existing_emi") or 0)
    rate = float(body.get("rate") or calc.default_rate)
    months = int(body.get("months") or calc.default_tenure)
    asset_value = float(body.get("asset_value") or 0)
    foir = None
    ltv = None
    if amount > 0 and income > 0:
        illustration = emi_amount(amount, rate, months)
        foir = round(((existing_emi + illustration["emi"]) / income) * 100, 2)
    if amount > 0 and asset_value > 0:
        ltv = round((amount / asset_value) * 100, 2)
    results = [_match_one(row, {**body, "months": months}, foir, ltv) for row in _active_policies(db, product)]
    results.sort(key=lambda item: (not item["matched"], len(item["mismatches"]), item["lender_name"]))
    run = RudraMatchRun(product=product, inputs=body, results=results, actor_user_id=actor.id if actor else None)
    db.add(run)
    db.commit()
    db.refresh(run)
    return {
        "id": str(run.id),
        "product": product,
        "foir_percent": foir,
        "ltv_percent": ltv,
        "matches": [item for item in results if item["matched"]],
        "mismatches": [item for item in results if not item["matched"]],
        "results": results,
        "compared": results,
        "preliminary": True,
        "final_decision": False,
        "disclaimer": DISCLAIMER,
        "published_policies": len(results),
    }


def analytics(db: Session) -> dict[str, Any]:
    cases = db.query(LoanCase).all()
    by_lender: dict[str, dict[str, Any]] = {}
    rejection_reasons: dict[str, int] = {}
    tat_samples: list[int] = []
    for case in cases:
        name = case.bank_name or "Unassigned"
        bucket = by_lender.setdefault(name, {"lender": name, "cases": 0, "approved": 0, "rejected": 0, "tat_days": []})
        bucket["cases"] += 1
        status = f"{case.lender_status} {case.stage} {case.flag}".lower()
        if case.stage in APPROVED_STAGES:
            bucket["approved"] += 1
        if any(marker in status for marker in REJECTED_MARKERS) or case.flag == "cancelled":
            bucket["rejected"] += 1
            reason = (case.lender_status or case.flag or "unspecified").strip() or "unspecified"
            rejection_reasons[reason] = rejection_reasons.get(reason, 0) + 1
        if case.created_at and case.updated_at:
            start = case.created_at if case.created_at.tzinfo else case.created_at
            end = case.updated_at if case.updated_at.tzinfo else case.updated_at
            days = max(0, (end - start).days)
            bucket["tat_days"].append(days)
            tat_samples.append(days)
    lenders = []
    for bucket in by_lender.values():
        decided = bucket["approved"] + bucket["rejected"]
        samples = bucket.pop("tat_days")
        lenders.append(
            {
                **bucket,
                "approval_ratio": round(bucket["approved"] / decided, 3) if decided else None,
                "avg_tat_days": round(sum(samples) / len(samples), 1) if samples else None,
            }
        )
    published = db.query(RudraLenderPolicy).filter(RudraLenderPolicy.status == "published").count()
    return {
        "lenders": lenders,
        "rejection_reasons": [{"reason": key, "count": value} for key, value in sorted(rejection_reasons.items(), key=lambda item: -item[1])],
        "avg_tat_days": round(sum(tat_samples) / len(tat_samples), 1) if tat_samples else None,
        "published_policies": published,
        "cases": len(cases),
        "note": "Ratios use stored case stages. They are historical counts, not a credit decision.",
        "generated_at": datetime.utcnow().isoformat() + "Z",
    }
