"""Mobile-safe partner desk. Figures come from CRM rows owned by the logged-in partner."""

from __future__ import annotations

from datetime import datetime, timezone
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.api.purchases import _purchase_out
from app.core.rate_limit import check_rate_limit
from app.db.session import get_db
from app.models import (
    CustomerBankLogin,
    CustomerDocument,
    Lead,
    LeadPurchase,
    LoanCase,
    PartnerApplication,
    User,
    UserNotification,
)
from app.services.leads import mask_phone, normalize_phone
from app.services.loan_cases import _visible, serialize, sync_case_for_purchase
from app.services.partners import upsert_partner_from_website
from app.services.payouts_bridge import partner_money

router = APIRouter(prefix="/api/partner", tags=["partner-desk"])
PARTNER_ROLES = {"dsa", "affiliate"}
ACTIVE_STAGES = {"new", "contacted", "docs_collected", "bank_submitted", "sanctioned"}
QUALIFIED_STAGES = {"contacted", "docs_collected", "bank_submitted", "sanctioned", "disbursed"}


class PartnerLeadIn(BaseModel):
    applicant_name: str = Field(min_length=2, max_length=200)
    full_phone: str = Field(min_length=10, max_length=20)
    email: str | None = None
    city: str = ""
    loan_amount: float = 0
    monthly_income: float | None = None
    employment_type: str | None = None
    product_subtype: str | None = None
    loan_type: str = "personal"
    requirement: str | None = None


class PartnerApplyIn(BaseModel):
    full_name: str = Field(min_length=2, max_length=200)
    phone: str = Field(min_length=10, max_length=20)
    email: str = Field(min_length=5, max_length=255)
    city: str = Field(min_length=2, max_length=120)
    state: str | None = None
    dsa_type: str | None = None


def require_partner(user: User = Depends(get_current_user)) -> User:
    if user.role not in PARTNER_ROLES:
        raise HTTPException(status_code=403, detail="Partner desk is not on this login")
    return user


def _day(value: datetime | None) -> str:
    if not value:
        return ""
    stamp = value if value.tzinfo else value.replace(tzinfo=timezone.utc)
    return stamp.date().isoformat()


def _in_range(value: datetime | None, date_from: str, date_to: str) -> bool:
    day = _day(value)
    if not day:
        return not date_from and not date_to
    if date_from and day < date_from:
        return False
    if date_to and day > date_to:
        return False
    return True


PERIOD_MONTHS = {"month": 1, "quarter": 3, "year": 12}


@router.get("/dashboard")
def partner_dashboard(
    date_from: str = Query(default=""),
    date_to: str = Query(default=""),
    product: str = Query(default=""),
    period: str = Query(default="month"),
    db: Session = Depends(get_db),
    user: User = Depends(require_partner),
) -> dict:
    purchases = db.query(LeadPurchase).filter(LeadPurchase.buyer_user_id == user.id).all()
    leads = {row.id: row for row in db.query(Lead).filter(Lead.id.in_([p.lead_id for p in purchases] or [uuid4()])).all()}
    available_products = sorted(
        {
            (leads.get(purchase.lead_id).product_subtype or leads.get(purchase.lead_id).loan_type or "Loan")
            for purchase in purchases
            if leads.get(purchase.lead_id)
        }
    )
    scoped = []
    for purchase in purchases:
        lead = leads.get(purchase.lead_id)
        if product and lead and (lead.product_subtype or lead.loan_type or "") != product:
            continue
        if not _in_range(purchase.created_at, date_from, date_to):
            continue
        scoped.append(purchase)

    purchase_ids = [row.id for row in scoped]
    pending_docs = 0
    if purchase_ids:
        pending_docs = (
            db.query(CustomerDocument)
            .filter(
                CustomerDocument.lead_purchase_id.in_(purchase_ids),
                CustomerDocument.status.in_(("pending", "rejected", "query")),
            )
            .count()
        )
    logins = 0
    if purchase_ids:
        logins = db.query(CustomerBankLogin).filter(CustomerBankLogin.lead_purchase_id.in_(purchase_ids)).count()

    cases = [row for row in _visible(db, user).all() if _in_range(row.created_at, date_from, date_to)]
    if product:
        cases = [row for row in cases if (row.loan_type or "") == product]
    sanctioned = sum(float(row.sanctioned_amount or 0) for row in cases if row.stage in {"sanctioned", "disbursed", "disbursed_confirmed", "collected"})
    disbursed = sum(float(row.loan_amount or 0) for row in cases if row.stage in {"disbursed", "disbursed_confirmed", "collected"})
    money = partner_money(db, user)
    monthly_target = float(user.monthly_target_inr or 0)
    period_key = period if period in PERIOD_MONTHS else "month"
    period_target = monthly_target * PERIOD_MONTHS[period_key]
    target_assigned = period_target > 0
    achieved = round((disbursed / period_target) * 100, 1) if target_assigned else None
    products: dict[str, dict] = {}
    for purchase in scoped:
        lead = leads.get(purchase.lead_id)
        key = (lead.product_subtype or lead.loan_type or "Loan") if lead else "Loan"
        bucket = products.setdefault(key, {"product": key, "leads": 0, "converted": 0, "deal_value": 0.0})
        bucket["leads"] += 1
        if purchase.converted or purchase.pipeline_stage == "disbursed":
            bucket["converted"] += 1
            bucket["deal_value"] += float(purchase.deal_value or 0)

    notes = (
        db.query(UserNotification)
        .filter(UserNotification.user_id == user.id)
        .order_by(UserNotification.created_at.desc())
        .limit(8)
        .all()
    )
    activity = []
    for purchase in sorted(scoped, key=lambda row: row.updated_at or row.created_at, reverse=True)[:8]:
        lead = leads.get(purchase.lead_id)
        activity.append(
            {
                "at": (purchase.updated_at or purchase.created_at).isoformat() if (purchase.updated_at or purchase.created_at) else "",
                "title": lead.applicant_name if lead else "Lead",
                "detail": purchase.pipeline_stage,
            }
        )
    rm = db.query(User).filter(User.id == user.rm1_user_id).first() if user.rm1_user_id else None
    return {
        "total_leads": len(scoped),
        "active_leads": sum(1 for row in scoped if row.pipeline_stage in ACTIVE_STAGES),
        "qualified_leads": sum(1 for row in scoped if row.pipeline_stage in QUALIFIED_STAGES),
        "active_cases": max(
            sum(1 for row in cases if row.stage not in {"collected", "cancelled"} and row.flag != "cancelled"),
            sum(1 for row in scoped if row.pipeline_stage not in {"rejected", "disbursed"}),
        ),
        "pending_documents": pending_docs,
        "loan_logins": logins,
        "sanctioned_business": round(sanctioned, 2),
        "disbursed_business": round(disbursed, 2),
        "total_commission": money["earned"],
        "pending_payout": money["pending"],
        "received_payout": money["paid"],
        "monthly_target": monthly_target,
        "period": period_key,
        "period_target": period_target,
        "target_assigned": target_assigned,
        "target_achievement": achieved,
        "product_performance": list(products.values()),
        "recent_activity": activity,
        "notifications": [
            {"id": str(note.id), "title": note.title, "body": note.body, "created_at": note.created_at.isoformat() if note.created_at else ""}
            for note in notes
        ],
        "relationship_manager": {"name": rm.full_name, "email": rm.email} if rm else None,
        "date_from": date_from,
        "date_to": date_to,
        "product": product,
        "available_products": available_products,
    }


@router.post("/leads")
def submit_partner_lead(
    body: PartnerLeadIn,
    db: Session = Depends(get_db),
    user: User = Depends(require_partner),
) -> dict:
    phone = normalize_phone(body.full_phone)
    if len(phone) < 10:
        raise HTTPException(status_code=400, detail="Valid phone is required")
    lead = Lead(
        applicant_name=body.applicant_name.strip(),
        full_phone=phone,
        masked_phone=mask_phone(phone),
        email=(body.email or "").strip() or None,
        city=body.city or "",
        loan_amount=float(body.loan_amount or 0),
        monthly_income=body.monthly_income,
        employment_type=body.employment_type,
        loan_type=body.loan_type or "personal",
        product_subtype=body.product_subtype,
        status="sold",
        source="partner_submit",
        is_marketplace=False,
        sale_available=False,
        raw_payload={"requirement": body.requirement or "", "submitted_by": str(user.id)},
    )
    db.add(lead)
    db.flush()
    purchase = LeadPurchase(lead_id=lead.id, buyer_user_id=user.id, price_paid=0, pipeline_stage="new")
    db.add(purchase)
    db.flush()
    sync_case_for_purchase(db, purchase)
    db.commit()
    db.refresh(purchase)
    return _purchase_out(db, purchase).model_dump()


@router.get("/onboarding")
def partner_onboarding(db: Session = Depends(get_db), user: User = Depends(require_partner)) -> dict:
    application = None
    if user.email:
        application = (
            db.query(PartnerApplication)
            .filter(PartnerApplication.email.ilike(user.email))
            .order_by(PartnerApplication.created_at.desc())
            .first()
        )
    rm = db.query(User).filter(User.id == user.rm1_user_id).first() if user.rm1_user_id else None
    return {
        "approval_status": application.status if application else "active",
        "kyc_status": "verified" if user.kyc_verified else "pending",
        "agreement_status": "recorded" if user.agreement_percent is not None else "pending",
        "agreement_percent": user.agreement_percent,
        "dsa_id": user.dsa_id,
        "plan_status": user.plan_status,
        "relationship_manager": {"name": rm.full_name, "email": rm.email} if rm else None,
        "verification_note": "PAN, Aadhaar and bureau checks stay with the authorized CRM desk.",
    }


@router.post("/apply")
def partner_apply(body: PartnerApplyIn, request: Request, db: Session = Depends(get_db)) -> dict:
    check_rate_limit(request, limit=8, window_sec=300, scope="partner_apply_mobile")
    try:
        row = upsert_partner_from_website(
            db,
            {
                "website_lead_id": f"DSA-MOB-{uuid4().hex[:10].upper()}",
                "full_name": body.full_name,
                "phone": body.phone,
                "email": body.email,
                "city": body.city,
                "state": body.state,
                "dsa_type": body.dsa_type or "dsa",
            },
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    return {"id": str(row.id), "status": row.status, "message": "Application received for CRM review."}


def _purchase_case(db: Session, purchase: LeadPurchase) -> dict:
    lead = db.query(Lead).filter(Lead.id == purchase.lead_id).first()
    existing = db.query(LoanCase).filter(LoanCase.lead_purchase_id == purchase.id).first()
    if existing:
        return serialize(existing)
    stage = purchase.pipeline_stage or "new"
    return {
        "id": str(purchase.id),
        "lead_purchase_id": str(purchase.id),
        "deal_no": "",
        "client_name": lead.applicant_name if lead else "Application",
        "loan_type": (lead.product_subtype or lead.loan_type) if lead else "",
        "stage": stage,
        "stage_label": stage.replace("_", " ").title(),
        "bank_name": "",
        "lender_status": stage,
        "sanctioned_amount": 0,
        "loan_amount": float(lead.loan_amount or 0) if lead else 0,
        "payout_status": "pending",
        "missing_papers": [],
        "source": "my_leads",
    }


@router.get("/cases")
def partner_cases(db: Session = Depends(get_db), user: User = Depends(require_partner)) -> dict:
    purchases = (
        db.query(LeadPurchase)
        .filter(LeadPurchase.buyer_user_id == user.id)
        .order_by(LeadPurchase.created_at.desc())
        .all()
    )
    items = [_purchase_case(db, purchase) for purchase in purchases if purchase.pipeline_stage != "rejected"]
    return {"items": items, "total": len(items)}


@router.get("/cases/{case_id}")
def partner_case(case_id: UUID, db: Session = Depends(get_db), user: User = Depends(require_partner)) -> dict:
    row = _visible(db, user).filter(LoanCase.id == case_id).first()
    if row:
        return serialize(row)
    purchase = (
        db.query(LeadPurchase)
        .filter(LeadPurchase.id == case_id, LeadPurchase.buyer_user_id == user.id)
        .first()
    )
    if not purchase:
        raise HTTPException(status_code=404, detail="Case not found")
    return _purchase_case(db, purchase)


@router.get("/cases/{case_id}/timeline")
def partner_case_timeline(case_id: UUID, db: Session = Depends(get_db), user: User = Depends(require_partner)) -> dict:
    row = _visible(db, user).filter(LoanCase.id == case_id).first()
    purchase = None
    if row and row.lead_purchase_id:
        purchase = db.query(LeadPurchase).filter(LeadPurchase.id == row.lead_purchase_id).first()
    if not purchase:
        purchase = (
            db.query(LeadPurchase)
            .filter(LeadPurchase.id == case_id, LeadPurchase.buyer_user_id == user.id)
            .first()
        )
    if not purchase:
        raise HTTPException(status_code=404, detail="Case not found")
    events = [
        {
            "action": "Application opened",
            "detail": purchase.pipeline_stage,
            "at": purchase.created_at.isoformat() if purchase.created_at else "",
        }
    ]
    for note in list(purchase.notes or []):
        if isinstance(note, dict):
            events.append({"action": "Update", "detail": str(note.get("text") or ""), "at": str(note.get("at") or "")})
    return {"events": events}
