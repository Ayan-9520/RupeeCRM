"""Internal campaign desk. Drafts, CSV import and stored spend. No live ads."""

from __future__ import annotations

import csv
import io
import re
import uuid
from datetime import date, datetime, timezone
from typing import Any

from openpyxl import load_workbook
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models import (
    Lead,
    LoanCase,
    RudraCampaign,
    RudraCampaignExpense,
    RudraCampaignLead,
    RudraMetaEvent,
    RudraSyncRun,
    User,
)
from app.services.leads import create_lead_from_website_payload, mask_phone, normalize_phone
from app.services.rudra_meta import MAX_EVENT_RETRIES, extract_leadgen_events, fetch_insights, fetch_lead, meta_status
from app.services.rudra_metrics import DISBURSED_STAGES, LOGIN_STAGES, QUALIFIED_SCORES
from app.services.rudra_orchestrator import audit, read_settings

PRODUCTS = {"lap", "used_car"}
PLATFORMS = {"facebook", "instagram", "manual", "csv"}
ORIGINS = {"unavailable", "manual", "simulated", "provider"}
CONSENT_TRUE = {"1", "true", "yes", "y", "consented", "opt_in", "opt-in"}
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _money(value: Any) -> float:
    return round(float(value or 0), 2)


def _digits(phone: str | None) -> str:
    return re.sub(r"\D", "", phone or "")[-10:]


def _product_ok(product: str) -> str:
    value = (product or "").strip().lower().replace(" ", "_")
    if value in {"loan_against_property", "loan_lap"}:
        return "lap"
    if value in {"used_car_loan", "car", "auto", "usedcar"}:
        return "used_car"
    if value not in PRODUCTS:
        raise ValueError("Product must be LAP or Used Car Loan")
    return value


def _platform_ok(platform: str) -> str:
    value = (platform or "manual").strip().lower()
    if value not in PLATFORMS:
        raise ValueError("Platform must be facebook, instagram, manual or csv")
    return value


def _consent_ok(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    return str(value or "").strip().lower() in CONSENT_TRUE


def _lead_payload(product: str, row: dict[str, Any], campaign: RudraCampaign) -> dict[str, Any]:
    phone = str(row.get("full_phone") or row.get("phone") or "").strip()
    if len(_digits(phone)) < 10:
        raise ValueError("A 10-digit phone is required")
    email = str(row.get("email") or "").strip()
    if email and not EMAIL_RE.match(email):
        raise ValueError("Email format is invalid")
    if product == "lap":
        loan_type, subtype = "lap", "loan_lap"
    else:
        loan_type, subtype = "auto", "loan_auto"
    return {
        "applicant_name": str(row.get("applicant_name") or row.get("name") or "Campaign Lead").strip() or "Campaign Lead",
        "full_phone": phone,
        "email": email or None,
        "city": str(row.get("city") or "Unknown").strip() or "Unknown",
        "state": str(row.get("state") or "").strip() or None,
        "loan_amount": row.get("loan_amount") or row.get("amount") or 0,
        "loan_type": loan_type,
        "product_category": "loan",
        "product_subtype": subtype,
        "source": "rudra_campaign",
        "utm_source": campaign.platform,
        "utm_medium": "rudra_campaign",
        "utm_campaign": campaign.name,
        "is_marketplace": False,
        "sale_available": False,
        "status": "available",
        "product_details": {
            "campaign_id": str(campaign.id),
            "campaign_name": campaign.name,
            "product": product,
            "used_car": product == "used_car",
            "consent": True,
        },
    }


def campaign_out(row: RudraCampaign) -> dict[str, Any]:
    return {
        "id": str(row.id),
        "name": row.name,
        "product": row.product,
        "platform": row.platform,
        "status": row.status,
        "campaign_ext_id": row.campaign_ext_id,
        "adset_id": row.adset_id,
        "ad_id": row.ad_id,
        "lead_source": row.lead_source,
        "budget": _money(row.budget),
        "target_leads": row.target_leads,
        "target_cpl": _money(row.target_cpl),
        "creative_brief": row.creative_brief,
        "impressions": row.impressions,
        "clicks": row.clicks,
        "impressions_source": row.impressions_source,
        "clicks_source": row.clicks_source,
        "spend_source": row.spend_source,
        "created_at": row.created_at.isoformat() if row.created_at else None,
    }


def require_writable(db: Session) -> None:
    if read_settings(db).paused:
        raise PermissionError("Emergency pause is on. Campaign changes are stopped.")


def create_campaign(db: Session, actor: User, body: dict[str, Any]) -> RudraCampaign:
    require_writable(db)
    name = str(body.get("name") or "").strip()
    if len(name) < 3:
        raise ValueError("Campaign name is required")
    row = RudraCampaign(
        name=name[:160],
        product=_product_ok(str(body.get("product") or "lap")),
        platform=_platform_ok(str(body.get("platform") or "manual")),
        status="draft",
        campaign_ext_id=str(body.get("campaign_ext_id") or "")[:80],
        adset_id=str(body.get("adset_id") or "")[:80],
        ad_id=str(body.get("ad_id") or "")[:80],
        budget=_money(body.get("budget")),
        target_leads=int(body.get("target_leads") or 0),
        target_cpl=_money(body.get("target_cpl")),
        creative_brief=str(body.get("creative_brief") or ""),
        created_by=actor.id,
    )
    db.add(row)
    db.flush()
    audit(db, actor, "campaign_draft_created", "rudra_campaign", str(row.id), {"name": row.name, "product": row.product})
    db.commit()
    db.refresh(row)
    return row


def update_campaign(db: Session, actor: User, campaign_id: uuid.UUID, body: dict[str, Any]) -> RudraCampaign:
    require_writable(db)
    row = db.query(RudraCampaign).filter(RudraCampaign.id == campaign_id).first()
    if not row:
        raise KeyError("Campaign not found")
    if "name" in body and str(body.get("name") or "").strip():
        row.name = str(body["name"]).strip()[:160]
    if "budget" in body:
        row.budget = _money(body.get("budget"))
    if "target_leads" in body:
        row.target_leads = int(body.get("target_leads") or 0)
    if "target_cpl" in body:
        row.target_cpl = _money(body.get("target_cpl"))
    if "creative_brief" in body:
        row.creative_brief = str(body.get("creative_brief") or "")
    if "campaign_ext_id" in body:
        row.campaign_ext_id = str(body.get("campaign_ext_id") or "")[:80]
    if "adset_id" in body:
        row.adset_id = str(body.get("adset_id") or "")[:80]
    if "ad_id" in body:
        row.ad_id = str(body.get("ad_id") or "")[:80]
    if body.get("impressions") not in (None, ""):
        row.impressions = int(body["impressions"])
        row.impressions_source = "manual"
    if body.get("clicks") not in (None, ""):
        row.clicks = int(body["clicks"])
        row.clicks_source = "manual"
    audit(db, actor, "campaign_draft_updated", "rudra_campaign", str(row.id), {"name": row.name})
    db.commit()
    db.refresh(row)
    return row


def publish_blocked() -> dict[str, Any]:
    return {
        "published": False,
        "live_ads": False,
        "spend_started": False,
        "note": "Live advertisements stay unpublished. Drafts remain internal.",
    }


def add_expense(db: Session, actor: User, campaign_id: uuid.UUID, body: dict[str, Any]) -> RudraCampaignExpense:
    require_writable(db)
    campaign = db.query(RudraCampaign).filter(RudraCampaign.id == campaign_id).first()
    if not campaign:
        raise KeyError("Campaign not found")
    amount = _money(body.get("amount"))
    if amount <= 0:
        raise ValueError("Expense amount must be greater than zero")
    spent_on = body.get("spent_on") or date.today().isoformat()
    row = RudraCampaignExpense(
        campaign_id=campaign.id,
        amount=amount,
        spent_on=date.fromisoformat(str(spent_on)[:10]),
        note=str(body.get("note") or "")[:240],
        data_origin="manual",
        created_by=actor.id,
    )
    campaign.spend_source = "manual"
    db.add(row)
    audit(db, actor, "campaign_expense_recorded", "rudra_campaign", str(campaign.id), {"amount": amount, "origin": "manual"})
    db.commit()
    db.refresh(row)
    return row


def _existing_campaign_phone(db: Session, campaign_id: uuid.UUID, phone: str) -> Lead | None:
    tail = _digits(phone)
    links = db.query(RudraCampaignLead).filter(RudraCampaignLead.campaign_id == campaign_id).all()
    lead_ids = [link.lead_id for link in links]
    if not lead_ids:
        return None
    for lead in db.query(Lead).filter(Lead.id.in_(lead_ids)).all():
        if _digits(lead.full_phone) == tail:
            return lead
    return None


def attach_lead(
    db: Session,
    actor: User | None,
    campaign: RudraCampaign,
    row: dict[str, Any],
    *,
    origin: str,
    platform: str,
    consent_source: str,
) -> dict[str, Any]:
    if origin not in ORIGINS:
        origin = "manual"
    if not _consent_ok(row.get("consent")):
        raise ValueError("Consent is required before a campaign lead is stored")
    payload = _lead_payload(campaign.product, row, campaign)
    phone = normalize_phone(payload["full_phone"])
    existing = _existing_campaign_phone(db, campaign.id, phone)
    duplicate = existing is not None
    if not existing:
        tail = _digits(phone)
        for candidate in db.query(Lead).all():
            if _digits(candidate.full_phone) == tail:
                existing = candidate
                duplicate = True
                break
    lead = existing or create_lead_from_website_payload(db, payload)
    if not duplicate:
        lead.masked_phone = lead.masked_phone or mask_phone(lead.full_phone)
        lead.is_marketplace = False
        lead.sale_available = False
        db.add(lead)
        db.commit()
        db.refresh(lead)
    link = (
        db.query(RudraCampaignLead)
        .filter(RudraCampaignLead.campaign_id == campaign.id, RudraCampaignLead.lead_id == lead.id)
        .first()
    )
    if not link:
        link = RudraCampaignLead(
            campaign_id=campaign.id,
            lead_id=lead.id,
            platform=platform,
            campaign_ext_id=str(row.get("campaign_ext_id") or campaign.campaign_ext_id or "")[:80],
            adset_id=str(row.get("adset_id") or campaign.adset_id or "")[:80],
            ad_id=str(row.get("ad_id") or campaign.ad_id or "")[:80],
            leadgen_id=str(row.get("leadgen_id") or "")[:80],
            consent=True,
            consent_source=consent_source,
            data_origin=origin,
            duplicate=duplicate,
        )
        db.add(link)
    audit(
        db,
        actor,
        "campaign_lead_imported",
        "rudra_campaign",
        str(campaign.id),
        {"lead_id": str(lead.id), "duplicate": duplicate, "origin": origin},
    )
    db.commit()
    return {
        "lead_id": str(lead.id),
        "duplicate": duplicate,
        "consent": True,
        "origin": origin,
        "marketplace": False,
    }


def _rows_from_csv(raw: bytes) -> list[dict[str, Any]]:
    text = raw.decode("utf-8-sig")
    reader = csv.DictReader(io.StringIO(text))
    return [{str(k or "").strip().lower(): v for k, v in row.items()} for row in reader]


def _rows_from_xlsx(raw: bytes) -> list[dict[str, Any]]:
    book = load_workbook(io.BytesIO(raw), read_only=True, data_only=True)
    sheet = book.active
    rows = list(sheet.iter_rows(values_only=True))
    if not rows:
        return []
    headers = [str(cell or "").strip().lower() for cell in rows[0]]
    out: list[dict[str, Any]] = []
    for values in rows[1:]:
        out.append({headers[i]: values[i] if i < len(values) else None for i in range(len(headers))})
    return out


def import_rows(db: Session, actor: User, campaign_id: uuid.UUID, rows: list[dict[str, Any]], origin: str = "manual") -> dict[str, Any]:
    require_writable(db)
    campaign = db.query(RudraCampaign).filter(RudraCampaign.id == campaign_id).first()
    if not campaign:
        raise KeyError("Campaign not found")
    imported = 0
    duplicates = 0
    rejected: list[dict[str, str]] = []
    for index, row in enumerate(rows, start=1):
        try:
            result = attach_lead(db, actor, campaign, row, origin=origin, platform=campaign.platform if campaign.platform != "manual" else "csv", consent_source="csv")
            imported += 1
            if result["duplicate"]:
                duplicates += 1
        except ValueError as exc:
            rejected.append({"row": str(index), "reason": str(exc)})
    run = RudraSyncRun(
        kind="csv_import",
        status="completed",
        detail={"campaign_id": str(campaign.id), "imported": imported, "duplicates": duplicates, "rejected": len(rejected)},
    )
    db.add(run)
    db.commit()
    return {"imported": imported, "duplicates": duplicates, "rejected": rejected, "origin": origin}


def import_file(db: Session, actor: User, campaign_id: uuid.UUID, filename: str, raw: bytes) -> dict[str, Any]:
    name = (filename or "").lower()
    if name.endswith(".xlsx"):
        rows = _rows_from_xlsx(raw)
    elif name.endswith(".csv") or not name:
        rows = _rows_from_csv(raw)
    else:
        raise ValueError("Upload a CSV or Excel file")
    return import_rows(db, actor, campaign_id, rows, origin="manual")


def _case_matches(lead: Lead, case: LoanCase, product: str) -> bool:
    if _digits(lead.full_phone) != _digits(case.client_phone):
        return False
    loan = (case.loan_type or "").strip().lower()
    if product == "lap":
        return loan in {"lap", "loan_lap", "loan against property"}
    return loan in {"auto", "used_car", "car", "used car loan"}


def campaign_metrics(db: Session, campaign: RudraCampaign) -> dict[str, Any]:
    links = db.query(RudraCampaignLead).filter(RudraCampaignLead.campaign_id == campaign.id).all()
    lead_ids = [link.lead_id for link in links]
    leads = db.query(Lead).filter(Lead.id.in_(lead_ids)).all() if lead_ids else []
    raw_leads = len(leads)
    qualified = sum(1 for lead in leads if (lead.score or "") in QUALIFIED_SCORES)
    cases = db.query(LoanCase).all()
    matched: list[LoanCase] = []
    seen: set[uuid.UUID] = set()
    for lead in leads:
        for case in cases:
            if case.id in seen:
                continue
            if _case_matches(lead, case, campaign.product):
                matched.append(case)
                seen.add(case.id)
    logins = sum(1 for case in matched if case.stage in LOGIN_STAGES)
    disbursed_cases = [case for case in matched if case.stage in DISBURSED_STAGES]
    disbursements = len(disbursed_cases)
    revenue = _money(sum(float(case.collected_amount or 0) for case in disbursed_cases))
    spend = _money(
        db.query(func.coalesce(func.sum(RudraCampaignExpense.amount), 0))
        .filter(RudraCampaignExpense.campaign_id == campaign.id)
        .scalar()
    )
    spend_source = campaign.spend_source if spend else "unavailable"
    budget = _money(campaign.budget)

    def ratio(numer: float, denom: float) -> float | None:
        if denom <= 0:
            return None
        return round(numer / denom, 2)

    cpl = ratio(spend, raw_leads) if spend else None
    cpql = ratio(spend, qualified) if spend else None
    cost_login = ratio(spend, logins) if spend else None
    cost_disb = ratio(spend, disbursements) if spend else None
    profitability = round(revenue - spend, 2) if spend else None
    roas = ratio(revenue, spend) if spend else None
    utilization = ratio(spend * 100, budget) if budget else None
    return {
        **campaign_out(campaign),
        "actual_spend": spend if spend else None,
        "spend_source": spend_source,
        "raw_leads": raw_leads,
        "qualified_leads": qualified,
        "loan_logins": logins,
        "disbursements": disbursements,
        "commission_revenue": revenue,
        "cost_per_lead": cpl,
        "cost_per_qualified_lead": cpql,
        "cost_per_login": cost_login,
        "cost_per_disbursement": cost_disb,
        "profitability": profitability,
        "revenue_to_ad_spend": roas,
        "budget_utilization": utilization,
        "impressions": campaign.impressions,
        "clicks": campaign.clicks,
        "data_origin": {
            "spend": spend_source,
            "impressions": campaign.impressions_source,
            "clicks": campaign.clicks_source,
            "leads": "manual" if raw_leads else "unavailable",
            "provider": "unavailable",
        },
        "calculation": "deterministic",
    }


def _period_key(stamp: datetime | None, grain: str) -> str:
    if not stamp:
        return "unknown"
    if grain == "monthly":
        return stamp.strftime("%Y-%m")
    if grain == "weekly":
        iso = stamp.isocalendar()
        return f"{iso.year}-W{iso.week:02d}"
    return stamp.strftime("%Y-%m-%d")


def marketing_dashboard(db: Session) -> dict[str, Any]:
    campaigns = db.query(RudraCampaign).order_by(RudraCampaign.created_at.desc()).all()
    rows = [campaign_metrics(db, campaign) for campaign in campaigns]
    spend_values = [row["actual_spend"] for row in rows if row["actual_spend"] is not None]
    total_spend = _money(sum(spend_values)) if spend_values else None
    total_leads = sum(row["raw_leads"] for row in rows)
    total_qualified = sum(row["qualified_leads"] for row in rows)
    total_logins = sum(row["loan_logins"] for row in rows)
    total_disb = sum(row["disbursements"] for row in rows)
    total_revenue = _money(sum(row["commission_revenue"] for row in rows))

    def product_bucket(product: str) -> dict[str, Any]:
        subset = [row for row in rows if row["product"] == product]
        spend = [row["actual_spend"] for row in subset if row["actual_spend"] is not None]
        return {
            "campaigns": len(subset),
            "leads": sum(row["raw_leads"] for row in subset),
            "qualified_leads": sum(row["qualified_leads"] for row in subset),
            "spend": _money(sum(spend)) if spend else None,
            "spend_source": "manual" if spend else "unavailable",
        }

    def platform_bucket(platform: str) -> dict[str, Any]:
        subset = [row for row in rows if row["platform"] == platform]
        spend = [row["actual_spend"] for row in subset if row["actual_spend"] is not None]
        return {
            "campaigns": len(subset),
            "leads": sum(row["raw_leads"] for row in subset),
            "spend": _money(sum(spend)) if spend else None,
            "provider": "unavailable",
        }

    links = db.query(RudraCampaignLead).all()
    lead_ids = [link.lead_id for link in links]
    leads = {lead.id: lead for lead in db.query(Lead).filter(Lead.id.in_(lead_ids)).all()} if lead_ids else {}
    geo: dict[str, dict[str, int]] = {}
    trends = {"daily": {}, "weekly": {}, "monthly": {}}
    for link in links:
        lead = leads.get(link.lead_id)
        if not lead:
            continue
        city = (lead.city or "Unknown").strip() or "Unknown"
        state = (lead.state or "Unknown").strip() or "Unknown"
        key = f"{city}, {state}"
        geo.setdefault(key, {"city": city, "state": state, "leads": 0})
        geo[key]["leads"] += 1
        for grain in trends:
            bucket = _period_key(link.created_at, grain)
            trends[grain][bucket] = trends[grain].get(bucket, 0) + 1

    ranked = sorted(rows, key=lambda row: (row["qualified_leads"], row["raw_leads"], row["commission_revenue"]), reverse=True)
    alerts: list[dict[str, str]] = []
    meta = meta_status()
    if not meta["live"]:
        alerts.append({"id": "meta_disabled", "severity": "info", "title": "Meta live sync is disabled", "note": meta["reason"]})
    for row in rows:
        if row["budget"] and row["actual_spend"] and row["actual_spend"] > row["budget"]:
            alerts.append({"id": f"overspend-{row['id']}", "severity": "high", "title": f"{row['name']} is over budget", "note": "Manual spend is above the stored budget."})
        if row["actual_spend"] and row["raw_leads"] == 0:
            alerts.append({"id": f"noleads-{row['id']}", "severity": "medium", "title": f"{row['name']} has spend and no leads", "note": "Check the import or attribution."})
        if row["target_cpl"] and row["cost_per_lead"] and row["cost_per_lead"] > row["target_cpl"]:
            alerts.append({"id": f"cpl-{row['id']}", "severity": "medium", "title": f"{row['name']} CPL is above target", "note": "Cost per lead uses stored manual spend."})
        if row["budget_utilization"] and row["budget_utilization"] >= 90:
            alerts.append({"id": f"util-{row['id']}", "severity": "medium", "title": f"{row['name']} budget is almost used", "note": "Utilization uses manual spend against the draft budget."})

    spend_for_ratios = total_spend or 0
    return {
        "meta": meta,
        "totals": {
            "advertising_expenditure": total_spend,
            "spend_source": "manual" if total_spend else "unavailable",
            "campaigns": len(rows),
            "raw_leads": total_leads,
            "qualified_leads": total_qualified,
            "loan_logins": total_logins,
            "disbursements": total_disb,
            "commission_revenue": total_revenue,
            "cost_per_lead": round(spend_for_ratios / total_leads, 2) if total_spend and total_leads else None,
            "cost_per_qualified_lead": round(spend_for_ratios / total_qualified, 2) if total_spend and total_qualified else None,
            "cost_per_login": round(spend_for_ratios / total_logins, 2) if total_spend and total_logins else None,
            "cost_per_disbursement": round(spend_for_ratios / total_disb, 2) if total_spend and total_disb else None,
            "revenue_to_ad_spend": round(total_revenue / total_spend, 2) if total_spend else None,
            "profitability": round(total_revenue - total_spend, 2) if total_spend else None,
        },
        "facebook": platform_bucket("facebook"),
        "instagram": platform_bucket("instagram"),
        "products": {"lap": product_bucket("lap"), "used_car": product_bucket("used_car")},
        "funnel": {
            "raw_leads": total_leads,
            "qualified_leads": total_qualified,
            "loan_logins": total_logins,
            "disbursements": total_disb,
        },
        "campaigns": rows,
        "best": ranked[:3],
        "worst": list(reversed(ranked[-3:])) if ranked else [],
        "geo": sorted(geo.values(), key=lambda item: item["leads"], reverse=True),
        "trends": {grain: [{"period": key, "leads": value} for key, value in sorted(values.items())] for grain, values in trends.items()},
        "alerts": alerts,
        "live_ads": False,
        "calculation": "deterministic",
    }


def store_webhook_events(db: Session, platform: str, payload: dict[str, Any]) -> dict[str, Any]:
    stored = 0
    duplicates = 0
    held = 0
    for item in extract_leadgen_events(payload, platform):
        existing = db.query(RudraMetaEvent).filter(RudraMetaEvent.event_key == item["event_key"]).first()
        if existing:
            duplicates += 1
            continue
        live = meta_status()["live"]
        status = "held_disabled" if not live else "received"
        event = RudraMetaEvent(
            event_key=item["event_key"],
            platform=platform,
            status=status,
            payload=item["payload"],
            campaign_ext_id=item["campaign_ext_id"],
            adset_id=item["adset_id"],
            ad_id=item["ad_id"],
            leadgen_id=item["leadgen_id"],
        )
        db.add(event)
        stored += 1
        if not live:
            held += 1
        else:
            process_event(db, event)
    db.add(
        RudraSyncRun(
            kind=f"webhook_{platform}",
            status="held_disabled" if not meta_status()["live"] else "received",
            detail={"stored": stored, "duplicates": duplicates, "held": held, "provider_called": False},
        )
    )
    db.commit()
    return {"stored": stored, "duplicates": duplicates, "held": held, "live": meta_status()["live"], "provider_called": False}


def process_event(db: Session, event: RudraMetaEvent) -> RudraMetaEvent:
    if event.status == "processed":
        return event
    if event.retry_count >= MAX_EVENT_RETRIES and event.status == "failed":
        return event
    if not meta_status()["live"]:
        event.status = "held_disabled"
        event.last_error = "Meta live retrieval is disabled"
        event.processed_at = utcnow()
        db.add(event)
        return event
    fetched = fetch_lead(event.leadgen_id)
    event.retry_count += 1
    event.status = "failed"
    event.last_error = fetched.get("reason") or "Lead retrieval failed"
    db.add(event)
    return event


def retry_failed_events(db: Session, actor: User) -> dict[str, Any]:
    require_writable(db)
    rows = db.query(RudraMetaEvent).filter(RudraMetaEvent.status.in_(("failed", "held_disabled"))).all()
    retried = 0
    for event in rows:
        if event.retry_count >= MAX_EVENT_RETRIES:
            continue
        event.retry_count += 1
        if not meta_status()["live"]:
            event.status = "held_disabled"
            event.last_error = "Retry stored. Live Meta retrieval is still disabled."
        else:
            process_event(db, event)
        retried += 1
    db.add(RudraSyncRun(kind="event_retry", status="completed", detail={"retried": retried, "provider_called": False}))
    audit(db, actor, "meta_events_retried", "rudra_meta", None, {"retried": retried})
    db.commit()
    return {"retried": retried, "live": meta_status()["live"], "provider_called": False}


def sync_history(db: Session) -> dict[str, Any]:
    runs = db.query(RudraSyncRun).order_by(RudraSyncRun.created_at.desc()).limit(30).all()
    events = db.query(RudraMetaEvent).order_by(RudraMetaEvent.created_at.desc()).limit(30).all()
    insights = fetch_insights("")
    return {
        "meta": meta_status(),
        "insights": insights,
        "runs": [
            {
                "id": str(row.id),
                "kind": row.kind,
                "status": row.status,
                "detail": row.detail or {},
                "created_at": row.created_at.isoformat() if row.created_at else None,
            }
            for row in runs
        ],
        "events": [
            {
                "id": str(row.id),
                "event_key": row.event_key,
                "platform": row.platform,
                "status": row.status,
                "campaign_ext_id": row.campaign_ext_id,
                "ad_id": row.ad_id,
                "leadgen_id": row.leadgen_id,
                "retry_count": row.retry_count,
                "last_error": row.last_error,
                "created_at": row.created_at.isoformat() if row.created_at else None,
            }
            for row in events
        ],
    }


def campaign_review(db: Session) -> dict[str, Any]:
    dash = marketing_dashboard(db)
    if not dash["campaigns"]:
        return {
            "title": "Campaign performance",
            "status": "unavailable",
            "note": "No campaign drafts or imported leads are stored yet. No campaign total was invented.",
            "calculation": "deterministic",
        }
    return {
        "title": "Campaign performance",
        "status": "ready",
        "totals": dash["totals"],
        "campaigns": dash["campaigns"][:8],
        "alerts": dash["alerts"],
        "live_ads": False,
        "calculation": "deterministic",
    }
