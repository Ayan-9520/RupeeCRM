"""Configurable DSA contest qualification engine. Draft rules stay unpublished."""

from __future__ import annotations

from datetime import date, datetime, timezone
from uuid import uuid4

from sqlalchemy.orm import Session

from app.models import (
    ContestCalcLog,
    ContestConfigRevision,
    ContestProgress,
    ContestSlab,
    ContestWinner,
    Lead,
    LeadPurchase,
    LoanCase,
    PartnerApplication,
    PartnerContest,
    User,
)
from app.services.contest_notify import emit_event, ensure_channels, process_due
from app.services.loan_cases import disbursed_base

ADMIN_ROLES = {"admin", "ceo", "super_admin"}
PARTNER_ROLES = {"dsa", "affiliate"}
DISBURSED_STAGES = {"disbursed", "disbursed_confirmed", "collected"}
CANCELLED_STAGES = {"rejected", "cancelled"}
DEFAULT_BADGES = [
    {"key": "rising_star", "name": "Rising Star", "kind": "percent", "threshold": 25},
    {"key": "bronze_achiever", "name": "Bronze Achiever", "kind": "percent", "threshold": 50},
    {"key": "silver_achiever", "name": "Silver Achiever", "kind": "percent", "threshold": 75},
    {"key": "gold_achiever", "name": "Gold Achiever", "kind": "percent", "threshold": 90},
    {"key": "contest_champion", "name": "Contest Champion", "kind": "milestone"},
    {"key": "elite_partner", "name": "Elite Partner", "kind": "highest_slab"},
    {"key": "grand_reward_winner", "name": "Grand Reward Winner", "kind": "approved_winner"},
]
LIVE_STATUSES = {"published", "active"}
CONFIG_STATUSES = {"draft", "published", "active", "paused", "closed", "finalized"}
LEGACY_DESTINATIONS = {"goa", "dubai", "bali", "europe"}
TAGLINE = "Dream. Perform. Explore."
TRAVEL_PACKAGE = "3 Nights and 4 Days, including approved airfare and accommodation."

DRAFT_CONTESTS = [
    {
        "slug": "grand-reward-challenge-2027-secured",
        "title": "THE GRAND REWARD CHALLENGE 2027 — Secured Loans",
        "category": "secured",
        "products": ["Loan Against Property", "LAP", "Home Loan", "Secured Loan", "Mortgage"],
        "budget_amount": 11250000,
        "slabs": [
            {"label": "Slab 1", "target_value": 100000000, "reward_title": "Kerala Escape", "reward_destination": "Kerala", "reward_cost": 30000, "badge_key": "kerala", "travellers": 1, "reward_kind": "travel"},
            {"label": "Slab 2", "target_value": 150000000, "reward_title": "Phuket Krabi", "reward_destination": "Phuket/Krabi", "reward_cost": 50000, "badge_key": "phuket", "travellers": 1, "reward_kind": "travel"},
            {"label": "Slab 3", "target_value": 250000000, "reward_title": "Phuket Krabi Duo", "reward_destination": "Phuket/Krabi", "reward_cost": 90000, "badge_key": "phuket-duo", "travellers": 2, "reward_kind": "travel"},
            {"label": "Slab 4", "target_value": 350000000, "reward_title": "Tashkent Journey", "reward_destination": "Tashkent", "reward_cost": 120000, "badge_key": "tashkent", "travellers": 2, "reward_kind": "travel"},
            {"label": "Slab 5", "target_value": 500000000, "reward_title": "Singapore Journey", "reward_destination": "Singapore", "reward_cost": 180000, "badge_key": "singapore", "travellers": 2, "reward_kind": "travel"},
        ],
    },
    {
        "slug": "grand-reward-challenge-2027-used-car",
        "title": "THE GRAND REWARD CHALLENGE 2027 — Used Car Loans",
        "category": "used_car",
        "products": ["Used Car Loan", "Used Car", "Car Loan"],
        "budget_amount": 2000000,
        "slabs": [
            {"label": "Voucher 1", "target_value": 7500000, "min_value": 7500000, "max_value": 9900000, "reward_title": "Gift Voucher", "reward_destination": "Gift Voucher", "reward_cost": 5000, "badge_key": "voucher-75", "travellers": 0, "reward_kind": "voucher", "voucher_amount": 5000, "voucher_quantity": 1},
            {"label": "Slab 1", "target_value": 10000000, "reward_title": "Kerala Escape", "reward_destination": "Kerala", "reward_cost": 30000, "badge_key": "kerala", "travellers": 1, "reward_kind": "travel"},
            {"label": "Slab 2", "target_value": 20000000, "reward_title": "Phuket Krabi", "reward_destination": "Phuket/Krabi", "reward_cost": 50000, "badge_key": "phuket", "travellers": 1, "reward_kind": "travel"},
            {"label": "Slab 3", "target_value": 50000000, "reward_title": "Phuket Krabi Duo", "reward_destination": "Phuket/Krabi", "reward_cost": 90000, "badge_key": "phuket-duo", "travellers": 2, "reward_kind": "travel"},
            {"label": "Slab 4", "target_value": 70000000, "reward_title": "Tashkent Journey", "reward_destination": "Tashkent", "reward_cost": 120000, "badge_key": "tashkent", "travellers": 2, "reward_kind": "travel"},
            {"label": "Slab 5", "target_value": 100000000, "reward_title": "Singapore Journey", "reward_destination": "Singapore", "reward_cost": 180000, "badge_key": "singapore", "travellers": 2, "reward_kind": "travel"},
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


def _pdd_cleared(purchase: LeadPurchase | None, case: LoanCase | None, contest: PartnerContest) -> bool:
    stage = (contest.pdd_stage or "collected").strip().lower()
    if purchase and (purchase.pipeline_stage or "").lower() == stage:
        return True
    if case and (case.stage or "").lower() == stage:
        return True
    return False


def _slab_from_spec(contest_id, slab: dict, index: int) -> ContestSlab:
    return ContestSlab(
        id=uuid4(),
        contest_id=contest_id,
        label=slab["label"],
        metric="disbursement_amount",
        target_value=slab["target_value"],
        reward_title=slab["reward_title"],
        reward_destination=slab["reward_destination"],
        reward_cost=slab["reward_cost"],
        badge_key=slab["badge_key"],
        qualifier_cap=50,
        sort_order=index,
        travellers=int(slab.get("travellers") or 0),
        reward_kind=str(slab.get("reward_kind") or "travel"),
        min_value=float(slab.get("min_value") or slab["target_value"] or 0),
        max_value=float(slab.get("max_value") or 0),
        voucher_amount=float(slab.get("voucher_amount") or 0),
        voucher_quantity=int(slab.get("voucher_quantity") or 0),
        voucher_code=str(slab.get("voucher_code") or ""),
    )


def _needs_launch_refresh(slabs: list[ContestSlab]) -> bool:
    if not slabs:
        return True
    destinations = {str(slab.reward_destination or "").strip().lower() for slab in slabs}
    return bool(destinations & LEGACY_DESTINATIONS)


def record_revision(db: Session, contest: PartnerContest, actor_id, action: str) -> None:
    db.add(
        ContestConfigRevision(
            id=uuid4(),
            contest_id=contest.id,
            actor_id=actor_id,
            action=action,
            snapshot=contest_payload(db, contest, include_draft_rules=True),
        )
    )


def ensure_defaults(db: Session) -> list[PartnerContest]:
    ensure_channels(db)
    rows = []
    terms = (
        "Qualification uses disbursed business in the contest window. "
        "PDD must be cleared by 15 April 2027. Winner announcement 30 April 2027. "
        "Travel May–June 2027. Target 50 qualifiers. "
        "Travel package: 3 Nights and 4 Days, including approved airfare and accommodation. "
        "Reward slabs follow the published contest configuration."
    )
    for spec in DRAFT_CONTESTS:
        row = db.query(PartnerContest).filter(PartnerContest.slug == spec["slug"]).first()
        created = False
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
                terms=terms,
                tagline=TAGLINE,
                description=spec["title"],
                travel_package=TRAVEL_PACKAGE,
                website_visible=False,
                mobile_visible=False,
                rules={
                    "metric": "disbursement_amount",
                    "require_pdd": True,
                    "qualifier_target": 50,
                    "approval_required": True,
                    "allow_overlap": False,
                    "cumulative_rewards": False,
                    "badges": DEFAULT_BADGES,
                    "website_promo": {
                        "strip_text": "The Grand Reward Challenge 2027 — Explore Exciting Travel Rewards.",
                        "popup_enabled": True,
                        "popup_delay_seconds": 5,
                        "popup_frequency_hours": 24,
                        "floating_trophy": True,
                        "popup_pages": ["/", "/contests", "/partners", "/about"],
                    },
                    "tagline": TAGLINE,
                    "draft_note": "Launch contests stay draft until authorized business approval.",
                },
            )
            db.add(row)
            db.flush()
            created = True
        else:
            row.tagline = row.tagline or TAGLINE
            row.travel_package = row.travel_package or TRAVEL_PACKAGE
            row.description = row.description or spec["title"]
            rules = dict(row.rules or {})
            rules.setdefault("allow_overlap", False)
            rules.setdefault("cumulative_rewards", False)
            rules.setdefault("badges", DEFAULT_BADGES)
            rules.setdefault(
                "website_promo",
                {
                    "strip_text": "The Grand Reward Challenge 2027 — Explore Exciting Travel Rewards.",
                    "popup_enabled": True,
                    "popup_delay_seconds": 5,
                    "popup_frequency_hours": 24,
                    "floating_trophy": True,
                    "popup_pages": ["/", "/contests", "/partners", "/about"],
                },
            )
            row.rules = rules
        existing = slabs_for(db, row.id)
        if created or _needs_launch_refresh(existing):
            for slab in existing:
                db.delete(slab)
            db.flush()
            for index, slab in enumerate(spec["slabs"], start=1):
                db.add(_slab_from_spec(row.id, slab, index))
            row.status = "draft"
            row.website_visible = False
            row.mobile_visible = False
            row.budget_amount = spec["budget_amount"]
            row.terms = terms
            row.tagline = TAGLINE
            row.travel_package = TRAVEL_PACKAGE
        rows.append(row)
    for contest in db.query(PartnerContest).all():
        rules = dict(contest.rules or {})
        rules.setdefault("allow_overlap", False)
        rules.setdefault("cumulative_rewards", False)
        rules.setdefault("badges", DEFAULT_BADGES)
        rules.setdefault(
            "website_promo",
            {
                "strip_text": "The Grand Reward Challenge 2027 — Explore Exciting Travel Rewards.",
                "popup_enabled": True,
                "popup_delay_seconds": 5,
                "popup_frequency_hours": 24,
                "floating_trophy": True,
                "popup_pages": ["/", "/contests", "/partners", "/about"],
            },
        )
        contest.rules = rules
    db.flush()
    return rows


def slabs_for(db: Session, contest_id) -> list[ContestSlab]:
    return (
        db.query(ContestSlab)
        .filter(ContestSlab.contest_id == contest_id)
        .order_by(ContestSlab.sort_order.asc(), ContestSlab.target_value.asc())
        .all()
    )


def _rules(contest: PartnerContest) -> dict:
    rules = dict(contest.rules or {})
    rules.setdefault("allow_overlap", False)
    rules.setdefault("cumulative_rewards", False)
    rules.setdefault("badges", DEFAULT_BADGES)
    return rules


def _partner_category(db: Session, user: User) -> str:
    application = (
        db.query(PartnerApplication)
        .filter((PartnerApplication.email == user.email) | (PartnerApplication.generated_dsa_id == (user.dsa_id or "")))
        .first()
    )
    return str((application.dsa_type if application else "") or user.role or "").strip().lower()


def _category_matches(db: Session, contest: PartnerContest, user: User) -> bool:
    wanted = [str(item).strip().lower() for item in (contest.eligible_partner_categories or []) if str(item).strip()]
    if not wanted:
        return True
    category = _partner_category(db, user)
    return category in wanted or user.role.lower() in wanted


def _lender_name(case: LoanCase | None, lead: Lead | None) -> str:
    if case and case.bank_name:
        return str(case.bank_name)
    details = (lead.product_details or {}) if lead else {}
    business = details.get("business") if isinstance(details, dict) else {}
    if isinstance(business, dict):
        applied = business.get("applied_to") or business.get("selected_lenders") or []
        if isinstance(applied, list) and applied:
            return str(applied[0])
    return ""


def _lender_matches(contest: PartnerContest, case: LoanCase | None, lead: Lead | None) -> bool:
    wanted = [str(item).strip().lower() for item in (contest.eligible_lenders or []) if str(item).strip()]
    if not wanted:
        return True
    name = _lender_name(case, lead).strip().lower()
    if not name:
        return False
    return any(token in name or name in token for token in wanted)


def _product_text(lead: Lead | None, case: LoanCase | None) -> str:
    return (product_name(lead) or (case.loan_type if case else "") or "").strip().lower()


def _product_score(contest: PartnerContest, lead: Lead | None, case: LoanCase | None) -> int:
    products = [str(item).strip().lower() for item in (contest.products or []) if str(item).strip()]
    name = _product_text(lead, case)
    if not products:
        return 1 if name or not contest.products else 0
    if not name:
        return 0
    scores = [len(token) for token in products if token in name or name in token]
    return max(scores) if scores else 0


def _file_matches(db: Session, contest: PartnerContest, user: User, lead: Lead | None, case: LoanCase | None) -> bool:
    if not _category_matches(db, contest, user):
        return False
    if _product_score(contest, lead, case) <= 0 and contest.products:
        return False
    return _lender_matches(contest, case, lead)


def _cancelled(purchase: LeadPurchase | None, case: LoanCase | None) -> bool:
    if purchase and (purchase.pipeline_stage or "").strip().lower() in CANCELLED_STAGES:
        return True
    if case and ((case.flag or "").strip().lower() == "cancelled" or (case.stage or "").strip().lower() in CANCELLED_STAGES):
        return True
    return False


def _is_disbursed(purchase: LeadPurchase | None, case: LoanCase | None) -> bool:
    if _cancelled(purchase, case):
        return False
    if case:
        return (case.stage or "").strip().lower() in DISBURSED_STAGES
    if not purchase:
        return False
    return bool(purchase.converted) or (purchase.pipeline_stage or "") in DISBURSED_STAGES


def _file_amount(purchase: LeadPurchase | None, case: LoanCase | None) -> float:
    if case:
        return float(disbursed_base(case) or 0)
    return float((purchase.deal_value if purchase else 0) or 0)


def _file_day(purchase: LeadPurchase | None, case: LoanCase | None) -> str:
    if case:
        dates = []
        for line in case.disbursements or []:
            if isinstance(line, dict):
                day = str(line.get("date") or "")[:10]
                if len(day) == 10:
                    dates.append(day)
        if dates:
            return max(dates)
        if case.updated_at:
            return case.updated_at.date().isoformat()
    if purchase and purchase.updated_at:
        return purchase.updated_at.date().isoformat()
    return ""


def _claiming_contest(db: Session, user: User, lead: Lead | None, case: LoanCase | None, contests: list[PartnerContest]) -> PartnerContest | None:
    exclusive = []
    for contest in contests:
        if _rules(contest).get("allow_overlap"):
            continue
        if not _file_matches(db, contest, user, lead, case):
            continue
        exclusive.append(contest)
    if not exclusive:
        return None
    exclusive.sort(
        key=lambda row: (
            -_product_score(row, lead, case),
            row.created_at.isoformat() if row.created_at else "",
            row.slug or "",
        )
    )
    return exclusive[0]


def _partner_files(db: Session, user: User) -> list[tuple[LeadPurchase | None, LoanCase | None, Lead | None]]:
    purchases = db.query(LeadPurchase).filter(LeadPurchase.buyer_user_id == user.id).all()
    lead_ids = [row.lead_id for row in purchases] or [uuid4()]
    leads = {row.id: row for row in db.query(Lead).filter(Lead.id.in_(lead_ids)).all()}
    cases = db.query(LoanCase).filter(LoanCase.partner_user_id == user.id).all()
    by_purchase = {row.lead_purchase_id: row for row in cases if row.lead_purchase_id}
    seen_cases = set()
    files = []
    for purchase in purchases:
        case = by_purchase.get(purchase.id)
        if case:
            seen_cases.add(case.id)
        files.append((purchase, case, leads.get(purchase.lead_id)))
    leftover_ids = [row.lead_purchase_id for row in cases if row.lead_purchase_id and row.id not in seen_cases]
    leftover_purchases = {
        row.id: row
        for row in db.query(LeadPurchase).filter(LeadPurchase.id.in_(leftover_ids or [uuid4()])).all()
    } if leftover_ids else {}
    leftover_leads = {}
    if leftover_purchases:
        leftover_leads = {
            row.id: row
            for row in db.query(Lead).filter(Lead.id.in_([item.lead_id for item in leftover_purchases.values()])).all()
        }
    for case in cases:
        if case.id in seen_cases:
            continue
        purchase = leftover_purchases.get(case.lead_purchase_id) if case.lead_purchase_id else None
        lead = leftover_leads.get(purchase.lead_id) if purchase else None
        files.append((purchase, case, lead))
    return files


def _badge_catalog(contest: PartnerContest) -> list[dict]:
    catalog = _rules(contest).get("badges") or DEFAULT_BADGES
    return [item for item in catalog if isinstance(item, dict) and item.get("key")]


def _earn_badges(
    contest: PartnerContest,
    slabs: list[ContestSlab],
    disbursed: float,
    current: ContestSlab | None,
    winner_status: str,
    previous_dates: dict,
) -> tuple[list[str], dict]:
    travel_slabs = [slab for slab in slabs if (slab.reward_kind or "travel") != "voucher"]
    first_target = float(travel_slabs[0].target_value or 0) if travel_slabs else 0
    highest = travel_slabs[-1] if travel_slabs else None
    percent = round((disbursed / first_target) * 100, 1) if first_target else 0
    earned = []
    dates = dict(previous_dates or {})
    today = _today()
    for slab in slabs:
        if not slab.badge_key:
            continue
        if (slab.reward_kind or "travel") == "voucher":
            low = float(slab.min_value or slab.target_value or 0)
            high = float(slab.max_value or 0)
            unlocked = disbursed >= low and (high <= 0 or disbursed <= high)
        else:
            unlocked = disbursed >= float(slab.target_value or 0)
        if unlocked:
            earned.append(slab.badge_key)
    for badge in _badge_catalog(contest):
        key = str(badge.get("key"))
        kind = str(badge.get("kind") or "")
        unlocked = False
        if kind == "percent":
            unlocked = percent >= float(badge.get("threshold") or 0)
        elif kind == "milestone":
            unlocked = current is not None
        elif kind == "highest_slab":
            unlocked = bool(highest and current and current.id == highest.id)
        elif kind == "approved_winner":
            unlocked = winner_status == "approved"
        if unlocked:
            earned.append(key)
    unique = []
    for key in earned:
        if key not in unique:
            unique.append(key)
            dates.setdefault(key, today)
    for key in list(dates):
        if key not in unique:
            dates.pop(key, None)
    return unique, dates


def measure_partner(db: Session, contest: PartnerContest, user: User, previous: ContestProgress | None = None) -> dict:
    contests = db.query(PartnerContest).all()
    winner = (
        db.query(ContestWinner)
        .filter(ContestWinner.contest_id == contest.id, ContestWinner.user_id == user.id)
        .first()
    )
    disbursed = 0.0
    files = 0
    pending_files = 0
    pending_amount = 0.0
    counted = []
    excluded = []
    seen = set()
    allow_overlap = bool(_rules(contest).get("allow_overlap"))
    for purchase, case, lead in _partner_files(db, user):
        file_key = str(case.id) if case else (str(purchase.id) if purchase else "")
        if not file_key or file_key in seen:
            excluded.append({"id": file_key, "reason": "duplicate"})
            continue
        seen.add(file_key)
        if not _file_matches(db, contest, user, lead, case):
            continue
        if not allow_overlap:
            owner = _claiming_contest(db, user, lead, case, contests)
            if owner and owner.id != contest.id:
                excluded.append({"id": file_key, "reason": "overlap", "contest": owner.slug})
                continue
        if _cancelled(purchase, case):
            excluded.append(
                {
                    "id": file_key,
                    "reason": "cancelled",
                    "amount": round(_file_amount(purchase, case), 2),
                    "purchase_id": str(purchase.id) if purchase else "",
                    "case_id": str(case.id) if case else "",
                    "lender": _lender_name(case, lead),
                    "product": _product_text(lead, case),
                }
            )
            continue
        day = _file_day(purchase, case)
        if not _in_window(day, contest.start_on, contest.end_on):
            excluded.append({"id": file_key, "reason": "outside_window", "day": day})
            continue
        if not _is_disbursed(purchase, case):
            continue
        amount = _file_amount(purchase, case)
        source = "loan_case" if case else "purchase"
        file_meta = {
            "id": file_key,
            "purchase_id": str(purchase.id) if purchase else "",
            "case_id": str(case.id) if case else "",
            "amount": round(amount, 2),
            "day": day,
            "source": source,
            "stage": (case.stage if case else purchase.pipeline_stage) if (case or purchase) else "",
            "lender": _lender_name(case, lead),
            "product": _product_text(lead, case),
            "city": (lead.city if lead else "") or "",
        }
        if contest.require_pdd and not _pdd_cleared(purchase, case, contest):
            pending_files += 1
            pending_amount += amount
            excluded.append({**file_meta, "reason": "pending_pdd"})
            continue
        files += 1
        disbursed += amount
        counted.append(file_meta)
    slabs = slabs_for(db, contest.id)
    travel_slabs = [slab for slab in slabs if (slab.reward_kind or "travel") != "voucher"]
    current = None
    nxt = None
    for slab in travel_slabs:
        if disbursed >= float(slab.target_value or 0):
            current = slab
        elif nxt is None:
            nxt = slab
    target = float((nxt or current).target_value) if (nxt or current) else 0
    percent = round((disbursed / target) * 100, 1) if target else 0
    previous_dates = ((previous.calc or {}).get("badge_dates") if previous else {}) or {}
    badges, badge_dates = _earn_badges(contest, slabs, disbursed, current, winner.status if winner else "", previous_dates)
    status = "tracking"
    if pending_files:
        status = "pending_pdd"
    if current:
        status = "qualified"
    calc = {
        "source": "loan_case_disbursements",
        "computed_at": datetime.now(timezone.utc).isoformat(),
        "allow_overlap": allow_overlap,
        "cumulative_rewards": bool(_rules(contest).get("cumulative_rewards")),
        "counted": counted,
        "excluded": excluded,
        "badge_dates": badge_dates,
        "disbursed_amount": round(disbursed, 2),
        "status": status,
    }
    return {
        "disbursed_amount": round(disbursed, 2),
        "qualified_files": files,
        "pending_pdd_files": pending_files,
        "pending_pdd_amount": round(pending_amount, 2),
        "current_slab": current,
        "next_slab": nxt,
        "qualification_percent": min(percent, 100) if travel_slabs else 0,
        "remaining_target": max(0.0, target - disbursed) if target else 0,
        "badges": badges,
        "status": status,
        "slabs": slabs,
        "calc": calc,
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
        "previous_rank": int((row.calc or {}).get("previous_rank") or row.rank or 0),
        "rank_delta": int((row.calc or {}).get("rank_delta") or 0),
        "status": row.status,
        "badges": row.badges or [],
        "badge_dates": (row.calc or {}).get("badge_dates") or {},
        "calc_source": (row.calc or {}).get("source") or "",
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
        stats = measure_partner(db, contest, partner, previous.get(partner.id))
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
        old_percent = float(row.qualification_percent or 0) if row else 0
        old_pending = int(row.pending_pdd_files or 0) if row else 0
        old_rank = int(row.rank or 0) if row else 0
        kept_previous = int(((row.calc or {}).get("previous_rank") if row else 0) or 0)
        before = {
            "disbursed_amount": old_amount,
            "status": old_status,
            "badges": list(old_badges),
            "current_slab_id": str(old_slab) if old_slab else "",
            "qualified_files": int(row.qualified_files or 0) if row else 0,
        }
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
        calc = dict(stats.get("calc") or {})
        if old_rank and old_rank != index:
            calc["previous_rank"] = old_rank
        else:
            calc["previous_rank"] = kept_previous or old_rank or index
        calc["rank"] = index
        calc["rank_delta"] = int(calc["previous_rank"] or index) - index
        row.calc = calc
        after = {
            "disbursed_amount": float(stats["disbursed_amount"] or 0),
            "status": status,
            "badges": list(stats["badges"] or []),
            "current_slab_id": str(stats["current_slab"].id) if stats["current_slab"] else "",
            "qualified_files": int(stats["qualified_files"] or 0),
        }
        if before != after:
            db.add(
                ContestCalcLog(
                    id=uuid4(),
                    contest_id=contest.id,
                    user_id=partner.id,
                    action="recompute",
                    before=before,
                    after={**after, "counted": (stats.get("calc") or {}).get("counted") or [], "excluded": (stats.get("calc") or {}).get("excluded") or []},
                )
            )
        rows.append(row)
        if not notify or contest.status not in LIVE_STATUSES:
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
        new_percent = float(stats["qualification_percent"] or 0)
        for band in (25, 50, 75, 90):
            if old_percent < band <= new_percent:
                emit_event(
                    db,
                    contest_id=contest.id,
                    partner=partner,
                    event_key=f"milestone_{band}",
                    values=values,
                    payload={"fingerprint": f"{contest.id}:{partner.id}:milestone_{band}"},
                )
        if stats["pending_pdd_files"] and old_status != "pending_pdd":
            emit_event(db, contest_id=contest.id, partner=partner, event_key="pending_pdd", values=values)
        if old_pending and not stats["pending_pdd_files"]:
            emit_event(db, contest_id=contest.id, partner=partner, event_key="pdd_cleared", values=values)
        if old_status and old_status != status:
            emit_event(db, contest_id=contest.id, partner=partner, event_key="status_change", values=values)
        new_badges = set(stats["badges"]) - old_badges
        if new_badges:
            emit_event(db, contest_id=contest.id, partner=partner, event_key="badge_unlock", values=values)
        if stats["current_slab"] and stats["current_slab"].id != old_slab:
            emit_event(db, contest_id=contest.id, partner=partner, event_key="reward_upgrade" if old_slab else "qualification", values=values)
        winner = (
            db.query(ContestWinner)
            .filter(ContestWinner.contest_id == contest.id, ContestWinner.user_id == partner.id)
            .first()
        )
        if status == "qualified":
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
            elif winner.status == "pending":
                winner.slab_id = stats["current_slab"].id if stats["current_slab"] else None
                winner.reward_cost = float(stats["current_slab"].reward_cost or 0) if stats["current_slab"] else 0
            elif winner.status == "reversed":
                winner.status = "pending"
                winner.slab_id = stats["current_slab"].id if stats["current_slab"] else None
                winner.reward_cost = float(stats["current_slab"].reward_cost or 0) if stats["current_slab"] else 0
                winner.notes = "Qualification restored after CRM recalculation."
        elif winner and winner.status == "pending":
            winner.status = "reversed"
            winner.reward_cost = 0
            winner.notes = "Qualification reversed after CRM disbursement, cancellation, or PDD change."
    db.flush()
    return rows


def recompute_all(db: Session, notify: bool = True) -> None:
    ensure_defaults(db)
    for contest in db.query(PartnerContest).all():
        recompute_contest(db, contest, notify=notify)
    process_due(db)
    db.commit()


def refresh_partner_contests(db: Session, user_id=None) -> None:
    """Recalculate contest progress after a CRM disbursement or stage change. Never publishes."""
    try:
        ensure_defaults(db)
        contests = db.query(PartnerContest).all()
        for contest in contests:
            recompute_contest(db, contest, notify=False)
        db.commit()
    except Exception:
        db.rollback()


def contest_payload(db: Session, contest: PartnerContest, user: User | None = None, include_draft_rules: bool = False) -> dict:
    published = contest.status in LIVE_STATUSES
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
        "tagline": contest.tagline or TAGLINE,
        "description": contest.description if show_rules else "",
        "travel_package": contest.travel_package if show_rules else "",
        "eligible_lenders": contest.eligible_lenders or [],
        "eligible_partner_categories": contest.eligible_partner_categories or [],
        "website_visible": bool(contest.website_visible) if include_draft_rules else bool(contest.website_visible and published),
        "mobile_visible": bool(contest.mobile_visible) if include_draft_rules else bool(contest.mobile_visible and published),
        "rules_published": published,
        "budget_amount": float(contest.budget_amount or 0) if include_draft_rules else 0,
        "rules": contest.rules or {} if include_draft_rules else {"badges": _badge_catalog(contest)},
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
                "travellers": int(slab.travellers or 0),
                "reward_kind": slab.reward_kind or "travel",
                "min_value": float(slab.min_value or 0),
                "max_value": float(slab.max_value or 0),
                "voucher_amount": float(slab.voucher_amount or 0),
                "voucher_quantity": int(slab.voucher_quantity or 0),
                "voucher_code": slab.voucher_code if include_draft_rules else "",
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
        payload["engagement"] = partner_engagement(db, contest, user, payload)
    return payload


def partner_engagement(db: Session, contest: PartnerContest, user: User, payload: dict) -> dict:
    achievement = payload.get("achievement") or {}
    progress = (
        db.query(ContestProgress)
        .filter(ContestProgress.contest_id == contest.id, ContestProgress.user_id == user.id)
        .first()
    )
    counted = ((progress.calc or {}).get("counted") if progress else []) or []
    products: dict[str, float] = {}
    for row in counted:
        key = str(row.get("product") or "Other")
        products[key] = round(products.get(key, 0) + float(row.get("amount") or 0), 2)
    disbursed = float(achievement.get("disbursed_amount") or 0)
    winner = (
        db.query(ContestWinner)
        .filter(ContestWinner.contest_id == contest.id, ContestWinner.user_id == user.id)
        .first()
    )
    winner_status = winner.status if winner else ""
    journey = []
    next_open = True
    for slab in payload.get("slabs") or []:
        kind = str(slab.get("reward_kind") or "travel")
        target = float(slab.get("target_value") or 0)
        if kind == "voucher":
            low = float(slab.get("min_value") or target)
            high = float(slab.get("max_value") or 0)
            reached = disbursed >= low and (high <= 0 or disbursed <= high)
        else:
            reached = disbursed >= target
        if winner_status == "approved" and reached:
            state = "approved"
        elif reached:
            state = "reached"
        elif next_open:
            state = "in_progress"
            next_open = False
        else:
            state = "locked"
        if reached and winner_status in {"pending", "provisional"}:
            state = "provisional"
        journey.append(
            {
                "id": slab.get("id"),
                "destination": slab.get("reward_destination"),
                "title": slab.get("reward_title"),
                "target_value": target,
                "reward_kind": kind,
                "state": state,
                "travellers": slab.get("travellers") or 0,
                "voucher_amount": slab.get("voucher_amount") or 0,
            }
        )
    earned = set(achievement.get("badges") or [])
    dates = achievement.get("badge_dates") or {}
    catalog = []
    for badge in _badge_catalog(contest):
        key = str(badge.get("key"))
        catalog.append(
            {
                "key": key,
                "name": badge.get("name") or key,
                "kind": badge.get("kind") or "",
                "threshold": badge.get("threshold") or 0,
                "earned": key in earned,
                "earned_on": dates.get(key) or "",
            }
        )
    history = [
        {"key": key, "earned_on": dates.get(key) or "", "name": next((item["name"] for item in catalog if item["key"] == key), key)}
        for key in (achievement.get("badges") or [])
    ]
    return {
        "products": [{"product": name, "amount": amount} for name, amount in sorted(products.items(), key=lambda item: item[1], reverse=True)],
        "journey": journey,
        "badges": catalog,
        "history": history,
        "pdd_status": "cleared" if int(achievement.get("pending_pdd_files") or 0) == 0 else "pending",
        "winner_status": winner_status,
        "qualified_files": int(achievement.get("qualified_files") or 0),
    }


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


def partner_profile(db: Session, user: User | None) -> dict:
    if not user:
        return {"city": "", "state": "", "region": "", "category": "", "rm_id": "", "rm_name": ""}
    application = (
        db.query(PartnerApplication)
        .filter((PartnerApplication.user_id == user.id) | (PartnerApplication.email == user.email) | (PartnerApplication.generated_dsa_id == (user.dsa_id or "")))
        .first()
    )
    rm = db.query(User).filter(User.id == user.rm1_user_id).first() if user.rm1_user_id else None
    city = (application.city if application else "") or ""
    state = (application.state if application else "") or ""
    return {
        "city": city,
        "state": state,
        "region": state or city,
        "category": str((application.dsa_type if application else "") or user.role or ""),
        "rm_id": str(user.rm1_user_id) if user.rm1_user_id else "",
        "rm_name": (rm.full_name if rm else "") or "",
    }


def near_band(percent: float, status: str) -> str:
    if status == "qualified":
        return ""
    if percent >= 90:
        return "90"
    if percent >= 75:
        return "75"
    if percent >= 50:
        return "50"
    return ""


def _sum_reason(calc: dict, reason: str) -> float:
    return round(sum(float(item.get("amount") or 0) for item in (calc.get("excluded") or []) if item.get("reason") == reason), 2)


def board_row(db: Session, contest: PartnerContest, row: ContestProgress, partner: User | None, slabs: dict, viewer: User | None = None) -> dict:
    current = slabs.get(row.current_slab_id)
    nxt = slabs.get(row.next_slab_id)
    profile = partner_profile(db, partner)
    admin = bool(viewer and viewer.role in ADMIN_ROLES)
    own = bool(viewer and partner and viewer.id == partner.id)
    remaining = max(0.0, float((nxt or current).target_value) - float(row.disbursed_amount or 0)) if (nxt or current) else 0
    return {
        "user_id": str(row.user_id) if admin else "",
        "rank": int(row.rank or 0),
        "previous_rank": int((row.calc or {}).get("previous_rank") or row.rank or 0),
        "rank_delta": int((row.calc or {}).get("rank_delta") or 0),
        "name": (partner.full_name if partner else "") or "Partner",
        "dsa_id": ((partner.dsa_id if partner else "") or "") if admin or own else "",
        "disbursed_amount": float(row.disbursed_amount or 0),
        "qualified_files": int(row.qualified_files or 0),
        "pending_pdd_files": int(row.pending_pdd_files or 0),
        "qualification_percent": float(row.qualification_percent or 0),
        "remaining_target": remaining,
        "status": row.status,
        "badges": row.badges or [],
        "reward": current.reward_title if current else "",
        "destination": current.reward_destination if current else "",
        "next_reward": nxt.reward_title if nxt else "",
        "next_destination": nxt.reward_destination if nxt else "",
        "city": profile["city"] if admin else "",
        "region": profile["region"] if admin else "",
        "category": profile["category"] if admin else "",
        "rm_id": profile["rm_id"] if admin else "",
        "rm_name": profile["rm_name"] if admin else "",
        "is_self": own,
        "near_band": near_band(float(row.qualification_percent or 0), row.status),
        "contest_id": str(contest.id),
        "contest": contest.title,
    }


def matrix_row(db: Session, contest: PartnerContest, row: ContestProgress, partner: User | None, slabs: dict, winner: ContestWinner | None, last_event: str = "") -> dict:
    payload = board_row(db, contest, row, partner, slabs, partner)
    payload["user_id"] = str(row.user_id)
    payload["dsa_id"] = (partner.dsa_id if partner else "") or ""
    calc = row.calc or {}
    current = slabs.get(row.current_slab_id)
    nxt = slabs.get(row.next_slab_id)
    reversed_amount = _sum_reason(calc, "cancelled")
    pending_amount = float(row.pending_pdd_amount or 0)
    eligible = float(row.disbursed_amount or 0)
    payload.update(
        {
            "city": partner_profile(db, partner)["city"],
            "region": partner_profile(db, partner)["region"],
            "category": partner_profile(db, partner)["category"],
            "rm_id": partner_profile(db, partner)["rm_id"],
            "rm_name": partner_profile(db, partner)["rm_name"],
            "products": contest.products or [],
            "total_business": round(eligible + pending_amount + reversed_amount, 2),
            "eligible_business": eligible,
            "reversed_business": reversed_amount,
            "pending_pdd_amount": pending_amount,
            "current_reward": current.reward_title if current else "",
            "next_reward": nxt.reward_title if nxt else "",
            "pdd_cleared": int(row.pending_pdd_files or 0) == 0,
            "eligibility": "eligible" if eligible or pending_amount else "tracking",
            "provisional_qualification": row.status == "qualified",
            "final_qualification": bool(winner and winner.status == "approved"),
            "reward_cost": float(winner.reward_cost or 0) if winner else float(current.reward_cost or 0) if current else 0,
            "approval_status": winner.status if winner else "",
            "notification_status": last_event or "none",
            "counted": calc.get("counted") or [],
            "excluded": calc.get("excluded") or [],
        }
    )
    return payload


def row_matches(item: dict, filters: dict) -> bool:
    status = str(filters.get("status") or "").strip().lower()
    if status and str(item.get("status") or "").lower() != status:
        return False
    city = str(filters.get("city") or "").strip().lower()
    if city and city not in str(item.get("city") or "").lower():
        return False
    region = str(filters.get("region") or "").strip().lower()
    if region and region not in str(item.get("region") or "").lower():
        return False
    category = str(filters.get("category") or "").strip().lower()
    if category and category not in str(item.get("category") or "").lower():
        return False
    rm_id = str(filters.get("rm_id") or "").strip()
    if rm_id and str(item.get("rm_id") or "") != rm_id:
        return False
    near = str(filters.get("near") or "").strip()
    if near and str(item.get("near_band") or "") != near:
        return False
    product = str(filters.get("product") or "").strip().lower()
    lender = str(filters.get("lender") or "").strip().lower()
    date_from = str(filters.get("date_from") or "").strip()
    date_to = str(filters.get("date_to") or "").strip()
    files = list(item.get("counted") or []) + [row for row in (item.get("excluded") or []) if row.get("reason") in {"pending_pdd", "cancelled"}]
    if product and not any(product in str(row.get("product") or "").lower() or str(row.get("product") or "").lower() in product for row in files):
        products = [str(value).lower() for value in (item.get("products") or [])]
        if not any(product in value or value in product for value in products):
            return False
    if lender and not any(lender in str(row.get("lender") or "").lower() for row in files):
        return False
    if date_from or date_to:
        days = [str(row.get("day") or "") for row in files if row.get("day")]
        if not days:
            return False
        if date_from and all(day < date_from for day in days):
            return False
        if date_to and all(day > date_to for day in days):
            return False
    return True
