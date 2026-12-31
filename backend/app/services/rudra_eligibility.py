"""Internal loan calculators. Results are preliminary estimates, not lender approval."""

from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session

from app.models import RudraCalcPolicy, RudraCalcRun, User
from app.services.rudra_orchestrator import audit, read_settings

DISCLAIMER = "Preliminary estimate only. This is not lender approval, and no credit decision is made."
IDENTITY = {
    "pan": {"enabled": False, "verified": False, "reason": "PAN provider is disconnected"},
    "aadhaar": {"enabled": False, "verified": False, "reason": "Aadhaar provider is disconnected"},
    "experian": {"enabled": False, "verified": False, "reason": "Experian provider is disconnected"},
}
DEFAULTS = {
    "lap": {"max_foir": 50.0, "max_ltv": 60.0, "default_rate": 10.0, "default_tenure": 120, "min_income": 25000.0, "max_vehicle_age": 0},
    "used_car": {"max_foir": 50.0, "max_ltv": 80.0, "default_rate": 12.0, "default_tenure": 60, "min_income": 20000.0, "max_vehicle_age": 10},
}
COMPARE_TENURES = (36, 60, 84, 120, 180, 240)


def require_writable(db: Session) -> None:
    if read_settings(db).paused:
        raise PermissionError("Emergency pause is on. Calculator changes are stopped.")


def emi_amount(principal: float, annual_rate: float, months: int) -> dict[str, float]:
    if principal <= 0 or months <= 0:
        raise ValueError("Amount and tenure are required")
    monthly = annual_rate / 12 / 100
    if monthly == 0:
        emi = principal / months
    else:
        factor = (1 + monthly) ** months
        emi = principal * monthly * factor / (factor - 1)
    total = emi * months
    return {"emi": round(emi, 2), "total_repayment": round(total, 2), "interest": round(total - principal, 2)}


def principal_from_emi(emi: float, annual_rate: float, months: int) -> float:
    if emi <= 0 or months <= 0:
        return 0.0
    monthly = annual_rate / 12 / 100
    if monthly == 0:
        return round(emi * months, 2)
    factor = (1 + monthly) ** months
    return round(emi * (factor - 1) / (monthly * factor), 2)


def policy_out(row: RudraCalcPolicy) -> dict[str, Any]:
    return {
        "id": str(row.id),
        "product": row.product,
        "max_foir": row.max_foir,
        "max_ltv": row.max_ltv,
        "default_rate": row.default_rate,
        "default_tenure": row.default_tenure,
        "min_income": row.min_income,
        "max_vehicle_age": row.max_vehicle_age,
        "notes": row.notes,
        "label": "Internal calculator assumption. Not a lender policy.",
    }


def ensure_policies(db: Session) -> list[RudraCalcPolicy]:
    rows = {row.product: row for row in db.query(RudraCalcPolicy).all()}
    created = False
    for product, values in DEFAULTS.items():
        if product in rows:
            continue
        row = RudraCalcPolicy(
            product=product,
            notes="Admin can change these internal assumptions. They are not lender rates.",
            **values,
        )
        db.add(row)
        created = True
    if created:
        db.commit()
    return db.query(RudraCalcPolicy).order_by(RudraCalcPolicy.product.asc()).all()


def get_policy(db: Session, product: str) -> RudraCalcPolicy:
    ensure_policies(db)
    row = db.query(RudraCalcPolicy).filter(RudraCalcPolicy.product == product).first()
    if not row:
        raise ValueError("Unknown product")
    return row


def save_policy(db: Session, actor: User, product: str, body: dict[str, Any]) -> dict[str, Any]:
    require_writable(db)
    row = get_policy(db, product)
    for field in ("max_foir", "max_ltv", "default_rate", "min_income"):
        if field in body and body[field] is not None:
            setattr(row, field, float(body[field]))
    for field in ("default_tenure", "max_vehicle_age"):
        if field in body and body[field] is not None:
            setattr(row, field, int(body[field]))
    if "notes" in body:
        row.notes = str(body.get("notes") or "")[:1000]
    audit(db, actor, "rudra_calc_policy", "rudra_calc_policy", str(row.id), {"product": product})
    db.commit()
    db.refresh(row)
    return policy_out(row)


def _store(db: Session, actor: User | None, kind: str, product: str, inputs: dict, outputs: dict) -> dict[str, Any]:
    row = RudraCalcRun(kind=kind, product=product, inputs=inputs, outputs=outputs, actor_user_id=actor.id if actor else None)
    db.add(row)
    db.commit()
    db.refresh(row)
    return {"id": str(row.id), "kind": kind, "product": product, "preliminary": True, "disclaimer": DISCLAIMER, "identity_checks": IDENTITY, **outputs}


def calculate(db: Session, actor: User | None, body: dict[str, Any]) -> dict[str, Any]:
    kind = str(body.get("kind") or "emi")
    product = str(body.get("product") or "lap")
    if product not in DEFAULTS:
        raise ValueError("Product must be lap or used_car")
    policy = get_policy(db, product)
    amount = float(body.get("amount") or 0)
    rate = float(body.get("rate") or policy.default_rate)
    months = int(body.get("months") or policy.default_tenure)
    income = float(body.get("monthly_income") or 0)
    existing_emi = float(body.get("existing_emi") or 0)
    asset_value = float(body.get("asset_value") or 0)
    vehicle_age = int(body.get("vehicle_age") or 0)

    if kind == "emi":
        result = emi_amount(amount, rate, months)
        if income > 0:
            result["emi_to_income_percent"] = round((result["emi"] / income) * 100, 2)
        return _store(db, actor, kind, product, body, result)

    if kind == "loan_amount":
        emi = float(body.get("emi") or 0)
        principal = principal_from_emi(emi, rate, months)
        return _store(db, actor, kind, product, body, {"loan_amount": principal, "emi": emi, "rate": rate, "months": months})

    if kind == "ltv":
        if asset_value <= 0:
            raise ValueError("Asset value is required")
        ltv = round((amount / asset_value) * 100, 2)
        return _store(
            db,
            actor,
            kind,
            product,
            body,
            {"ltv_percent": ltv, "max_ltv": policy.max_ltv, "within_internal_ltv": ltv <= policy.max_ltv, "max_loan_by_ltv": round(asset_value * policy.max_ltv / 100, 2)},
        )

    if kind == "foir":
        if income <= 0:
            raise ValueError("Monthly income is required")
        illustration = emi_amount(amount, rate, months) if amount > 0 else {"emi": 0.0}
        total_emi = existing_emi + float(illustration["emi"])
        foir = round((total_emi / income) * 100, 2)
        return _store(
            db,
            actor,
            kind,
            product,
            body,
            {
                "new_emi": illustration["emi"],
                "existing_emi": existing_emi,
                "foir_percent": foir,
                "max_foir": policy.max_foir,
                "within_internal_foir": foir <= policy.max_foir,
                "existing_emi_impact_percent": round((existing_emi / income) * 100, 2),
            },
        )

    if kind == "eligibility":
        if income <= 0:
            raise ValueError("Monthly income is required")
        max_emi = max(0.0, income * policy.max_foir / 100 - existing_emi)
        income_cap = principal_from_emi(max_emi, rate, months)
        ltv_cap = round(asset_value * policy.max_ltv / 100, 2) if asset_value > 0 else None
        eligible = income_cap if ltv_cap is None else min(income_cap, ltv_cap)
        if product == "used_car" and policy.max_vehicle_age and vehicle_age > policy.max_vehicle_age:
            eligible = 0.0
        if income < policy.min_income:
            eligible = 0.0
        return _store(
            db,
            actor,
            kind,
            product,
            body,
            {
                "eligible_amount": round(eligible, 2),
                "income_cap": income_cap,
                "ltv_cap": ltv_cap,
                "max_emi": round(max_emi, 2),
                "max_foir": policy.max_foir,
                "max_ltv": policy.max_ltv,
                "requested_amount": amount,
                "status": "preliminary",
            },
        )

    if kind == "tenure_compare":
        rows = []
        for tenure in COMPARE_TENURES:
            item = emi_amount(amount, rate, tenure)
            rows.append({"months": tenure, **item})
        return _store(db, actor, kind, product, body, {"comparisons": rows, "rate": rate, "amount": amount})

    if kind in {"lap_value", "used_car_value"}:
        if asset_value <= 0:
            raise ValueError("Property or vehicle value is required")
        max_loan = round(asset_value * policy.max_ltv / 100, 2)
        extra: dict[str, Any] = {"asset_value": asset_value, "max_ltv": policy.max_ltv, "max_loan": max_loan}
        if kind == "used_car_value":
            extra["vehicle_age"] = vehicle_age
            extra["max_vehicle_age"] = policy.max_vehicle_age
            extra["age_ok"] = not policy.max_vehicle_age or vehicle_age <= policy.max_vehicle_age
            if not extra["age_ok"]:
                extra["max_loan"] = 0.0
        return _store(db, actor, kind, product, body, extra)

    raise ValueError("Unknown calculator")


def recent_runs(db: Session, limit: int = 12) -> list[dict[str, Any]]:
    rows = db.query(RudraCalcRun).order_by(RudraCalcRun.created_at.desc()).limit(limit).all()
    return [
        {
            "id": str(row.id),
            "kind": row.kind,
            "product": row.product,
            "outputs": row.outputs,
            "created_at": row.created_at.isoformat() if row.created_at else None,
        }
        for row in rows
    ]
