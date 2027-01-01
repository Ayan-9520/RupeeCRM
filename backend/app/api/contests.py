"""Partner and admin contest APIs. Draft rules stay hidden from partners."""

from __future__ import annotations

from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models import ContestProgress, ContestSlab, PartnerContest, User
from app.services.contest_engine import (
    ADMIN_ROLES,
    PARTNER_ROLES,
    contest_payload,
    ensure_defaults,
    recompute_contest,
    slabs_for,
)

router = APIRouter(prefix="/api/contests", tags=["contests"])


class ContestIn(BaseModel):
    title: str = Field(min_length=3, max_length=200)
    slug: str | None = None
    status: str = "draft"
    start_on: str = ""
    end_on: str = ""
    products: list[str] = Field(default_factory=list)
    terms: str = ""
    category: str = ""
    pdd_deadline: str = ""
    winner_announce_on: str = ""
    travel_start: str = ""
    travel_end: str = ""
    qualifier_target: int = 50
    require_pdd: bool = True
    pdd_stage: str = "collected"
    budget_amount: float = 0
    rules: dict = Field(default_factory=dict)


class SlabIn(BaseModel):
    label: str = ""
    metric: str = "disbursement_amount"
    target_value: float = 0
    reward_title: str = ""
    reward_destination: str = ""
    voucher_code: str = ""
    sort_order: int = 0
    reward_cost: float = 0
    badge_key: str = ""
    qualifier_cap: int = 0


def require_admin(user: User = Depends(get_current_user)) -> User:
    if user.role not in ADMIN_ROLES:
        raise HTTPException(status_code=403, detail="Admin only")
    return user


@router.get("")
def list_contests(db: Session = Depends(get_db), user: User = Depends(get_current_user)) -> dict:
    if user.role not in ADMIN_ROLES | PARTNER_ROLES:
        raise HTTPException(status_code=403, detail="Not allowed")
    ensure_defaults(db)
    db.commit()
    query = db.query(PartnerContest)
    if user.role not in ADMIN_ROLES:
        query = query.filter(PartnerContest.status == "published")
    rows = query.order_by(PartnerContest.created_at.desc()).all()
    return {"items": [contest_payload(db, row, user, include_draft_rules=user.role in ADMIN_ROLES) for row in rows]}


@router.get("/dashboard")
def partner_dashboard(db: Session = Depends(get_db), user: User = Depends(get_current_user)) -> dict:
    if user.role not in PARTNER_ROLES | ADMIN_ROLES:
        raise HTTPException(status_code=403, detail="Not allowed")
    ensure_defaults(db)
    published = db.query(PartnerContest).filter(PartnerContest.status == "published").all()
    for contest in published:
        recompute_contest(db, contest, notify=False)
    db.commit()
    items = [contest_payload(db, row, user if user.role in PARTNER_ROLES else None) for row in published]
    return {
        "items": items,
        "published": len(items),
        "message": "No published contests" if not items else "",
    }


@router.get("/{contest_id}")
def read_contest(contest_id: UUID, db: Session = Depends(get_db), user: User = Depends(get_current_user)) -> dict:
    if user.role not in ADMIN_ROLES | PARTNER_ROLES:
        raise HTTPException(status_code=403, detail="Not allowed")
    row = db.query(PartnerContest).filter(PartnerContest.id == contest_id).first()
    if not row or (user.role not in ADMIN_ROLES and row.status != "published"):
        raise HTTPException(status_code=404, detail="Contest not found")
    return contest_payload(db, row, user, include_draft_rules=user.role in ADMIN_ROLES)


@router.get("/{contest_id}/leaderboard")
def contest_leaderboard(contest_id: UUID, db: Session = Depends(get_db), user: User = Depends(get_current_user)) -> dict:
    if user.role not in ADMIN_ROLES | PARTNER_ROLES:
        raise HTTPException(status_code=403, detail="Not allowed")
    contest = db.query(PartnerContest).filter(PartnerContest.id == contest_id).first()
    if not contest or (user.role not in ADMIN_ROLES and contest.status != "published"):
        raise HTTPException(status_code=404, detail="Contest not found")
    recompute_contest(db, contest, notify=False)
    db.commit()
    rows = (
        db.query(ContestProgress)
        .filter(ContestProgress.contest_id == contest.id)
        .order_by(ContestProgress.rank.asc())
        .all()
    )
    users = {row.id: row for row in db.query(User).filter(User.id.in_([item.user_id for item in rows] or [uuid4()])).all()}
    slabs = {slab.id: slab for slab in slabs_for(db, contest.id)}
    items = []
    for row in rows:
        partner = users.get(row.user_id)
        current = slabs.get(row.current_slab_id)
        items.append(
            {
                "rank": row.rank,
                "name": (partner.full_name if partner else "") or "Partner",
                "dsa_id": (partner.dsa_id if partner else "") or "",
                "disbursed_amount": float(row.disbursed_amount or 0),
                "qualified_files": row.qualified_files,
                "status": row.status,
                "reward": current.reward_title if current else "",
                "destination": current.reward_destination if current else "",
            }
        )
    return {"contest_id": str(contest.id), "title": contest.title, "items": items}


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
        category=body.category,
        pdd_deadline=body.pdd_deadline,
        winner_announce_on=body.winner_announce_on,
        travel_start=body.travel_start,
        travel_end=body.travel_end,
        qualifier_target=body.qualifier_target,
        require_pdd=body.require_pdd,
        pdd_stage=body.pdd_stage,
        budget_amount=body.budget_amount,
        rules=body.rules,
        created_by=user.id,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return contest_payload(db, row, include_draft_rules=True)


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
    row.category = body.category or row.category
    row.pdd_deadline = body.pdd_deadline or row.pdd_deadline
    row.winner_announce_on = body.winner_announce_on or row.winner_announce_on
    row.travel_start = body.travel_start or row.travel_start
    row.travel_end = body.travel_end or row.travel_end
    row.qualifier_target = body.qualifier_target or row.qualifier_target
    row.require_pdd = body.require_pdd
    row.pdd_stage = body.pdd_stage or row.pdd_stage
    row.budget_amount = body.budget_amount
    if body.rules:
        row.rules = body.rules
    db.commit()
    db.refresh(row)
    return contest_payload(db, row, include_draft_rules=True)


@router.put("/{contest_id}/slabs/{slab_id}")
def update_slab(
    contest_id: UUID,
    slab_id: UUID,
    body: SlabIn,
    db: Session = Depends(get_db),
    user: User = Depends(require_admin),
) -> dict:
    contest = db.query(PartnerContest).filter(PartnerContest.id == contest_id).first()
    slab = db.query(ContestSlab).filter(ContestSlab.id == slab_id, ContestSlab.contest_id == contest_id).first()
    if not contest or not slab:
        raise HTTPException(status_code=404, detail="Slab not found")
    slab.label = body.label or slab.label
    slab.metric = body.metric or slab.metric
    slab.target_value = body.target_value
    slab.reward_title = body.reward_title
    slab.reward_destination = body.reward_destination
    slab.voucher_code = body.voucher_code
    slab.sort_order = body.sort_order or slab.sort_order
    slab.reward_cost = body.reward_cost
    slab.badge_key = body.badge_key
    slab.qualifier_cap = body.qualifier_cap
    db.commit()
    return contest_payload(db, contest, include_draft_rules=True)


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
        reward_cost=body.reward_cost,
        badge_key=body.badge_key,
        qualifier_cap=body.qualifier_cap,
    )
    db.add(slab)
    db.commit()
    return contest_payload(db, contest, include_draft_rules=True)
