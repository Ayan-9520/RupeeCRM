"""Public website contest promotion. Draft and unpublished contests stay hidden."""

from __future__ import annotations

from datetime import date
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models import ContestAnalyticsEvent, ContestEvent, PartnerContest
from app.services.contest_engine import LIVE_STATUSES, contest_payload, ensure_defaults, slabs_for

router = APIRouter(prefix="/api/public/contests", tags=["public-contests"])

DEFAULT_PROMO = {
    "strip_text": "The Grand Reward Challenge 2027 — Explore Exciting Travel Rewards.",
    "popup_enabled": True,
    "popup_delay_seconds": 5,
    "popup_frequency_hours": 24,
    "floating_trophy": True,
    "popup_pages": ["/", "/contests", "/partners", "/about"],
    "strip_enabled": True,
    "banner_enabled": True,
    "cta_text": "Explore Contest",
    "cta_destination": "/contests",
    "display_from": "",
    "display_to": "",
    "display_priority": 1,
    "public_leaderboard": False,
    "mobile_banner": True,
    "destination_images": [],
    "promo_video": "",
}


class VisitIn(BaseModel):
    path: str = Field(default="/contests", max_length=160)
    slug: str = Field(default="", max_length=80)
    source: str = Field(default="website", max_length=40)
    event_key: str = Field(default="page_view", max_length=40)
    device: str = Field(default="unknown", max_length=20)


def _today() -> str:
    return date.today().isoformat()


def _promo(contest: PartnerContest) -> dict:
    promo = dict(DEFAULT_PROMO)
    stored = (contest.rules or {}).get("website_promo") or {}
    if isinstance(stored, dict):
        promo.update({key: stored[key] for key in stored if key in DEFAULT_PROMO or key == "strip_text"})
    today = _today()
    if promo.get("display_from") and today < str(promo.get("display_from")):
        promo["strip_enabled"] = False
        promo["banner_enabled"] = False
        promo["popup_enabled"] = False
    if promo.get("display_to") and today > str(promo.get("display_to")):
        promo["strip_enabled"] = False
        promo["banner_enabled"] = False
        promo["popup_enabled"] = False
    return promo


def _live_website_contests(db: Session) -> list[PartnerContest]:
    ensure_defaults(db)
    today = _today()
    rows = (
        db.query(PartnerContest)
        .filter(PartnerContest.status.in_(tuple(LIVE_STATUSES)), PartnerContest.website_visible.is_(True))
        .order_by(PartnerContest.created_at.asc())
        .all()
    )
    visible = []
    for row in rows:
        if row.start_on and today < row.start_on:
            continue
        if row.end_on and today > row.end_on:
            continue
        visible.append(row)
    visible.sort(key=lambda item: int(_promo(item).get("display_priority") or 1))
    return visible


def _public_payload(db: Session, contest: PartnerContest) -> dict:
    payload = contest_payload(db, contest, include_draft_rules=False)
    slabs = []
    for slab in slabs_for(db, contest.id):
        slabs.append(
            {
                "label": slab.label,
                "target_value": float(slab.target_value or 0),
                "reward_title": slab.reward_title,
                "reward_destination": slab.reward_destination,
                "travellers": int(slab.travellers or 0),
                "reward_kind": slab.reward_kind or "travel",
                "min_value": float(slab.min_value or 0),
                "max_value": float(slab.max_value or 0),
                "voucher_amount": float(slab.voucher_amount or 0),
                "voucher_quantity": int(slab.voucher_quantity or 0),
            }
        )
    return {
        "id": payload["id"],
        "slug": payload["slug"],
        "title": payload["title"],
        "category": payload["category"],
        "tagline": payload["tagline"],
        "description": payload["description"],
        "travel_package": payload["travel_package"],
        "start_on": payload["start_on"],
        "end_on": payload["end_on"],
        "pdd_deadline": payload["pdd_deadline"],
        "winner_announce_on": payload["winner_announce_on"],
        "travel_start": payload["travel_start"],
        "travel_end": payload["travel_end"],
        "products": payload["products"],
        "terms": payload["terms"],
        "require_pdd": payload["require_pdd"],
        "slabs": slabs,
        "promo": _promo(contest),
    }


@router.get("")
def list_public_contests(db: Session = Depends(get_db)) -> dict:
    rows = _live_website_contests(db)
    db.commit()
    items = [_public_payload(db, row) for row in rows]
    promo = items[0]["promo"] if items else DEFAULT_PROMO
    return {
        "items": items,
        "published": len(items),
        "promo": promo,
        "message": "" if items else "No published contests",
    }


@router.get("/{slug}")
def read_public_contest(slug: str, db: Session = Depends(get_db)) -> dict:
    rows = _live_website_contests(db)
    db.commit()
    contest = next((row for row in rows if row.slug == slug or str(row.id) == slug), None)
    if not contest:
        raise HTTPException(status_code=404, detail="Contest not found")
    return _public_payload(db, contest)


@router.post("/visit")
def record_visit(body: VisitIn, db: Session = Depends(get_db)) -> dict:
    rows = _live_website_contests(db)
    contest = next((row for row in rows if row.slug == body.slug), rows[0] if rows else None)
    if not contest:
        db.commit()
        return {"stored": False}
    db.add(
        ContestEvent(
            id=uuid4(),
            contest_id=contest.id,
            user_id=None,
            event_key="website_visit",
            title="Website contest visit",
            body=body.path[:160],
            payload={"path": body.path[:160], "slug": body.slug, "source": body.source, "event_key": body.event_key},
        )
    )
    db.add(
        ContestAnalyticsEvent(
            id=uuid4(),
            contest_id=contest.id,
            event_key=(body.event_key or "page_view")[:40],
            path=body.path[:160],
            source=body.source[:40],
            device=body.device[:20],
        )
    )
    db.commit()
    return {"stored": True}
