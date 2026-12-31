"""Historical forecasts, MIS reports and JFM 2027 pilot tracking. Forecasts are not guarantees."""

from __future__ import annotations

import csv
import io
from datetime import date, datetime, timedelta, timezone
from typing import Any

from openpyxl import Workbook
from sqlalchemy.orm import Session

from app.models import CustomerDocument, Lead, LeadPurchase, LoanCase, RudraApproval, RudraPilot, RudraReport, User
from app.services.rudra_finance import DISBURSED_STAGES, _money, finance_snapshot
from app.services.rudra_ledger import profitability
from app.services.rudra_metrics import live_metrics
from app.services.rudra_orchestrator import audit, read_settings

REPORT_KINDS = (
    "daily",
    "weekly",
    "monthly_mis",
    "quarterly_mis",
    "direct",
    "dsa",
    "marketing",
    "finance",
    "productivity",
    "approvals",
    "documents",
    "targets",
    "budget",
    "risk",
)
DEFAULT_TARGETS = {
    "advertising_budget": 0,
    "raw_leads": 0,
    "qualified_leads": 0,
    "logins": 0,
    "disbursements": 0,
    "lap_revenue": 0,
    "used_car_revenue": 0,
    "dsa_targets": 0,
    "operating_expense_budget": 0,
    "profitability_target": 0,
}


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def require_writable(db: Session) -> None:
    if read_settings(db).paused:
        raise PermissionError("Emergency pause is on. Report changes are stopped.")


def forecast(db: Session) -> dict[str, Any]:
    leads = db.query(Lead).count()
    cases = db.query(LoanCase).all()
    disbursed = [case for case in cases if case.stage in DISBURSED_STAGES]
    conversion = (len(disbursed) / leads) if leads else None
    avg_disbursed = (sum(float(case.sanctioned_amount or case.loan_amount or 0) for case in disbursed) / len(disbursed)) if disbursed else None
    collected = [float(case.collected_amount or 0) for case in disbursed if float(case.collected_amount or 0) > 0]
    avg_commission = (sum(collected) / len(collected)) if collected else None
    open_cases = [case for case in cases if case.stage not in DISBURSED_STAGES | {"cancelled", "rejected"}]
    warnings = []
    if leads < 10:
        warnings.append("Fewer than 10 stored leads. Conversion forecast is weak.")
    if not disbursed:
        warnings.append("No disbursed cases are stored. Expected disbursement stays unavailable.")
    if not collected:
        warnings.append("No collected commission is stored. Expected commission stays unavailable.")
    expected_disbursement = round(len(open_cases) * conversion * avg_disbursed, 2) if conversion and avg_disbursed else None
    expected_commission = round(len(open_cases) * conversion * avg_commission, 2) if conversion and avg_commission else None
    cities: dict[str, int] = {}
    for lead in db.query(Lead).all():
        cities[lead.city or "Unknown"] = cities.get(lead.city or "Unknown", 0) + 1
    pending_docs = db.query(CustomerDocument).filter(CustomerDocument.status.in_(("pending", "rejected", "missing"))).count()
    followups = db.query(LeadPurchase).filter(LeadPurchase.next_followup_at.isnot(None), LeadPurchase.next_followup_at < utcnow()).count()
    rejections: dict[str, int] = {}
    for case in cases:
        blob = f"{case.lender_status} {case.flag}".lower()
        if "reject" in blob or case.flag == "cancelled":
            reason = case.lender_status or case.flag or "unspecified"
            rejections[reason] = rejections.get(reason, 0) + 1
    bottlenecks = []
    if pending_docs:
        bottlenecks.append(f"{pending_docs} documents are pending or rejected")
    if followups:
        bottlenecks.append(f"{followups} follow-ups are overdue")
    if open_cases:
        bottlenecks.append(f"{len(open_cases)} cases are still open")
    return {
        "lead_conversion": round(conversion, 4) if conversion is not None else None,
        "expected_monthly_disbursement": expected_disbursement,
        "expected_commission_revenue": expected_commission,
        "open_cases": len(open_cases),
        "geographic_demand": [{"city": key, "leads": value} for key, value in sorted(cities.items(), key=lambda item: -item[1])[:12]],
        "pending_documents": pending_docs,
        "overdue_followups": followups,
        "rejection_reasons": [{"reason": key, "count": value} for key, value in rejections.items()],
        "bottlenecks": bottlenecks,
        "assumptions": [
            "Conversion uses stored disbursed cases divided by stored leads.",
            "Expected disbursement uses open cases times historical conversion times average disbursed amount.",
            "These figures are historical estimates, not guaranteed outcomes.",
        ],
        "warnings": warnings,
        "guaranteed": False,
    }


def ensure_pilot(db: Session) -> RudraPilot:
    row = db.query(RudraPilot).first()
    if row:
        return row
    row = RudraPilot(
        name="JFM 2027",
        start_on=date(2027, 1, 1),
        end_on=date(2027, 3, 31),
        products=["lap", "used_car"],
        targets=dict(DEFAULT_TARGETS),
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return row


def save_pilot(db: Session, actor: User, body: dict[str, Any]) -> dict[str, Any]:
    require_writable(db)
    row = ensure_pilot(db)
    targets = dict(row.targets or DEFAULT_TARGETS)
    incoming = body.get("targets") if isinstance(body.get("targets"), dict) else body
    for key in DEFAULT_TARGETS:
        if key in incoming and incoming[key] is not None:
            targets[key] = float(incoming[key] or 0)
    row.targets = targets
    audit(db, actor, "rudra_pilot_save", "rudra_pilot", str(row.id), {"targets": targets})
    db.commit()
    db.refresh(row)
    return pilot_dashboard(db)


def _actuals(db: Session) -> dict[str, float]:
    metrics = live_metrics(db)
    finance = finance_snapshot(db)
    profit = profitability(db)
    lap_rev = next((item["revenue"] for item in profit["products"] if item["product"] in {"lap", "loan against property"}), 0)
    car_rev = next((item["revenue"] for item in profit["products"] if "car" in item["product"] or item["product"] == "used_car"), 0)
    return {
        "raw_leads": float(metrics.get("total_leads") or 0),
        "qualified_leads": float(metrics.get("qualified_leads") or 0),
        "logins": float(metrics.get("logins") or 0),
        "disbursements": float(metrics.get("disbursements") or 0),
        "lap_revenue": float(lap_rev or 0),
        "used_car_revenue": float(car_rev or 0),
        "operating_expense_budget": float(finance.get("operating_expenses") or 0),
        "profitability_target": float(finance.get("profitability") or 0),
        "advertising_budget": float(finance.get("campaign_expenses") or 0),
        "dsa_targets": float((metrics.get("channels") or {}).get("dsa_partner", {}).get("cases") or 0),
    }


def pilot_dashboard(db: Session) -> dict[str, Any]:
    row = ensure_pilot(db)
    actual = _actuals(db)
    targets = {**DEFAULT_TARGETS, **(row.targets or {})}
    comparison = []
    alerts = []
    for key, target in targets.items():
        value = actual.get(key, 0)
        comparison.append({"metric": key, "target": target, "actual": value, "variance": round(value - float(target or 0), 2)})
        if key in {"advertising_budget", "operating_expense_budget"} and target and value > float(target):
            alerts.append(f"{key} is above the stored budget")
        if key not in {"advertising_budget", "operating_expense_budget"} and target and value < float(target):
            alerts.append(f"{key} is below the stored target")
    return {
        "name": row.name,
        "start_on": row.start_on.isoformat(),
        "end_on": row.end_on.isoformat(),
        "products": row.products,
        "targets": targets,
        "actual": actual,
        "comparison": comparison,
        "alerts": alerts,
        "note": "Targets are configurable. Actuals come from stored CRM data. Simulator results are not actual business data.",
    }


def simulate(body: dict[str, Any]) -> dict[str, Any]:
    leads = float(body.get("raw_leads") or 0)
    qualify = float(body.get("qualify_rate") or 0)
    login = float(body.get("login_rate") or 0)
    disburse = float(body.get("disburse_rate") or 0)
    ticket = float(body.get("avg_ticket") or 0)
    commission = float(body.get("commission_rate") or 0)
    spend = float(body.get("advertising_budget") or 0)
    qualified = leads * qualify / 100
    logins = qualified * login / 100
    disbursed = logins * disburse / 100
    revenue = disbursed * ticket * commission / 100
    return {
        "qualified_leads": round(qualified, 2),
        "logins": round(logins, 2),
        "disbursements": round(disbursed, 2),
        "revenue": round(revenue, 2),
        "profit_after_ads": round(revenue - spend, 2),
        "simulation": True,
        "actual": False,
        "note": "Simulator output is not stored as actual business data.",
    }


def build_report(db: Session, kind: str) -> dict[str, Any]:
    if kind not in REPORT_KINDS:
        raise ValueError("Unknown report")
    metrics = live_metrics(db)
    finance = finance_snapshot(db)
    forecast_data = forecast(db)
    profit = profitability(db)
    pilot = pilot_dashboard(db)
    payload = {
        "kind": kind,
        "generated_at": utcnow().isoformat(),
        "metrics": metrics,
        "finance": finance,
        "forecast": forecast_data,
        "profitability": profit,
        "pilot": {"comparison": pilot["comparison"], "alerts": pilot["alerts"]},
        "pending_approvals": db.query(RudraApproval).filter(RudraApproval.status == "pending").count(),
        "calculation": "deterministic",
        "guaranteed": False,
    }
    return payload


def save_report(db: Session, actor: User, kind: str) -> dict[str, Any]:
    payload = build_report(db, kind)
    row = RudraReport(kind=kind, period=date.today().isoformat(), payload=payload, created_by=actor.id)
    db.add(row)
    db.commit()
    db.refresh(row)
    return {"id": str(row.id), "kind": kind, "payload": payload}


def export_report(db: Session, kind: str, fmt: str) -> tuple[bytes, str, str]:
    payload = build_report(db, kind)
    rows = [
        ("kind", kind),
        ("total_leads", payload["metrics"].get("total_leads")),
        ("qualified_leads", payload["metrics"].get("qualified_leads")),
        ("disbursements", payload["metrics"].get("disbursements")),
        ("commission_revenue", payload["finance"].get("commission_revenue")),
        ("retained_revenue", payload["finance"].get("retained_revenue")),
        ("expected_commission", payload["forecast"].get("expected_commission_revenue")),
        ("guaranteed", "no"),
    ]
    if fmt == "csv":
        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow(["field", "value"])
        writer.writerows(rows)
        return buf.getvalue().encode("utf-8"), "text/csv", f"rudra-{kind}.csv"
    if fmt == "xlsx":
        book = Workbook()
        sheet = book.active
        sheet.title = "MIS"
        sheet.append(["field", "value"])
        for row in rows:
            sheet.append(list(row))
        out = io.BytesIO()
        book.save(out)
        return out.getvalue(), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", f"rudra-{kind}.xlsx"
    if fmt == "pdf":
        lines = ["RUDRA MIS", f"Report {kind}", "Forecasts are not guaranteed."] + [f"{key}: {value}" for key, value in rows]
        content = "\n".join(lines)
        stream = f"BT /F1 12 Tf 40 750 Td ({content.replace('(', '').replace(')', '')[:800]}) Tj ET"
        pdf = (
            "%PDF-1.1\n"
            "1 0 obj<< /Type /Catalog /Pages 2 0 R >>endobj\n"
            "2 0 obj<< /Type /Pages /Kids [3 0 R] /Count 1 >>endobj\n"
            "3 0 obj<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources<< /Font<< /F1 5 0 R >> >> >>endobj\n"
            f"4 0 obj<< /Length {len(stream)} >>stream\n{stream}\nendstream\nendobj\n"
            "5 0 obj<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>endobj\n"
            "trailer<< /Root 1 0 R >>\n%%EOF\n"
        )
        return pdf.encode("latin-1", errors="ignore"), "application/pdf", f"rudra-{kind}.pdf"
    raise ValueError("Format must be csv, xlsx or pdf")
