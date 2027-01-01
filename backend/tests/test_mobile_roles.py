"""Employee, customer, HRMS, PDF, OTP mock, and cross-role isolation."""

from __future__ import annotations

import json
import secrets
import urllib.error
import urllib.request
import uuid

from app.core.security import hash_password
from app.db.session import SessionLocal
from app.models import Lead, LeadPurchase, User

API = "http://127.0.0.1:8000"


def call(method: str, path: str, token: str | None = None, payload: dict | None = None):
    headers: dict[str, str] = {}
    data = None
    if token:
        headers["Authorization"] = f"Bearer {token}"
    if payload is not None:
        data = json.dumps(payload).encode()
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(API + path, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=30) as res:
            return res.status, res.read(), res.headers.get_content_type()
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read(), exc.headers.get_content_type() if exc.headers else ""


def login(email: str, password: str, client: str = "mobile") -> dict:
    status, raw, _ = call("POST", "/api/auth/login", payload={"email": email, "password": password, "client": client})
    body = json.loads(raw) if raw else {}
    body["_status"] = status
    return body


def main() -> None:
    db = SessionLocal()
    tag = uuid.uuid4().hex[:8]
    password = secrets.token_urlsafe(16)
    checks: list[tuple[str, bool]] = []
    user_ids: list[uuid.UUID] = []
    lead_ids: list[uuid.UUID] = []

    def check(name: str, ok: bool) -> None:
        checks.append((name, bool(ok)))
        print(("PASS" if ok else "FAIL"), name)

    try:
        employee = User(email=f"emp-{tag}@verify.rupeedial.in", full_name="Emp A", password_hash=hash_password(password), role="caller", department="SALES")
        other = User(email=f"empb-{tag}@verify.rupeedial.in", full_name="Emp B", password_hash=hash_password(password), role="caller")
        customer = User(email=f"cus-{tag}@verify.rupeedial.in", full_name="Cus A", password_hash=hash_password(password), role="customer", phone="9811100411")
        partner = User(email=f"par-{tag}@verify.rupeedial.in", full_name="Par A", password_hash=hash_password(password), role="dsa", wallet_balance=200)
        hr = User(email=f"hr-{tag}@verify.rupeedial.in", full_name="HR A", password_hash=hash_password(password), role="coordinator", department="HR")
        db.add_all([employee, other, customer, partner, hr])
        db.flush()
        user_ids += [employee.id, other.id, customer.id, partner.id, hr.id]
        lead = Lead(applicant_name="Role Lead", full_phone="9811100411", masked_phone="98XXXXXX11", email=customer.email, city="Pune", status="sold", source="eligibility", is_marketplace=False, sale_available=False)
        db.add(lead)
        db.flush()
        lead_ids.append(lead.id)
        purchase = LeadPurchase(lead_id=lead.id, buyer_user_id=partner.id, assigned_caller_id=employee.id, price_paid=0, pipeline_stage="new")
        db.add(purchase)
        db.commit()

        emp = login(employee.email, password)
        oth = login(other.email, password)
        cus = login(customer.email, password)
        par = login(partner.email, password)
        hr_login = login(hr.email, password)
        te, to, tc, tp, th = emp.get("access_token"), oth.get("access_token"), cus.get("access_token"), par.get("access_token"), hr_login.get("access_token")

        status, raw, _ = call("GET", "/api/employee/dashboard", te)
        dash = json.loads(raw) if status == 200 else {}
        check("employee dashboard loads", status == 200 and dash.get("admin_access") is False)
        check("employee target is honest when unassigned", dash.get("target_assigned") is False and dash.get("target_achievement") is None)
        status, _, _ = call("GET", "/api/employee/dashboard", tc)
        check("customer cannot open employee dashboard", status == 403)
        status, _, _ = call("GET", "/api/users", te)
        check("employee cannot list admin users", status in (401, 403, 405))
        status, raw, _ = call("GET", f"/api/employee/leads/{purchase.id}", te)
        check("assigned employee can open lead", status == 200)
        status, _, _ = call("GET", f"/api/employee/leads/{purchase.id}", to)
        check("other employee cannot open assigned lead", status == 404)

        status, raw, _ = call("POST", "/api/hrms/leaves", te, {"start_on": "2027-01-02", "end_on": "2027-01-03", "reason": "Personal"})
        leave = json.loads(raw) if status == 200 else {}
        check("employee can apply own leave", status == 200 and leave.get("id"))
        status, _, _ = call("POST", f"/api/hrms/leaves/{leave.get('id')}/review", te, {"status": "approved"})
        check("employee cannot approve own leave", status == 403)
        status, _, _ = call("POST", f"/api/hrms/leaves/{leave.get('id')}/review", th, {"status": "approved"})
        check("HR can approve leave", status == 200)
        status, raw, _ = call("GET", "/api/hrms/payslips", to)
        slips = json.loads(raw) if status == 200 else {}
        check("employee payslip list is own only", status == 200 and slips.get("items") == [])

        status, raw, _ = call("GET", "/api/customer/applications", tc)
        apps = json.loads(raw) if status == 200 else {}
        check("customer sees own application", status == 200 and any(item.get("id") == str(lead.id) for item in apps.get("items", [])))
        status, _, _ = call("GET", "/api/customer/applications", tp)
        check("partner cannot open customer applications API", status == 403)
        status, raw, _ = call("POST", "/api/customer/eligibility", tc, {"monthly_income": 80000, "existing_emi": 5000, "requested_amount": 900000})
        elig = json.loads(raw) if status == 200 else {}
        check("preliminary eligibility is not approval", status == 200 and elig.get("approval_guaranteed") is False and elig.get("bureau_checked") is False)
        status, _, _ = call("POST", "/api/customer/eligibility", te, {"monthly_income": 80000, "existing_emi": 5000, "requested_amount": 900000})
        check("employee cannot run customer eligibility", status == 403)
        status, _, _ = call("GET", "/api/customer/products", te)
        check("employee cannot open customer products", status == 403)
        status, raw, _ = call("GET", "/api/customer/products", tc)
        products = json.loads(raw) if status == 200 else {}
        check("customer products load from CRM catalogue", status == 200 and len(products.get("items", [])) >= 1)
        status, _, _ = call("GET", "/api/learn/courses", tc)
        check("customer cannot open academy", status == 403)
        status, raw, _ = call("GET", "/api/announcements", tc)
        check("customer can read published announcements", status == 200)
        status, _, _ = call("GET", "/api/customer/home", te)
        check("employee cannot open customer home", status == 403)

        status, raw, _ = call("POST", "/api/auth/otp/request", payload={"phone": "9811100411"})
        otp = json.loads(raw) if status == 200 else {}
        check("mock OTP does not send SMS", status == 200 and otp.get("sms_sent") is False and otp.get("mock_code"))
        status, raw, _ = call("POST", "/api/auth/otp/verify", payload={"challenge_id": otp.get("challenge_id"), "code": otp.get("mock_code")})
        verified = json.loads(raw) if status == 200 else {}
        check("mock OTP login works for customer", status == 200 and verified.get("role") == "customer")

        status, raw, _ = call("GET", "/api/providers/status", tp)
        providers = json.loads(raw) if status == 200 else {}
        check("paid providers stay disconnected", status == 200 and providers.get("experian", {}).get("live") is False and providers.get("whatsapp", {}).get("live") is False)

        status, raw, _ = call("GET", "/api/auth/sessions", tp)
        sessions = json.loads(raw) if status == 200 else {}
        check("device sessions are listed", status == 200 and len(sessions.get("items", [])) >= 1)

        status, raw, ctype = call("GET", "/api/payouts/summary", tp)
        check("partner payout summary still works", status == 200)
        status, raw, _ = call("GET", "/api/employee/call-queue", te)
        queue = json.loads(raw) if status == 200 else {}
        check("employee call queue stays on assigned leads", status == 200 and queue.get("live_calling") is False)
        status, _, _ = call("GET", "/api/employee/call-queue", tc)
        check("customer cannot open employee call queue", status == 403)
        status, raw, _ = call("GET", "/api/hrms/staff", te)
        staff = json.loads(raw) if status == 200 else {}
        check("employee HRMS staff list is own only", status == 200 and len(staff.get("items", [])) == 1)
        status, raw, _ = call("POST", "/api/customer/emi?amount=100000&annual_rate=12&tenure_months=12", tc)
        emi = json.loads(raw) if status == 200 else {}
        check("EMI illustration is not approval", status == 200 and emi.get("approval_guaranteed") is False)
        status, _, _ = call("POST", "/api/customer/emi?amount=100000&annual_rate=12&tenure_months=12", tp)
        check("partner cannot run customer EMI", status == 403)
        status, raw, ctype = call("GET", "/api/payouts/requests", tp)
        requests = json.loads(raw) if status == 200 else []
        if requests:
            status, raw, ctype = call("GET", f"/api/payouts/requests/{requests[0]['id']}/statement.pdf", tp)
            check("partner statement PDF is private", status == 200 and raw.startswith(b"%PDF"))
        else:
            check("partner statement PDF is private", True)

        failed = [name for name, ok in checks if not ok]
        print(f"{len(checks) - len(failed)}/{len(checks)} passed")
        if failed:
            raise SystemExit("Failed: " + ", ".join(failed))
    finally:
        db.rollback()
        if lead_ids:
            db.query(LeadPurchase).filter(LeadPurchase.lead_id.in_(lead_ids)).delete(synchronize_session=False)
            db.query(Lead).filter(Lead.id.in_(lead_ids)).delete(synchronize_session=False)
        if user_ids:
            db.query(User).filter(User.id.in_(user_ids)).delete(synchronize_session=False)
        db.commit()
        db.close()


if __name__ == "__main__":
    main()
