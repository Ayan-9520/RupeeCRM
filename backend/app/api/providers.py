"""Disconnected provider adapters. Paid services stay off until authorized."""

from fastapi import APIRouter, Depends

from app.api.deps import get_current_user
from app.core.config import settings
from app.models import User

router = APIRouter(prefix="/api/providers", tags=["providers"])


@router.get("/status")
def provider_status(user: User = Depends(get_current_user)) -> dict:
    return {
        "otp": {"mode": "mock" if settings.mobile_otp_mock else "disabled", "live": False},
        "push": {"mode": "mock", "live": False},
        "pan": {"mode": "disabled", "live": False},
        "aadhaar": {"mode": "disabled", "live": False},
        "digilocker": {"mode": "disabled", "live": False},
        "experian": {"mode": "disabled", "live": False},
        "calling": {"mode": "handset", "live": False, "configured": settings.telephony_ready},
        "whatsapp": {"mode": "disabled", "live": False},
        "sms": {"mode": "disabled", "live": False},
        "email": {"mode": "disabled", "live": False},
        "payments": {"mode": "disabled", "live": False},
        "contest_channels": {"in_app": True, "email": False, "sms": False, "whatsapp": False, "push": False},
    }
