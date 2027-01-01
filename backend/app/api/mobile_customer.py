"""Customer mobile APIs. No public ingestion key is used."""

from __future__ import annotations

from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.customer_documents import CATALOG_BY_SLUG, _ensure_slots, _event, _out, _profile
from app.api.deps import get_current_user
from app.core.rate_limit import check_rate_limit
from app.core.security import hash_password
from app.db.session import get_db
from app.models import AccountDeletionRequest, CustomerConsent, CustomerDocument, Lead, LeadPurchase, User
from sqlalchemy import or_

from app.services.content_sync import published_products
from app.services.customers import applications_for, recommended_for, save_eligibility_application
from app.services.document_files import delete_key, safe_filename, save_bytes, sniff_mime
from app.services.leads import mask_phone, normalize_phone

router = APIRouter(prefix="/api/customer", tags=["mobile-customer"])

PRODUCTS = [
    {
        "id": "lap",
        "name": "Loan Against Property",
        "benefits": ["Higher ticket size against eligible property", "Longer tenure options depending on lender policy"],
        "risks": ["Property can be at risk if repayments fail", "Approval, rate, and LTV stay with the lender"],
    },
    {
        "id": "used-car",
        "name": "Used Car Loan",
        "benefits": ["Finance against an eligible used vehicle", "Tenure depends on vehicle age and lender rules"],
        "risks": ["Vehicle age and RC status can reduce eligibility", "Approval is never guaranteed"],
    },
]


class RegisterIn(BaseModel):
    full_name: str = Field(min_length=2, max_length=120)
    email: str
    phone: str
    password: str = Field(min_length=8, max_length=128)
    accept_privacy: bool = False


class ApplyIn(BaseModel):
    product: str
    city: str = ""
    monthly_income: float = 0
    employment: str = ""
    requested_amount: float = 0
    existing_emi: float = 0
    accept_consent: bool = False


class ConsentIn(BaseModel):
    privacy: bool = False
    marketing: bool = False
    credit_check: bool = False


class DeleteIn(BaseModel):
    reason: str = ""


class CallbackIn(BaseModel):
    note: str = ""


def require_customer(user: User = Depends(get_current_user)) -> User:
    if user.role != "customer":
        raise HTTPException(status_code=403, detail="Customer login required")
    return user


def _emi(amount: float, rate: float, months: int) -> float:
    if amount <= 0 or months <= 0:
        return 0
    monthly = rate / 12 / 100
    if monthly == 0:
        return round(amount / months, 2)
    factor = (1 + monthly) ** months
    return round(amount * monthly * factor / (factor - 1), 2)


@router.get("/products")
def customer_products(db: Session = Depends(get_db), user: User = Depends(require_customer)) -> dict:
    return {"items": published_products(db), "approval_guaranteed": False}


@router.post("/emi")
def customer_emi(
    amount: float = 0,
    annual_rate: float = 10.5,
    tenure_months: int = 60,
    user: User = Depends(require_customer),
) -> dict:
    return {
        "emi": _emi(amount, annual_rate, tenure_months),
        "note": "This is an illustration only. The lender decides the final rate and EMI.",
        "approval_guaranteed": False,
    }


@router.post("/eligibility")
def customer_eligibility(
    monthly_income: float = 0,
    existing_emi: float = 0,
    requested_amount: float = 0,
    user: User = Depends(require_customer),
) -> dict:
    surplus = max(0.0, monthly_income * 0.5 - existing_emi)
    eligible = round(min(requested_amount or surplus * 60, surplus * 60), 2)
    return {
        "preliminary_eligible_amount": eligible,
        "note": "Preliminary only. This is not a credit bureau result and not a loan approval.",
        "approval_guaranteed": False,
        "bureau_checked": False,
    }


@router.post("/register")
def customer_register(body: RegisterIn, request: Request, db: Session = Depends(get_db)) -> dict:
    check_rate_limit(request, limit=8, window_sec=300, scope="customer_register")
    if not body.accept_privacy:
        raise HTTPException(status_code=400, detail="Privacy consent is required")
    email = body.email.strip().lower()
    if "@" not in email:
        raise HTTPException(status_code=400, detail="Valid email is required")
    if db.query(User).filter(User.email == email).first():
        raise HTTPException(status_code=409, detail="An account already exists for this email")
    phone = normalize_phone(body.phone)
    user = User(
        email=email,
        full_name=body.full_name.strip(),
        password_hash=hash_password(body.password),
        role="customer",
        phone=phone,
        is_active=True,
    )
    db.add(user)
    db.flush()
    db.add(CustomerConsent(user_id=user.id, privacy=True, marketing=False, credit_check=False))
    db.commit()
    return {"id": str(user.id), "email": user.email, "role": "customer"}


@router.post("/applications")
def customer_apply(body: ApplyIn, db: Session = Depends(get_db), user: User = Depends(require_customer)) -> dict:
    if not body.accept_consent:
        raise HTTPException(status_code=400, detail="Consent is required")
    product = body.product.strip()
    if product not in {"Loan Against Property", "Used Car Loan", "LAP", "Used Car"}:
        raise HTTPException(status_code=400, detail="This app currently accepts Loan Against Property and Used Car Loan")
    lead, _, _ = save_eligibility_application(
        db,
        {
            "full_name": user.full_name,
            "mobile": user.phone or "",
            "email": user.email,
            "city": body.city,
            "product": "Loan Against Property" if "against" in product.lower() or product == "LAP" else "Used Car Loan",
            "employment": body.employment,
            "monthly_income": body.monthly_income,
            "existing_emi": body.existing_emi,
            "requested_amount": body.requested_amount,
            "eligible_amount": 0,
            "accept_consent": True,
        },
    )
    return {"id": str(lead.id), "status": "submitted", "approval_guaranteed": False}


def _own_applications(db: Session, user: User) -> list[dict]:
    phone = "".join(ch for ch in (user.phone or "") if ch.isdigit())[-10:]
    filters = [Lead.email.ilike(user.email)]
    if phone:
        filters.append(Lead.full_phone.ilike(f"%{phone}"))
    rows = db.query(Lead).filter(or_(*filters)).order_by(Lead.created_at.desc()).limit(50).all()
    items = []
    seen = set()
    for lead in rows:
        if lead.id in seen:
            continue
        seen.add(lead.id)
        details = lead.product_details or {}
        items.append(
            {
                "id": str(lead.id),
                "reference": lead.website_lead_id or str(lead.id)[:8],
                "product": lead.product_subtype or lead.loan_type or "Loan",
                "city": lead.city,
                "amount": float(details.get("eligible_amount") or lead.loan_amount or 0),
                "status": str(details.get("application_status") or lead.status or "submitted"),
                "created_at": lead.created_at.isoformat() if lead.created_at else None,
                "recommended": recommended_for(lead.product_subtype),
            }
        )
    if not items:
        return applications_for(db, user)
    return items


@router.get("/applications")
def customer_applications(db: Session = Depends(get_db), user: User = Depends(require_customer)) -> dict:
    return {"items": _own_applications(db, user), "approval_guaranteed": False}


@router.get("/applications/{lead_id}")
def customer_application(lead_id: UUID, db: Session = Depends(get_db), user: User = Depends(require_customer)) -> dict:
    items = [row for row in _own_applications(db, user) if row["id"] == str(lead_id)]
    if not items:
        raise HTTPException(status_code=404, detail="Application not found")
    lead = db.query(Lead).filter(Lead.id == lead_id).first()
    purchase = db.query(LeadPurchase).filter(LeadPurchase.lead_id == lead_id).first()
    docs = []
    if purchase:
        docs = [
            {"doc_slug": row.doc_slug, "doc_label": row.doc_label, "status": row.status}
            for row in db.query(CustomerDocument).filter(CustomerDocument.lead_purchase_id == purchase.id).all()
        ]
    advisor = None
    if purchase:
        partner = db.query(User).filter(User.id == purchase.buyer_user_id).first()
        if partner and partner.rm1_user_id:
            rm = db.query(User).filter(User.id == partner.rm1_user_id).first()
            if rm:
                advisor = {"name": rm.full_name, "email": rm.email}
    payload = items[0]
    payload["documents"] = docs
    payload["relationship_manager"] = advisor
    payload["phone_masked"] = mask_phone(lead.full_phone) if lead else ""
    return payload


@router.get("/consent")
def get_consent(db: Session = Depends(get_db), user: User = Depends(require_customer)) -> dict:
    row = db.query(CustomerConsent).filter(CustomerConsent.user_id == user.id).first()
    if not row:
        row = CustomerConsent(user_id=user.id, privacy=True)
        db.add(row)
        db.commit()
    return {"privacy": row.privacy, "marketing": row.marketing, "credit_check": row.credit_check, "bureau_enabled": False}


@router.put("/consent")
def save_consent(body: ConsentIn, db: Session = Depends(get_db), user: User = Depends(require_customer)) -> dict:
    row = db.query(CustomerConsent).filter(CustomerConsent.user_id == user.id).first()
    if not row:
        row = CustomerConsent(user_id=user.id)
        db.add(row)
    row.privacy = body.privacy
    row.marketing = body.marketing
    row.credit_check = False
    db.commit()
    return get_consent(db, user)


@router.post("/deletion-request")
def request_deletion(body: DeleteIn, db: Session = Depends(get_db), user: User = Depends(require_customer)) -> dict:
    row = AccountDeletionRequest(id=uuid4(), user_id=user.id, reason=body.reason[:400], status="pending")
    db.add(row)
    db.commit()
    return {"id": str(row.id), "status": "pending", "note": "Deletion is reviewed by the CRM desk. The account stays active until that review."}


def _own_lead(db: Session, user: User, lead_id: UUID) -> Lead:
    items = [row for row in _own_applications(db, user) if row["id"] == str(lead_id)]
    if not items:
        raise HTTPException(status_code=404, detail="Application not found")
    lead = db.query(Lead).filter(Lead.id == lead_id).first()
    if not lead:
        raise HTTPException(status_code=404, detail="Application not found")
    return lead


def _own_purchase(db: Session, user: User, lead_id: UUID) -> LeadPurchase:
    lead = _own_lead(db, user, lead_id)
    purchase = db.query(LeadPurchase).filter(LeadPurchase.lead_id == lead.id).first()
    if not purchase:
        raise HTTPException(status_code=400, detail="A processing file is not open for this application yet")
    return purchase


@router.get("/applications/{lead_id}/documents")
def customer_documents(lead_id: UUID, db: Session = Depends(get_db), user: User = Depends(require_customer)) -> dict:
    purchase = _own_purchase(db, user, lead_id)
    profile = _profile(db, purchase.id)
    rows = _ensure_slots(db, profile, user)
    pending = [row for row in rows if row.status in {"pending", "rejected", "requested"}]
    return {"documents": [_out(row) for row in rows], "pending": len(pending)}


@router.post("/applications/{lead_id}/documents/{slug}/file")
async def customer_upload_document(
    lead_id: UUID,
    slug: str,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    user: User = Depends(require_customer),
) -> dict:
    if slug not in CATALOG_BY_SLUG:
        raise HTTPException(status_code=400, detail="Unknown document")
    purchase = _own_purchase(db, user, lead_id)
    profile = _profile(db, purchase.id)
    _ensure_slots(db, profile, user)
    row = (
        db.query(CustomerDocument)
        .filter(CustomerDocument.lead_purchase_id == purchase.id, CustomerDocument.doc_slug == slug)
        .first()
    )
    if not row:
        raise HTTPException(status_code=404, detail="Document not found")
    payload = await file.read()
    mime = sniff_mime(payload, file.content_type or "")
    previous = row.storage_key
    key = save_bytes(str(purchase.id), str(row.id), payload, mime)
    row.file_name = safe_filename(file.filename or "document")
    row.storage_key = key
    row.file_size = len(payload)
    row.mime_type = mime
    row.status = "uploaded"
    row.uploaded_by = user.id
    _event(db, row, user, "uploaded")
    db.commit()
    db.refresh(row)
    if previous and previous != key:
        delete_key(previous)
    return _out(row)


@router.post("/callback")
def request_callback(body: CallbackIn, db: Session = Depends(get_db), user: User = Depends(require_customer)) -> dict:
    from app.models import SupportTicket

    ticket = SupportTicket(user_id=user.id, subject="Callback request", body=body.note or "Please call me back.")
    db.add(ticket)
    db.commit()
    return {"id": str(ticket.id), "status": "open"}
