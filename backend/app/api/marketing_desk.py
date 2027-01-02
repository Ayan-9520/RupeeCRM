"""Approved partner marketing resources. Nothing is sent or published from this API."""

from __future__ import annotations

from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models import MarketingAsset, User

router = APIRouter(prefix="/api/marketing", tags=["marketing"])
ADMIN_ROLES = {"admin", "ceo", "super_admin"}
PARTNER_ROLES = {"dsa", "affiliate"}
STAFF_ROLES = {"caller", "coordinator"}
READER_ROLES = ADMIN_ROLES | PARTNER_ROLES | STAFF_ROLES

DEFAULT_ASSETS = (
    ("brochure", "Personal loan brochure", "personal", "Approved RupeeDial personal loan overview. Share only this approved copy."),
    ("brochure", "Loan against property brochure", "lap", "Approved LAP conversation guide. Do not promise LTV or sanction."),
    ("brochure", "Used car loan brochure", "used-car", "Approved used-car loan overview. Vehicle age and RC rules stay with the lender."),
    ("poster", "Grand Reward Challenge 2027 poster", "contest", "Contest creative placeholder. Publish only after admin approval of rules."),
    ("creative", "Contest destination creative", "contest", "Approved destination creative for Kerala, Phuket/Krabi, Tashkent and Singapore. Do not add unapproved claims."),
    ("brochure", "Contest brochure", "contest", "Approved contest brochure covering qualification, PDD and reward slabs."),
    ("whatsapp", "Contest WhatsApp template", "contest", "Hello, this is {partner_name} from RupeeDial. Ask me about the Grand Reward Challenge 2027 partner contest. Rewards stay subject to approved rules."),
    ("video", "Contest explainer script", "contest", "Approved contest explainer: eligibility, disbursal, PDD and winner approval. Do not promise travel booking."),
    ("creative", "Contest social creative", "contest", "Approved social creative. Share only this approved copy."),
    ("brochure", "Contest terms document", "contest", "Approved contest terms. Final winner approval stays with authorized CRM users."),
    ("whatsapp", "Personal loan WhatsApp template", "personal", "Hello, this is {partner_name} from RupeeDial. I can help you compare personal loan options. Approval stays with the lender."),
    ("whatsapp", "LAP WhatsApp template", "lap", "Hello, this is {partner_name} from RupeeDial. If you own property, I can collect the requirement for a loan against property review."),
    ("creative", "RupeeDial partner creative", "brand", "Use only this approved RupeeDial creative. Do not edit rates or approval claims."),
    ("video", "LAP process training reel script", "lap", "Approved in-app lesson script: requirement, documents, lender login, decision. Do not promise sanction."),
    ("video", "Used car loan process reel script", "used-car", "Approved in-app lesson script: RC, vehicle age, income papers, lender decision."),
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
    existing = {row[0] for row in db.query(MarketingAsset.title).all()}
    added = False
    for kind, title, product, body in DEFAULT_ASSETS:
        if title in existing:
            continue
        db.add(MarketingAsset(id=uuid4(), kind=kind, title=title, product=product, body=body, approved=True))
        added = True
    if added:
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
    if user.role not in READER_ROLES:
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


@router.put("/assets/{asset_id}")
def update_asset(asset_id: UUID, body: AssetIn, db: Session = Depends(get_db), user: User = Depends(require_admin)) -> dict:
    row = db.query(MarketingAsset).filter(MarketingAsset.id == asset_id).first()
    if not row:
        raise HTTPException(status_code=404, detail="Asset not found")
    row.kind = body.kind
    row.title = body.title
    row.product = body.product
    row.body = body.body
    row.file_url = body.file_url
    row.approved = body.approved
    db.commit()
    db.refresh(row)
    return _out(row)


@router.get("/assets/{asset_id}")
def read_asset(asset_id: UUID, db: Session = Depends(get_db), user: User = Depends(get_current_user)) -> dict:
    if user.role not in READER_ROLES:
        raise HTTPException(status_code=403, detail="Not allowed")
    row = db.query(MarketingAsset).filter(MarketingAsset.id == asset_id).first()
    if not row or (user.role not in ADMIN_ROLES and not row.approved):
        raise HTTPException(status_code=404, detail="Asset not found")
    return _out(row)


@router.get("/assets/{asset_id}/file")
def download_asset(asset_id: UUID, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    if user.role not in READER_ROLES:
        raise HTTPException(status_code=403, detail="Not allowed")
    row = db.query(MarketingAsset).filter(MarketingAsset.id == asset_id).first()
    if not row or (user.role not in ADMIN_ROLES and not row.approved):
        raise HTTPException(status_code=404, detail="Asset not found")
    filename = f"{row.kind}-{row.title}".replace(" ", "-")[:80]
    body = "\n".join(
        [
            "RupeeDial approved marketing resource",
            f"Title: {row.title}",
            f"Kind: {row.kind}",
            f"Product: {row.product or 'brand'}",
            "",
            row.body or "",
            "",
            f"File URL: {row.file_url}" if row.file_url else "No external file URL is published for this asset.",
            "Share only this approved copy. Do not add rates or approval claims.",
        ]
    )
    return PlainTextResponse(
        body,
        headers={"Content-Disposition": f'attachment; filename="{filename}.txt"'},
        media_type="text/plain; charset=utf-8",
    )
