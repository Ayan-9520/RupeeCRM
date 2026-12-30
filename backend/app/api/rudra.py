"""RUDRA AI shell. Phase 1 exposes module status only. No live CRM figures."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models import User

router = APIRouter(prefix="/api/rudra", tags=["rudra"])

ADMIN_ROLES = {"admin", "ceo", "super_admin"}

MODULES = [
    {"id": "overview", "title": "Overview", "path": "/dashboard/rudra", "status": "ready"},
    {"id": "direct-business", "title": "Direct Business AI", "path": "/dashboard/rudra/direct-business", "status": "not_started"},
    {"id": "telecalling", "title": "Telecalling", "path": "/dashboard/rudra/telecalling", "status": "not_started"},
    {"id": "verification", "title": "Verification & Backend", "path": "/dashboard/rudra/verification", "status": "not_started"},
    {"id": "partner-growth", "title": "Partner Growth AI", "path": "/dashboard/rudra/partner-growth", "status": "not_started"},
    {"id": "onboarding", "title": "Partner Onboarding", "path": "/dashboard/rudra/onboarding", "status": "not_started"},
    {"id": "campaigns", "title": "Campaign Manager", "path": "/dashboard/rudra/campaigns", "status": "not_started"},
    {"id": "marketing", "title": "Marketing & Social Media", "path": "/dashboard/rudra/marketing", "status": "not_started"},
    {"id": "analytics", "title": "Analytics & Reports", "path": "/dashboard/rudra/analytics", "status": "not_started"},
    {"id": "approvals", "title": "Approval Centre", "path": "/dashboard/rudra/approvals", "status": "not_started"},
    {"id": "settings", "title": "Settings & Integrations", "path": "/dashboard/rudra/settings", "status": "not_started"},
]

CHANNELS = [
    {
        "id": "rudra_direct",
        "title": "RUDRA Direct Business",
        "owner": "RUDRA telecalling, verification and backend team",
        "note": "Independently generated and processed. Source attribution stays separate from partner and human sales files.",
    },
    {
        "id": "human_direct",
        "title": "Human Direct Sales",
        "owner": "ZSM, ASM and Sales Managers",
        "note": "Sales leaders source and close their own business. RUDRA does not take ownership of those files.",
    },
    {
        "id": "dsa_partner",
        "title": "DSA & Partner Distribution",
        "owner": "DSA Support Executives",
        "note": "RUDRA acquires partners later. Dedicated support executives service those partners.",
    },
]


def require_admin(user: User = Depends(get_current_user)) -> User:
    if user.role not in ADMIN_ROLES:
        raise HTTPException(status_code=403, detail="Admin only")
    return user


def _shell(user: User) -> dict:
    return {
        "phase": 1,
        "name": "RUDRA AI",
        "status": "shell",
        "autonomous": False,
        "live_business_data": False,
        "viewer": {"role": user.role, "name": user.full_name},
        "modules": MODULES,
        "channels": CHANNELS,
        "metrics": {
            "connected": False,
            "note": "Phase 1 does not read leads, cases, invoices or payouts.",
        },
        "approvals_pending": 0,
        "agents": [
            {"id": "campaign", "title": "Campaign Agent", "status": "not_started"},
            {"id": "lead", "title": "Lead Agent", "status": "not_started"},
            {"id": "calling", "title": "Calling Agent", "status": "not_started"},
            {"id": "loan", "title": "Loan Processing Agent", "status": "not_started"},
            {"id": "document", "title": "Document Agent", "status": "not_started"},
            {"id": "lender", "title": "Lender Matching Agent", "status": "not_started"},
            {"id": "login", "title": "Login Desk Agent", "status": "not_started"},
            {"id": "approval", "title": "Approval Agent", "status": "not_started"},
            {"id": "finance", "title": "Finance Agent", "status": "not_started"},
            {"id": "mis", "title": "MIS Agent", "status": "not_started"},
        ],
    }


@router.get("/health")
def health(_admin: User = Depends(require_admin), _db: Session = Depends(get_db)) -> dict[str, str]:
    return {"status": "ok", "module": "rudra", "phase": "1"}


@router.get("/overview")
def overview(admin: User = Depends(require_admin), _db: Session = Depends(get_db)) -> dict:
    return _shell(admin)
