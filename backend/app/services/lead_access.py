"""Record-level access for CRM leads. Marketplace rows stay masked until purchase."""

from __future__ import annotations

from uuid import UUID

from sqlalchemy import or_
from sqlalchemy.orm import Query, Session

from app.models import Lead, LeadPurchase, LoanCase, User
from app.services.loan_cases import _visible
from app.services.sales_grades import downline_ids

ADMIN_ROLES = {"ceo", "super_admin", "admin"}
PARTNER_ROLES = {"dsa", "affiliate"}
BOARD_ROLES = ADMIN_ROLES | PARTNER_ROLES
FINANCE_LEVELS = {"manager", "business_head", "accounts", "rm"}


def is_admin(user: User) -> bool:
    return user.role in ADMIN_ROLES


def _partner_ids_for_employee(db: Session, user: User) -> set[UUID]:
    ids = downline_ids(db, user.id)
    ids.add(user.id)
    partner_rows = (
        db.query(User.id)
        .filter(
            User.role.in_(tuple(PARTNER_ROLES)),
            or_(User.rm1_user_id == user.id, User.rm2_user_id == user.id, User.id.in_(ids or {user.id})),
        )
        .all()
    )
    return {row[0] for row in partner_rows} | ids


def owned_lead_ids(db: Session, user: User) -> set[UUID] | None:
    """None means every lead. Empty set means no lead rows."""
    if is_admin(user):
        return None
    if user.role == "customer":
        phone = "".join(ch for ch in (user.phone or "") if ch.isdigit())[-10:]
        filters = [Lead.email.ilike(user.email)]
        if phone:
            filters.append(Lead.full_phone.ilike(f"%{phone}"))
        rows = db.query(Lead.id).filter(or_(*filters)).all()
        return {row[0] for row in rows}
    if user.role in PARTNER_ROLES:
        buyer_ids = {user.id}
        if user.seat_owner_id:
            buyer_ids.add(user.seat_owner_id)
        rows = db.query(LeadPurchase.lead_id).filter(LeadPurchase.buyer_user_id.in_(buyer_ids)).all()
        return {row[0] for row in rows}
    if user.role == "caller":
        q = db.query(LeadPurchase.lead_id)
        if user.seat_owner_id:
            owner = db.query(User).filter(User.id == user.seat_owner_id, User.role.in_(tuple(PARTNER_ROLES))).first()
            if owner:
                q = q.filter(LeadPurchase.buyer_user_id == owner.id)
            else:
                q = q.filter(LeadPurchase.assigned_caller_id == user.id)
        else:
            q = q.filter(LeadPurchase.assigned_caller_id == user.id)
        return {row[0] for row in q.all()}
    if user.role == "coordinator":
        if user.department == "OPS" and not user.finance_level:
            return {row[0] for row in db.query(LeadPurchase.lead_id).all()}
        if user.finance_level in FINANCE_LEVELS:
            visible_ids = [row.id for row in _visible(db, user).all()]
            if not visible_ids:
                return set()
            purchase_ids = {
                row[0]
                for row in db.query(LoanCase.lead_purchase_id).filter(LoanCase.id.in_(visible_ids)).all()
                if row[0]
            }
            if not purchase_ids:
                return set()
            return {row[0] for row in db.query(LeadPurchase.lead_id).filter(LeadPurchase.id.in_(purchase_ids)).all()}
        partner_ids = _partner_ids_for_employee(db, user)
        if not partner_ids:
            return set()
        return {
            row[0]
            for row in db.query(LeadPurchase.lead_id).filter(LeadPurchase.buyer_user_id.in_(partner_ids)).all()
        }
    return set()


def apply_lead_scope(query: Query, db: Session, user: User, *, board: bool) -> Query:
    if board:
        if user.role not in BOARD_ROLES:
            return query.filter(Lead.id.is_(None))
        return query.filter(Lead.is_marketplace.is_(True), Lead.sale_available.is_(True), Lead.status == "available")
    allowed = owned_lead_ids(db, user)
    if allowed is None:
        return query
    if not allowed:
        return query.filter(Lead.id.is_(None))
    return query.filter(Lead.id.in_(allowed))


def can_read_lead(db: Session, user: User, lead: Lead) -> tuple[bool, bool]:
    """Return (allowed, unmasked). Unmasked is true only for owned or admin records."""
    if is_admin(user):
        return True, True
    allowed = owned_lead_ids(db, user)
    if allowed is not None and lead.id in allowed:
        return True, True
    if (
        user.role in PARTNER_ROLES
        and lead.is_marketplace
        and lead.sale_available
        and lead.status == "available"
    ):
        return True, False
    return False, False


def mask_lead_payload(lead: Lead) -> dict:
    phone = lead.masked_phone or ""
    return {
        "id": lead.id,
        "applicant_name": lead.applicant_name,
        "full_phone": phone,
        "masked_phone": phone,
        "email": None,
        "city": lead.city,
        "state": lead.state,
        "loan_amount": lead.loan_amount,
        "monthly_income": None,
        "employment_type": lead.employment_type,
        "company_name": None,
        "loan_type": lead.loan_type,
        "product_category": lead.product_category,
        "product_subtype": lead.product_subtype,
        "product_type_id": lead.product_type_id,
        "status": lead.status,
        "score": lead.score,
        "price": lead.price,
        "source": lead.source,
        "utm_source": None,
        "utm_medium": None,
        "utm_campaign": None,
        "is_marketplace": lead.is_marketplace,
        "sale_available": lead.sale_available,
        "phone_verified": lead.phone_verified,
        "product_details": {},
        "quality_score": lead.quality_score,
        "lead_grade": lead.lead_grade,
        "listing_type": lead.listing_type,
        "website_lead_id": None,
        "raw_payload": None,
        "created_at": lead.created_at,
        "updated_at": lead.updated_at,
    }
