"""RUDRA campaign manager, marketing intelligence and disabled Meta webhooks."""

from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.rate_limit import check_rate_limit
from app.db.session import get_db
from app.models import RudraCampaign, RudraCampaignExpense, User
from app.services.rudra_campaigns import (
    add_expense,
    campaign_metrics,
    campaign_out,
    create_campaign,
    import_file,
    import_rows,
    marketing_dashboard,
    publish_blocked,
    retry_failed_events,
    store_webhook_events,
    sync_history,
    update_campaign,
)
from app.services.rudra_integrations import centre, configure, disable, test_connection
from app.services.rudra_meta import meta_status, valid_signature, verify_webhook

router = APIRouter(tags=["rudra-campaigns"])
public_router = APIRouter(prefix="/api/public/meta", tags=["meta-webhooks"])

ADMIN_ROLES = {"admin", "ceo", "super_admin"}


def require_admin(user: User = Depends(get_current_user)) -> User:
    if user.role not in ADMIN_ROLES:
        raise HTTPException(status_code=403, detail="Admin only")
    return user


class CampaignIn(BaseModel):
    name: str = Field(min_length=3, max_length=160)
    product: str = "lap"
    platform: str = "manual"
    budget: float = 0
    target_leads: int = 0
    target_cpl: float = 0
    creative_brief: str = ""
    campaign_ext_id: str = ""
    adset_id: str = ""
    ad_id: str = ""


class CampaignPatch(BaseModel):
    name: str | None = None
    budget: float | None = None
    target_leads: int | None = None
    target_cpl: float | None = None
    creative_brief: str | None = None
    campaign_ext_id: str | None = None
    adset_id: str | None = None
    ad_id: str | None = None
    impressions: int | None = None
    clicks: int | None = None


class ExpenseIn(BaseModel):
    amount: float
    spent_on: str | None = None
    note: str = ""


class LeadIn(BaseModel):
    applicant_name: str = "Campaign Lead"
    full_phone: str
    email: str | None = None
    city: str = "Unknown"
    state: str | None = None
    loan_amount: float = 0
    consent: bool = False
    campaign_ext_id: str = ""
    adset_id: str = ""
    ad_id: str = ""
    leadgen_id: str = ""


class LeadBatchIn(BaseModel):
    leads: list[LeadIn]


def _http(exc: Exception) -> HTTPException:
    if isinstance(exc, PermissionError):
        return HTTPException(status_code=409, detail=str(exc))
    if isinstance(exc, KeyError):
        return HTTPException(status_code=404, detail=str(exc))
    return HTTPException(status_code=400, detail=str(exc))


class IntegrationIn(BaseModel):
    mode: str = "disconnected"
    credential: str = ""
    webhook_url: str = ""
    budget_limit: float | None = None


@router.get("/api/rudra/integrations")
def integrations(_admin: User = Depends(require_admin), db: Session = Depends(get_db)) -> dict:
    return centre(db)


@router.post("/api/rudra/integrations/{provider}")
def post_integration(provider: str, body: IntegrationIn, admin: User = Depends(require_admin), db: Session = Depends(get_db)) -> dict:
    try:
        return configure(db, admin, provider, body.model_dump())
    except (ValueError, PermissionError, KeyError) as exc:
        raise _http(exc) from exc


@router.post("/api/rudra/integrations/{provider}/test")
def post_integration_test(provider: str, admin: User = Depends(require_admin), db: Session = Depends(get_db)) -> dict:
    try:
        return test_connection(db, admin, provider)
    except (ValueError, PermissionError, KeyError) as exc:
        raise _http(exc) from exc


@router.post("/api/rudra/integrations/{provider}/disable")
def post_integration_disable(provider: str, admin: User = Depends(require_admin), db: Session = Depends(get_db)) -> dict:
    try:
        return disable(db, admin, provider)
    except (ValueError, PermissionError, KeyError) as exc:
        raise _http(exc) from exc


@router.get("/api/rudra/campaigns")
def list_campaigns(_admin: User = Depends(require_admin), db: Session = Depends(get_db)) -> dict:
    rows = db.query(RudraCampaign).order_by(RudraCampaign.created_at.desc()).all()
    return {"campaigns": [campaign_metrics(db, row) for row in rows], "meta": meta_status(), "live_ads": False}


@router.post("/api/rudra/campaigns")
def post_campaign(body: CampaignIn, admin: User = Depends(require_admin), db: Session = Depends(get_db)) -> dict:
    try:
        row = create_campaign(db, admin, body.model_dump())
    except (ValueError, PermissionError) as exc:
        raise _http(exc) from exc
    return campaign_out(row)


@router.patch("/api/rudra/campaigns/{campaign_id}")
def patch_campaign(campaign_id: UUID, body: CampaignPatch, admin: User = Depends(require_admin), db: Session = Depends(get_db)) -> dict:
    try:
        row = update_campaign(db, admin, campaign_id, body.model_dump(exclude_none=True))
    except (ValueError, PermissionError, KeyError) as exc:
        raise _http(exc) from exc
    return campaign_metrics(db, row)


@router.post("/api/rudra/campaigns/{campaign_id}/publish")
def publish_campaign(campaign_id: UUID, _admin: User = Depends(require_admin), db: Session = Depends(get_db)) -> dict:
    row = db.query(RudraCampaign).filter(RudraCampaign.id == campaign_id).first()
    if not row:
        raise HTTPException(status_code=404, detail="Campaign not found")
    return {**publish_blocked(), "campaign_id": str(row.id), "status": row.status}


@router.post("/api/rudra/campaigns/{campaign_id}/expenses")
def post_expense(campaign_id: UUID, body: ExpenseIn, admin: User = Depends(require_admin), db: Session = Depends(get_db)) -> dict:
    try:
        row = add_expense(db, admin, campaign_id, body.model_dump())
    except (ValueError, PermissionError, KeyError) as exc:
        raise _http(exc) from exc
    return {
        "id": str(row.id),
        "campaign_id": str(row.campaign_id),
        "amount": float(row.amount),
        "spent_on": row.spent_on.isoformat(),
        "note": row.note,
        "data_origin": row.data_origin,
    }


@router.get("/api/rudra/campaigns/{campaign_id}/expenses")
def list_expenses(campaign_id: UUID, _admin: User = Depends(require_admin), db: Session = Depends(get_db)) -> dict:
    rows = db.query(RudraCampaignExpense).filter(RudraCampaignExpense.campaign_id == campaign_id).all()
    return {
        "expenses": [
            {
                "id": str(row.id),
                "amount": float(row.amount),
                "spent_on": row.spent_on.isoformat(),
                "note": row.note,
                "data_origin": row.data_origin,
            }
            for row in rows
        ]
    }


@router.post("/api/rudra/campaigns/{campaign_id}/leads")
def post_leads(campaign_id: UUID, body: LeadBatchIn, admin: User = Depends(require_admin), db: Session = Depends(get_db)) -> dict:
    try:
        return import_rows(db, admin, campaign_id, [item.model_dump() for item in body.leads], origin="manual")
    except (ValueError, PermissionError, KeyError) as exc:
        raise _http(exc) from exc


@router.post("/api/rudra/campaigns/{campaign_id}/import")
async def post_import(
    campaign_id: UUID,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
    file: UploadFile = File(...),
) -> dict:
    raw = await file.read()
    try:
        return import_file(db, admin, campaign_id, file.filename or "leads.csv", raw)
    except (ValueError, PermissionError, KeyError) as exc:
        raise _http(exc) from exc


@router.get("/api/rudra/marketing")
def marketing(_admin: User = Depends(require_admin), db: Session = Depends(get_db)) -> dict:
    return marketing_dashboard(db)


@router.get("/api/rudra/meta/history")
def meta_history(_admin: User = Depends(require_admin), db: Session = Depends(get_db)) -> dict:
    return sync_history(db)


@router.post("/api/rudra/meta/retry")
def meta_retry(admin: User = Depends(require_admin), db: Session = Depends(get_db)) -> dict:
    try:
        return retry_failed_events(db, admin)
    except PermissionError as exc:
        raise _http(exc) from exc


def _verify(request: Request) -> PlainTextResponse:
    params = request.query_params
    try:
        challenge = verify_webhook(params.get("hub.mode"), params.get("hub.verify_token"), params.get("hub.challenge"))
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    return PlainTextResponse(challenge)


async def _ingest(platform: str, request: Request, db: Session) -> dict:
    check_rate_limit(request, limit=60, window_sec=60, scope=f"meta_{platform}")
    raw = await request.body()
    if not valid_signature(raw, request.headers.get("X-Hub-Signature-256")):
        raise HTTPException(status_code=403, detail="Meta signature validation failed")
    try:
        import json

        payload = json.loads(raw.decode("utf-8") or "{}")
    except Exception as exc:
        raise HTTPException(status_code=400, detail="Webhook payload must be JSON") from exc
    if not isinstance(payload, dict):
        raise HTTPException(status_code=400, detail="Webhook payload must be an object")
    return store_webhook_events(db, platform, payload)


@public_router.get("/facebook")
def verify_facebook(request: Request) -> PlainTextResponse:
    return _verify(request)


@public_router.get("/instagram")
def verify_instagram(request: Request) -> PlainTextResponse:
    return _verify(request)


@public_router.post("/facebook")
async def ingest_facebook(request: Request, db: Session = Depends(get_db)) -> dict:
    return await _ingest("facebook", request, db)


@public_router.post("/instagram")
async def ingest_instagram(request: Request, db: Session = Depends(get_db)) -> dict:
    return await _ingest("instagram", request, db)
