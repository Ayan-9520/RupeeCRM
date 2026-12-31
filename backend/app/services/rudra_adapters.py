"""Future calling and WhatsApp adapters. Live provider calls stay disabled."""

from __future__ import annotations

from typing import Any

from app.core.config import settings


def calling_adapter_status() -> dict[str, Any]:
    return {
        "name": "ai_calling",
        "connected": False,
        "live": False,
        "provider_called": False,
        "placed": False,
        "handset_fallback": not settings.telephony_ready,
        "reason": "AI calling stays disabled. Manual dispositions and mock sessions still work. No automated call is placed.",
    }


def whatsapp_adapter_status() -> dict[str, Any]:
    return {
        "name": "whatsapp_business",
        "connected": False,
        "live": False,
        "provider_called": False,
        "sent": False,
        "unofficial_automation": False,
        "reason": "Official WhatsApp Business API stays disabled. Approved messages can be copied for permitted manual use. No message is sent.",
    }


def adapters_status() -> dict[str, Any]:
    return {
        "calling": calling_adapter_status(),
        "whatsapp": whatsapp_adapter_status(),
        "external_actions_enabled": False,
    }
