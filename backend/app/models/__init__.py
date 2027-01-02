import uuid
from datetime import date, datetime

from sqlalchemy import Boolean, Date, DateTime, Float, ForeignKey, Integer, Numeric, String, Text, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.session import Base


class User(Base):
    __tablename__ = "users"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    full_name: Mapped[str] = mapped_column(String(120), nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(String(40), nullable=False, default="admin")
    phone: Mapped[str | None] = mapped_column(String(30), nullable=True)
    dsa_id: Mapped[str | None] = mapped_column(String(40), nullable=True, index=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    # Phase 2 — subscription
    plan_id: Mapped[str | None] = mapped_column(String(40), nullable=True, index=True)
    plan_cycle: Mapped[str | None] = mapped_column(String(20), nullable=True)
    plan_status: Mapped[str] = mapped_column(String(20), nullable=False, default="none")
    plan_started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    plan_ends_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    wallet_balance: Mapped[float] = mapped_column(Float, nullable=False, default=0)
    monthly_target_inr: Mapped[float | None] = mapped_column(Float, nullable=True)
    monthly_login_target_inr: Mapped[float | None] = mapped_column(Float, nullable=True)
    joining_credit_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    seat_owner_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), nullable=True, index=True
    )
    payout_bank: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    kyc_verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    finance_level: Mapped[str | None] = mapped_column(String(30), nullable=True)
    department: Mapped[str | None] = mapped_column(String(40), nullable=True)
    rm1_user_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    rm2_user_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    sales_grade: Mapped[str | None] = mapped_column(String(20), nullable=True, index=True)
    reports_to_user_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True, index=True)
    agreement_percent: Mapped[float | None] = mapped_column(Float, nullable=True)
    hr_profile: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class AuthSession(Base):
    """Refresh-token session. Web login still works with the access token alone."""

    __tablename__ = "auth_sessions"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    refresh_token_hash: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    device_label: Mapped[str] = mapped_column(String(120), nullable=False, default="")
    client: Mapped[str] = mapped_column(String(40), nullable=False, default="web")
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Lead(Base):
    __tablename__ = "leads"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    applicant_name: Mapped[str] = mapped_column(String(200), nullable=False)
    full_phone: Mapped[str] = mapped_column(String(30), nullable=False, index=True)
    masked_phone: Mapped[str] = mapped_column(String(30), nullable=False, default="")
    email: Mapped[str | None] = mapped_column(String(255), nullable=True)
    city: Mapped[str] = mapped_column(String(120), nullable=False, default="")
    state: Mapped[str | None] = mapped_column(String(120), nullable=True)
    loan_amount: Mapped[float] = mapped_column(Float, nullable=False, default=0)
    monthly_income: Mapped[float | None] = mapped_column(Float, nullable=True)
    employment_type: Mapped[str | None] = mapped_column(String(80), nullable=True)
    company_name: Mapped[str | None] = mapped_column(String(200), nullable=True)
    loan_type: Mapped[str] = mapped_column(String(40), nullable=False, default="personal")
    product_category: Mapped[str] = mapped_column(String(40), nullable=False, default="loan")
    product_subtype: Mapped[str | None] = mapped_column(String(80), nullable=True)
    product_type_id: Mapped[str | None] = mapped_column(String(80), nullable=True)
    status: Mapped[str] = mapped_column(String(40), nullable=False, default="available", index=True)
    score: Mapped[str] = mapped_column(String(20), nullable=False, default="cold")
    price: Mapped[float] = mapped_column(Float, nullable=False, default=0)
    source: Mapped[str | None] = mapped_column(String(80), nullable=True, index=True)
    business_channel: Mapped[str] = mapped_column(String(40), nullable=False, default="unclassified", index=True)
    utm_source: Mapped[str | None] = mapped_column(String(120), nullable=True)
    utm_medium: Mapped[str | None] = mapped_column(String(120), nullable=True)
    utm_campaign: Mapped[str | None] = mapped_column(String(120), nullable=True)
    is_marketplace: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    sale_available: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    phone_verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    fraud_risk: Mapped[str] = mapped_column(String(40), nullable=False, default="low")
    workspace_id: Mapped[str | None] = mapped_column(String(80), nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    product_details: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    quality_factors: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    quality_score: Mapped[int | None] = mapped_column(Integer, nullable=True)
    website_lead_id: Mapped[str | None] = mapped_column(String(120), nullable=True, index=True)
    raw_payload: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), index=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    @property
    def lead_grade(self) -> str:
        from app.services.lead_grades import grade_code

        return grade_code(self)

    @property
    def listing_type(self) -> str:
        from app.services.lead_grades import listing_type

        return listing_type(self)


DEFAULT_PIPELINE_STAGES = [
    "new",
    "contacted",
    "docs_collected",
    "bank_submitted",
    "sanctioned",
    "disbursed",
    "rejected",
]


class LeadPurchase(Base):
    __tablename__ = "lead_purchases"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    lead_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    buyer_user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    price_paid: Mapped[float] = mapped_column(Float, nullable=False, default=0)
    pipeline_stage: Mapped[str] = mapped_column(String(60), nullable=False, default="new", index=True)
    assigned_caller_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True, index=True)
    notes: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    next_followup_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    converted: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    deal_value: Mapped[float | None] = mapped_column(Float, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), index=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


PARTNER_STATUSES = ("pending", "under_review", "approved", "rejected")


class PartnerApplication(Base):
    """Website partner apply → CRM review → DSA login."""

    __tablename__ = "partner_applications"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    website_lead_id: Mapped[str] = mapped_column(String(80), unique=True, nullable=False, index=True)
    ref_code: Mapped[str | None] = mapped_column(String(40), nullable=True)
    dsa_type: Mapped[str | None] = mapped_column(String(40), nullable=True)
    full_name: Mapped[str] = mapped_column(String(200), nullable=False)
    phone: Mapped[str] = mapped_column(String(30), nullable=False, index=True)
    email: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    city: Mapped[str] = mapped_column(String(120), nullable=False, default="")
    state: Mapped[str | None] = mapped_column(String(120), nullable=True)
    status: Mapped[str] = mapped_column(String(40), nullable=False, default="pending", index=True)
    generated_dsa_id: Mapped[str | None] = mapped_column(String(40), nullable=True, index=True)
    rejection_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    internal_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    documents: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    user_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True, index=True)
    reviewed_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    raw_payload: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), index=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

CAREER_STATUSES = ("new", "shortlisted", "rejected")


class CareerApplication(Base):
    """Website career form. HR inbox for admin. Not a sales lead."""

    __tablename__ = "career_applications"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    website_lead_id: Mapped[str] = mapped_column(String(80), unique=True, nullable=False, index=True)
    full_name: Mapped[str] = mapped_column(String(200), nullable=False)
    phone: Mapped[str] = mapped_column(String(30), nullable=False, default="")
    email: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    position: Mapped[str] = mapped_column(String(160), nullable=False, default="")
    experience: Mapped[str] = mapped_column(String(80), nullable=False, default="")
    city: Mapped[str] = mapped_column(String(120), nullable=False, default="")
    message: Mapped[str] = mapped_column(Text, nullable=False, default="")
    current_role: Mapped[str] = mapped_column(String(160), nullable=False, default="")
    notice_period: Mapped[str] = mapped_column(String(40), nullable=False, default="")
    expected_salary: Mapped[str] = mapped_column(String(80), nullable=False, default="")
    source: Mapped[str] = mapped_column(String(80), nullable=False, default="")
    work_mode: Mapped[str] = mapped_column(String(40), nullable=False, default="")
    resume_url: Mapped[str] = mapped_column(Text, nullable=False, default="")
    status: Mapped[str] = mapped_column(String(40), nullable=False, default="new", index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), index=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class PartnerProfile(Base):
    """Public firm profile — Growth+ published; Pro can be directory_featured."""

    __tablename__ = "partner_profiles"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    owner_user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), unique=True, nullable=False, index=True)
    firm_name: Mapped[str] = mapped_column(String(200), nullable=False, default="")
    slug: Mapped[str] = mapped_column(String(80), unique=True, nullable=False, index=True)
    tagline: Mapped[str | None] = mapped_column(String(240), nullable=True)
    bio: Mapped[str | None] = mapped_column(Text, nullable=True)
    city: Mapped[str] = mapped_column(String(120), nullable=False, default="")
    state: Mapped[str | None] = mapped_column(String(120), nullable=True)
    phone: Mapped[str | None] = mapped_column(String(30), nullable=True)
    email: Mapped[str | None] = mapped_column(String(255), nullable=True)
    logo_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    cover_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    products: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    theme: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    published: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    directory_featured: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    suspended: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class VisitingCard(Base):
    """Digital visiting card per seat user."""

    __tablename__ = "visiting_cards"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), unique=True, nullable=False, index=True)
    designation: Mapped[str | None] = mapped_column(String(120), nullable=True)
    company_name: Mapped[str | None] = mapped_column(String(200), nullable=True)
    phone: Mapped[str | None] = mapped_column(String(30), nullable=True)
    email: Mapped[str | None] = mapped_column(String(255), nullable=True)
    whatsapp: Mapped[str | None] = mapped_column(String(30), nullable=True)
    website: Mapped[str | None] = mapped_column(String(300), nullable=True)
    city: Mapped[str | None] = mapped_column(String(120), nullable=True)
    photo_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    logo_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    products: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    theme: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    qr_target_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

class ProfileVisit(Base):
    """One counted open of a public partner profile. Refreshes in the same session do not add another row."""

    __tablename__ = "profile_visits"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    slug: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    partner_user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    session_key: Mapped[str] = mapped_column(String(80), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), index=True)


class PayoutRequest(Base):
    """Partner bank payout request — manual admin settle (no RazorpayX yet)."""

    __tablename__ = "payout_requests"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    amount: Mapped[float] = mapped_column(Numeric(14, 2), nullable=False)
    status: Mapped[str] = mapped_column(String(40), nullable=False, default="pending", index=True)
    bank_snapshot: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    rejection_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    utr: Mapped[str | None] = mapped_column(String(80), nullable=True)
    reviewed_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    stage: Mapped[str | None] = mapped_column(String(30), nullable=True, index=True)
    queried_stage: Mapped[str | None] = mapped_column(String(30), nullable=True)
    gst_amount: Mapped[float | None] = mapped_column(Numeric(14, 2), nullable=True)
    tds_amount: Mapped[float | None] = mapped_column(Numeric(14, 2), nullable=True)
    net_payable: Mapped[float | None] = mapped_column(Numeric(14, 2), nullable=True)
    payment_mode: Mapped[str | None] = mapped_column(String(20), nullable=True)
    payment_bank: Mapped[str | None] = mapped_column(String(120), nullable=True)
    payment_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    paid_amount: Mapped[float | None] = mapped_column(Numeric(14, 2), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), index=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())


class InvoiceApproval(Base):
    __tablename__ = "invoice_approvals"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    request_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    stage: Mapped[str] = mapped_column(String(30), nullable=False)
    action: Mapped[str] = mapped_column(String(20), nullable=False)
    comment: Mapped[str | None] = mapped_column(Text, nullable=True)
    actor_user_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    actor_name: Mapped[str | None] = mapped_column(String(200), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class AuditEvent(Base):
    """Append-only trust audit trail (Phase 7)."""

    __tablename__ = "audit_events"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    actor_user_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True, index=True)
    action: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    entity_type: Mapped[str | None] = mapped_column(String(60), nullable=True, index=True)
    entity_id: Mapped[str | None] = mapped_column(String(80), nullable=True, index=True)
    detail: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), index=True)


class CommissionSettings(Base):
    """Admin payout percent on disbursed cases. Default 1 until changed."""

    __tablename__ = "commission_settings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    rate_percent: Mapped[float] = mapped_column(Float, nullable=False, default=1)
    gst_percent: Mapped[float] = mapped_column(Float, nullable=False, default=18)
    tds_percent: Mapped[float] = mapped_column(Float, nullable=False, default=2)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())


class PayoutGrid(Base):
    """Approved lender rate for a product from a date. Does not rewrite old cases."""

    __tablename__ = "payout_grids"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    channel_name: Mapped[str] = mapped_column(String(160), nullable=False, index=True)
    product: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    effective_from: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    receivable_percent: Mapped[float] = mapped_column(Float, nullable=False)
    payable_percent: Mapped[float] = mapped_column(Float, nullable=False)
    note: Mapped[str] = mapped_column(Text, nullable=False, default="")
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="pending", index=True)
    created_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    approved_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class PayoutAdjustment(Base):
    """Case-only change. The grid stays as approved."""

    __tablename__ = "payout_adjustments"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    loan_case_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    deal_no: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    kind: Mapped[str] = mapped_column(String(30), nullable=False, default="subvention")
    subvention_points: Mapped[float] = mapped_column(Float, nullable=False, default=0)
    other_points: Mapped[float] = mapped_column(Float, nullable=False, default=0)
    payable_percent: Mapped[float | None] = mapped_column(Float, nullable=True)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    before_receivable: Mapped[float | None] = mapped_column(Float, nullable=True)
    before_payable: Mapped[float | None] = mapped_column(Float, nullable=True)
    after_receivable: Mapped[float | None] = mapped_column(Float, nullable=True)
    after_payable: Mapped[float | None] = mapped_column(Float, nullable=True)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="pending", index=True)
    created_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    approved_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class NetworkSettings(Base):
    """Admin-editable network levels and revenue share. Not hardcoded in payouts."""

    __tablename__ = "network_settings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    levels: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())


class LoanCase(Base):
    """Closure file. Bank commission in, connector payout out, company net left."""

    __tablename__ = "loan_cases"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    deal_no: Mapped[str] = mapped_column(String(40), unique=True, nullable=False, index=True)
    stage: Mapped[str] = mapped_column(String(40), nullable=False, default="draft", index=True)
    flag: Mapped[str] = mapped_column(String(40), nullable=False, default="")
    loan_type: Mapped[str] = mapped_column(String(40), nullable=False, default="LAP")
    lead_source: Mapped[str] = mapped_column(String(40), nullable=False, default="Connector")
    business_channel: Mapped[str] = mapped_column(String(40), nullable=False, default="unclassified", index=True)
    partner_code: Mapped[str] = mapped_column(String(40), nullable=False, default="")
    partner_name: Mapped[str] = mapped_column(String(200), nullable=False, default="")
    partner_user_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True, index=True)
    client_name: Mapped[str] = mapped_column(String(200), nullable=False, default="")
    client_phone: Mapped[str] = mapped_column(String(30), nullable=False, default="")
    project_name: Mapped[str] = mapped_column(String(200), nullable=False, default="")
    expected_sanction_on: Mapped[str] = mapped_column(String(20), nullable=False, default="")
    client_access: Mapped[str] = mapped_column(String(80), nullable=False, default="")
    loan_amount: Mapped[float] = mapped_column(Numeric(14, 2), nullable=False, default=0)
    sanctioned_amount: Mapped[float] = mapped_column(Numeric(14, 2), nullable=False, default=0)
    receivable_percent: Mapped[float] = mapped_column(Float, nullable=False, default=1.4)
    payable_percent: Mapped[float] = mapped_column(Float, nullable=False, default=90)
    loyalty_name: Mapped[str] = mapped_column(String(200), nullable=False, default="")
    loyalty_amount: Mapped[float] = mapped_column(Numeric(14, 2), nullable=False, default=0)
    application_no: Mapped[str] = mapped_column(String(80), nullable=False, default="")
    lan: Mapped[str] = mapped_column(String(80), nullable=False, default="")
    roi: Mapped[float] = mapped_column(Float, nullable=False, default=0)
    tenure_months: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    disbursements: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    bonus_name: Mapped[str] = mapped_column(String(120), nullable=False, default="")
    bonus_amount: Mapped[float] = mapped_column(Numeric(14, 2), nullable=False, default=0)
    lender_status: Mapped[str] = mapped_column(String(40), nullable=False, default="")
    paper_history: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    bonus_partner_percent: Mapped[float] = mapped_column(Float, nullable=False, default=0)
    bank_name: Mapped[str] = mapped_column(String(200), nullable=False, default="")
    lender_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True, index=True)
    product_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    branch_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    contact_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    scheme_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    bank_rm: Mapped[str] = mapped_column(String(120), nullable=False, default="")
    bank_rm_phone: Mapped[str] = mapped_column(String(30), nullable=False, default="")
    bankers: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    customer: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    stakeholders: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    submitted_by: Mapped[str] = mapped_column(String(120), nullable=False, default="")
    pod_pending: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    pod_remarks: Mapped[str] = mapped_column(Text, nullable=False, default="")
    counted: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    invoice_amount: Mapped[float] = mapped_column(Numeric(14, 2), nullable=False, default=0)
    collected_amount: Mapped[float] = mapped_column(Numeric(14, 2), nullable=False, default=0)
    payout_status: Mapped[str] = mapped_column(String(20), nullable=False, default="none")
    payout_note: Mapped[str] = mapped_column(Text, nullable=False, default="")
    sanction_letter_key: Mapped[str] = mapped_column(String(240), nullable=False, default="")
    sanction_letter_name: Mapped[str] = mapped_column(String(180), nullable=False, default="")
    bank_confirmation_key: Mapped[str] = mapped_column(String(240), nullable=False, default="")
    bank_confirmation_name: Mapped[str] = mapped_column(String(180), nullable=False, default="")
    owner_user_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True, index=True)
    lead_purchase_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True, unique=True)
    case_no: Mapped[int | None] = mapped_column(Integer, nullable=True, unique=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), index=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class CustomerProfile(Base):
    """One customer file per purchased lead. Owner is the purchase buyer, not the caller."""

    __tablename__ = "customer_profiles"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    lead_purchase_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, unique=True, index=True)
    lead_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    dsa_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    workspace_id: Mapped[str | None] = mapped_column(String(80), nullable=True)
    full_name: Mapped[str | None] = mapped_column(String(200), nullable=True)
    mobile: Mapped[str | None] = mapped_column(String(15), nullable=True)
    alternate_mobile: Mapped[str | None] = mapped_column(String(15), nullable=True)
    email: Mapped[str | None] = mapped_column(String(255), nullable=True)
    dob: Mapped[str | None] = mapped_column(String(20), nullable=True)
    gender: Mapped[str | None] = mapped_column(String(40), nullable=True)
    marital_status: Mapped[str | None] = mapped_column(String(40), nullable=True)
    father_name: Mapped[str | None] = mapped_column(String(200), nullable=True)
    mother_name: Mapped[str | None] = mapped_column(String(200), nullable=True)
    pan: Mapped[str | None] = mapped_column(String(10), nullable=True)
    aadhaar: Mapped[str | None] = mapped_column(String(12), nullable=True)
    education: Mapped[str | None] = mapped_column(String(80), nullable=True)
    residence_type: Mapped[str | None] = mapped_column(String(80), nullable=True)
    current_address: Mapped[str | None] = mapped_column(Text, nullable=True)
    permanent_address: Mapped[str | None] = mapped_column(Text, nullable=True)
    city: Mapped[str | None] = mapped_column(String(120), nullable=True)
    state: Mapped[str | None] = mapped_column(String(120), nullable=True)
    pincode: Mapped[str | None] = mapped_column(String(6), nullable=True)
    family_members: Mapped[int | None] = mapped_column(Integer, nullable=True)
    employment_type: Mapped[str | None] = mapped_column(String(80), nullable=True)
    company_name: Mapped[str | None] = mapped_column(String(200), nullable=True)
    business_name: Mapped[str | None] = mapped_column(String(200), nullable=True)
    designation: Mapped[str | None] = mapped_column(String(120), nullable=True)
    industry_type: Mapped[str | None] = mapped_column(String(120), nullable=True)
    monthly_income: Mapped[float | None] = mapped_column(Float, nullable=True)
    net_salary: Mapped[float | None] = mapped_column(Float, nullable=True)
    annual_turnover: Mapped[float | None] = mapped_column(Float, nullable=True)
    work_experience: Mapped[str | None] = mapped_column(String(80), nullable=True)
    business_vintage: Mapped[str | None] = mapped_column(String(80), nullable=True)
    salary_mode: Mapped[str | None] = mapped_column(String(40), nullable=True)
    gst_number: Mapped[str | None] = mapped_column(String(20), nullable=True)
    itr_filed: Mapped[str | None] = mapped_column(String(20), nullable=True)
    office_address: Mapped[str | None] = mapped_column(Text, nullable=True)
    profile_completion: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class CustomerBankAccount(Base):
    __tablename__ = "customer_bank_accounts"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    customer_profile_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    lead_purchase_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    dsa_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    bank_name: Mapped[str | None] = mapped_column(String(200), nullable=True)
    account_type: Mapped[str | None] = mapped_column(String(80), nullable=True)
    account_vintage: Mapped[str | None] = mapped_column(String(80), nullable=True)
    average_balance: Mapped[float | None] = mapped_column(Float, nullable=True)
    is_salary_account: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    emi_bounce_history: Mapped[str | None] = mapped_column(String(200), nullable=True)
    statement_available: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    is_primary: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)


class CustomerObligation(Base):
    __tablename__ = "customer_obligations"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    customer_profile_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    lead_purchase_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    dsa_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    loan_type: Mapped[str | None] = mapped_column(String(80), nullable=True)
    bank_name: Mapped[str | None] = mapped_column(String(200), nullable=True)
    emi: Mapped[float | None] = mapped_column(Float, nullable=True)
    outstanding_amount: Mapped[float | None] = mapped_column(Float, nullable=True)
    sanction_amount: Mapped[float | None] = mapped_column(Float, nullable=True)
    remaining_tenure: Mapped[int | None] = mapped_column(Integer, nullable=True)
    start_date: Mapped[str | None] = mapped_column(String(20), nullable=True)
    overdue_status: Mapped[str | None] = mapped_column(String(80), nullable=True)
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)


class CustomerCoApplicant(Base):
    __tablename__ = "customer_co_applicants"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    customer_profile_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    lead_purchase_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    dsa_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    relation: Mapped[str | None] = mapped_column(String(80), nullable=True)
    full_name: Mapped[str | None] = mapped_column(String(200), nullable=True)
    mobile: Mapped[str | None] = mapped_column(String(15), nullable=True)
    pan: Mapped[str | None] = mapped_column(String(10), nullable=True)
    aadhaar: Mapped[str | None] = mapped_column(String(12), nullable=True)
    employment_type: Mapped[str | None] = mapped_column(String(80), nullable=True)
    income: Mapped[float | None] = mapped_column(Float, nullable=True)
    obligations_summary: Mapped[str | None] = mapped_column(String(400), nullable=True)
    cibil_score: Mapped[int | None] = mapped_column(Integer, nullable=True)
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)


class CustomerLoanRequirement(Base):
    __tablename__ = "customer_loan_requirements"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    customer_profile_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    lead_purchase_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    dsa_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    product_type: Mapped[str | None] = mapped_column(String(80), nullable=True)
    loan_amount: Mapped[float | None] = mapped_column(Float, nullable=True)
    tenure_months: Mapped[int | None] = mapped_column(Integer, nullable=True)
    purpose: Mapped[str | None] = mapped_column(String(200), nullable=True)
    property_value: Mapped[float | None] = mapped_column(Float, nullable=True)
    has_existing_loan: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    balance_transfer: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    top_up_required: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    insurance_type: Mapped[str | None] = mapped_column(String(80), nullable=True)
    roi_percent: Mapped[float | None] = mapped_column(Float, nullable=True)
    extra_fields: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)


class CustomerDocument(Base):
    """One catalog slot per purchase. File bytes live on disk, not in this row."""

    __tablename__ = "customer_documents"
    __table_args__ = (UniqueConstraint("lead_purchase_id", "doc_slug", name="uq_customer_documents_purchase_slug"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    customer_profile_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    lead_purchase_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    lead_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    dsa_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    category: Mapped[str] = mapped_column(String(40), nullable=False)
    doc_slug: Mapped[str] = mapped_column(String(80), nullable=False)
    doc_label: Mapped[str] = mapped_column(String(120), nullable=False)
    file_name: Mapped[str | None] = mapped_column(String(200), nullable=True)
    storage_key: Mapped[str | None] = mapped_column(String(240), nullable=True)
    file_size: Mapped[int | None] = mapped_column(Integer, nullable=True)
    mime_type: Mapped[str | None] = mapped_column(String(80), nullable=True)
    status: Mapped[str] = mapped_column(String(40), nullable=False, default="pending")
    verification_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    comments: Mapped[str | None] = mapped_column(Text, nullable=True)
    uploaded_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    verified_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class CustomerDocumentEvent(Base):
    """History of uploads, status changes, and file removals."""

    __tablename__ = "customer_document_events"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    document_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    lead_purchase_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    action: Mapped[str] = mapped_column(String(40), nullable=False)
    status: Mapped[str | None] = mapped_column(String(40), nullable=True)
    file_name: Mapped[str | None] = mapped_column(String(200), nullable=True)
    actor_user_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class CustomerFollowup(Base):
    """Follow-up history. The purchase's next_followup_at remains the single scheduled time."""

    __tablename__ = "customer_followups"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    customer_profile_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    lead_purchase_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    lead_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    dsa_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    note_type: Mapped[str] = mapped_column(String(40), nullable=False, default="other")
    followup_date: Mapped[str | None] = mapped_column(String(10), nullable=True)
    followup_time: Mapped[str | None] = mapped_column(String(5), nullable=True)
    priority: Mapped[str] = mapped_column(String(20), nullable=False, default="medium")
    assigned_user_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    discussion_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    outcome: Mapped[str | None] = mapped_column(String(200), nullable=True)
    next_action: Mapped[str | None] = mapped_column(String(200), nullable=True)
    completed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class CustomerBankLogin(Base):
    """Lender login tracking. This is not a bank credential store."""

    __tablename__ = "customer_bank_logins"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    customer_profile_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    lead_purchase_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    lead_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    dsa_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    bank_name: Mapped[str | None] = mapped_column(String(120), nullable=True)
    product: Mapped[str | None] = mapped_column(String(120), nullable=True)
    login_date: Mapped[str | None] = mapped_column(String(10), nullable=True)
    login_amount: Mapped[float | None] = mapped_column(Float, nullable=True)
    roi_percent: Mapped[float | None] = mapped_column(Float, nullable=True)
    tenure_months: Mapped[int | None] = mapped_column(Integer, nullable=True)
    banker_name: Mapped[str | None] = mapped_column(String(120), nullable=True)
    banker_mobile: Mapped[str | None] = mapped_column(String(10), nullable=True)
    branch: Mapped[str | None] = mapped_column(String(120), nullable=True)
    login_status: Mapped[str] = mapped_column(String(40), nullable=False, default="draft")
    sanction_amount: Mapped[float | None] = mapped_column(Float, nullable=True)
    approved_amount: Mapped[float | None] = mapped_column(Float, nullable=True)
    rejection_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    processing_fees: Mapped[float | None] = mapped_column(Float, nullable=True)
    disbursal_status: Mapped[str | None] = mapped_column(String(80), nullable=True)
    expected_disbursal_date: Mapped[str | None] = mapped_column(String(10), nullable=True)
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class CustomerLosPipeline(Base):
    """One LOS stage record per purchase. Distinct from the lead-board pipeline."""

    __tablename__ = "customer_los_pipelines"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    customer_profile_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    lead_purchase_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, unique=True, index=True)
    lead_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    dsa_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    current_stage: Mapped[str] = mapped_column(String(40), nullable=False, default="lead_purchased")
    case_owner_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    assigned_rm_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    assigned_dsa_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    banker_name: Mapped[str | None] = mapped_column(String(120), nullable=True)
    banker_mobile: Mapped[str | None] = mapped_column(String(10), nullable=True)
    banker_email: Mapped[str | None] = mapped_column(String(255), nullable=True)
    priority: Mapped[str] = mapped_column(String(20), nullable=False, default="medium")
    sla_target_date: Mapped[str | None] = mapped_column(String(10), nullable=True)
    reminder_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_stage_changed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    last_stage_changed_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class CustomerPipelineHistory(Base):
    __tablename__ = "customer_pipeline_history"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    lead_purchase_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    from_stage: Mapped[str | None] = mapped_column(String(40), nullable=True)
    to_stage: Mapped[str] = mapped_column(String(40), nullable=False)
    changed_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    notes: Mapped[str | None] = mapped_column(String(500), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class CustomerLenderCase(Base):
    """A lender the case was sent to. Separate from bank-login tracking rows."""

    __tablename__ = "customer_lender_cases"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    customer_profile_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    lead_purchase_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    lead_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    dsa_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    lender_name: Mapped[str | None] = mapped_column(String(120), nullable=True)
    branch: Mapped[str | None] = mapped_column(String(120), nullable=True)
    banker_name: Mapped[str | None] = mapped_column(String(120), nullable=True)
    banker_mobile: Mapped[str | None] = mapped_column(String(10), nullable=True)
    banker_email: Mapped[str | None] = mapped_column(String(255), nullable=True)
    login_date: Mapped[str | None] = mapped_column(String(10), nullable=True)
    login_status: Mapped[str] = mapped_column(String(40), nullable=False, default="draft")
    sanctioned_amount: Mapped[float | None] = mapped_column(Float, nullable=True)
    roi: Mapped[float | None] = mapped_column(Float, nullable=True)
    tenure: Mapped[int | None] = mapped_column(Integer, nullable=True)
    processing_fee: Mapped[float | None] = mapped_column(Float, nullable=True)
    insurance_amount: Mapped[float | None] = mapped_column(Float, nullable=True)
    disbursed_amount: Mapped[float | None] = mapped_column(Float, nullable=True)
    payout_expected: Mapped[float | None] = mapped_column(Float, nullable=True)
    payout_received: Mapped[float | None] = mapped_column(Float, nullable=True)
    payout_status: Mapped[str | None] = mapped_column(String(20), nullable=True)
    rejection_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    remarks: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_best_offer: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    created_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class CustomerTask(Base):
    __tablename__ = "customer_tasks"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    customer_profile_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    lead_purchase_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    lead_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    dsa_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    task_type: Mapped[str] = mapped_column(String(40), nullable=False, default="general")
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="pending")
    due_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    assigned_user_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    comments: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class CustomerSanctionDisbursal(Base):
    """Explicit sanction figures. Saving this row does not approve the loan by itself."""

    __tablename__ = "customer_sanction_disbursals"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    customer_profile_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    lead_purchase_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, unique=True, index=True)
    lender_case_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    lead_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    dsa_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    sanction_amount: Mapped[float | None] = mapped_column(Float, nullable=True)
    final_roi: Mapped[float | None] = mapped_column(Float, nullable=True)
    final_tenure: Mapped[int | None] = mapped_column(Integer, nullable=True)
    emi: Mapped[float | None] = mapped_column(Float, nullable=True)
    processing_fee: Mapped[float | None] = mapped_column(Float, nullable=True)
    insurance_deduction: Mapped[float | None] = mapped_column(Float, nullable=True)
    net_disbursal: Mapped[float | None] = mapped_column(Float, nullable=True)
    disbursal_date: Mapped[str | None] = mapped_column(String(10), nullable=True)
    utr_number: Mapped[str | None] = mapped_column(String(80), nullable=True)
    bank_account_credited: Mapped[str | None] = mapped_column(String(40), nullable=True)
    payout_expected: Mapped[float | None] = mapped_column(Float, nullable=True)
    payout_received: Mapped[float | None] = mapped_column(Float, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class CustomerDisbursal(Base):
    """A recorded disbursal. Net, EMI, and payout pending are calculated, not typed as rules."""

    __tablename__ = "customer_disbursals"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    customer_profile_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    lead_purchase_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    lender_case_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    lead_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    dsa_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    disbursal_status: Mapped[str] = mapped_column(String(40), nullable=False, default="pending")
    sanctioned_amount: Mapped[float | None] = mapped_column(Float, nullable=True)
    disbursed_amount: Mapped[float | None] = mapped_column(Float, nullable=True)
    net_disbursal: Mapped[float | None] = mapped_column(Float, nullable=True)
    roi: Mapped[float | None] = mapped_column(Float, nullable=True)
    tenure: Mapped[int | None] = mapped_column(Integer, nullable=True)
    emi: Mapped[float | None] = mapped_column(Float, nullable=True)
    processing_fee: Mapped[float | None] = mapped_column(Float, nullable=True)
    insurance_amount: Mapped[float | None] = mapped_column(Float, nullable=True)
    deductions: Mapped[float | None] = mapped_column(Float, nullable=True)
    payout_expected: Mapped[float | None] = mapped_column(Float, nullable=True)
    payout_received: Mapped[float | None] = mapped_column(Float, nullable=True)
    payout_pending: Mapped[float | None] = mapped_column(Float, nullable=True)
    payout_status: Mapped[str | None] = mapped_column(String(20), nullable=True)
    disbursal_date: Mapped[str | None] = mapped_column(String(10), nullable=True)
    utr_number: Mapped[str | None] = mapped_column(String(80), nullable=True)
    credited_bank_name: Mapped[str | None] = mapped_column(String(120), nullable=True)
    credited_account_number: Mapped[str | None] = mapped_column(String(18), nullable=True)
    credited_ifsc: Mapped[str | None] = mapped_column(String(11), nullable=True)
    first_emi_date: Mapped[str | None] = mapped_column(String(10), nullable=True)
    disbursal_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class CustomerCasePayout(Base):
    """Case commission/incentive ledger. Separate from partner payout requests."""

    __tablename__ = "customer_case_payouts"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    customer_profile_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    lead_purchase_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    lender_case_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    lead_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    dsa_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    payout_amount: Mapped[float | None] = mapped_column(Float, nullable=True)
    payout_type: Mapped[str] = mapped_column(String(20), nullable=False, default="commission")
    payout_status: Mapped[str] = mapped_column(String(20), nullable=False, default="expected")
    expected_date: Mapped[str | None] = mapped_column(String(10), nullable=True)
    received_date: Mapped[str | None] = mapped_column(String(10), nullable=True)
    payout_reference: Mapped[str | None] = mapped_column(String(80), nullable=True)
    payout_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class CommunityPost(Base):
    """One public community note. No customer phone numbers."""

    __tablename__ = "community_posts"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    author_name: Mapped[str] = mapped_column(String(80), nullable=False)
    author_role: Mapped[str] = mapped_column(String(40), nullable=False, default="partner")
    topic: Mapped[str] = mapped_column(String(40), nullable=False, default="")
    body: Mapped[str] = mapped_column(Text, nullable=False)
    like_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), index=True)


class CommunityPostLike(Base):
    """One like from a logged-in user. A person can like a post only once."""

    __tablename__ = "community_post_likes"
    __table_args__ = (UniqueConstraint("post_id", "user_id", name="uq_community_post_like"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    post_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("community_posts.id", ondelete="CASCADE"), nullable=False, index=True
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class UserNotification(Base):
    """In-app notice for one user. Not a substitute for email or SMS."""

    __tablename__ = "user_notifications"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    type: Mapped[str] = mapped_column(String(40), nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    body: Mapped[str | None] = mapped_column(String(500), nullable=True)
    link: Mapped[str | None] = mapped_column(String(200), nullable=True)
    read_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class CustomerAutomationLog(Base):
    """A run of one of the built-in case rules. Rules themselves stay in application code."""

    __tablename__ = "customer_automation_logs"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    lead_purchase_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    dsa_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    rule_key: Mapped[str] = mapped_column(String(60), nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False)
    message: Mapped[str] = mapped_column(String(300), nullable=False)
    task_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    retry_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    actor_user_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Certificate(Base):
    """Academy certificate issued once per user and course on a passing quiz score."""

    __tablename__ = "certificates"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    course_slug: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    course_title: Mapped[str] = mapped_column(String(160), nullable=False)
    badge: Mapped[str] = mapped_column(String(80), nullable=False)
    score_percent: Mapped[int] = mapped_column(Integer, nullable=False)
    points: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    certificate_no: Mapped[str] = mapped_column(String(40), nullable=False, unique=True)
    issued_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class NetworkLink(Base):
    __tablename__ = "network_links"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    parent_user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    child_user_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True, index=True)
    invite_name: Mapped[str] = mapped_column(String(120), nullable=False, default="")
    invite_phone: Mapped[str] = mapped_column(String(30), nullable=False, default="")
    invite_email: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    invite_code: Mapped[str] = mapped_column(String(40), nullable=False, unique=True, index=True)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="invited", index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), index=True)


class BillingPayment(Base):
    """A plan or wallet payment. Offline admin confirmation and Razorpay both write here."""

    __tablename__ = "billing_payments"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    description: Mapped[str] = mapped_column(String(200), nullable=False)
    amount: Mapped[float] = mapped_column(Float, nullable=False, default=0)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="pending", index=True)
    provider: Mapped[str] = mapped_column(String(20), nullable=False, default="offline")
    provider_order_id: Mapped[str | None] = mapped_column(String(80), nullable=True, index=True)
    provider_payment_id: Mapped[str | None] = mapped_column(String(80), nullable=True)
    plan_id: Mapped[str | None] = mapped_column(String(40), nullable=True)
    cycle: Mapped[str | None] = mapped_column(String(20), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), index=True)
    paid_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class Lender(Base):
    __tablename__ = "lenders"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    code: Mapped[str] = mapped_column(String(40), nullable=False, unique=True)
    lender_type: Mapped[str] = mapped_column(String(20), nullable=False, default="bank")
    active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    gst_treatment: Mapped[str] = mapped_column(String(20), nullable=False, default="exclusive")
    website: Mapped[str] = mapped_column(String(200), nullable=False, default="")
    phone: Mapped[str] = mapped_column(String(30), nullable=False, default="")
    notes: Mapped[str] = mapped_column(Text, nullable=False, default="")
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())


class LenderBranch(Base):
    __tablename__ = "lender_branches"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    lender_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    city: Mapped[str] = mapped_column(String(80), nullable=False, default="")
    code: Mapped[str] = mapped_column(String(40), nullable=False, default="")
    address: Mapped[str] = mapped_column(String(240), nullable=False, default="")
    state: Mapped[str] = mapped_column(String(80), nullable=False, default="")
    pincode: Mapped[str] = mapped_column(String(10), nullable=False, default="")
    phone: Mapped[str] = mapped_column(String(30), nullable=False, default="")
    active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)


class CommissionSnapshot(Base):
    """Copy of the case money inputs at the moment the file was first counted. Not a second calculator."""

    __tablename__ = "commission_snapshots"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    loan_case_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    lender_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    product_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    method: Mapped[str] = mapped_column(String(40), nullable=False, default="percent_of_disbursed_base")
    base_amount: Mapped[float] = mapped_column(Numeric(14, 2), nullable=False, default=0)
    receivable_percent: Mapped[float] = mapped_column(Float, nullable=False, default=0)
    payable_percent: Mapped[float] = mapped_column(Float, nullable=False, default=0)
    receivable_amount: Mapped[float] = mapped_column(Numeric(14, 2), nullable=False, default=0)
    payable_amount: Mapped[float] = mapped_column(Numeric(14, 2), nullable=False, default=0)
    bonus_name: Mapped[str] = mapped_column(String(120), nullable=False, default="")
    bonus_amount: Mapped[float] = mapped_column(Numeric(14, 2), nullable=False, default=0)
    bonus_partner_percent: Mapped[float] = mapped_column(Float, nullable=False, default=0)
    loyalty_amount: Mapped[float] = mapped_column(Numeric(14, 2), nullable=False, default=0)
    inputs: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    created_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class LenderProduct(Base):
    __tablename__ = "lender_products"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    lender_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    category: Mapped[str] = mapped_column(String(80), nullable=False, default="")
    notes: Mapped[str] = mapped_column(Text, nullable=False, default="")
    active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)


class LenderContact(Base):
    __tablename__ = "lender_contacts"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    lender_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    branch_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True, index=True)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    designation: Mapped[str] = mapped_column(String(80), nullable=False, default="")
    phone: Mapped[str] = mapped_column(String(30), nullable=False, default="")
    email: Mapped[str] = mapped_column(String(160), nullable=False, default="")
    notes: Mapped[str] = mapped_column(Text, nullable=False, default="")
    active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)


class CaseApplication(Base):
    __tablename__ = "case_applications"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    loan_case_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    lender_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    branch_name: Mapped[str] = mapped_column(String(160), nullable=False, default="")
    application_no: Mapped[str] = mapped_column(String(80), nullable=False, default="")
    lan: Mapped[str] = mapped_column(String(80), nullable=False, default="")
    lender_status: Mapped[str] = mapped_column(String(40), nullable=False, default="")
    amount: Mapped[float] = mapped_column(Numeric(14, 2), nullable=False, default=0)


class LenderScheme(Base):
    __tablename__ = "lender_schemes"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    lender_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True, index=True)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    bonus_amount: Mapped[float] = mapped_column(Numeric(14, 2), nullable=False, default=0)
    partner_percent: Mapped[float] = mapped_column(Numeric(6, 2), nullable=False, default=0)
    active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    code: Mapped[str] = mapped_column(String(40), nullable=False, default="")
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    category: Mapped[str] = mapped_column(String(80), nullable=False, default="")
    start_on: Mapped[str] = mapped_column(String(10), nullable=False, default="")
    end_on: Mapped[str] = mapped_column(String(10), nullable=False, default="")
    notes: Mapped[str] = mapped_column(Text, nullable=False, default="")
    created_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())


class SchemeTarget(Base):
    __tablename__ = "scheme_targets"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    lender_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True, index=True)
    scheme_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True, index=True)
    period_kind: Mapped[str] = mapped_column(String(20), nullable=False, default="custom")
    start_on: Mapped[str] = mapped_column(String(10), nullable=False, default="")
    end_on: Mapped[str] = mapped_column(String(10), nullable=False, default="")
    metric: Mapped[str] = mapped_column(String(40), nullable=False, default="disbursement_amount")
    target_value: Mapped[float] = mapped_column(Numeric(14, 2), nullable=False, default=0)
    active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class LedgerNote(Base):
    __tablename__ = "ledger_notes"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    loan_case_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    kind: Mapped[str] = mapped_column(String(20), nullable=False)
    amount: Mapped[float] = mapped_column(Numeric(14, 2), nullable=False, default=0)
    note: Mapped[str] = mapped_column(Text, nullable=False, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class ImportBatch(Base):
    __tablename__ = "import_batches"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    filename: Mapped[str] = mapped_column(String(180), nullable=False, default="")
    created_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="applied")
    snapshot: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    preview: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    mapping: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    approved_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class LenderImportTemplate(Base):
    __tablename__ = "lender_import_templates"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    lender_name: Mapped[str] = mapped_column(String(160), nullable=False, default="")
    mapping: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class AutomationRulePref(Base):
    """Whether one user has a built-in case rule turned on. Missing row means on."""

    __tablename__ = "automation_rule_prefs"
    __table_args__ = (UniqueConstraint("user_id", "rule_key", name="uq_automation_rule_pref"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    rule_key: Mapped[str] = mapped_column(String(60), nullable=False)
    enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())


class RudraSettings(Base):
    """One control row for RUDRA mode and emergency pause."""

    __tablename__ = "rudra_settings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    mode: Mapped[str] = mapped_column(String(20), nullable=False, default="supervised")
    paused: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    updated_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())


class RudraTask(Base):
    __tablename__ = "rudra_tasks"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    command_text: Mapped[str] = mapped_column(Text, nullable=False)
    intent: Mapped[str] = mapped_column(String(60), nullable=False)
    agent_id: Mapped[str] = mapped_column(String(40), nullable=False)
    channel: Mapped[str] = mapped_column(String(40), nullable=False, default="company")
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="queued", index=True)
    requires_approval: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    approval_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    result: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    retry_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    cost_units: Mapped[float] = mapped_column(Numeric(12, 4), nullable=False, default=0)
    created_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    parent_task_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    handoff_from_agent: Mapped[str | None] = mapped_column(String(40), nullable=True)
    queued_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class RudraApproval(Base):
    __tablename__ = "rudra_approvals"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    task_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    action_type: Mapped[str] = mapped_column(String(60), nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="pending", index=True)
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    requested_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    decided_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    execution_result: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class RudraAudit(Base):
    __tablename__ = "rudra_audit"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    actor_user_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    action: Mapped[str] = mapped_column(String(80), nullable=False)
    entity_type: Mapped[str | None] = mapped_column(String(40), nullable=True)
    entity_id: Mapped[str | None] = mapped_column(String(80), nullable=True)
    detail: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), index=True)


class RudraAgent(Base):
    __tablename__ = "rudra_agents"

    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    title: Mapped[str] = mapped_column(String(80), nullable=False)
    enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="idle")
    last_task_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())


class RudraSchedule(Base):
    __tablename__ = "rudra_schedules"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(80), unique=True, nullable=False)
    intent: Mapped[str] = mapped_column(String(60), nullable=False)
    command_text: Mapped[str] = mapped_column(String(200), nullable=False)
    interval_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=1440)
    enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    last_run_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    next_run_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class RudraHandoff(Base):
    __tablename__ = "rudra_handoffs"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    from_task_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    to_task_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    from_agent: Mapped[str] = mapped_column(String(40), nullable=False)
    to_agent: Mapped[str] = mapped_column(String(40), nullable=False)
    reason: Mapped[str] = mapped_column(String(200), nullable=False, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class RudraCampaign(Base):
    __tablename__ = "rudra_campaigns"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    product: Mapped[str] = mapped_column(String(40), nullable=False, default="lap", index=True)
    platform: Mapped[str] = mapped_column(String(40), nullable=False, default="manual")
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="draft", index=True)
    campaign_ext_id: Mapped[str] = mapped_column(String(80), nullable=False, default="")
    adset_id: Mapped[str] = mapped_column(String(80), nullable=False, default="")
    ad_id: Mapped[str] = mapped_column(String(80), nullable=False, default="")
    lead_source: Mapped[str] = mapped_column(String(80), nullable=False, default="rudra_campaign")
    budget: Mapped[float] = mapped_column(Numeric(14, 2), nullable=False, default=0)
    target_leads: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    target_cpl: Mapped[float] = mapped_column(Numeric(14, 2), nullable=False, default=0)
    creative_brief: Mapped[str] = mapped_column(Text, nullable=False, default="")
    impressions: Mapped[int | None] = mapped_column(Integer, nullable=True)
    clicks: Mapped[int | None] = mapped_column(Integer, nullable=True)
    impressions_source: Mapped[str] = mapped_column(String(20), nullable=False, default="unavailable")
    clicks_source: Mapped[str] = mapped_column(String(20), nullable=False, default="unavailable")
    spend_source: Mapped[str] = mapped_column(String(20), nullable=False, default="unavailable")
    created_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())


class RudraCampaignLead(Base):
    __tablename__ = "rudra_campaign_leads"
    __table_args__ = (UniqueConstraint("campaign_id", "lead_id", name="uq_rudra_campaign_leads_campaign_lead"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    campaign_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    lead_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    platform: Mapped[str] = mapped_column(String(40), nullable=False, default="manual")
    campaign_ext_id: Mapped[str] = mapped_column(String(80), nullable=False, default="")
    adset_id: Mapped[str] = mapped_column(String(80), nullable=False, default="")
    ad_id: Mapped[str] = mapped_column(String(80), nullable=False, default="")
    leadgen_id: Mapped[str] = mapped_column(String(80), nullable=False, default="", index=True)
    consent: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    consent_source: Mapped[str] = mapped_column(String(40), nullable=False, default="manual")
    data_origin: Mapped[str] = mapped_column(String(20), nullable=False, default="manual")
    duplicate: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class RudraCampaignExpense(Base):
    __tablename__ = "rudra_campaign_expenses"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    campaign_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    amount: Mapped[float] = mapped_column(Numeric(14, 2), nullable=False)
    spent_on: Mapped[date] = mapped_column(Date, nullable=False)
    note: Mapped[str] = mapped_column(String(240), nullable=False, default="")
    data_origin: Mapped[str] = mapped_column(String(20), nullable=False, default="manual")
    created_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class RudraMetaEvent(Base):
    __tablename__ = "rudra_meta_events"
    __table_args__ = (UniqueConstraint("event_key", name="uq_rudra_meta_events_event_key"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    event_key: Mapped[str] = mapped_column(String(160), nullable=False)
    platform: Mapped[str] = mapped_column(String(40), nullable=False)
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="received", index=True)
    payload: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    campaign_ext_id: Mapped[str] = mapped_column(String(80), nullable=False, default="")
    adset_id: Mapped[str] = mapped_column(String(80), nullable=False, default="")
    ad_id: Mapped[str] = mapped_column(String(80), nullable=False, default="")
    leadgen_id: Mapped[str] = mapped_column(String(80), nullable=False, default="")
    retry_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    last_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    processed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class RudraSyncRun(Base):
    __tablename__ = "rudra_sync_runs"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    kind: Mapped[str] = mapped_column(String(40), nullable=False)
    status: Mapped[str] = mapped_column(String(30), nullable=False)
    detail: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class RudraLeadOps(Base):
    __tablename__ = "rudra_lead_ops"
    __table_args__ = (UniqueConstraint("lead_id", name="uq_rudra_lead_ops_lead_id"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    lead_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    owner_user_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    assigned_user_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True, index=True)
    consent: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    consent_source: Mapped[str] = mapped_column(String(40), nullable=False, default="")
    opt_out: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    opt_out_reason: Mapped[str] = mapped_column(String(200), nullable=False, default="")
    followup_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    score_points: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    score_label: Mapped[str] = mapped_column(String(20), nullable=False, default="cold")
    score_factors: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    product_class: Mapped[str] = mapped_column(String(40), nullable=False, default="")
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())


class RudraLeadEvent(Base):
    __tablename__ = "rudra_lead_events"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    lead_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    action: Mapped[str] = mapped_column(String(40), nullable=False)
    detail: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    actor_user_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class RudraLeadTask(Base):
    __tablename__ = "rudra_lead_tasks"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    lead_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="pending")
    assigned_user_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    due_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class RudraKnowledge(Base):
    __tablename__ = "rudra_knowledge"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    product: Mapped[str] = mapped_column(String(40), nullable=False, default="lap", index=True)
    category: Mapped[str] = mapped_column(String(60), nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False, default="")
    tags: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    source_ref: Mapped[str] = mapped_column(String(240), nullable=False, default="")
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="draft", index=True)
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    effective_from: Mapped[date | None] = mapped_column(Date, nullable=True)
    effective_to: Mapped[date | None] = mapped_column(Date, nullable=True)
    approved_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    created_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())


class RudraKnowledgeVersion(Base):
    __tablename__ = "rudra_knowledge_versions"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    article_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    version: Mapped[int] = mapped_column(Integer, nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False, default="")
    status: Mapped[str] = mapped_column(String(20), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class RudraConversation(Base):
    __tablename__ = "rudra_conversations"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    channel: Mapped[str] = mapped_column(String(40), nullable=False, default="chatbot")
    language: Mapped[str] = mapped_column(String(20), nullable=False, default="en")
    phone: Mapped[str] = mapped_column(String(30), nullable=False, default="", index=True)
    lead_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    consent: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    opt_out: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    product: Mapped[str] = mapped_column(String(40), nullable=False, default="")
    summary: Mapped[str] = mapped_column(Text, nullable=False, default="")
    escalated: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())


class RudraMessage(Base):
    __tablename__ = "rudra_messages"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    conversation_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    role: Mapped[str] = mapped_column(String(20), nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class RudraMemory(Base):
    __tablename__ = "rudra_memory"
    __table_args__ = (UniqueConstraint("phone", name="uq_rudra_memory_phone"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    phone: Mapped[str] = mapped_column(String(30), nullable=False)
    lead_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    requirements: Mapped[str] = mapped_column(Text, nullable=False, default="")
    product_preference: Mapped[str] = mapped_column(String(40), nullable=False, default="")
    pending_documents: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    followup_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    preferences: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())


class RudraCalcPolicy(Base):
    __tablename__ = "rudra_calc_policies"
    __table_args__ = (UniqueConstraint("product", name="uq_rudra_calc_policies_product"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    product: Mapped[str] = mapped_column(String(40), nullable=False)
    max_foir: Mapped[float] = mapped_column(Float, nullable=False, default=50)
    max_ltv: Mapped[float] = mapped_column(Float, nullable=False, default=60)
    default_rate: Mapped[float] = mapped_column(Float, nullable=False, default=12)
    default_tenure: Mapped[int] = mapped_column(Integer, nullable=False, default=60)
    min_income: Mapped[float] = mapped_column(Float, nullable=False, default=0)
    max_vehicle_age: Mapped[int] = mapped_column(Integer, nullable=False, default=10)
    notes: Mapped[str] = mapped_column(Text, nullable=False, default="")
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())


class RudraCalcRun(Base):
    __tablename__ = "rudra_calc_runs"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    kind: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    product: Mapped[str] = mapped_column(String(40), nullable=False, default="lap")
    inputs: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    outputs: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    actor_user_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class RudraDocJob(Base):
    __tablename__ = "rudra_doc_jobs"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    lead_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True, index=True)
    product: Mapped[str] = mapped_column(String(40), nullable=False, default="lap")
    doc_slug: Mapped[str] = mapped_column(String(80), nullable=False, default="")
    file_name: Mapped[str] = mapped_column(String(200), nullable=False, default="")
    storage_key: Mapped[str] = mapped_column(String(240), nullable=False, default="")
    mime_type: Mapped[str] = mapped_column(String(80), nullable=False, default="")
    file_hash: Mapped[str] = mapped_column(String(64), nullable=False, default="", index=True)
    file_size: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    status: Mapped[str] = mapped_column(String(40), nullable=False, default="uploaded", index=True)
    ocr_status: Mapped[str] = mapped_column(String(40), nullable=False, default="pending")
    extracted_text: Mapped[str] = mapped_column(Text, nullable=False, default="")
    extracted_fields: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    review_notes: Mapped[str] = mapped_column(Text, nullable=False, default="")
    expires_on: Mapped[date | None] = mapped_column(Date, nullable=True)
    duplicate_of: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    authenticity_claimed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    reviewed_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())


class RudraDocEvent(Base):
    __tablename__ = "rudra_doc_events"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    job_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    action: Mapped[str] = mapped_column(String(40), nullable=False)
    detail: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    actor_user_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class RudraLenderPolicy(Base):
    __tablename__ = "rudra_lender_policies"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    lender_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    lender_name: Mapped[str] = mapped_column(String(160), nullable=False)
    product: Mapped[str] = mapped_column(String(40), nullable=False, default="lap", index=True)
    min_amount: Mapped[float] = mapped_column(Float, nullable=False, default=0)
    max_amount: Mapped[float] = mapped_column(Float, nullable=False, default=0)
    rate_min: Mapped[float] = mapped_column(Float, nullable=False, default=0)
    rate_max: Mapped[float] = mapped_column(Float, nullable=False, default=0)
    tenure_min: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    tenure_max: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    max_ltv: Mapped[float] = mapped_column(Float, nullable=False, default=0)
    max_foir: Mapped[float] = mapped_column(Float, nullable=False, default=0)
    min_income: Mapped[float] = mapped_column(Float, nullable=False, default=0)
    max_vehicle_age: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    property_types: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    documents: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    cities: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    payout_note: Mapped[str] = mapped_column(Text, nullable=False, default="")
    tat_days: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    source_ref: Mapped[str] = mapped_column(String(240), nullable=False, default="")
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="draft", index=True)
    effective_from: Mapped[date | None] = mapped_column(Date, nullable=True)
    effective_to: Mapped[date | None] = mapped_column(Date, nullable=True)
    created_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())


class RudraMatchRun(Base):
    __tablename__ = "rudra_match_runs"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    product: Mapped[str] = mapped_column(String(40), nullable=False, default="lap")
    inputs: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    results: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    actor_user_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class RudraDirectFile(Base):
    __tablename__ = "rudra_direct_files"
    __table_args__ = (UniqueConstraint("lead_id", name="uq_rudra_direct_files_lead_id"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    lead_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    case_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    owner_user_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    stage: Mapped[str] = mapped_column(String(40), nullable=False, default="received", index=True)
    product: Mapped[str] = mapped_column(String(40), nullable=False, default="lap")
    eligibility_done: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    documents_done: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    matching_done: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    login_prepared: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    human_review: Mapped[str] = mapped_column(String(20), nullable=False, default="pending")
    external_submitted: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    revenue_amount: Mapped[float] = mapped_column(Float, nullable=False, default=0)
    exception: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    exception_note: Mapped[str] = mapped_column(Text, nullable=False, default="")
    stage_changed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())


class RudraDirectEvent(Base):
    __tablename__ = "rudra_direct_events"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    file_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    action: Mapped[str] = mapped_column(String(40), nullable=False)
    from_stage: Mapped[str] = mapped_column(String(40), nullable=False, default="")
    to_stage: Mapped[str] = mapped_column(String(40), nullable=False, default="")
    detail: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    actor_user_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class RudraDirectTask(Base):
    __tablename__ = "rudra_direct_tasks"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    file_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    stage: Mapped[str] = mapped_column(String(40), nullable=False, default="")
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="pending")
    owner_user_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class RudraPartnerOps(Base):
    __tablename__ = "rudra_partner_ops"
    __table_args__ = (UniqueConstraint("application_id", name="uq_rudra_partner_ops_application_id"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    application_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    checklist: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    agreement_status: Mapped[str] = mapped_column(String(40), nullable=False, default="pending")
    training_status: Mapped[str] = mapped_column(String(40), nullable=False, default="pending")
    assessment_score: Mapped[int | None] = mapped_column(Integer, nullable=True)
    activation_requested: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    support_note: Mapped[str] = mapped_column(Text, nullable=False, default="")
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())


class RudraExpense(Base):
    __tablename__ = "rudra_expenses"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    category: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    amount: Mapped[float] = mapped_column(Float, nullable=False, default=0)
    spent_on: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    channel: Mapped[str] = mapped_column(String(40), nullable=False, default="unclassified")
    product: Mapped[str] = mapped_column(String(40), nullable=False, default="")
    campaign_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    note: Mapped[str] = mapped_column(String(240), nullable=False, default="")
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="pending", index=True)
    data_origin: Mapped[str] = mapped_column(String(20), nullable=False, default="manual")
    created_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    reviewed_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class RudraClawback(Base):
    __tablename__ = "rudra_clawbacks"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    case_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    amount: Mapped[float] = mapped_column(Float, nullable=False, default=0)
    reason: Mapped[str] = mapped_column(String(240), nullable=False, default="")
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="open")
    created_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class RudraBudget(Base):
    __tablename__ = "rudra_budgets"
    __table_args__ = (UniqueConstraint("period", "category", name="uq_rudra_budgets_period_category"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    period: Mapped[str] = mapped_column(String(20), nullable=False)
    category: Mapped[str] = mapped_column(String(40), nullable=False)
    amount: Mapped[float] = mapped_column(Float, nullable=False, default=0)


class RudraPilot(Base):
    __tablename__ = "rudra_pilot"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(80), nullable=False, default="JFM 2027")
    start_on: Mapped[date] = mapped_column(Date, nullable=False)
    end_on: Mapped[date] = mapped_column(Date, nullable=False)
    products: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    targets: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())


class RudraReport(Base):
    __tablename__ = "rudra_reports"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    kind: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    period: Mapped[str] = mapped_column(String(20), nullable=False, default="")
    payload: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    created_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class RudraCallScript(Base):
    __tablename__ = "rudra_call_scripts"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    product: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False, default="")
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="approved")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class RudraCallLog(Base):
    __tablename__ = "rudra_call_logs"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    lead_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    caller_user_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True, index=True)
    kind: Mapped[str] = mapped_column(String(20), nullable=False, default="manual")
    disposition: Mapped[str] = mapped_column(String(40), nullable=False, default="")
    interest: Mapped[str] = mapped_column(String(20), nullable=False, default="")
    note: Mapped[str] = mapped_column(String(400), nullable=False, default="")
    callback_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    placed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    provider_called: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class RudraWaTemplate(Base):
    __tablename__ = "rudra_wa_templates"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    kind: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    product: Mapped[str] = mapped_column(String(40), nullable=False, default="")
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False, default="")
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="draft", index=True)
    created_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    reviewed_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class RudraWaMessage(Base):
    __tablename__ = "rudra_wa_messages"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    lead_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True, index=True)
    template_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    kind: Mapped[str] = mapped_column(String(40), nullable=False, default="manual")
    body: Mapped[str] = mapped_column(Text, nullable=False, default="")
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="draft", index=True)
    consent: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    copied: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    sent: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    provider_called: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    reviewed_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class RudraIntegration(Base):
    __tablename__ = "rudra_integrations"
    __table_args__ = (UniqueConstraint("provider", name="uq_rudra_integrations_provider"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    provider: Mapped[str] = mapped_column(String(40), nullable=False)
    mode: Mapped[str] = mapped_column(String(20), nullable=False, default="disconnected")
    credential_mask: Mapped[str] = mapped_column(String(20), nullable=False, default="")
    webhook_configured: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    budget_limit: Mapped[float] = mapped_column(Float, nullable=False, default=0)
    usage_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    last_error: Mapped[str] = mapped_column(String(240), nullable=False, default="")
    disabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    updated_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())


class PartnerContest(Base):
    """Admin-configured partner contest. Slabs stay empty until admin publishes them."""

    __tablename__ = "partner_contests"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    slug: Mapped[str] = mapped_column(String(80), unique=True, nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="draft", index=True)
    start_on: Mapped[str] = mapped_column(String(10), nullable=False, default="")
    end_on: Mapped[str] = mapped_column(String(10), nullable=False, default="")
    products: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    terms: Mapped[str] = mapped_column(Text, nullable=False, default="")
    tagline: Mapped[str] = mapped_column(String(160), nullable=False, default="")
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    travel_package: Mapped[str] = mapped_column(String(240), nullable=False, default="")
    category: Mapped[str] = mapped_column(String(40), nullable=False, default="")
    pdd_deadline: Mapped[str] = mapped_column(String(10), nullable=False, default="")
    winner_announce_on: Mapped[str] = mapped_column(String(10), nullable=False, default="")
    travel_start: Mapped[str] = mapped_column(String(10), nullable=False, default="")
    travel_end: Mapped[str] = mapped_column(String(10), nullable=False, default="")
    qualifier_target: Mapped[int] = mapped_column(Integer, nullable=False, default=50)
    require_pdd: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    pdd_stage: Mapped[str] = mapped_column(String(40), nullable=False, default="collected")
    budget_amount: Mapped[float] = mapped_column(Numeric(14, 2), nullable=False, default=0)
    eligible_lenders: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    eligible_partner_categories: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    website_visible: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    mobile_visible: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    rules: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    created_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())


class ContestSlab(Base):
    __tablename__ = "contest_slabs"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    contest_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    label: Mapped[str] = mapped_column(String(120), nullable=False, default="")
    metric: Mapped[str] = mapped_column(String(40), nullable=False, default="disbursement_amount")
    target_value: Mapped[float] = mapped_column(Numeric(14, 2), nullable=False, default=0)
    reward_title: Mapped[str] = mapped_column(String(160), nullable=False, default="")
    reward_destination: Mapped[str] = mapped_column(String(160), nullable=False, default="")
    voucher_code: Mapped[str] = mapped_column(String(80), nullable=False, default="")
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    reward_cost: Mapped[float] = mapped_column(Numeric(14, 2), nullable=False, default=0)
    badge_key: Mapped[str] = mapped_column(String(40), nullable=False, default="")
    qualifier_cap: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    travellers: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    reward_kind: Mapped[str] = mapped_column(String(20), nullable=False, default="travel")
    min_value: Mapped[float] = mapped_column(Numeric(14, 2), nullable=False, default=0)
    max_value: Mapped[float] = mapped_column(Numeric(14, 2), nullable=False, default=0)
    voucher_amount: Mapped[float] = mapped_column(Numeric(14, 2), nullable=False, default=0)
    voucher_quantity: Mapped[int] = mapped_column(Integer, nullable=False, default=0)


class ContestProgress(Base):
    __tablename__ = "contest_progress"
    __table_args__ = (UniqueConstraint("contest_id", "user_id", name="uq_contest_progress_user"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    contest_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    disbursed_amount: Mapped[float] = mapped_column(Numeric(14, 2), nullable=False, default=0)
    qualified_files: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    pending_pdd_files: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    pending_pdd_amount: Mapped[float] = mapped_column(Numeric(14, 2), nullable=False, default=0)
    current_slab_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    next_slab_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    qualification_percent: Mapped[float] = mapped_column(Numeric(8, 2), nullable=False, default=0)
    rank: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="tracking")
    badges: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    calc: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())


class ContestWinner(Base):
    __tablename__ = "contest_winners"
    __table_args__ = (UniqueConstraint("contest_id", "user_id", name="uq_contest_winners_user"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    contest_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    slab_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="pending")
    reward_cost: Mapped[float] = mapped_column(Numeric(14, 2), nullable=False, default=0)
    notes: Mapped[str] = mapped_column(Text, nullable=False, default="")
    decided_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    workflow_stage: Mapped[str] = mapped_column(String(40), nullable=False, default="provisional")
    destination: Mapped[str] = mapped_column(String(120), nullable=False, default="")
    travellers: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    entitlement: Mapped[str] = mapped_column(String(200), nullable=False, default="")
    approved_budget: Mapped[float] = mapped_column(Numeric(14, 2), nullable=False, default=0)
    travel_docs_status: Mapped[str] = mapped_column(String(40), nullable=False, default="pending")
    fulfillment_status: Mapped[str] = mapped_column(String(40), nullable=False, default="pending")
    finance_approved: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    history: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class ContestEvent(Base):
    __tablename__ = "contest_events"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    contest_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    user_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    event_key: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False, default="")
    payload: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class ContestDeliveryLog(Base):
    __tablename__ = "contest_delivery_logs"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    event_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    channel: Mapped[str] = mapped_column(String(20), nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="queued", index=True)
    attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    last_error: Mapped[str] = mapped_column(String(300), nullable=False, default="")
    provider_ref: Mapped[str] = mapped_column(String(80), nullable=False, default="")
    language: Mapped[str] = mapped_column(String(8), nullable=False, default="en")
    scheduled_for: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())


class ContestNotifyPref(Base):
    __tablename__ = "contest_notify_prefs"

    user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True)
    language: Mapped[str] = mapped_column(String(8), nullable=False, default="en")
    in_app: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    opted_out: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    email_consent: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    sms_consent: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    whatsapp_consent: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    push_consent: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    max_per_day: Mapped[int] = mapped_column(Integer, nullable=False, default=20)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())


class ContestEventRule(Base):
    __tablename__ = "contest_event_rules"

    event_key: Mapped[str] = mapped_column(String(40), primary_key=True)
    enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    notify_partner: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    notify_rm: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    notify_admin: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    cooldown_hours: Mapped[int] = mapped_column(Integer, nullable=False, default=12)


class ContestChannelSetting(Base):
    __tablename__ = "contest_channel_settings"

    channel: Mapped[str] = mapped_column(String(20), primary_key=True)
    enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    live: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    provider: Mapped[str] = mapped_column(String(40), nullable=False, default="")
    notes: Mapped[str] = mapped_column(String(240), nullable=False, default="")


class ContestCalcLog(Base):
    __tablename__ = "contest_calc_logs"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    contest_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    action: Mapped[str] = mapped_column(String(40), nullable=False, default="recompute")
    before: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    after: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class ContestConfigRevision(Base):
    __tablename__ = "contest_config_revisions"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    contest_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    actor_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    action: Mapped[str] = mapped_column(String(40), nullable=False, default="update")
    snapshot: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class ContestAnalyticsEvent(Base):
    __tablename__ = "contest_analytics_events"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    contest_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True, index=True)
    event_key: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    path: Mapped[str] = mapped_column(String(160), nullable=False, default="")
    source: Mapped[str] = mapped_column(String(40), nullable=False, default="website")
    device: Mapped[str] = mapped_column(String(20), nullable=False, default="unknown")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), index=True)


class MarketingAsset(Base):
    """CRM-managed partner marketing resource. The app never sends or publishes it."""

    __tablename__ = "marketing_assets"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    kind: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    product: Mapped[str] = mapped_column(String(80), nullable=False, default="")
    body: Mapped[str] = mapped_column(Text, nullable=False, default="")
    file_url: Mapped[str] = mapped_column(String(500), nullable=False, default="")
    approved: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, index=True)
    created_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class SupportTicket(Base):
    __tablename__ = "support_tickets"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    subject: Mapped[str] = mapped_column(String(200), nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False, default="")
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="open", index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())


class NotificationPreference(Base):
    __tablename__ = "notification_preferences"

    user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True)
    leads: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    cases: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    payouts: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    contests: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    marketing: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())


class HrmsAttendance(Base):
    __tablename__ = "hrms_attendance"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    day: Mapped[str] = mapped_column(String(10), nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(4), nullable=False, default="")
    marked_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())


class HrmsLeave(Base):
    __tablename__ = "hrms_leaves"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    start_on: Mapped[str] = mapped_column(String(10), nullable=False)
    end_on: Mapped[str] = mapped_column(String(10), nullable=False)
    reason: Mapped[str] = mapped_column(String(400), nullable=False, default="")
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="pending", index=True)
    reviewed_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class HrmsPayslip(Base):
    __tablename__ = "hrms_payslips"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    month: Mapped[str] = mapped_column(String(7), nullable=False)
    basic: Mapped[float] = mapped_column(Numeric(12, 2), nullable=False, default=0)
    allowances: Mapped[float] = mapped_column(Numeric(12, 2), nullable=False, default=0)
    deductions: Mapped[float] = mapped_column(Numeric(12, 2), nullable=False, default=0)
    net: Mapped[float] = mapped_column(Numeric(12, 2), nullable=False, default=0)
    created_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class CustomerConsent(Base):
    __tablename__ = "customer_consents"

    user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True)
    privacy: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    marketing: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    credit_check: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())


class AccountDeletionRequest(Base):
    __tablename__ = "account_deletion_requests"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    reason: Mapped[str] = mapped_column(String(400), nullable=False, default="")
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="pending")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class OtpChallenge(Base):
    __tablename__ = "otp_challenges"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    phone: Mapped[str] = mapped_column(String(20), nullable=False, index=True)
    code_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    purpose: Mapped[str] = mapped_column(String(40), nullable=False, default="login")
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    consumed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class AcademyCourse(Base):
    """CRM-published academy course. Mobile Learn reads this catalogue."""

    __tablename__ = "academy_courses"

    slug: Mapped[str] = mapped_column(String(80), primary_key=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    tagline: Mapped[str] = mapped_column(Text, nullable=False, default="")
    category: Mapped[str] = mapped_column(String(40), nullable=False, default="loan")
    product: Mapped[str] = mapped_column(String(80), nullable=False, default="")
    badge: Mapped[str] = mapped_column(String(80), nullable=False, default="")
    points: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    modules: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    published: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, index=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())


class CatalogueProduct(Base):
    """CRM-published customer loan product copy."""

    __tablename__ = "catalogue_products"

    slug: Mapped[str] = mapped_column(String(40), primary_key=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    benefits: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    risks: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    published: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, index=True)
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())


class CrmAnnouncement(Base):
    """Admin-published notice retrieved by the mobile apps."""

    __tablename__ = "crm_announcements"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False, default="")
    audience: Mapped[str] = mapped_column(String(20), nullable=False, default="all", index=True)
    published: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, index=True)
    created_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())




