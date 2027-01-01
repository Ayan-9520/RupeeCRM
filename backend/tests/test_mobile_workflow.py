"""Synthetic partner → employee → customer → payout workflow. No live payments."""

from __future__ import annotations

import json
import secrets
import urllib.error
import urllib.request
import uuid

from app.core.security import hash_password
from app.db.session import SessionLocal
from app.models import HrmsPayslip, Lead, LeadPurchase, PartnerContest, User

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
            return res.status, res.read()
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read()


def login(email: str, password: str) -> str:
    status, raw = call("POST", "/api/auth/login", payload={"email": email, "password": password, "client": "mobile"})
    body = json.loads(raw) if raw else {}
    if status != 200:
        raise SystemExit(f"login failed {email}: {status} {raw!r}")
    return body["access_token"]


def main() -> None:
    db = SessionLocal()
    tag = uuid.uuid4().hex[:8]
    password = secrets.token_urlsafe(16)
    checks: list[tuple[str, bool]] = []
    user_ids: list[uuid.UUID] = []
    lead_ids: list[uuid.UUID] = []
    contest_ids: list[uuid.UUID] = []

    def check(name: str, ok: bool) -> None:
        checks.append((name, bool(ok)))
        print(("PASS" if ok else "FAIL"), name)

    try:
        partner = User(
            email=f"wf-p-{tag}@verify.rupeedial.in",
            full_name="Workflow Partner",
            password_hash=hash_password(password),
            role="dsa",
            plan_id="starter",
            plan_status="active",
            kyc_verified=True,
            payout_bank={
                "account_holder": "Workflow Partner",
                "account_number": "1234567890",
                "ifsc": "HDFC0000001",
                "bank_name": "Test Bank",
            },
        )
        caller = User(email=f"wf-c-{tag}@verify.rupeedial.in", full_name="Workflow Caller", password_hash=hash_password(password), role="caller")
        ops = User(email=f"wf-o-{tag}@verify.rupeedial.in", full_name="Workflow Ops", password_hash=hash_password(password), role="coordinator", department="OPS")
        hr = User(email=f"wf-h-{tag}@verify.rupeedial.in", full_name="Workflow HR", password_hash=hash_password(password), role="coordinator", department="HR")
        customer = User(email=f"wf-u-{tag}@verify.rupeedial.in", full_name="Workflow Customer", password_hash=hash_password(password), role="customer", phone="9811100555")
        db.add_all([partner, caller, ops, hr, customer])
        db.flush()
        user_ids += [partner.id, caller.id, ops.id, hr.id, customer.id]
        db.commit()

        tp, tc, to, th, tu = login(partner.email, password), login(caller.email, password), login(ops.email, password), login(hr.email, password), login(customer.email, password)

        status, raw = call(
            "POST",
            "/api/partner/leads",
            tp,
            {
                "applicant_name": "Workflow Applicant",
                "full_phone": "9811100555",
                "email": customer.email,
                "city": "Pune",
                "loan_amount": 200000,
                "product_subtype": "Loan Against Property",
                "loan_type": "lap",
            },
        )
        lead = json.loads(raw) if status == 200 else {}
        purchase_id = lead.get("id")
        check("partner submits lead", status == 200 and purchase_id)
        if lead.get("lead_id"):
            lead_ids.append(uuid.UUID(str(lead["lead_id"])))

        db.expire_all()
        purchase = db.query(LeadPurchase).filter(LeadPurchase.id == uuid.UUID(str(purchase_id))).first()
        purchase.assigned_caller_id = caller.id
        db.commit()

        status, raw = call("GET", f"/api/employee/leads/{purchase_id}", tc)
        check("assigned employee receives lead", status == 200)
        status, _ = call("GET", f"/api/employee/leads/{purchase_id}", to)
        check("ops desk can open company processing lead", status == 200)

        status, raw = call(
            "POST",
            "/api/customer/applications",
            tu,
            {
                "product": "Loan Against Property",
                "city": "Pune",
                "monthly_income": 80000,
                "requested_amount": 200000,
                "accept_consent": True,
            },
        )
        app = json.loads(raw) if status == 200 else {}
        check("customer application submitted", status == 200 and app.get("approval_guaranteed") is False)
        if app.get("id"):
            lead_ids.append(uuid.UUID(str(app["id"])))
        status, raw = call("GET", "/api/customer/applications", tu)
        apps = json.loads(raw) if status == 200 else {}
        check("customer sees own submitted status", status == 200 and any(item.get("status") for item in apps.get("items", [])))

        status, _ = call("POST", f"/api/employee/leads/{purchase_id}/disposition", tc, {"disposition": "interested"})
        check("employee records disposition", status == 200)
        status, _ = call("POST", f"/api/employee/leads/{purchase_id}/stage", to, {"pipeline_stage": "docs_collected"})
        check("ops marks documents collected", status == 200)
        status, _ = call("POST", f"/api/employee/leads/{purchase_id}/bank-logins", to, {"bank_name": "Test Lender", "login_status": "logged_in"})
        check("lender login is recorded without a live bank call", status == 200)
        status, _ = call("POST", f"/api/employee/leads/{purchase_id}/stage", to, {"pipeline_stage": "sanctioned"})
        check("simulated sanction stays internal", status == 200)
        status, raw = call("POST", f"/api/employee/leads/{purchase_id}/stage", to, {"pipeline_stage": "disbursed", "deal_value": 200000})
        disbursed = json.loads(raw) if status == 200 else {}
        check("simulated disbursement recorded", status == 200 and disbursed.get("pipeline_stage") == "disbursed")
        status, _ = call("POST", f"/api/employee/leads/{purchase_id}/stage", tc, {"pipeline_stage": "disbursed"})
        check("caller cannot record disbursement", status == 403)

        status, raw = call("GET", "/api/payouts/summary", tp)
        summary = json.loads(raw) if status == 200 else {}
        check("partner earnings reflect disbursed commission", status == 200 and float(summary.get("earned") or 0) > 0)
        status, raw = call("POST", "/api/payouts/requests", tp, {"amount": 1000})
        payout = json.loads(raw) if status == 200 else {}
        check("payout request recorded without live payment", status == 200 and payout.get("id"))
        if payout.get("id"):
            status, raw = call("GET", f"/api/payouts/requests/{payout['id']}/statement.pdf", tp)
            check("partner statement PDF is private", status == 200 and raw.startswith(b"%PDF"))
            status, raw = call("GET", f"/api/payouts/requests/{payout['id']}/invoice.pdf", tp)
            check("partner invoice PDF is private", status == 200 and raw.startswith(b"%PDF"))
            status, _ = call("GET", f"/api/payouts/requests/{payout['id']}/statement.pdf", tu)
            check("customer cannot download partner statement", status in (403, 404))

        status, raw = call("POST", "/api/hrms/leaves", tc, {"start_on": "2027-01-04", "end_on": "2027-01-04", "reason": "Workflow"})
        leave = json.loads(raw) if status == 200 else {}
        check("employee leave request persists", status == 200 and leave.get("id"))
        status, _ = call("POST", f"/api/hrms/leaves/{leave.get('id')}/review", th, {"status": "approved"})
        check("HR approves leave", status == 200)
        status, _ = call("PUT", "/api/hrms/attendance", tc, {"user_id": str(caller.id), "day": "2027-01-01", "status": "P"})
        check("attendance persists", status == 200)
        status, raw = call("POST", "/api/hrms/payslips", th, {"user_id": str(caller.id), "month": "2027-01", "basic": 25000, "allowances": 2000, "deductions": 1000})
        slip = json.loads(raw) if status == 200 else {}
        check("HR issues payslip", status == 200 and slip.get("id"))
        if slip.get("id"):
            status, raw = call("GET", f"/api/hrms/payslips/{slip['id']}/pdf", tc)
            check("employee downloads own payslip PDF", status == 200 and raw.startswith(b"%PDF"))
            status, _ = call("GET", f"/api/hrms/payslips/{slip['id']}/pdf", to)
            check("other employee cannot download payslip", status == 404)
        status, raw = call("GET", "/api/employee/performance", tc)
        perf = json.loads(raw) if status == 200 else {}
        check("employee performance is scoped", status == 200 and perf.get("team_visible") is False)

        admin_status, admin_raw = call("POST", "/api/auth/login", payload={"email": "admin@rupeedial.com", "password": "Admin@12345", "client": "web"})
        admin = json.loads(admin_raw) if admin_status == 200 else {}
        ta = admin.get("access_token")
        status, raw = call(
            "POST",
            "/api/contests",
            ta,
            {
                "title": f"Synthetic contest {tag}",
                "slug": f"synthetic-{tag}",
                "status": "published",
                "products": ["Loan Against Property"],
                "terms": "Synthetic test rules only.",
            },
        )
        contest = json.loads(raw) if status == 200 else {}
        check("admin can configure contest rules", status == 200 and contest.get("id"))
        if contest.get("id"):
            contest_ids.append(uuid.UUID(str(contest["id"])))
            status, _ = call(
                "POST",
                f"/api/contests/{contest['id']}/slabs",
                ta,
                {"label": "Test slab", "target_value": 100000, "reward_title": "Test reward", "reward_destination": "CRM desk", "metric": "disbursement_amount"},
            )
            check("admin can add qualification slab", status == 200)
            status, raw = call("GET", "/api/contests", tp)
            items = json.loads(raw).get("items", []) if status == 200 else []
            row = next((item for item in items if item.get("id") == contest["id"]), {})
            achievement = row.get("achievement") or {}
            check("partner contest achievement uses CRM disbursement", status == 200 and float(achievement.get("disbursed_amount") or 0) >= 200000)
            status, _ = call("PUT", f"/api/contests/{contest['id']}", ta, {"title": contest["title"], "status": "closed", "terms": "Closed after synthetic test."})
            check("synthetic contest is closed after test", status == 200)
        status, raw = call("GET", "/api/leaderboard", tp)
        check("partner leaderboard loads", status == 200)

        failed = [name for name, ok in checks if not ok]
        print(f"{len(checks) - len(failed)}/{len(checks)} passed")
        if failed:
            raise SystemExit("Failed: " + ", ".join(failed))
    finally:
        db.rollback()
        if contest_ids:
            from app.models import ContestSlab

            db.query(ContestSlab).filter(ContestSlab.contest_id.in_(contest_ids)).delete(synchronize_session=False)
            db.query(PartnerContest).filter(PartnerContest.id.in_(contest_ids)).delete(synchronize_session=False)
        if user_ids:
            db.query(HrmsPayslip).filter(HrmsPayslip.user_id.in_(user_ids)).delete(synchronize_session=False)
            from app.models import HrmsAttendance, HrmsLeave, PayoutRequest

            db.query(HrmsAttendance).filter(HrmsAttendance.user_id.in_(user_ids)).delete(synchronize_session=False)
            db.query(HrmsLeave).filter(HrmsLeave.user_id.in_(user_ids)).delete(synchronize_session=False)
            db.query(PayoutRequest).filter(PayoutRequest.user_id.in_(user_ids)).delete(synchronize_session=False)
            purchases = db.query(LeadPurchase).filter(LeadPurchase.buyer_user_id.in_(user_ids)).all()
            purchase_ids = [row.id for row in purchases]
            lead_ids.extend([row.lead_id for row in purchases])
            if purchase_ids:
                db.query(LeadPurchase).filter(LeadPurchase.id.in_(purchase_ids)).delete(synchronize_session=False)
        if lead_ids:
            db.query(Lead).filter(Lead.id.in_(list(set(lead_ids)))).delete(synchronize_session=False)
        if user_ids:
            db.query(User).filter(User.id.in_(user_ids)).delete(synchronize_session=False)
        db.commit()
        db.close()


if __name__ == "__main__":
    main()
