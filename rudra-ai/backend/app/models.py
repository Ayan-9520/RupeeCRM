from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy import Boolean, DateTime, Float, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.types import JSON

from app.db import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def new_id() -> str:
    return str(uuid.uuid4())


class User(Base):
    __tablename__ = "users"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    email: Mapped[str] = mapped_column(String(180), unique=True, nullable=False)
    full_name: Mapped[str] = mapped_column(String(160), nullable=False, default="Admin")
    password_hash: Mapped[str] = mapped_column(String(200), nullable=False)
    role: Mapped[str] = mapped_column(String(40), nullable=False, default="admin")
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)


class Setting(Base):
    __tablename__ = "settings"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, default=1)
    mode: Mapped[str] = mapped_column(String(40), nullable=False, default="supervised")
    paused: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)


class Lead(Base):
    __tablename__ = "leads"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    leadgen_id: Mapped[str] = mapped_column(String(80), unique=True, nullable=False)
    applicant_name: Mapped[str] = mapped_column(String(160), nullable=False, default="Meta Lead")
    phone: Mapped[str] = mapped_column(String(30), nullable=False, default="")
    email: Mapped[str] = mapped_column(String(180), nullable=False, default="")
    city: Mapped[str] = mapped_column(String(80), nullable=False, default="")
    product: Mapped[str] = mapped_column(String(40), nullable=False, default="lap")
    loan_amount: Mapped[float] = mapped_column(Float, nullable=False, default=0)
    monthly_income: Mapped[float] = mapped_column(Float, nullable=False, default=0)
    campaign_ext_id: Mapped[str] = mapped_column(String(80), nullable=False, default="")
    adset_id: Mapped[str] = mapped_column(String(80), nullable=False, default="")
    ad_id: Mapped[str] = mapped_column(String(80), nullable=False, default="")
    platform: Mapped[str] = mapped_column(String(40), nullable=False, default="facebook")
    source: Mapped[str] = mapped_column(String(40), nullable=False, default="meta")
    consent: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    opt_out: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    assigned_to: Mapped[str] = mapped_column(String(160), nullable=False, default="")
    score: Mapped[str] = mapped_column(String(20), nullable=False, default="cold")
    score_points: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    stage: Mapped[str] = mapped_column(String(40), nullable=False, default="received")
    payload: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class MetaEvent(Base):
    __tablename__ = "meta_events"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    event_key: Mapped[str] = mapped_column(String(120), unique=True, nullable=False)
    leadgen_id: Mapped[str] = mapped_column(String(80), nullable=False, default="")
    platform: Mapped[str] = mapped_column(String(40), nullable=False, default="facebook")
    status: Mapped[str] = mapped_column(String(40), nullable=False, default="stored")
    payload: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    error: Mapped[str] = mapped_column(Text, nullable=False, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Campaign(Base):
    __tablename__ = "campaigns"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    product: Mapped[str] = mapped_column(String(40), nullable=False, default="lap")
    platform: Mapped[str] = mapped_column(String(40), nullable=False, default="facebook")
    campaign_ext_id: Mapped[str] = mapped_column(String(80), nullable=False, default="")
    budget: Mapped[float] = mapped_column(Float, nullable=False, default=0)
    status: Mapped[str] = mapped_column(String(40), nullable=False, default="draft")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Knowledge(Base):
    __tablename__ = "knowledge"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    product: Mapped[str] = mapped_column(String(40), nullable=False, default="lap")
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False, default="")
    source_ref: Mapped[str] = mapped_column(String(200), nullable=False, default="")
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="draft")


class Conversation(Base):
    __tablename__ = "conversations"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    lead_id: Mapped[str] = mapped_column(String(36), nullable=False, default="")
    last_message: Mapped[str] = mapped_column(Text, nullable=False, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class DocumentJob(Base):
    __tablename__ = "document_jobs"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    lead_id: Mapped[str] = mapped_column(String(36), nullable=False, default="")
    product: Mapped[str] = mapped_column(String(40), nullable=False, default="lap")
    doc_slug: Mapped[str] = mapped_column(String(80), nullable=False, default="pan_card")
    file_name: Mapped[str] = mapped_column(String(200), nullable=False, default="")
    status: Mapped[str] = mapped_column(String(40), nullable=False, default="uploaded")
    extracted_text: Mapped[str] = mapped_column(Text, nullable=False, default="")
    authenticity_claimed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)


class LenderPolicy(Base):
    __tablename__ = "lender_policies"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    lender_name: Mapped[str] = mapped_column(String(160), nullable=False)
    product: Mapped[str] = mapped_column(String(40), nullable=False, default="lap")
    min_income: Mapped[float] = mapped_column(Float, nullable=False, default=0)
    max_foir: Mapped[float] = mapped_column(Float, nullable=False, default=50)
    max_ltv: Mapped[float] = mapped_column(Float, nullable=False, default=60)
    source_ref: Mapped[str] = mapped_column(String(200), nullable=False, default="")
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="draft")


class Expense(Base):
    __tablename__ = "expenses"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    category: Mapped[str] = mapped_column(String(40), nullable=False, default="ads")
    amount: Mapped[float] = mapped_column(Float, nullable=False, default=0)
    note: Mapped[str] = mapped_column(String(240), nullable=False, default="")
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="pending")
    paid: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)


class Task(Base):
    __tablename__ = "tasks"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    command_text: Mapped[str] = mapped_column(Text, nullable=False)
    intent: Mapped[str] = mapped_column(String(60), nullable=False, default="unknown")
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="queued")
    result: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Approval(Base):
    __tablename__ = "approvals"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    task_id: Mapped[str] = mapped_column(String(36), nullable=False, default="")
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="pending")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Audit(Base):
    __tablename__ = "audit"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    action: Mapped[str] = mapped_column(String(80), nullable=False)
    detail: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class CallLog(Base):
    __tablename__ = "call_logs"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    lead_id: Mapped[str] = mapped_column(String(36), nullable=False)
    disposition: Mapped[str] = mapped_column(String(40), nullable=False, default="")
    placed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class WaDraft(Base):
    __tablename__ = "wa_drafts"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    lead_id: Mapped[str] = mapped_column(String(36), nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False, default="")
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="pending")
    sent: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
