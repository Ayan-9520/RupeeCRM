"""Meta Lead Ads adapters. Live Graph calls stay off until credentials are authorized."""

from __future__ import annotations

import hashlib
import hmac
import json
from typing import Any

from app.core.config import settings

MAX_EVENT_RETRIES = 3


def meta_status() -> dict[str, Any]:
    live = bool(settings.meta_live_enabled and settings.meta_credentials_ready)
    return {
        "live": live,
        "enabled_flag": bool(settings.meta_live_enabled),
        "credentials_configured": bool(settings.meta_credentials_ready),
        "verify_token_configured": bool(settings.meta_verify_token.strip()),
        "app_secret_configured": bool(settings.meta_app_secret.strip()),
        "page_token_configured": bool(settings.meta_page_access_token.strip()),
        "graph": graph_adapter_status(),
        "insights": insights_adapter_status(),
        "provider_called": False,
        "reason": (
            "Meta live sync is on."
            if live
            else "Meta Lead Ads stay disabled. Manual CSV, drafts and stored CRM data still work."
        ),
    }


def graph_adapter_status() -> dict[str, Any]:
    return {
        "name": "graph",
        "connected": False,
        "live": False,
        "provider_called": False,
        "reason": "Graph API is not called while Meta live integration is disabled.",
    }


def insights_adapter_status() -> dict[str, Any]:
    return {
        "name": "insights",
        "connected": False,
        "live": False,
        "provider_called": False,
        "reason": "Campaign Insights stay unavailable until Meta is authorized.",
    }


def verify_webhook(mode: str | None, token: str | None, challenge: str | None) -> str:
    expected = settings.meta_verify_token.strip()
    if not expected:
        raise PermissionError("Meta verify token is not configured")
    if (mode or "") != "subscribe" or (token or "") != expected or not challenge:
        raise PermissionError("Meta webhook verification failed")
    return challenge


def valid_signature(raw_body: bytes, header: str | None) -> bool:
    secret = settings.meta_app_secret.strip()
    if not secret or not header:
        return False
    prefix = "sha256="
    if not header.startswith(prefix):
        return False
    digest = hmac.new(secret.encode("utf-8"), raw_body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(digest, header[len(prefix) :])


def fetch_lead(_leadgen_id: str) -> dict[str, Any]:
    """Never retrieve a live Meta lead while the adapter is disabled."""
    return {
        "status": "disabled",
        "provider_called": False,
        "lead": None,
        "reason": "Lead retrieval waits for authorized Meta credentials.",
    }


def fetch_insights(_campaign_ext_id: str) -> dict[str, Any]:
    return {
        "status": "unavailable",
        "provider_called": False,
        "impressions": None,
        "clicks": None,
        "spend": None,
        "reason": "Insights are unavailable without a live Meta connection.",
    }


def extract_leadgen_events(payload: dict[str, Any], platform: str) -> list[dict[str, Any]]:
    events: list[dict[str, Any]] = []
    for entry in payload.get("entry") or []:
        if not isinstance(entry, dict):
            continue
        for change in entry.get("changes") or []:
            if not isinstance(change, dict):
                continue
            value = change.get("value") if isinstance(change.get("value"), dict) else {}
            leadgen_id = str(value.get("leadgen_id") or "").strip()
            campaign_ext_id = str(value.get("campaign_id") or "").strip()
            adset_id = str(value.get("adgroup_id") or value.get("adset_id") or "").strip()
            ad_id = str(value.get("ad_id") or "").strip()
            event_key = leadgen_id or hashlib.sha256(
                json.dumps({"platform": platform, "value": value, "entry": entry.get("id")}, sort_keys=True).encode()
            ).hexdigest()
            events.append(
                {
                    "event_key": f"{platform}:{event_key}",
                    "platform": platform,
                    "leadgen_id": leadgen_id,
                    "campaign_ext_id": campaign_ext_id,
                    "adset_id": adset_id,
                    "ad_id": ad_id,
                    "payload": {"entry_id": entry.get("id"), "change": change},
                }
            )
    if not events:
        digest = hashlib.sha256(json.dumps(payload, sort_keys=True, default=str).encode()).hexdigest()
        events.append(
            {
                "event_key": f"{platform}:{digest}",
                "platform": platform,
                "leadgen_id": "",
                "campaign_ext_id": "",
                "adset_id": "",
                "ad_id": "",
                "payload": payload,
            }
        )
    return events
