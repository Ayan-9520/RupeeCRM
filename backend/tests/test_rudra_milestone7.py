"""Milestone 7: finance ledger, forecasting, MIS and pilot management."""

from __future__ import annotations

import json
import secrets
import urllib.error
import urllib.request
import uuid

from app.core.security import hash_password
from app.db.session import SessionLocal
from app.models import RudraBudget, RudraClawback, RudraExpense, RudraPilot, RudraReport, User

API = "http://127.0.0.1:8000"


def call(method: str, path: str, token: str | None = None, payload: dict | None = None, raw: bytes | None = None, content_type: str | None = None):
    headers: dict[str, str] = {}
    data = None
    if token:
        headers["Authorization"] = f"Bearer {token}"
    if payload is not None:
        data = json.dumps(payload).encode()
        headers["Content-Type"] = "application/json"
    if raw is not None:
        data = raw
        if content_type:
            headers["Content-Type"] = content_type
    req = urllib.request.Request(API + path, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=30) as res:
            return res.status, res.read(), dict(res.headers)
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read(), dict(exc.headers)


def login(email: str, password: str) -> str:
    status, body, _ = call("POST", "/api/auth/login", payload={"email": email, "password": password})
    if status != 200:
        raise RuntimeError(f"login failed: {status}")
    return json.loads(body)["access_token"]


def main() -> None:
    checks: list[tuple[str, bool]] = []

    def check(name: str, ok: bool) -> None:
        checks.append((name, bool(ok)))
        print(("PASS" if ok else "FAIL"), name)

    db = SessionLocal()
    tag = uuid.uuid4().hex[:8]
    password = secrets.token_urlsafe(16)
    user_ids: list[uuid.UUID] = []
    expense_ids: list[uuid.UUID] = []
    clawback_ids: list[uuid.UUID] = []
    report_ids: list[uuid.UUID] = []
    try:
        admin = User(email=f"rudra-m7-admin-{tag}@verify.rupeedial.in", full_name="Rudra M7 Admin", password_hash=hash_password(password), role="admin", is_active=True)
        partner = User(email=f"rudra-m7-dsa-{tag}@verify.rupeedial.in", full_name="Rudra M7 Partner", password_hash=hash_password(password), role="dsa", is_active=True)
        db.add_all([admin, partner])
        db.flush()
        user_ids = [admin.id, partner.id]
        db.commit()

        partner_token = login(partner.email, password)
        status, _, _ = call("GET", "/api/rudra/ledger", token=partner_token)
        check("partner cannot open ledger", status == 403)

        token = login(admin.email, password)
        status, body, _ = call("GET", "/api/rudra/finance", token=token)
        finance = json.loads(body) if status == 200 else {}
        check("finance snapshot stays deterministic", status == 200 and finance.get("payments_executed") is False)

        status, body, _ = call("POST", "/api/rudra/ledger", token=token, payload={"category": "salary", "amount": 12000, "channel": "rudra_direct", "note": f"m7-{tag}"})
        expense = json.loads(body) if status == 200 else {}
        check("manual expense starts pending", status == 200 and expense.get("status") == "pending" and expense.get("paid") is False)
        if expense.get("id"):
            expense_ids.append(uuid.UUID(expense["id"]))

        status, body, _ = call("GET", "/api/rudra/finance", token=token)
        before = json.loads(body) if status == 200 else {}
        check("pending expense is not counted", before.get("operating_expenses") is None and before.get("operating_expenses_status") == "unavailable")

        status, body, _ = call("POST", f"/api/rudra/ledger/{expense.get('id')}/review", token=token, payload={"decision": "approved"})
        approved = json.loads(body) if status == 200 else {}
        check("expense approval does not pay", status == 200 and approved.get("status") == "approved" and approved.get("paid") is False)

        status, body, _ = call("GET", "/api/rudra/finance", token=token)
        after = json.loads(body) if status == 200 else {}
        check("approved expense appears in snapshot", status == 200 and float(after.get("operating_expenses") or 0) >= 12000)

        csv_body = f"category,amount,spent_on,channel,product,note\ncalling,500,2026-12-31,unclassified,lap,m7-{tag}\n"
        boundary = "----RudraM7"
        raw = (
            f"--{boundary}\r\nContent-Disposition: form-data; name=\"file\"; filename=\"expenses.csv\"\r\nContent-Type: text/csv\r\n\r\n".encode()
            + csv_body.encode()
            + f"\r\n--{boundary}--\r\n".encode()
        )
        status, body, _ = call("POST", "/api/rudra/ledger/import", token=token, raw=raw, content_type=f"multipart/form-data; boundary={boundary}")
        imported = json.loads(body) if status == 200 else {}
        check("csv expense import stores pending rows", status == 200 and imported.get("created") == 1 and imported.get("paid") is False)

        status, body, _ = call("POST", "/api/rudra/clawbacks", token=token, payload={"amount": 250, "reason": f"m7-{tag}"})
        claw = json.loads(body) if status == 200 else {}
        check("clawback is tracked without payment", status == 200 and claw.get("paid") is False)
        if claw.get("id"):
            clawback_ids.append(uuid.UUID(claw["id"]))

        status, body, _ = call("POST", "/api/rudra/budgets", token=token, payload={"period": "2026-12", "category": "salary", "amount": 20000})
        check("budget can be stored", status == 200 and json.loads(body).get("amount") == 20000)

        status, body, _ = call("GET", "/api/rudra/ledger", token=token)
        book = json.loads(body) if status == 200 else {}
        check("channel profitability is available", status == 200 and len((book.get("profitability") or {}).get("channels") or []) == 4)
        check("payout reconciliation does not pay", ((book.get("profitability") or {}).get("payout_reconciliation") or {}).get("calculation") == "deterministic")

        status, body, _ = call("GET", "/api/rudra/forecast", token=token)
        forecast = json.loads(body) if status == 200 else {}
        check("forecast is not guaranteed", status == 200 and forecast.get("guaranteed") is False and forecast.get("assumptions"))

        status, body, _ = call("GET", "/api/rudra/pilot", token=token)
        pilot = json.loads(body) if status == 200 else {}
        check("jfm pilot window is configured", status == 200 and pilot.get("start_on") == "2027-01-01" and pilot.get("end_on") == "2027-03-31")
        check("pilot targets start unset", (pilot.get("targets") or {}).get("lap_revenue") == 0)

        status, body, _ = call("POST", "/api/rudra/pilot", token=token, payload={"raw_leads": 10, "lap_revenue": 0})
        check("pilot targets are configurable", status == 200 and (json.loads(body).get("targets") or {}).get("raw_leads") == 10)

        status, body, _ = call("POST", "/api/rudra/pilot/simulate", token=token, payload={"raw_leads": 100, "qualify_rate": 40, "login_rate": 50, "disburse_rate": 40, "avg_ticket": 1000000, "commission_rate": 1, "advertising_budget": 10000})
        sim = json.loads(body) if status == 200 else {}
        check("simulator is not actual data", status == 200 and sim.get("simulation") is True and sim.get("actual") is False)

        status, body, _ = call("POST", "/api/rudra/reports", token=token, payload={"kind": "monthly_mis"})
        report = json.loads(body) if status == 200 else {}
        check("monthly mis is deterministic", status == 200 and (report.get("payload") or {}).get("calculation") == "deterministic")
        if report.get("id"):
            report_ids.append(uuid.UUID(report["id"]))

        status, body, headers = call("GET", "/api/rudra/reports/export?kind=monthly_mis&format=csv", token=token)
        check("csv export works", status == 200 and b"total_leads" in body)
        status, body, headers = call("GET", "/api/rudra/reports/export?kind=finance&format=xlsx", token=token)
        check("excel export works", status == 200 and body[:2] == b"PK")
        status, body, headers = call("GET", "/api/rudra/reports/export?kind=risk&format=pdf", token=token)
        check("pdf export works", status == 200 and body.startswith(b"%PDF"))

        status, body, _ = call("GET", "/api/cases", token=token)
        check("existing cases API still works", status == 200)
    finally:
        db.query(RudraExpense).filter(RudraExpense.note.ilike(f"%m7-{tag}%")).delete(synchronize_session=False)
        if expense_ids:
            db.query(RudraExpense).filter(RudraExpense.id.in_(expense_ids)).delete(synchronize_session=False)
        if clawback_ids:
            db.query(RudraClawback).filter(RudraClawback.id.in_(clawback_ids)).delete(synchronize_session=False)
        db.query(RudraBudget).filter(RudraBudget.period == "2026-12", RudraBudget.category == "salary").delete(synchronize_session=False)
        if report_ids:
            db.query(RudraReport).filter(RudraReport.id.in_(report_ids)).delete(synchronize_session=False)
        db.query(RudraPilot).delete(synchronize_session=False)
        if user_ids:
            db.query(RudraReport).filter(RudraReport.created_by.in_(user_ids)).delete(synchronize_session=False)
            db.query(User).filter(User.id.in_(user_ids)).delete(synchronize_session=False)
        db.commit()
        db.close()

    failed = [name for name, ok in checks if not ok]
    print(f"{len(checks) - len(failed)}/{len(checks)} passed")
    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
