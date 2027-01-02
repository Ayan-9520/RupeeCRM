"""Partner and admin contest APIs. Draft rules stay hidden from partners."""

from __future__ import annotations

from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models import ContestConfigRevision, ContestEvent, ContestProgress, ContestSlab, PartnerContest, User, UserNotification
from app.services.contest_notify import pref_for, pref_payload
from app.services.contest_engine import (
    ADMIN_ROLES,
    CONFIG_STATUSES,
    DEFAULT_BADGES,
    LIVE_STATUSES,
    PARTNER_ROLES,
    board_row,
    contest_payload,
    ensure_defaults,
    recompute_contest,
    record_revision,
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
    tagline: str = ""
    description: str = ""
    travel_package: str = ""
    eligible_lenders: list[str] = Field(default_factory=list)
    eligible_partner_categories: list[str] = Field(default_factory=list)
    website_visible: bool = False
    mobile_visible: bool = False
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
    travellers: int = 1
    reward_kind: str = "travel"
    min_value: float = 0
    max_value: float = 0
    voucher_amount: float = 0
    voucher_quantity: int = 0


def _locked(contest: PartnerContest) -> bool:
    return contest.status in LIVE_STATUSES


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
        query = query.filter(PartnerContest.status.in_(tuple(LIVE_STATUSES)), PartnerContest.mobile_visible.is_(True))
    rows = query.order_by(PartnerContest.created_at.desc()).all()
    return {"items": [contest_payload(db, row, user, include_draft_rules=user.role in ADMIN_ROLES) for row in rows]}


@router.get("/dashboard")
def partner_dashboard(db: Session = Depends(get_db), user: User = Depends(get_current_user)) -> dict:
    if user.role not in PARTNER_ROLES | ADMIN_ROLES:
        raise HTTPException(status_code=403, detail="Not allowed")
    ensure_defaults(db)
    published_query = db.query(PartnerContest).filter(PartnerContest.status.in_(tuple(LIVE_STATUSES)))
    if user.role in PARTNER_ROLES:
        published_query = published_query.filter(PartnerContest.mobile_visible.is_(True))
    published = published_query.all()
    for contest in published:
        recompute_contest(db, contest, notify=False)
    db.commit()
    items = []
    for row in published:
        item = contest_payload(db, row, user if user.role in PARTNER_ROLES else None)
        promo = dict((row.rules or {}).get("website_promo") or {})
        item["mobile_banner"] = promo.get("mobile_banner", True)
        items.append(item)
    items = [item for item in items if item.get("mobile_banner") is not False]
    return {
        "items": items,
        "published": len(items),
        "message": "No published contests" if not items else "",
    }


@router.get("/notifications")
def contest_notifications(db: Session = Depends(get_db), user: User = Depends(get_current_user)) -> dict:
    if user.role not in PARTNER_ROLES | ADMIN_ROLES | {"caller", "coordinator"}:
        raise HTTPException(status_code=403, detail="Not allowed")
    notes = (
        db.query(UserNotification)
        .filter(UserNotification.user_id == user.id, UserNotification.type == "contest")
        .order_by(UserNotification.created_at.desc())
        .limit(50)
        .all()
    )
    events = (
        db.query(ContestEvent)
        .filter(ContestEvent.user_id == user.id)
        .order_by(ContestEvent.created_at.desc())
        .limit(50)
        .all()
    )
    return {
        "items": [
            {
                "id": str(row.id),
                "type": "contest",
                "title": row.title,
                "body": row.body or "",
                "read_at": row.read_at.isoformat() if row.read_at else None,
                "created_at": row.created_at.isoformat() if row.created_at else None,
                "link": row.link or "/partner/contest",
            }
            for row in notes
        ],
        "events": [
            {
                "id": str(row.id),
                "event_key": row.event_key,
                "title": row.title,
                "body": row.body,
                "created_at": row.created_at.isoformat() if row.created_at else None,
            }
            for row in events
        ],
        "preferences": pref_payload(pref_for(db, user)),
    }


class NotifyPrefIn(BaseModel):
    language: str = "en"
    in_app: bool = True
    opted_out: bool = False
    email_consent: bool = False
    sms_consent: bool = False
    whatsapp_consent: bool = False
    push_consent: bool = False
    max_per_day: int = 20


@router.get("/notification-preferences")
def read_notification_preferences(db: Session = Depends(get_db), user: User = Depends(get_current_user)) -> dict:
    if user.role not in PARTNER_ROLES | ADMIN_ROLES | {"caller", "coordinator"}:
        raise HTTPException(status_code=403, detail="Not allowed")
    payload = pref_payload(pref_for(db, user))
    db.commit()
    return payload


@router.put("/notification-preferences")
def save_notification_preferences(body: NotifyPrefIn, db: Session = Depends(get_db), user: User = Depends(get_current_user)) -> dict:
    if user.role not in PARTNER_ROLES | ADMIN_ROLES | {"caller", "coordinator"}:
        raise HTTPException(status_code=403, detail="Not allowed")
    row = pref_for(db, user)
    row.language = "hi" if body.language == "hi" else "en"
    row.in_app = body.in_app
    row.opted_out = body.opted_out
    row.email_consent = body.email_consent
    row.sms_consent = body.sms_consent
    row.whatsapp_consent = body.whatsapp_consent
    row.push_consent = body.push_consent
    row.max_per_day = max(1, min(50, int(body.max_per_day or 20)))
    db.commit()
    return pref_payload(row)


@router.get("/{contest_id}")
def read_contest(contest_id: UUID, db: Session = Depends(get_db), user: User = Depends(get_current_user)) -> dict:
    if user.role not in ADMIN_ROLES | PARTNER_ROLES:
        raise HTTPException(status_code=403, detail="Not allowed")
    row = db.query(PartnerContest).filter(PartnerContest.id == contest_id).first()
    if not row or (user.role not in ADMIN_ROLES and (row.status not in LIVE_STATUSES or not row.mobile_visible)):
        raise HTTPException(status_code=404, detail="Contest not found")
    return contest_payload(db, row, user, include_draft_rules=user.role in ADMIN_ROLES)


@router.get("/{contest_id}/leaderboard")
def contest_leaderboard(contest_id: UUID, db: Session = Depends(get_db), user: User = Depends(get_current_user)) -> dict:
    if user.role not in ADMIN_ROLES | PARTNER_ROLES:
        raise HTTPException(status_code=403, detail="Not allowed")
    contest = db.query(PartnerContest).filter(PartnerContest.id == contest_id).first()
    if not contest or (user.role not in ADMIN_ROLES and (contest.status not in LIVE_STATUSES or not contest.mobile_visible)):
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
    items = [board_row(db, contest, row, users.get(row.user_id), slabs, user) for row in rows]
    return {
        "contest_id": str(contest.id),
        "title": contest.title,
        "tie_break": "Eligible disbursal, then qualified files, then partner name.",
        "items": items,
    }


@router.post("")
def create_contest(body: ContestIn, db: Session = Depends(get_db), user: User = Depends(require_admin)) -> dict:
    slug = (body.slug or body.title).strip().lower().replace(" ", "-")[:80]
    row = PartnerContest(
        slug=slug,
        title=body.title.strip(),
        status="draft",
        start_on=body.start_on,
        end_on=body.end_on,
        products=body.products,
        terms=body.terms,
        tagline=body.tagline,
        description=body.description,
        travel_package=body.travel_package,
        category=body.category,
        pdd_deadline=body.pdd_deadline,
        winner_announce_on=body.winner_announce_on,
        travel_start=body.travel_start,
        travel_end=body.travel_end,
        qualifier_target=body.qualifier_target,
        require_pdd=body.require_pdd,
        pdd_stage=body.pdd_stage,
        budget_amount=body.budget_amount,
        eligible_lenders=body.eligible_lenders,
        eligible_partner_categories=body.eligible_partner_categories,
        website_visible=False,
        mobile_visible=False,
        rules=body.rules,
        created_by=user.id,
    )
    db.add(row)
    db.flush()
    record_revision(db, row, user.id, "create")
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
    previous_status = row.status
    next_status = body.status if body.status in CONFIG_STATUSES else row.status
    rule_change = any(
        [
            body.start_on != row.start_on,
            body.end_on != row.end_on,
            body.products != (row.products or []),
            (body.pdd_deadline or row.pdd_deadline) != row.pdd_deadline,
            (body.qualifier_target or row.qualifier_target) != row.qualifier_target,
            body.require_pdd != row.require_pdd,
        ]
    )
    if _locked(row) and rule_change and next_status in LIVE_STATUSES:
        raise HTTPException(status_code=409, detail="Pause or return the contest to draft before changing published qualification rules")
    row.title = body.title.strip()
    row.status = next_status
    row.start_on = body.start_on
    row.end_on = body.end_on
    row.products = body.products
    row.terms = body.terms
    row.tagline = body.tagline or row.tagline
    row.description = body.description or row.description
    row.travel_package = body.travel_package or row.travel_package
    row.category = body.category or row.category
    row.pdd_deadline = body.pdd_deadline or row.pdd_deadline
    row.winner_announce_on = body.winner_announce_on or row.winner_announce_on
    row.travel_start = body.travel_start or row.travel_start
    row.travel_end = body.travel_end or row.travel_end
    row.qualifier_target = body.qualifier_target or row.qualifier_target
    row.require_pdd = body.require_pdd
    row.pdd_stage = body.pdd_stage or row.pdd_stage
    row.budget_amount = body.budget_amount
    row.eligible_lenders = body.eligible_lenders
    row.eligible_partner_categories = body.eligible_partner_categories
    if next_status in LIVE_STATUSES:
        row.website_visible = body.website_visible
        row.mobile_visible = body.mobile_visible
    else:
        row.website_visible = False
        row.mobile_visible = False
    if body.rules:
        merged = dict(row.rules or {})
        merged.update(body.rules)
        merged.setdefault("allow_overlap", False)
        merged.setdefault("cumulative_rewards", False)
        merged.setdefault("badges", DEFAULT_BADGES)
        row.rules = merged
    record_revision(db, row, user.id, "update")
    from app.services.contest_notify import emit_contest_lifecycle

    emit_contest_lifecycle(db, row, previous_status)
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
    if _locked(contest):
        raise HTTPException(status_code=409, detail="Pause or return the contest to draft before changing published slabs")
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
    slab.travellers = body.travellers
    slab.reward_kind = body.reward_kind or slab.reward_kind
    slab.min_value = body.min_value
    slab.max_value = body.max_value
    slab.voucher_amount = body.voucher_amount
    slab.voucher_quantity = body.voucher_quantity
    record_revision(db, contest, user.id, "slab_update")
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
    if _locked(contest):
        raise HTTPException(status_code=409, detail="Pause or return the contest to draft before changing published slabs")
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
        travellers=body.travellers,
        reward_kind=body.reward_kind or "travel",
        min_value=body.min_value,
        max_value=body.max_value,
        voucher_amount=body.voucher_amount,
        voucher_quantity=body.voucher_quantity,
    )
    db.add(slab)
    record_revision(db, contest, user.id, "slab_create")
    db.commit()
    return contest_payload(db, contest, include_draft_rules=True)


@router.get("/{contest_id}/revisions")
def contest_revisions(contest_id: UUID, db: Session = Depends(get_db), user: User = Depends(require_admin)) -> dict:
    rows = (
        db.query(ContestConfigRevision)
        .filter(ContestConfigRevision.contest_id == contest_id)
        .order_by(ContestConfigRevision.created_at.desc())
        .limit(50)
        .all()
    )
    return {
        "items": [
            {
                "id": str(row.id),
                "action": row.action,
                "created_at": row.created_at.isoformat() if row.created_at else "",
                "snapshot": row.snapshot or {},
            }
            for row in rows
        ]
    }
