"""Approved partner marketing resources. Nothing is sent or published from this API."""

from __future__ import annotations

from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models import MarketingAsset, User

router = APIRouter(prefix="/api/marketing", tags=["marketing"])
ADMIN_ROLES = {"admin", "ceo", "super_admin"}
PARTNER_ROLES = {"dsa", "affiliate"}

DEFAULT_ASSETS = (
    ("brochure", "Personal loan brochure", "personal", "Approved RupeeDial personal loan overview. Share only this approved copy."),
    ("brochure", "Loan against property brochure", "lap", "Approved LAP conversation guide. Do not promise LTV or sanction."),
    ("brochure", "Used car loan brochure", "used-car", "Approved used-car loan overview. Vehicle age and RC rules stay with the lender."),
    ("poster", "Grand Reward Challenge 2027 poster", "contest", "Contest creative placeholder. Publish only after admin approval of rules."),
    ("whatsapp", "Personal loan WhatsApp template", "personal", "Hello, this is {partner_name} from RupeeDial. I can help you compare personal loan options. Approval stays with the lender."),
    ("whatsapp", "LAP WhatsApp template", "lap", "Hello, this is {partner_name} from RupeeDial. If you own property, I can collect the requirement for a loan against property review."),
    ("creative", "RupeeDial partner creative", "brand", "Use only this approved RupeeDial creative. Do not edit rates or approval claims."),
)


class AssetIn(BaseModel):
    kind: str = Field(min_length=3, max_length=40)
    title: str = Field(min_length=3, max_length=200)
    product: str = ""
    body: str = ""
    file_url: str = ""
    approved: bool = False


def require_admin(user: User = Depends(get_current_user)) -> User:
    if user.role not in ADMIN_ROLES:
        raise HTTPException(status_code=403, detail="Admin only")
    return user


def _ensure_defaults(db: Session) -> None:
    if db.query(MarketingAsset).count():
        return
    for kind, title, product, body in DEFAULT_ASSETS:
        db.add(MarketingAsset(id=uuid4(), kind=kind, title=title, product=product, body=body, approved=True))
    db.commit()


def _out(row: MarketingAsset) -> dict:
    return {
        "id": str(row.id),
        "kind": row.kind,
        "title": row.title,
        "product": row.product,
        "body": row.body,
        "file_url": row.file_url,
        "approved": row.approved,
    }


@router.get("/assets")
def list_assets(db: Session = Depends(get_db), user: User = Depends(get_current_user)) -> dict:
    if user.role not in ADMIN_ROLES | PARTNER_ROLES:
        raise HTTPException(status_code=403, detail="Not allowed")
    _ensure_defaults(db)
    query = db.query(MarketingAsset)
    if user.role not in ADMIN_ROLES:
        query = query.filter(MarketingAsset.approved.is_(True))
    rows = query.order_by(MarketingAsset.kind.asc(), MarketingAsset.title.asc()).all()
    return {"items": [_out(row) for row in rows], "send_enabled": False, "publish_enabled": False}


@router.post("/assets")
def create_asset(body: AssetIn, db: Session = Depends(get_db), user: User = Depends(require_admin)) -> dict:
    row = MarketingAsset(
        kind=body.kind,
        title=body.title,
        product=body.product,
        body=body.body,
        file_url=body.file_url,
        approved=body.approved,
        created_by=user.id,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return _out(row)


@router.get("/assets/{asset_id}")
def read_asset(asset_id: UUID, db: Session = Depends(get_db), user: User = Depends(get_current_user)) -> dict:
    if user.role not in ADMIN_ROLES | PARTNER_ROLES:
        raise HTTPException(status_code=403, detail="Not allowed")
    row = db.query(MarketingAsset).filter(MarketingAsset.id == asset_id).first()
    if not row or (user.role not in ADMIN_ROLES and not row.approved):
        raise HTTPException(status_code=404, detail="Asset not found")
    return _out(row)
