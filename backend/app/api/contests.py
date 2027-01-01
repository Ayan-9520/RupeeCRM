"""Admin-configurable partner contests. Reward slabs are never invented in code."""

from __future__ import annotations

from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models import ContestSlab, Lead, LeadPurchase, PartnerContest, User

router = APIRouter(prefix="/api/contests", tags=["contests"])
ADMIN_ROLES = {"admin", "ceo", "super_admin"}
PARTNER_ROLES = {"dsa", "affiliate"}
DEFAULT_SLUG = "grand-reward-challenge-2027"


class ContestIn(BaseModel):
    title: str = Field(min_length=3, max_length=200)
    slug: str | None = None
    status: str = "draft"
    start_on: str = ""
    end_on: str = ""
    products: list[str] = Field(default_factory=list)
    terms: str = ""


class SlabIn(BaseModel):
    label: str = ""
    metric: str = "disbursement_amount"
    target_value: float = 0
    reward_title: str = ""
    reward_destination: str = ""
    voucher_code: str = ""
    sort_order: int = 0


def require_admin(user: User = Depends(get_current_user)) -> User:
    if user.role not in ADMIN_ROLES:
        raise HTTPException(status_code=403, detail="Admin only")
    return user


def _ensure_default(db: Session) -> PartnerContest:
    row = db.query(PartnerContest).filter(PartnerContest.slug == DEFAULT_SLUG).first()
    if row:
        return row
    row = PartnerContest(
        id=uuid4(),
        slug=DEFAULT_SLUG,
        title="RupeeDial Grand Reward Challenge 2027",
        status="draft",
        terms="Contest rules, slabs and rewards are published only after admin approval.",
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return row


def _achievement(db: Session, user: User, contest: PartnerContest) -> dict:
    purchases = db.query(LeadPurchase).filter(LeadPurchase.buyer_user_id == user.id).all()
    leads = {row.id: row for row in db.query(Lead).filter(Lead.id.in_([p.lead_id for p in purchases] or [uuid4()])).all()}
    products = set(contest.products or [])
    disbursed = 0.0
    files = 0
    for purchase in purchases:
        lead = leads.get(purchase.lead_id)
        product = (lead.product_subtype or lead.loan_type or "") if lead else ""
        if products and product not in products:
            continue
        day = purchase.updated_at.date().isoformat() if purchase.updated_at else ""
        if contest.start_on and day and day < contest.start_on:
            continue
        if contest.end_on and day and day > contest.end_on:
            continue
        if purchase.pipeline_stage == "disbursed" or purchase.converted:
            files += 1
            disbursed += float(purchase.deal_value or 0)
    slabs = (
        db.query(ContestSlab)
        .filter(ContestSlab.contest_id == contest.id)
        .order_by(ContestSlab.sort_order.asc(), ContestSlab.target_value.asc())
        .all()
    )
    current = None
    nxt = None
    for slab in slabs:
        value = disbursed if slab.metric == "disbursement_amount" else files
        if value >= float(slab.target_value or 0):
            current = slab
        elif nxt is None:
            nxt = slab
    target = float((nxt or current).target_value) if (nxt or current) else 0
    metric_value = disbursed if not nxt or nxt.metric == "disbursement_amount" else files
    percent = round((metric_value / target) * 100, 1) if target else 0
    remaining = max(0.0, target - metric_value) if target else 0
    return {
        "disbursed_amount": round(disbursed, 2),
        "qualified_files": files,
        "qualification_percent": min(percent, 100) if slabs else 0,
        "remaining_target": remaining,
        "current_slab": current.label if current else "",
        "reward_status": "qualified" if current else ("tracking" if slabs else "awaiting_rules"),
        "next_reward": nxt.reward_title if nxt else (current.reward_title if current else ""),
        "slabs": [
            {
                "id": str(slab.id),
                "label": slab.label,
                "metric": slab.metric,
                "target_value": float(slab.target_value or 0),
                "reward_title": slab.reward_title,
                "reward_destination": slab.reward_destination,
                "voucher_code": slab.voucher_code if current and current.id == slab.id else "",
            }
            for slab in slabs
        ],
    }


def _contest_out(db: Session, contest: PartnerContest, user: User | None = None) -> dict:
    payload = {
        "id": str(contest.id),
        "slug": contest.slug,
        "title": contest.title,
        "status": contest.status,
        "start_on": contest.start_on,
        "end_on": contest.end_on,
        "products": contest.products or [],
        "terms": contest.terms,
        "rules_published": contest.status == "published",
    }
    if user and user.role in PARTNER_ROLES:
        payload["achievement"] = _achievement(db, user, contest)
    return payload


@router.get("")
def list_contests(db: Session = Depends(get_db), user: User = Depends(get_current_user)) -> dict:
    if user.role not in ADMIN_ROLES | PARTNER_ROLES:
        raise HTTPException(status_code=403, detail="Not allowed")
    _ensure_default(db)
    query = db.query(PartnerContest)
    if user.role not in ADMIN_ROLES:
        query = query.filter(PartnerContest.status.in_(("published", "draft")))
    rows = query.order_by(PartnerContest.created_at.desc()).all()
    return {"items": [_contest_out(db, row, user) for row in rows]}


@router.get("/{contest_id}")
def read_contest(contest_id: UUID, db: Session = Depends(get_db), user: User = Depends(get_current_user)) -> dict:
    if user.role not in ADMIN_ROLES | PARTNER_ROLES:
        raise HTTPException(status_code=403, detail="Not allowed")
    row = db.query(PartnerContest).filter(PartnerContest.id == contest_id).first()
    if not row:
        raise HTTPException(status_code=404, detail="Contest not found")
    return _contest_out(db, row, user)


@router.post("")
def create_contest(body: ContestIn, db: Session = Depends(get_db), user: User = Depends(require_admin)) -> dict:
    slug = (body.slug or body.title).strip().lower().replace(" ", "-")[:80]
    row = PartnerContest(
        slug=slug,
        title=body.title.strip(),
        status=body.status if body.status in {"draft", "published", "closed"} else "draft",
        start_on=body.start_on,
        end_on=body.end_on,
        products=body.products,
        terms=body.terms,
        created_by=user.id,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return _contest_out(db, row)


@router.put("/{contest_id}")
def update_contest(
    contest_id: UUID,
    body: ContestIn,
    db: Session = Depends(get_db),
    user: User = Depends(require_admin),
) -> dict:
    row = db.query(PartnerContest).filter(PartnerContest.id == contest_id).first()
    if not row:
        raise HTTPException(status_code=404, detail="Contest not found")
    row.title = body.title.strip()
    row.status = body.status if body.status in {"draft", "published", "closed"} else row.status
    row.start_on = body.start_on
    row.end_on = body.end_on
    row.products = body.products
    row.terms = body.terms
    db.commit()
    db.refresh(row)
    return _contest_out(db, row)


@router.post("/{contest_id}/slabs")
def add_slab(
    contest_id: UUID,
    body: SlabIn,
    db: Session = Depends(get_db),
    user: User = Depends(require_admin),
) -> dict:
    contest = db.query(PartnerContest).filter(PartnerContest.id == contest_id).first()
    if not contest:
        raise HTTPException(status_code=404, detail="Contest not found")
    slab = ContestSlab(
        contest_id=contest.id,
        label=body.label,
        metric=body.metric,
        target_value=body.target_value,
        reward_title=body.reward_title,
        reward_destination=body.reward_destination,
        voucher_code=body.voucher_code,
        sort_order=body.sort_order,
    )
    db.add(slab)
    db.commit()
    return _contest_out(db, contest)
