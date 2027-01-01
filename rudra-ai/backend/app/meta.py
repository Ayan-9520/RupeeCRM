from __future__ import annotations

import hashlib
import hmac
import json
import urllib.error
import urllib.parse
import urllib.request
from typing import Any

from app.config import settings


def meta_status() -> dict[str, Any]:
    live = settings.meta_live
    return {
        "live": live,
        "enabled_flag": bool(settings.meta_live_enabled),
        "credentials_configured": settings.meta_credentials_ready,
        "verify_token_configured": bool(settings.meta_verify_token.strip()),
        "app_secret_configured": bool(settings.meta_app_secret.strip()),
        "page_token_configured": bool(settings.meta_page_access_token.strip()),
        "test_ingest": bool(settings.meta_test_ingest),
        "provider_called": False,
        "live_ads": False,
        "reason": "Meta Lead Ads live sync is on." if live else "Meta webhook can verify and store events. Graph fetch waits for credentials and META_LIVE_ENABLED=true.",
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
            event_key = leadgen_id or hashlib.sha256(
                json.dumps({"platform": platform, "value": value, "entry": entry.get("id")}, sort_keys=True).encode()
            ).hexdigest()
            events.append(
                {
                    "event_key": f"{platform}:{event_key}",
                    "platform": platform,
                    "leadgen_id": leadgen_id,
                    "campaign_ext_id": str(value.get("campaign_id") or "").strip(),
                    "adset_id": str(value.get("adgroup_id") or value.get("adset_id") or "").strip(),
                    "ad_id": str(value.get("ad_id") or "").strip(),
                    "field_data": value.get("field_data") if isinstance(value.get("field_data"), list) else [],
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
                "field_data": [],
                "payload": payload,
            }
        )
    return events


def _field_map(field_data: list[Any]) -> dict[str, str]:
    mapped: dict[str, str] = {}
    for item in field_data:
        if not isinstance(item, dict):
            continue
        name = str(item.get("name") or "").strip().lower()
        values = item.get("values") if isinstance(item.get("values"), list) else []
        mapped[name] = str(values[0]).strip() if values else ""
    return mapped


def lead_from_fields(fields: dict[str, str], event: dict[str, Any]) -> dict[str, Any]:
    product_raw = (fields.get("product") or fields.get("loan_type") or "lap").lower()
    product = "used_car" if "car" in product_raw else "lap"
    amount = fields.get("loan_amount") or fields.get("amount") or "0"
    income = fields.get("monthly_income") or fields.get("income") or "0"
    try:
        loan_amount = float(str(amount).replace(",", "") or 0)
    except ValueError:
        loan_amount = 0
    try:
        monthly_income = float(str(income).replace(",", "") or 0)
    except ValueError:
        monthly_income = 0
    return {
        "leadgen_id": event.get("leadgen_id") or "",
        "applicant_name": fields.get("full_name") or fields.get("name") or "Meta Lead",
        "phone": fields.get("phone_number") or fields.get("phone") or "",
        "email": fields.get("email") or "",
        "city": fields.get("city") or "",
        "product": product,
        "loan_amount": loan_amount,
        "monthly_income": monthly_income,
        "campaign_ext_id": event.get("campaign_ext_id") or "",
        "adset_id": event.get("adset_id") or "",
        "ad_id": event.get("ad_id") or "",
        "platform": event.get("platform") or "facebook",
        "consent": True,
        "payload": {"fields": fields, "event": event.get("payload") or {}},
    }


def fetch_lead(leadgen_id: str) -> dict[str, Any]:
    if not settings.meta_live:
        return {
            "status": "disabled",
            "provider_called": False,
            "lead": None,
            "reason": "Lead retrieval waits for authorized Meta credentials.",
        }
    query = urllib.parse.urlencode(
        {
            "access_token": settings.meta_page_access_token.strip(),
            "fields": "created_time,ad_id,adset_id,campaign_id,field_data,platform",
        }
    )
    url = f"https://graph.facebook.com/{settings.meta_graph_version}/{leadgen_id}?{query}"
    try:
        with urllib.request.urlopen(url, timeout=15) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
        return {"status": "error", "provider_called": True, "lead": None, "reason": str(exc)}
    fields = _field_map(payload.get("field_data") or [])
    event = {
        "leadgen_id": leadgen_id,
        "campaign_ext_id": str(payload.get("campaign_id") or ""),
        "adset_id": str(payload.get("adset_id") or ""),
        "ad_id": str(payload.get("ad_id") or ""),
        "platform": str(payload.get("platform") or "facebook"),
        "payload": payload,
    }
    return {"status": "ok", "provider_called": True, "lead": lead_from_fields(fields, event), "reason": ""}
