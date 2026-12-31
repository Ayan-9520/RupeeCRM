"""Provider catalogue. Live external calls stay off. Credentials are stored only as a mask."""

from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session

from app.core.config import settings
from app.models import RudraIntegration, User
from app.services.rudra_adapters import calling_adapter_status, whatsapp_adapter_status
from app.services.rudra_local_ai import local_ai_status
from app.services.rudra_meta import insights_adapter_status, meta_status
from app.services.rudra_orchestrator import audit, read_settings

MODES = {"disconnected", "mock", "sandbox"}
PROVIDERS = (
    ("meta_lead_ads", "Meta Lead Ads", "Leads stay on CSV import until live Meta is authorized."),
    ("meta_insights", "Meta Campaign Insights", "Campaign spend stays on stored manual expenses."),
    ("google_ads", "Google Ads", "No Google Ads adapter is connected."),
    ("local_ai", "Local AI model", "Rule-based RUDRA stays active. No model is downloaded."),
    ("external_ai", "External AI model", "Paid model APIs stay disconnected."),
    ("ai_calling", "AI Calling", "Manual dispositions and mock sessions only."),
    ("speech_to_text", "Speech to text", "No transcription provider is connected."),
    ("text_to_speech", "Text to speech", "No speech provider is connected."),
    ("whatsapp_business", "WhatsApp Business", "Approved messages can be copied. Nothing is sent."),
    ("pan_verification", "PAN verification", "PAN values stay masked. No verification bureau is called."),
    ("aadhaar_digilocker", "Aadhaar or DigiLocker", "Identity providers stay disconnected."),
    ("experian", "Experian", "Credit bureau calls stay disconnected."),
    ("lender_api", "Lender APIs", "Lender matching uses published internal policy only."),
    ("email", "Email service", "RUDRA does not send mail from this centre."),
    ("payment_gateway", "Payment gateway", "No payment is executed."),
)


def require_writable(db: Session) -> None:
    if read_settings(db).paused:
        raise PermissionError("Emergency pause is on. Integration changes are stopped.")


def _mask(secret: str) -> str:
    raw = (secret or "").strip()
    if not raw:
        return ""
    tail = raw[-4:] if len(raw) >= 4 else raw
    return f"••••{tail}"


def _row(db: Session, provider: str) -> RudraIntegration | None:
    return db.query(RudraIntegration).filter(RudraIntegration.provider == provider).first()


def _base(provider: str, title: str, note: str, row: RudraIntegration | None) -> dict[str, Any]:
    mode = row.mode if row else "disconnected"
    disabled = bool(row.disabled) if row else False
    if mode not in MODES:
        mode = "disconnected"
    return {
        "id": provider,
        "title": title,
        "note": note,
        "mode": "disconnected" if disabled else mode,
        "live": False,
        "connected": False,
        "provider_called": False,
        "credentials_configured": bool(row and row.credential_mask),
        "credential_mask": row.credential_mask if row else "",
        "webhook_configured": bool(row and row.webhook_configured),
        "budget_limit": float(row.budget_limit) if row else 0,
        "usage_count": int(row.usage_count) if row else 0,
        "last_error": row.last_error if row else "",
        "approval_required": True,
        "disabled": disabled,
        "sandbox": mode == "sandbox" and not disabled,
        "mock": mode == "mock" and not disabled,
    }


def catalogue(db: Session) -> list[dict[str, Any]]:
    stored = {row.provider: row for row in db.query(RudraIntegration).all()}
    items = []
    meta = meta_status()
    local = local_ai_status()
    calling = calling_adapter_status()
    whatsapp = whatsapp_adapter_status()
    insights = insights_adapter_status()
    for provider, title, note in PROVIDERS:
        item = _base(provider, title, note, stored.get(provider))
        if provider == "meta_lead_ads":
            item["live"] = False
            item["connected"] = False
            item["provider_called"] = False
            item["status_source"] = meta["reason"]
        elif provider == "meta_insights":
            item["status_source"] = insights["reason"]
        elif provider == "local_ai":
            item["connected"] = bool(local.get("model_powered"))
            item["provider_called"] = False
            item["status_source"] = local.get("reason")
            item["model_powered"] = bool(local.get("model_powered"))
            item["download_attempted"] = bool(local.get("download_attempted"))
        elif provider == "ai_calling":
            item["status_source"] = calling["reason"]
        elif provider == "whatsapp_business":
            item["status_source"] = whatsapp["reason"]
        elif provider == "email":
            item["credentials_configured"] = item["credentials_configured"] or bool(settings.smtp_enabled)
            item["credential_mask"] = item["credential_mask"] or ("configured" if settings.smtp_enabled else "")
            item["status_source"] = "SMTP settings exist for CRM mail. RUDRA does not send from this centre."
        elif provider == "payment_gateway":
            item["credentials_configured"] = item["credentials_configured"] or bool(settings.razorpay_enabled)
            item["credential_mask"] = item["credential_mask"] or ("configured" if settings.razorpay_enabled else "")
            item["status_source"] = "Payment execution stays off."
            item["payments_executed"] = False
        else:
            item["status_source"] = "Adapter contract only. Provider-specific live work is not connected."
        item["live"] = False
        item["provider_called"] = False
        items.append(item)
    return items


def centre(db: Session) -> dict[str, Any]:
    meta = meta_status()
    return {
        "meta": meta,
        "external_actions_enabled": False,
        "live_ads": False,
        "providers": catalogue(db),
        "note": "Every external integration stays disconnected. Mock and sandbox labels do not call a provider.",
    }


def configure(db: Session, actor: User, provider: str, body: dict[str, Any]) -> dict[str, Any]:
    require_writable(db)
    known = {item[0] for item in PROVIDERS}
    if provider not in known:
        raise KeyError("Provider not found")
    mode = str(body.get("mode") or "disconnected")
    if mode == "live":
        raise PermissionError("Live mode is disabled. External providers stay disconnected.")
    if mode not in MODES:
        raise ValueError("Mode must be disconnected, mock or sandbox")
    row = _row(db, provider)
    if not row:
        row = RudraIntegration(provider=provider)
        db.add(row)
    row.mode = mode
    row.disabled = False
    if body.get("credential"):
        row.credential_mask = _mask(str(body["credential"]))
    if "webhook_url" in body:
        row.webhook_configured = bool(str(body.get("webhook_url") or "").strip())
    if body.get("budget_limit") is not None:
        row.budget_limit = max(0, float(body.get("budget_limit") or 0))
    row.last_error = ""
    row.updated_by = actor.id
    audit(db, actor, "rudra_integration_configure", "rudra_integration", provider, {"mode": mode, "provider_called": False, "live": False})
    db.commit()
    return next(item for item in catalogue(db) if item["id"] == provider)


def test_connection(db: Session, actor: User, provider: str) -> dict[str, Any]:
    require_writable(db)
    known = {item[0] for item in PROVIDERS}
    if provider not in known:
        raise KeyError("Provider not found")
    row = _row(db, provider)
    mode = row.mode if row and not row.disabled else "disconnected"
    result = {
        "id": provider,
        "tested": True,
        "mode": mode,
        "connected": False,
        "live": False,
        "provider_called": False,
        "mock_result": mode == "mock",
        "message": "Connection test stayed inside RUDRA. No provider was called.",
    }
    if row:
        row.usage_count = int(row.usage_count or 0) + 1
        row.last_error = "" if mode != "disconnected" else "Provider is disconnected."
    audit(db, actor, "rudra_integration_test", "rudra_integration", provider, {"provider_called": False})
    db.commit()
    return result


def disable(db: Session, actor: User, provider: str) -> dict[str, Any]:
    require_writable(db)
    known = {item[0] for item in PROVIDERS}
    if provider not in known:
        raise KeyError("Provider not found")
    row = _row(db, provider)
    if not row:
        row = RudraIntegration(provider=provider)
        db.add(row)
    row.mode = "disconnected"
    row.disabled = True
    row.updated_by = actor.id
    audit(db, actor, "rudra_integration_disable", "rudra_integration", provider, {"disabled": True, "provider_called": False})
    db.commit()
    return next(item for item in catalogue(db) if item["id"] == provider)
