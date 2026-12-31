"""RUDRA lead desk on top of existing CRM leads. Scoring uses enquiry fields only."""

from __future__ import annotations

import csv
import io
import re
import uuid
from datetime import datetime, timezone
from typing import Any

from openpyxl import load_workbook
from sqlalchemy.orm import Session

from app.models import Lead, LeadPurchase, RudraLeadEvent, RudraLeadOps, RudraLeadTask, User
from app.services.leads import mask_phone, normalize_phone
from app.services.rudra_orchestrator import audit, read_settings

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
CONSENT_TRUE = {"1", "true", "yes", "y", "consented"}


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _digits(phone: str | None) -> str:
    return re.sub(r"\D", "", phone or "")[-10:]


def require_writable(db: Session) -> None:
    if read_settings(db).paused:
        raise PermissionError("Emergency pause is on. Lead desk changes are stopped.")


def classify_product(lead: Lead) -> str:
    blob = " ".join(
        str(part or "")
        for part in (lead.loan_type, lead.product_subtype, lead.product_category, (lead.product_details or {}).get("product"))
    ).lower()
    if "lap" in blob or "against property" in blob:
        return "lap"
    if "used" in blob or lead.loan_type in {"auto", "car"} or "loan_auto" in blob:
        return "used_car"
    return lead.loan_type or "unclassified"


def score_lead(lead: Lead, consent: bool) -> dict[str, Any]:
    factors: list[dict[str, Any]] = []
    points = 0

    def add(name: str, value: int, ok: bool) -> None:
        nonlocal points
        factors.append({"factor": name, "points": value if ok else 0, "matched": ok})
        if ok:
            points += value

    add("contactable_phone", 20, len(_digits(lead.full_phone)) == 10)
    add("email_format", 10, bool(lead.email and EMAIL_RE.match(lead.email)))
    add("loan_amount_present", 15, float(lead.loan_amount or 0) > 0)
    add("income_present", 15, lead.monthly_income not in (None, 0, 0.0))
    add("employment_present", 10, bool(lead.employment_type))
    add("city_present", 10, bool(lead.city and lead.city.strip() and lead.city.strip().lower() != "unknown"))
    add("consent_recorded", 10, consent)
    add("product_in_scope", 10, classify_product(lead) in {"lap", "used_car"})
    label = "hot" if points >= 70 else "warm" if points >= 40 else "cold"
    return {"points": points, "label": label, "factors": factors, "basis": "enquiry_and_workflow_only"}


def event(db: Session, lead_id: uuid.UUID, action: str, actor: User | None, detail: dict | None = None) -> None:
    db.add(RudraLeadEvent(lead_id=lead_id, action=action, actor_user_id=actor.id if actor else None, detail=detail or {}))


def ops_for(db: Session, lead: Lead) -> RudraLeadOps:
    row = db.query(RudraLeadOps).filter(RudraLeadOps.lead_id == lead.id).first()
    if row:
        return row
    scored = score_lead(lead, False)
    row = RudraLeadOps(
        lead_id=lead.id,
        score_points=scored["points"],
        score_label=scored["label"],
        score_factors=scored["factors"],
        product_class=classify_product(lead),
    )
    db.add(row)
    db.flush()
    return row


def refresh_score(db: Session, lead: Lead, ops: RudraLeadOps) -> None:
    scored = score_lead(lead, ops.consent)
    ops.score_points = scored["points"]
    ops.score_label = scored["label"]
    ops.score_factors = scored["factors"]
    ops.product_class = classify_product(lead)
    if str(lead.source or "").startswith("rudra"):
        lead.score = scored["label"]


def lead_out(db: Session, lead: Lead) -> dict[str, Any]:
    ops = ops_for(db, lead)
    refresh_score(db, lead, ops)
    purchase = db.query(LeadPurchase).filter(LeadPurchase.lead_id == lead.id).order_by(LeadPurchase.created_at.desc()).first()
    age_days = 0
    if lead.created_at:
        stamp = lead.created_at if lead.created_at.tzinfo else lead.created_at.replace(tzinfo=timezone.utc)
        age_days = max(0, (utcnow() - stamp).days)
    missed = bool(ops.followup_at and ops.followup_at < utcnow() and not ops.opt_out)
    return {
        "id": str(lead.id),
        "applicant_name": lead.applicant_name,
        "masked_phone": lead.masked_phone or mask_phone(lead.full_phone),
        "email": lead.email,
        "city": lead.city,
        "state": lead.state,
        "loan_amount": float(lead.loan_amount or 0),
        "product": ops.product_class,
        "source": lead.source,
        "channel": lead.business_channel,
        "status": lead.status,
        "score": ops.score_label,
        "score_points": ops.score_points,
        "score_factors": ops.score_factors,
        "owner_user_id": str(ops.owner_user_id) if ops.owner_user_id else None,
        "assigned_user_id": str(ops.assigned_user_id) if ops.assigned_user_id else None,
        "consent": ops.consent,
        "opt_out": ops.opt_out,
        "followup_at": ops.followup_at.isoformat() if ops.followup_at else None,
        "age_days": age_days,
        "missed_followup": missed,
        "converted": bool(purchase.converted) if purchase else False,
        "marketplace": bool(lead.is_marketplace),
        "created_at": lead.created_at.isoformat() if lead.created_at else None,
    }


def list_desk(db: Session, q: str | None = None) -> dict[str, Any]:
    query = db.query(Lead).order_by(Lead.created_at.desc())
    if q:
        like = f"%{q.strip()}%"
        query = query.filter(Lead.applicant_name.ilike(like) | Lead.city.ilike(like) | Lead.full_phone.ilike(like))
    rows = query.limit(80).all()
    items = [lead_out(db, lead) for lead in rows]
    db.commit()
    missed = [item for item in items if item["missed_followup"]]
    return {
        "leads": items,
        "alerts": [{"id": item["id"], "title": f"Missed follow-up: {item['applicant_name']}", "followup_at": item["followup_at"]} for item in missed],
        "scoring": "Points use phone, email, amount, income, employment, city, consent and product. Protected characteristics are not used.",
    }


def _validate_contact(phone: str, email: str | None) -> str:
    normalized = normalize_phone(phone)
    if len(_digits(normalized)) != 10:
        raise ValueError("A 10-digit mobile number is required")
    if email and not EMAIL_RE.match(email):
        raise ValueError("Email format is invalid")
    return normalized


def find_duplicate(db: Session, phone: str, product: str) -> Lead | None:
    tail = _digits(phone)
    for lead in db.query(Lead).order_by(Lead.created_at.desc()).limit(500).all():
        if _digits(lead.full_phone) == tail and classify_product(lead) == product:
            return lead
    return None


def create_manual(db: Session, actor: User, body: dict[str, Any]) -> dict[str, Any]:
    require_writable(db)
    if not body.get("consent"):
        raise ValueError("Consent is required before a lead is stored")
    phone = _validate_contact(str(body.get("full_phone") or ""), body.get("email"))
    product = str(body.get("product") or "lap")
    existing = find_duplicate(db, phone, product)
    if existing:
        ops = ops_for(db, existing)
        event(db, existing.id, "duplicate_blocked", actor, {"phone": mask_phone(phone)})
        db.commit()
        return {"duplicate": True, "lead": lead_out(db, existing)}
    loan_type, subtype = ("lap", "loan_lap") if product == "lap" else ("auto", "loan_auto")
    lead = Lead(
        applicant_name=str(body.get("applicant_name") or "Manual Lead").strip() or "Manual Lead",
        full_phone=phone,
        masked_phone=mask_phone(phone),
        email=(body.get("email") or None),
        city=str(body.get("city") or "Unknown"),
        state=body.get("state"),
        loan_amount=float(body.get("loan_amount") or 0),
        monthly_income=body.get("monthly_income"),
        employment_type=body.get("employment_type"),
        loan_type=loan_type,
        product_category="loan",
        product_subtype=subtype,
        source=str(body.get("source") or "rudra_manual"),
        is_marketplace=False,
        sale_available=False,
        status="available",
        product_details={"consent": True, "product": product},
    )
    db.add(lead)
    db.flush()
    ops = ops_for(db, lead)
    ops.consent = True
    ops.consent_source = "manual"
    ops.owner_user_id = actor.id
    refresh_score(db, lead, ops)
    event(db, lead.id, "created", actor, {"source": lead.source})
    audit(db, actor, "lead_created", "lead", str(lead.id), {"source": lead.source})
    db.commit()
    db.refresh(lead)
    return {"duplicate": False, "lead": lead_out(db, lead)}


def _rows_from_csv(raw: bytes) -> list[dict[str, Any]]:
    reader = csv.DictReader(io.StringIO(raw.decode("utf-8-sig")))
    return [{str(k or "").strip().lower(): v for k, v in row.items()} for row in reader]


def _rows_from_xlsx(raw: bytes) -> list[dict[str, Any]]:
    book = load_workbook(io.BytesIO(raw), read_only=True, data_only=True)
    sheet = book.active
    rows = list(sheet.iter_rows(values_only=True))
    if not rows:
        return []
    headers = [str(cell or "").strip().lower() for cell in rows[0]]
    return [{headers[i]: values[i] if i < len(values) else None for i in range(len(headers))} for values in rows[1:]]


def import_file(db: Session, actor: User, filename: str, raw: bytes) -> dict[str, Any]:
    require_writable(db)
    name = (filename or "").lower()
    rows = _rows_from_xlsx(raw) if name.endswith(".xlsx") else _rows_from_csv(raw)
    created = 0
    duplicates = 0
    rejected: list[dict[str, str]] = []
    for index, row in enumerate(rows, start=1):
        consent = str(row.get("consent") or "").strip().lower() in CONSENT_TRUE or row.get("consent") is True
        try:
            result = create_manual(
                db,
                actor,
                {
                    "applicant_name": row.get("applicant_name") or row.get("name"),
                    "full_phone": row.get("full_phone") or row.get("phone"),
                    "email": row.get("email"),
                    "city": row.get("city"),
                    "state": row.get("state"),
                    "loan_amount": row.get("loan_amount") or 0,
                    "product": row.get("product") or "lap",
                    "source": "rudra_csv",
                    "consent": consent,
                },
            )
            if result["duplicate"]:
                duplicates += 1
            else:
                created += 1
        except ValueError as exc:
            rejected.append({"row": str(index), "reason": str(exc)})
    return {"created": created, "duplicates": duplicates, "rejected": rejected}


def assign_lead(db: Session, actor: User, lead_id: uuid.UUID, user_id: uuid.UUID, reassign: bool = False) -> dict[str, Any]:
    require_writable(db)
    lead = db.query(Lead).filter(Lead.id == lead_id).first()
    user = db.query(User).filter(User.id == user_id, User.is_active.is_(True)).first()
    if not lead or not user:
        raise KeyError("Lead or user not found")
    ops = ops_for(db, lead)
    if ops.opt_out:
        raise ValueError("This lead opted out. Assignment is blocked.")
    previous = str(ops.assigned_user_id) if ops.assigned_user_id else None
    ops.assigned_user_id = user.id
    if not ops.owner_user_id:
        ops.owner_user_id = user.id
    event(db, lead.id, "reassigned" if reassign or previous else "assigned", actor, {"from": previous, "to": str(user.id)})
    db.commit()
    return lead_out(db, lead)


def set_followup(db: Session, actor: User, lead_id: uuid.UUID, when: str) -> dict[str, Any]:
    require_writable(db)
    lead = db.query(Lead).filter(Lead.id == lead_id).first()
    if not lead:
        raise KeyError("Lead not found")
    ops = ops_for(db, lead)
    ops.followup_at = datetime.fromisoformat(when.replace("Z", "+00:00"))
    event(db, lead.id, "followup_scheduled", actor, {"followup_at": ops.followup_at.isoformat()})
    db.commit()
    return lead_out(db, lead)


def set_consent(db: Session, actor: User, lead_id: uuid.UUID, consent: bool, opt_out: bool, reason: str = "") -> dict[str, Any]:
    require_writable(db)
    lead = db.query(Lead).filter(Lead.id == lead_id).first()
    if not lead:
        raise KeyError("Lead not found")
    ops = ops_for(db, lead)
    ops.consent = consent
    ops.consent_source = "admin"
    ops.opt_out = opt_out
    ops.opt_out_reason = reason[:200]
    refresh_score(db, lead, ops)
    event(db, lead.id, "opt_out" if opt_out else "consent_updated", actor, {"consent": consent, "opt_out": opt_out})
    db.commit()
    return lead_out(db, lead)


def add_task(db: Session, actor: User, lead_id: uuid.UUID, title: str, assigned_user_id: uuid.UUID | None) -> dict[str, Any]:
    require_writable(db)
    lead = db.query(Lead).filter(Lead.id == lead_id).first()
    if not lead:
        raise KeyError("Lead not found")
    row = RudraLeadTask(lead_id=lead.id, title=title[:200], assigned_user_id=assigned_user_id, created_by=actor.id)
    db.add(row)
    event(db, lead.id, "task_created", actor, {"title": row.title})
    db.commit()
    db.refresh(row)
    return {"id": str(row.id), "title": row.title, "status": row.status}


def history(db: Session, lead_id: uuid.UUID) -> dict[str, Any]:
    rows = db.query(RudraLeadEvent).filter(RudraLeadEvent.lead_id == lead_id).order_by(RudraLeadEvent.created_at.desc()).limit(40).all()
    tasks = db.query(RudraLeadTask).filter(RudraLeadTask.lead_id == lead_id).order_by(RudraLeadTask.created_at.desc()).all()
    return {
        "events": [{"id": str(row.id), "action": row.action, "detail": row.detail, "created_at": row.created_at.isoformat() if row.created_at else None} for row in rows],
        "tasks": [{"id": str(row.id), "title": row.title, "status": row.status} for row in tasks],
    }
