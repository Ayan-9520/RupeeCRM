from __future__ import annotations

import re
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models import Lead, LeadPurchase, User
from app.plans import default_lead_price

KNOWN_FIELDS = {
    "applicant_name",
    "full_phone",
    "masked_phone",
    "email",
    "city",
    "state",
    "loan_amount",
    "monthly_income",
    "employment_type",
    "company_name",
    "loan_type",
    "product_category",
    "product_subtype",
    "product_type_id",
    "status",
    "score",
    "price",
    "source",
    "utm_source",
    "utm_medium",
    "utm_campaign",
    "is_marketplace",
    "sale_available",
    "workspace_id",
    "product_details",
}


def normalize_phone(phone: str | None) -> str:
    raw = (phone or "").strip()
    digits = re.sub(r"\D", "", raw)
    if digits.startswith("91") and len(digits) == 12:
        return f"+{digits}"
    if len(digits) == 10:
        return f"+91{digits}"
    if raw.startswith("+"):
        return raw
    return f"+{digits}" if digits else raw


def mask_phone(phone: str) -> str:
    digits = re.sub(r"\D", "", phone)
    if len(digits) >= 10:
        local = digits[-10:]
        return f"{local[:2]}XXXXXX{local[-2:]}"
    if len(phone) >= 4:
        return f"{phone[:2]}****{phone[-2:]}"
    return "****"


def _as_float(value: Any, default: float = 0.0) -> float:
    try:
        if value is None or value == "":
            return default
        return float(value)
    except (TypeError, ValueError):
        return default


PUBLIC_INTAKE_SOURCES = {"website", "campaign", "partner_referral"}
_SCORE_RANK = {"cold": 0, "warm": 1, "hot": 2}


def phone_tail(phone: str | None) -> str:
    digits = re.sub(r"\D", "", phone or "")
    return digits[-10:] if len(digits) >= 10 else digits


def enquiry_product_key(
    product_subtype: Any = None,
    loan_type: Any = None,
    product_category: Any = None,
) -> str:
    raw = product_subtype or loan_type or product_category or "general"
    return str(raw).strip().lower().replace(" ", "_") or "general"


def lead_product_key(lead: Lead) -> str:
    return enquiry_product_key(lead.product_subtype, lead.loan_type, lead.product_category)


def payload_product_key(payload: dict[str, Any]) -> str:
    return enquiry_product_key(
        payload.get("product_subtype"),
        payload.get("loan_type"),
        payload.get("product_category"),
    )


def _is_public_intake(lead: Lead) -> bool:
    return (lead.source or "website") in PUBLIC_INTAKE_SOURCES


def find_same_public_enquiry(db: Session, phone: str, product_key: str) -> Lead | None:
    """One mobile + one product is one website enquiry. Keep the first file."""
    tail = phone_tail(phone)
    if len(tail) < 10 or not product_key:
        return None
    rows = (
        db.query(Lead)
        .filter(Lead.full_phone.ilike(f"%{tail}"))
        .order_by(Lead.created_at.asc())
        .all()
    )
    for lead in rows:
        if phone_tail(lead.full_phone) != tail:
            continue
        if not _is_public_intake(lead):
            continue
        if lead_product_key(lead) == product_key:
            return lead
    return None


def collapse_same_enquiry(leads: list[Lead]) -> list[Lead]:
    """Show one row per mobile + product. Extra copies stay in the database."""
    groups: dict[tuple[str, str], list[Lead]] = {}
    order: list[tuple[str, str]] = []
    passthrough: list[Lead] = []
    for lead in leads:
        tail = phone_tail(lead.full_phone)
        if len(tail) < 10:
            passthrough.append(lead)
            continue
        key = (tail, lead_product_key(lead))
        if key not in groups:
            groups[key] = []
            order.append(key)
        groups[key].append(lead)

    collapsed: list[Lead] = []
    for key in order:
        members = groups[key]
        canonical = min(members, key=lambda row: row.created_at or datetime.min.replace(tzinfo=timezone.utc))
        latest = max(members, key=lambda row: row.created_at or datetime.min.replace(tzinfo=timezone.utc))
        details = dict(canonical.product_details or {})
        stored_repeats = int(details.get("repeat_count") or 0)
        details["submission_count"] = max(len(members) + stored_repeats, 1)
        if latest.created_at and canonical.created_at and latest.id != canonical.id:
            details["last_submission_at"] = latest.created_at.isoformat()
        canonical.product_details = details
        collapsed.append(canonical)
    collapsed.extend(passthrough)
    collapsed.sort(key=lambda row: row.created_at or datetime.min.replace(tzinfo=timezone.utc), reverse=True)
    return collapsed


def _hotter_score(current: str | None, incoming: str | None) -> str:
    left = (current or "cold").strip().lower()
    right = (incoming or "").strip().lower()
    if _SCORE_RANK.get(right, -1) > _SCORE_RANK.get(left, -1):
        return right
    return left or "cold"


def _refresh_existing_enquiry(db: Session, lead: Lead, payload: dict[str, Any], details: dict[str, Any]) -> Lead:
    name = (payload.get("applicant_name") or "").strip()
    if name and name != "Website Lead":
        lead.applicant_name = name
    email = (payload.get("email") or "").strip()
    if email:
        lead.email = email
    city = (payload.get("city") or "").strip()
    if city and city.lower() != "unknown":
        lead.city = city
    if payload.get("state"):
        lead.state = payload.get("state")
    amount = _as_float(payload.get("loan_amount"))
    if amount > 0:
        lead.loan_amount = amount
    if payload.get("monthly_income") not in (None, ""):
        lead.monthly_income = _as_float(payload.get("monthly_income"))
    if payload.get("employment_type"):
        lead.employment_type = payload.get("employment_type")
    if payload.get("company_name"):
        lead.company_name = payload.get("company_name")
    lead.score = _hotter_score(lead.score, payload.get("score"))

    merged = dict(lead.product_details or {})
    merged.update(details)
    repeats = list(merged.get("repeat_submissions") or [])
    repeats.append(
        {
            "at": datetime.now(timezone.utc).isoformat(),
            "website_lead_id": str(details.get("lead_id") or payload.get("website_lead_id") or "") or None,
            "loan_amount": amount or None,
            "city": city or None,
        }
    )
    merged["repeat_submissions"] = repeats[-20:]
    merged["repeat_count"] = int(merged.get("repeat_count") or 0) + 1
    merged["last_repeat_at"] = repeats[-1]["at"]
    lead.product_details = merged
    lead.raw_payload = payload
    lead.updated_at = datetime.now(timezone.utc)
    db.add(lead)
    db.commit()
    db.refresh(lead)
    if lead.status != "sold":
        assign_referral(db, lead, details.get("ref_code"))
        db.refresh(lead)
    lead.intake_duplicate = True  # type: ignore[attr-defined]
    return lead


def create_lead_from_website_payload(db: Session, payload: dict[str, Any]) -> Lead:
    phone = normalize_phone(payload.get("full_phone") or payload.get("phone") or "")
    details = payload.get("product_details") or {}
    if isinstance(details, str):
        try:
            import json

            details = json.loads(details) if details.strip() else {}
        except Exception:
            details = {"raw": details}
    if not isinstance(details, dict):
        details = {}

    # Fold extra PHP fields into product_details so nothing is lost
    for key, value in payload.items():
        if key not in KNOWN_FIELDS and value is not None:
            details[key] = value
        if key in {"documents", "banks", "primary_bank", "interest_rate", "emi"} and value is not None:
            details[key] = value

    website_lead_id = None
    if isinstance(details.get("lead_id"), (str, int)):
        website_lead_id = str(details["lead_id"])

    source = str(payload.get("source") or "website").strip().lower() or "website"
    if source in {"website", "campaign"}:
        existing = find_same_public_enquiry(db, phone, payload_product_key(payload))
        if existing:
            return _refresh_existing_enquiry(db, existing, payload, details)

    name = (payload.get("applicant_name") or "").strip() or "Website Lead"
    city = (payload.get("city") or "").strip() or "Unknown"

    lead = Lead(
        applicant_name=name,
        full_phone=phone or "unknown",
        masked_phone=payload.get("masked_phone") or mask_phone(phone),
        email=(payload.get("email") or None) or None,
        city=city,
        state=payload.get("state"),
        loan_amount=_as_float(payload.get("loan_amount")),
        monthly_income=(
            _as_float(payload.get("monthly_income"))
            if payload.get("monthly_income") not in (None, "")
            else None
        ),
        employment_type=payload.get("employment_type") or None,
        company_name=payload.get("company_name") or None,
        loan_type=payload.get("loan_type") or "personal",
        product_category=payload.get("product_category") or "loan",
        product_subtype=payload.get("product_subtype"),
        product_type_id=str(payload["product_type_id"]) if payload.get("product_type_id") else None,
        status=payload.get("status") or "available",
        score=payload.get("score") or "cold",
        price=(
            _as_float(payload.get("price"))
            if payload.get("price") not in (None, "", 0, 0.0)
            else default_lead_price(payload.get("product_category") or "loan")
        ),
        source=source,
        utm_source=payload.get("utm_source"),
        utm_medium=payload.get("utm_medium"),
        utm_campaign=payload.get("utm_campaign"),
        is_marketplace=bool(payload.get("is_marketplace", True)),
        sale_available=bool(payload.get("sale_available", True)),
        workspace_id=str(payload["workspace_id"]) if payload.get("workspace_id") else None,
        product_details=details,
        website_lead_id=website_lead_id,
        raw_payload=payload,
        phone_verified=False,
        fraud_risk="low",
    )
    db.add(lead)
    db.commit()
    db.refresh(lead)
    assign_referral(db, lead, details.get("ref_code"))
    lead.intake_duplicate = False  # type: ignore[attr-defined]
    return lead


def assign_referral(db: Session, lead: Lead, ref_code: Any) -> LeadPurchase | None:
    """A customer who applies through a partner's link belongs to that partner.

    The lead skips the marketplace and lands in the partner's My Leads free of charge,
    so the normal disbursed-case commission applies to it.
    """
    code = str(ref_code or "").strip()
    if not code:
        return None
    partner = (
        db.query(User)
        .filter(func.upper(User.dsa_id) == code.upper(), User.is_active.is_(True), User.role != "customer")
        .first()
    )
    if not partner:
        return None
    if db.query(LeadPurchase).filter(LeadPurchase.lead_id == lead.id).first():
        return None

    now = datetime.now(timezone.utc).isoformat()
    purchase = LeadPurchase(
        lead_id=lead.id,
        buyer_user_id=partner.id,
        price_paid=0,
        pipeline_stage="new",
        notes=[{"at": now, "text": "Customer applied through your referral link", "by": "system", "kind": "referral"}],
    )
    lead.status = "sold"
    lead.is_marketplace = False
    lead.sale_available = False
    lead.source = "partner_referral"
    lead.product_details = {**(lead.product_details or {}), "referred_by_user_id": str(partner.id)}
    db.add(purchase)
    db.commit()
    db.refresh(purchase)
    return purchase
