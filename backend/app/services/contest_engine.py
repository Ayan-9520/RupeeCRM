"""Configurable DSA contest qualification engine. Draft rules stay unpublished."""

from __future__ import annotations

from datetime import date
from uuid import uuid4

from sqlalchemy.orm import Session

from app.models import (
    ContestProgress,
    ContestSlab,
    ContestWinner,
    Lead,
    LeadPurchase,
    LoanCase,
    PartnerContest,
    User,
)
from app.services.contest_notify import emit_event, ensure_channels

ADMIN_ROLES = {"admin", "ceo", "super_admin"}
PARTNER_ROLES = {"dsa", "affiliate"}
DISBURSED_STAGES = {"disbursed", "disbursed_confirmed", "collected"}

DRAFT_CONTESTS = [
    {
        "slug": "grand-reward-challenge-2027-secured",
        "title": "THE GRAND REWARD CHALLENGE 2027 — Secured Loans",
        "category": "secured",
        "products": ["Loan Against Property", "LAP", "Home Loan", "Secured Loan", "Mortgage"],
        "budget_amount": 11250000,
        "slabs": [
            {"label": "Slab 1", "target_value": 5000000, "reward_title": "Domestic Escape", "reward_destination": "Goa", "reward_cost": 45000, "badge_key": "goa"},
            {"label": "Slab 2", "target_value": 10000000, "reward_title": "Desert Discovery", "reward_destination": "Dubai", "reward_cost": 85000, "badge_key": "dubai"},
            {"label": "Slab 3", "target_value": 15000000, "reward_title": "Island Retreat", "reward_destination": "Bali", "reward_cost": 110000, "badge_key": "bali"},
            {"label": "Slab 4", "target_value": 25000000, "reward_title": "City Lights", "reward_destination": "Singapore", "reward_cost": 140000, "badge_key": "singapore"},
            {"label": "Slab 5", "target_value": 40000000, "reward_title": "Signature Journey", "reward_destination": "Europe", "reward_cost": 225000, "badge_key": "europe"},
        ],
    },
    {
        "slug": "grand-reward-challenge-2027-used-car",
        "title": "THE GRAND REWARD CHALLENGE 2027 — Used Car Loans",
        "category": "used_car",
        "products": ["Used Car Loan", "Used Car", "Car Loan"],
        "budget_amount": 11250000,
        "slabs": [
            {"label": "Slab 1", "target_value": 2500000, "reward_title": "Domestic Escape", "reward_destination": "Goa", "reward_cost": 45000, "badge_key": "goa"},
            {"label": "Slab 2", "target_value": 5000000, "reward_title": "Desert Discovery", "reward_destination": "Dubai", "reward_cost": 85000, "badge_key": "dubai"},
            {"label": "Slab 3", "target_value": 7500000, "reward_title": "Island Retreat", "reward_destination": "Bali", "reward_cost": 110000, "badge_key": "bali"},
            {"label": "Slab 4", "target_value": 12500000, "reward_title": "City Lights", "reward_destination": "Singapore", "reward_cost": 140000, "badge_key": "singapore"},
            {"label": "Slab 5", "target_value": 20000000, "reward_title": "Signature Journey", "reward_destination": "Europe", "reward_cost": 225000, "badge_key": "europe"},
        ],
    },
]


def _today() -> str:
    return date.today().isoformat()


def product_name(lead: Lead | None) -> str:
    if not lead:
        return ""
    return str(lead.product_subtype or lead.loan_type or "")


def product_matches(contest: PartnerContest, lead: Lead | None) -> bool:
    products = [str(item).strip().lower() for item in (contest.products or []) if str(item).strip()]
    if not products:
        return True
    name = product_name(lead).strip().lower()
    if not name:
        return False
    return any(token in name or name in token for token in products)


def _in_window(day: str, start: str, end: str) -> bool:
    if start and day and day < start:
        return False
    if end and day and day > end:
        return False
    return True


def _pdd_cleared(purchase: LeadPurchase, case: LoanCase | None, contest: PartnerContest) -> bool:
    stage = (contest.pdd_stage or "collected").strip().lower()
    if (purchase.pipeline_stage or "").lower() == stage:
        return True
    if case and (case.stage or "").lower() == stage:
        return True
    return False


def ensure_defaults(db: Session) -> list[PartnerContest]:
    ensure_channels(db)
    rows = []
    for spec in DRAFT_CONTESTS:
        row = db.query(PartnerContest).filter(PartnerContest.slug == spec["slug"]).first()
        if not row:
            row = PartnerContest(
                id=uuid4(),
                slug=spec["slug"],
                title=spec["title"],
                status="draft",
                start_on="2027-01-01",
                end_on="2027-03-31",
                products=spec["products"],
                category=spec["category"],
                pdd_deadline="2027-04-15",
                winner_announce_on="2027-04-30",
                travel_start="2027-05-01",
                travel_end="2027-06-30",
                qualifier_target=50,
                require_pdd=True,
                pdd_stage="collected",
                budget_amount=spec["budget_amount"],
                terms=(
                    "Draft contest. Qualification uses disbursed business in the contest window. "
                    "PDD must be cleared by 15 April 2027. Winner announcement 30 April 2027. "
                    "Travel May–June 2027. Target 50 qualifiers, subject to final approval. "
                    "Slabs and reward costs stay unpublished until authorized business approval."
                ),
                rules={
                    "metric": "disbursement_amount",
                    "require_pdd": True,
                    "qualifier_target": 50,
                    "approval_required": True,
                    "draft_note": "Destination slabs and reward costs are draft configuration pending business approval.",
                },
            )
            db.add(row)
            db.flush()
        existing = db.query(ContestSlab).filter(ContestSlab.contest_id == row.id).count()
        if existing == 0:
            for index, slab in enumerate(spec["slabs"], start=1):
                db.add(
                    ContestSlab(
                        id=uuid4(),
                        contest_id=row.id,
                        label=slab["label"],
                        metric="disbursement_amount",
                        target_value=slab["target_value"],
                        reward_title=slab["reward_title"],
                        reward_destination=slab["reward_destination"],
                        reward_cost=slab["reward_cost"],
                        badge_key=slab["badge_key"],
                        qualifier_cap=50,
                        sort_order=index,
                    )
                )
        rows.append(row)
    db.flush()
    return rows


def slabs_for(db: Session, contest_id) -> list[ContestSlab]:
    return (
        db.query(ContestSlab)
        .filter(ContestSlab.contest_id == contest_id)
        .order_by(ContestSlab.sort_order.asc(), ContestSlab.target_value.asc())
        .all()
    )


def measure_partner(db: Session, contest: PartnerContest, user: User) -> dict:
    purchases = db.query(LeadPurchase).filter(LeadPurchase.buyer_user_id == user.id).all()
    lead_ids = [row.lead_id for row in purchases] or [uuid4()]
    leads = {row.id: row for row in db.query(Lead).filter(Lead.id.in_(lead_ids)).all()}
    cases = {
        row.lead_purchase_id: row
        for row in db.query(LoanCase).filter(LoanCase.partner_user_id == user.id, LoanCase.lead_purchase_id.isnot(None)).all()
    }
    disbursed = 0.0
    files = 0
    pending_files = 0
    pending_amount = 0.0
    for purchase in purchases:
        lead = leads.get(purchase.lead_id)
        if not product_matches(contest, lead):
            continue
        day = purchase.updated_at.date().isoformat() if purchase.updated_at else ""
        if not _in_window(day, contest.start_on, contest.end_on):
            continue
        closed = bool(purchase.converted) or (purchase.pipeline_stage or "") in DISBURSED_STAGES
        if not closed:
            continue
        amount = float(purchase.deal_value or 0)
        case = cases.get(purchase.id)
        if contest.require_pdd and not _pdd_cleared(purchase, case, contest):
            pending_files += 1
            pending_amount += amount
            if contest.pdd_deadline and _today() > contest.pdd_deadline:
                continue
            continue
        files += 1
        disbursed += amount
    slabs = slabs_for(db, contest.id)
    current = None
    nxt = None
    for slab in slabs:
        if disbursed >= float(slab.target_value or 0):
            current = slab
        elif nxt is None:
            nxt = slab
    target = float((nxt or current).target_value) if (nxt or current) else 0
    percent = round((disbursed / target) * 100, 1) if target else 0
    badges = [slab.badge_key for slab in slabs if slab.badge_key and disbursed >= float(slab.target_value or 0)]
    status = "tracking"
    if pending_files:
        status = "pending_pdd"
    if current:
        status = "qualified"
    return {
        "disbursed_amount": round(disbursed, 2),
        "qualified_files": files,
        "pending_pdd_files": pending_files,
        "pending_pdd_amount": round(pending_amount, 2),
        "current_slab": current,
        "next_slab": nxt,
        "qualification_percent": min(percent, 100) if slabs else 0,
        "remaining_target": max(0.0, target - disbursed) if target else 0,
        "badges": badges,
        "status": status,
        "slabs": slabs,
    }


def _progress_out(row: ContestProgress, user: User | None = None, slabs: dict | None = None) -> dict:
    current = (slabs or {}).get(row.current_slab_id)
    nxt = (slabs or {}).get(row.next_slab_id)
    return {
        "user_id": str(row.user_id),
        "name": (user.full_name if user else "") or "Partner",
        "dsa_id": (user.dsa_id if user else "") or "",
        "disbursed_amount": float(row.disbursed_amount or 0),
        "qualified_files": int(row.qualified_files or 0),
        "pending_pdd_files": int(row.pending_pdd_files or 0),
        "pending_pdd_amount": float(row.pending_pdd_amount or 0),
        "qualification_percent": float(row.qualification_percent or 0),
        "rank": int(row.rank or 0),
        "status": row.status,
        "badges": row.badges or [],
        "current_slab": current.label if current else "",
        "current_reward": current.reward_title if current else "",
        "current_destination": current.reward_destination if current else "",
        "next_reward": nxt.reward_title if nxt else "",
        "next_destination": nxt.reward_destination if nxt else "",
        "remaining_target": max(0.0, float((nxt or current).target_value) - float(row.disbursed_amount or 0)) if (nxt or current) else 0,
    }


def recompute_contest(db: Session, contest: PartnerContest, notify: bool = True) -> list[ContestProgress]:
    partners = db.query(User).filter(User.role.in_(tuple(PARTNER_ROLES)), User.is_active.is_(True)).all()
    slabs = {slab.id: slab for slab in slabs_for(db, contest.id)}
    previous = {
        row.user_id: row
        for row in db.query(ContestProgress).filter(ContestProgress.contest_id == contest.id).all()
    }
    measured = []
    for partner in partners:
        stats = measure_partner(db, contest, partner)
        measured.append((partner, stats))
    measured.sort(key=lambda item: (-item[1]["disbursed_amount"], -item[1]["qualified_files"], (item[0].full_name or "").lower()))
    qualifier_cap = int(contest.qualifier_target or 50)
    qualified_seen = 0
    rows = []
    for index, (partner, stats) in enumerate(measured, start=1):
        status = stats["status"]
        if status == "qualified":
            qualified_seen += 1
            if qualifier_cap and qualified_seen > qualifier_cap:
                status = "waitlist"
        row = previous.get(partner.id)
        old_status = row.status if row else ""
        old_slab = row.current_slab_id if row else None
        old_badges = set(row.badges or []) if row else set()
        old_amount = float(row.disbursed_amount or 0) if row else 0
        if not row:
            row = ContestProgress(id=uuid4(), contest_id=contest.id, user_id=partner.id)
            db.add(row)
        row.disbursed_amount = stats["disbursed_amount"]
        row.qualified_files = stats["qualified_files"]
        row.pending_pdd_files = stats["pending_pdd_files"]
        row.pending_pdd_amount = stats["pending_pdd_amount"]
        row.current_slab_id = stats["current_slab"].id if stats["current_slab"] else None
        row.next_slab_id = stats["next_slab"].id if stats["next_slab"] else None
        row.qualification_percent = stats["qualification_percent"]
        row.rank = index
        row.status = status
        row.badges = stats["badges"]
        rows.append(row)
        if not notify:
            continue
        values = {
            "name": partner.full_name or "Partner",
            "amount": f"₹{stats['disbursed_amount']:,.0f}",
            "contest": contest.title,
            "reward": stats["current_slab"].reward_title if stats["current_slab"] else "",
            "destination": stats["current_slab"].reward_destination if stats["current_slab"] else "",
            "badge": (stats["badges"][-1] if stats["badges"] else ""),
            "files": stats["pending_pdd_files"],
            "deadline": contest.pdd_deadline,
            "status": status,
        }
        if stats["disbursed_amount"] > old_amount:
            emit_event(db, contest_id=contest.id, partner=partner, event_key="achievement", values=values)
        if stats["pending_pdd_files"] and old_status != "pending_pdd":
            emit_event(db, contest_id=contest.id, partner=partner, event_key="pending_pdd", values=values)
        new_badges = set(stats["badges"]) - old_badges
        if new_badges:
            emit_event(db, contest_id=contest.id, partner=partner, event_key="badge_unlock", values=values)
        if stats["current_slab"] and stats["current_slab"].id != old_slab:
            emit_event(db, contest_id=contest.id, partner=partner, event_key="reward_upgrade" if old_slab else "qualification", values=values)
        if status == "qualified":
            winner = (
                db.query(ContestWinner)
                .filter(ContestWinner.contest_id == contest.id, ContestWinner.user_id == partner.id)
                .first()
            )
            if not winner:
                db.add(
                    ContestWinner(
                        id=uuid4(),
                        contest_id=contest.id,
                        user_id=partner.id,
                        slab_id=stats["current_slab"].id if stats["current_slab"] else None,
                        status="pending",
                        reward_cost=float(stats["current_slab"].reward_cost or 0) if stats["current_slab"] else 0,
                    )
                )
    db.flush()
    return rows


def recompute_all(db: Session, notify: bool = True) -> None:
    ensure_defaults(db)
    for contest in db.query(PartnerContest).all():
        recompute_contest(db, contest, notify=notify)
    db.commit()


def contest_payload(db: Session, contest: PartnerContest, user: User | None = None, include_draft_rules: bool = False) -> dict:
    published = contest.status == "published"
    show_rules = published or include_draft_rules
    slabs = slabs_for(db, contest.id) if show_rules else []
    payload = {
        "id": str(contest.id),
        "slug": contest.slug,
        "title": contest.title,
        "status": contest.status,
        "category": contest.category,
        "start_on": contest.start_on,
        "end_on": contest.end_on,
        "pdd_deadline": contest.pdd_deadline if show_rules else "",
        "winner_announce_on": contest.winner_announce_on if show_rules else "",
        "travel_start": contest.travel_start if show_rules else "",
        "travel_end": contest.travel_end if show_rules else "",
        "qualifier_target": contest.qualifier_target if show_rules else 0,
        "require_pdd": contest.require_pdd,
        "products": contest.products or [],
        "terms": contest.terms if show_rules else "Contest rules are published only after admin approval.",
        "rules_published": published,
        "budget_amount": float(contest.budget_amount or 0) if include_draft_rules else 0,
        "rules": contest.rules or {},
    }
    if show_rules:
        payload["slabs"] = [
            {
                "id": str(slab.id),
                "label": slab.label,
                "metric": slab.metric,
                "target_value": float(slab.target_value or 0),
                "reward_title": slab.reward_title,
                "reward_destination": slab.reward_destination,
                "reward_cost": float(slab.reward_cost or 0) if include_draft_rules else 0,
                "badge_key": slab.badge_key,
                "sort_order": slab.sort_order,
            }
            for slab in slabs
        ]
    if user and user.role in PARTNER_ROLES and published:
        progress = (
            db.query(ContestProgress)
            .filter(ContestProgress.contest_id == contest.id, ContestProgress.user_id == user.id)
            .first()
        )
        slab_map = {slab.id: slab for slab in slabs_for(db, contest.id)}
        if progress:
            payload["achievement"] = _progress_out(progress, user, slab_map)
        else:
            stats = measure_partner(db, contest, user)
            payload["achievement"] = {
                "disbursed_amount": stats["disbursed_amount"],
                "qualified_files": stats["qualified_files"],
                "pending_pdd_files": stats["pending_pdd_files"],
                "qualification_percent": stats["qualification_percent"],
                "remaining_target": stats["remaining_target"],
                "current_slab": stats["current_slab"].label if stats["current_slab"] else "",
                "reward_status": stats["status"],
                "next_reward": stats["next_slab"].reward_title if stats["next_slab"] else "",
                "badges": stats["badges"],
                "slabs": payload.get("slabs") or [],
            }
        if "achievement" in payload and "slabs" not in payload["achievement"]:
            payload["achievement"]["slabs"] = payload.get("slabs") or []
            payload["achievement"]["reward_status"] = payload["achievement"].get("status") or payload["achievement"].get("reward_status")
    return payload


def command_centre(db: Session) -> dict:
    ensure_defaults(db)
    contests = db.query(PartnerContest).order_by(PartnerContest.created_at.asc()).all()
    items = []
    liability = 0.0
    budget = 0.0
    pending_winners = 0
    for contest in contests:
        progress = db.query(ContestProgress).filter(ContestProgress.contest_id == contest.id).all()
        winners = db.query(ContestWinner).filter(ContestWinner.contest_id == contest.id).all()
        qualified = [row for row in progress if row.status == "qualified"]
        pending = [row for row in winners if row.status == "pending"]
        approved = [row for row in winners if row.status == "approved"]
        contest_liability = sum(float(row.reward_cost or 0) for row in pending + approved)
        liability += contest_liability
        budget += float(contest.budget_amount or 0)
        pending_winners += len(pending)
        items.append(
            {
                **contest_payload(db, contest, include_draft_rules=True),
                "participants": len(progress),
                "qualified": len(qualified),
                "pending_pdd": sum(1 for row in progress if row.pending_pdd_files),
                "pending_winners": len(pending),
                "approved_winners": len(approved),
                "liability": round(contest_liability, 2),
            }
        )
    return {
        "contests": items,
        "budget_amount": round(budget, 2),
        "liability": round(liability, 2),
        "remaining_budget": round(budget - liability, 2),
        "pending_winners": pending_winners,
        "draft_locked": all(row.status == "draft" for row in contests if row.slug.startswith("grand-reward-challenge-2027")),
    }
