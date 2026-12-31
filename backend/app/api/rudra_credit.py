"""RUDRA eligibility calculators, document intelligence and lender matching."""

from __future__ import annotations

from datetime import date
from uuid import UUID

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from fastapi.responses import Response
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models import User
from app.services.rudra_documents import completeness, list_jobs, read_job_file, review_job, save_upload
from app.services.rudra_eligibility import calculate, ensure_policies, policy_out, recent_runs, save_policy as save_calc_policy
from app.services.rudra_lenders import analytics, list_policies, match_lenders, publish_policy, save_policy

router = APIRouter(tags=["rudra-credit"])
ADMIN_ROLES = {"admin", "ceo", "super_admin"}


def require_admin(user: User = Depends(get_current_user)) -> User:
    if user.role not in ADMIN_ROLES:
        raise HTTPException(status_code=403, detail="Admin only")
    return user


def _http(exc: Exception) -> HTTPException:
    if isinstance(exc, HTTPException):
        return exc
    if isinstance(exc, PermissionError):
        return HTTPException(status_code=409, detail=str(exc))
    if isinstance(exc, KeyError):
        return HTTPException(status_code=404, detail=str(exc))
    return HTTPException(status_code=400, detail=str(exc))


class CalcIn(BaseModel):
    kind: str = "emi"
    product: str = "lap"
    amount: float | None = None
    rate: float | None = None
    months: int | None = None
    emi: float | None = None
    monthly_income: float | None = None
    existing_emi: float | None = None
    asset_value: float | None = None
    vehicle_age: int | None = None


class CalcPolicyIn(BaseModel):
    max_foir: float | None = None
    max_ltv: float | None = None
    default_rate: float | None = None
    default_tenure: int | None = None
    min_income: float | None = None
    max_vehicle_age: int | None = None
    notes: str | None = None


class ReviewIn(BaseModel):
    status: str
    notes: str = ""


class LenderPolicyIn(BaseModel):
    lender_name: str
    lender_id: str | None = None
    product: str = "lap"
    min_amount: float = 0
    max_amount: float = 0
    rate_min: float = 0
    rate_max: float = 0
    tenure_min: int = 0
    tenure_max: int = 0
    max_ltv: float = 0
    max_foir: float = 0
    min_income: float = 0
    max_vehicle_age: int = 0
    property_types: list[str] = []
    documents: list[str] = []
    cities: list[str] = []
    payout_note: str = ""
    tat_days: int = 0
    source_ref: str = ""
    effective_from: str | None = None
    effective_to: str | None = None


class MatchIn(BaseModel):
    product: str = "lap"
    amount: float = 0
    monthly_income: float = 0
    existing_emi: float = 0
    rate: float | None = None
    months: int | None = None
    asset_value: float = 0
    city: str = ""
    vehicle_age: int = 0
    property_type: str = ""


@router.get("/api/rudra/calculators")
def get_calculators(_admin: User = Depends(require_admin), db: Session = Depends(get_db)) -> dict:
    return {
        "policies": [policy_out(row) for row in ensure_policies(db)],
        "runs": recent_runs(db),
        "kinds": ["emi", "loan_amount", "ltv", "foir", "eligibility", "tenure_compare", "lap_value", "used_car_value"],
        "disclaimer": "Preliminary estimate only. This is not lender approval.",
        "identity_checks": {
            "pan": {"enabled": False, "reason": "PAN provider is disconnected"},
            "aadhaar": {"enabled": False, "reason": "Aadhaar provider is disconnected"},
            "experian": {"enabled": False, "reason": "Experian provider is disconnected"},
        },
    }


@router.post("/api/rudra/calculators")
def post_calculator(body: CalcIn, admin: User = Depends(require_admin), db: Session = Depends(get_db)) -> dict:
    try:
        return calculate(db, admin, body.model_dump())
    except (ValueError, PermissionError) as exc:
        raise _http(exc) from exc


@router.patch("/api/rudra/calculators/policies/{product}")
def patch_calc_policy(product: str, body: CalcPolicyIn, admin: User = Depends(require_admin), db: Session = Depends(get_db)) -> dict:
    try:
        return save_calc_policy(db, admin, product, body.model_dump())
    except (ValueError, PermissionError) as exc:
        raise _http(exc) from exc


@router.get("/api/rudra/documents")
def get_documents(
    product: str | None = Query(default=None),
    lead_id: UUID | None = Query(default=None),
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> dict:
    return list_jobs(db, product, lead_id)


@router.get("/api/rudra/documents/completeness")
def get_completeness(
    product: str = "lap",
    lead_id: UUID | None = Query(default=None),
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> dict:
    return completeness(db, product, lead_id)


@router.post("/api/rudra/documents")
async def post_document(
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
    file: UploadFile = File(...),
    product: str = Form("lap"),
    doc_slug: str = Form("pan_card"),
    lead_id: str | None = Form(default=None),
    expires_on: str | None = Form(default=None),
) -> dict:
    data = await file.read()
    try:
        parsed_lead = UUID(lead_id) if lead_id else None
        parsed_expiry = date.fromisoformat(expires_on) if expires_on else None
        return save_upload(
            db,
            admin,
            product=product,
            doc_slug=doc_slug,
            filename=file.filename or "document",
            claimed_mime=file.content_type or "",
            data=data,
            lead_id=parsed_lead,
            expires_on=parsed_expiry,
        )
    except (ValueError, PermissionError, HTTPException) as exc:
        raise _http(exc) from exc


@router.post("/api/rudra/documents/{job_id}/review")
def post_review(job_id: UUID, body: ReviewIn, admin: User = Depends(require_admin), db: Session = Depends(get_db)) -> dict:
    try:
        return review_job(db, admin, job_id, body.status, body.notes)
    except (ValueError, PermissionError, KeyError) as exc:
        raise _http(exc) from exc


@router.get("/api/rudra/documents/{job_id}/file")
def get_document_file(job_id: UUID, _admin: User = Depends(require_admin), db: Session = Depends(get_db)) -> Response:
    data, mime, name = read_job_file(db, job_id)
    return Response(content=data, media_type=mime, headers={"Content-Disposition": f'inline; filename="{name}"'})


@router.get("/api/rudra/lenders")
def get_lenders(_admin: User = Depends(require_admin), db: Session = Depends(get_db)) -> dict:
    payload = list_policies(db)
    payload["analytics"] = analytics(db)
    return payload


@router.post("/api/rudra/lenders")
def post_lender(body: LenderPolicyIn, admin: User = Depends(require_admin), db: Session = Depends(get_db)) -> dict:
    try:
        return save_policy(db, admin, body.model_dump())
    except (ValueError, PermissionError) as exc:
        raise _http(exc) from exc


@router.patch("/api/rudra/lenders/{policy_id}")
def patch_lender(policy_id: UUID, body: LenderPolicyIn, admin: User = Depends(require_admin), db: Session = Depends(get_db)) -> dict:
    try:
        return save_policy(db, admin, body.model_dump(), policy_id)
    except (ValueError, PermissionError, KeyError) as exc:
        raise _http(exc) from exc


@router.post("/api/rudra/lenders/{policy_id}/publish")
def post_publish(policy_id: UUID, admin: User = Depends(require_admin), db: Session = Depends(get_db)) -> dict:
    try:
        return publish_policy(db, admin, policy_id)
    except (ValueError, PermissionError, KeyError) as exc:
        raise _http(exc) from exc


@router.post("/api/rudra/lenders/match")
def post_match(body: MatchIn, admin: User = Depends(require_admin), db: Session = Depends(get_db)) -> dict:
    try:
        return match_lenders(db, admin, body.model_dump())
    except (ValueError, PermissionError) as exc:
        raise _http(exc) from exc
