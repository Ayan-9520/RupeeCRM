"""Stored business-channel attribution. Unknown sources stay unclassified."""

from __future__ import annotations

from sqlalchemy import event

from app.models import Lead, LoanCase

KNOWN_CHANNELS = {"rudra_direct", "human_direct", "dsa_partner", "unclassified"}
HUMAN_SOURCES = {"self", "self business", "direct", "sales", "human", "zsm", "asm"}
DSA_LEAD_SOURCES = {"partner_referral", "connector", "dsa", "partner"}
DSA_CASE_SOURCES = {"connector", "dsa", "partner"}


def lead_channel(source: str | None) -> str:
    value = (source or "").strip().lower()
    if "rudra" in value:
        return "rudra_direct"
    if value in HUMAN_SOURCES:
        return "human_direct"
    if value in DSA_LEAD_SOURCES:
        return "dsa_partner"
    return "unclassified"


def channel_bucket(lead_source: str | None, partner_user_id) -> str:
    source = (lead_source or "").strip().lower()
    if "rudra" in source:
        return "rudra_direct"
    if source in HUMAN_SOURCES:
        return "human_direct"
    if partner_user_id or source in DSA_CASE_SOURCES:
        return "dsa_partner"
    return "unclassified"


def stored_or_computed(stored: str | None, fallback: str) -> str:
    value = (stored or "").strip()
    if value in KNOWN_CHANNELS:
        return value
    return fallback if fallback in KNOWN_CHANNELS else "unclassified"


@event.listens_for(Lead, "before_insert")
def _stamp_lead_insert(_mapper, _connection, target: Lead) -> None:
    target.business_channel = lead_channel(target.source)


@event.listens_for(Lead, "before_update")
def _stamp_lead_update(_mapper, _connection, target: Lead) -> None:
    target.business_channel = lead_channel(target.source)


@event.listens_for(LoanCase, "before_insert")
def _stamp_case_insert(_mapper, _connection, target: LoanCase) -> None:
    target.business_channel = channel_bucket(target.lead_source, target.partner_user_id)


@event.listens_for(LoanCase, "before_update")
def _stamp_case_update(_mapper, _connection, target: LoanCase) -> None:
    target.business_channel = channel_bucket(target.lead_source, target.partner_user_id)
