"""Partner mobile isolation, masking, contests, marketing, and session checks."""

from __future__ import annotations

import json
import secrets
import urllib.error
import urllib.request
import uuid

from app.core.security import hash_password
from app.db.session import SessionLocal
from app.models import Lead, LeadPurchase, SupportTicket, User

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


def login(email: str, password: str, client: str = "mobile") -> dict:
    status, raw = call("POST", "/api/auth/login", payload={"email": email, "password": password, "client": client})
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
    ticket_ids: list[uuid.UUID] = []

    def check(name: str, ok: bool) -> None:
        checks.append((name, bool(ok)))
        print(("PASS" if ok else "FAIL"), name)

    try:
        partner_a = User(email=f"p3-a-{tag}@verify.rupeedial.in", full_name="Partner A", password_hash=hash_password(password), role="dsa", wallet_balance=500)
        partner_b = User(email=f"p3-b-{tag}@verify.rupeedial.in", full_name="Partner B", password_hash=hash_password(password), role="dsa", wallet_balance=500)
        customer = User(email=f"p3-c-{tag}@verify.rupeedial.in", full_name="Customer C", password_hash=hash_password(password), role="customer", phone="9811100211")
        employee = User(email=f"p3-e-{tag}@verify.rupeedial.in", full_name="Employee E", password_hash=hash_password(password), role="caller")
        db.add_all([partner_a, partner_b, customer, employee])
        db.flush()
        user_ids += [partner_a.id, partner_b.id, customer.id, employee.id]

        market = Lead(
            applicant_name="P3 Market",
            full_phone="9811100299",
            masked_phone="98XXXXXX99",
            email="secret-p3@verify.rupeedial.in",
            city="Pune",
            price=149,
            is_marketplace=True,
            sale_available=True,
            status="available",
            source="website",
        )
        owned_a = Lead(
            applicant_name="P3 Owned A",
            full_phone="9811100288",
            masked_phone="98XXXXXX88",
            email="owneda@verify.rupeedial.in",
            city="Pune",
            status="sold",
            source="manual",
            is_marketplace=False,
            sale_available=False,
        )
        owned_b = Lead(
            applicant_name="P3 Owned B",
            full_phone="9811100277",
            masked_phone="98XXXXXX77",
            email="ownedb@verify.rupeedial.in",
            city="Pune",
            status="sold",
            source="manual",
            is_marketplace=False,
            sale_available=False,
        )
        db.add_all([market, owned_a, owned_b])
        db.flush()
        lead_ids += [market.id, owned_a.id, owned_b.id]
        buy_a = LeadPurchase(lead_id=owned_a.id, buyer_user_id=partner_a.id, price_paid=149)
        buy_b = LeadPurchase(lead_id=owned_b.id, buyer_user_id=partner_b.id, price_paid=149)
        db.add_all([buy_a, buy_b])
        db.commit()

        admin = login("admin@rupeedial.com", "Admin@12345", "web")
        a = login(partner_a.email, password)
        b = login(partner_b.email, password)
        c = login(customer.email, password)
        e = login(employee.email, password)
        check("partner mobile login", a.get("_status") == 200 and a.get("expires_in") == 1800)
        ta, tb, tc, te = a.get("access_token"), b.get("access_token"), c.get("access_token"), e.get("access_token")

        status, raw = call("GET", "/api/partner/dashboard", ta)
        dash = json.loads(raw) if status == 200 else {}
        check("partner dashboard loads own totals", status == 200 and dash.get("total_leads") == 1)
        check("unassigned partner target is not a fake percent", dash.get("target_assigned") in (True, False) and (dash.get("target_assigned") or dash.get("target_achievement") is None))
        status, raw = call("GET", "/api/partner/dashboard?period=quarter", ta)
        quarter = json.loads(raw) if status == 200 else {}
        check("quarter dashboard keeps period metadata", status == 200 and quarter.get("period") == "quarter")

        status, raw = call("GET", f"/api/my-leads/{buy_b.id}", ta)
        check("partner A cannot open partner B lead", status == 404)
        status, raw = call("GET", f"/api/my-leads/{buy_a.id}", ta)
        own = json.loads(raw) if status == 200 else {}
        check("partner A can open own lead", status == 200 and own.get("lead", {}).get("full_phone") == "9811100288")

        status, raw = call("GET", f"/api/leads/{market.id}", ta)
        market_detail = json.loads(raw) if status == 200 else {}
        check("marketplace stays masked", status == 200 and market_detail.get("full_phone") == "98XXXXXX99")

        status, _ = call("GET", "/api/partner/dashboard", tc)
        check("customer cannot open partner dashboard", status == 403)
        status, _ = call("GET", "/api/partner/dashboard", te)
        check("employee cannot open partner dashboard", status == 403)
        status, _ = call("GET", "/api/payouts/admin/requests", ta)
        check("partner cannot open admin payouts", status == 403)
        status, _ = call("GET", "/api/users", ta)
        check("partner cannot list admin users", status in (401, 403, 405))

        status, raw = call(
            "POST",
            "/api/partner/leads",
            ta,
            {"applicant_name": "P3 Submit", "full_phone": "9811100266", "city": "Pune", "loan_amount": 250000, "product_subtype": "Personal Loan"},
        )
        submitted = json.loads(raw) if status == 200 else {}
        check("partner can submit own lead", status == 200 and submitted.get("id"))
        if submitted.get("lead_id"):
            lead_ids.append(uuid.UUID(str(submitted["lead_id"])))
        status, _ = call("POST", "/api/partner/leads", tc, {"applicant_name": "No", "full_phone": "9811100255", "city": "Pune"})
        check("customer cannot submit partner lead", status == 403)

        status, raw = call("GET", f"/api/my-leads/{buy_a.id}/documents", ta)
        check("partner A can list own documents", status == 200)
        status, _ = call("GET", f"/api/my-leads/{buy_b.id}/documents", ta)
        check("partner A cannot list partner B documents", status == 404)

        status, raw = call("GET", "/api/payouts/summary", ta)
        check("partner can read own payout summary", status == 200)
        status, raw = call("GET", "/api/payouts/centre", tb)
        centre = json.loads(raw) if status == 200 else {}
        check("partner B payout centre has no partner A cases", status == 200 and all(item.get("purchase_id") != str(buy_a.id) for item in centre.get("cases", [])))

        status, raw = call("GET", "/api/contests", ta)
        contests = json.loads(raw) if status == 200 else {}
        check("partner contest list hides unpublished drafts", status == 200 and all(item.get("status") == "published" for item in contests.get("items", [])))
        status, raw = call("GET", "/api/learn/courses", tc)
        check("customer cannot open academy courses", status == 403)
        status, raw = call("GET", "/api/announcements", ta)
        check("partner can read published announcements", status == 200)

        status, raw = call("GET", "/api/marketing/assets", ta)
        assets = json.loads(raw) if status == 200 else {}
        check("approved marketing assets load", status == 200 and len(assets.get("items", [])) >= 1 and assets.get("send_enabled") is False)
        status, _ = call("GET", "/api/marketing/assets", tc)
        check("customer cannot open marketing centre", status == 403)

        status, raw = call("GET", "/api/learn/courses", ta)
        courses = json.loads(raw) if status == 200 else {}
        slugs = {item.get("slug") for item in courses.get("items", [])}
        check("learn includes LAP and used car", status == 200 and "lap-specialist" in slugs and "used-car-loan-guide" in slugs)
        status, raw = call("GET", "/api/learn/courses/lap-specialist", ta)
        course = json.loads(raw) if status == 200 else {}
        modules = course.get("modules") or []
        check("course detail includes in-app training modules", status == 200 and any(item.get("type") == "video" for item in modules))
        first_asset = (assets.get("items") or [{}])[0]
        if first_asset.get("id"):
            status, raw = call("GET", f"/api/marketing/assets/{first_asset['id']}/file", ta)
            check("partner can download approved marketing file", status == 200 and b"RupeeDial approved" in raw)
        else:
            check("partner can download approved marketing file", False)
        status, _ = call("GET", "/api/marketing/assets", te)
        check("employee can open approved marketing centre", status == 200)
        status, _ = call("GET", "/api/learn/courses", te)
        check("employee can open CRM academy", status == 200)

        status, raw = call("POST", "/api/support/tickets", ta, {"subject": "Need help", "body": "Synthetic partner ticket"})
        ticket = json.loads(raw) if status == 200 else {}
        check("partner can create support ticket", status == 200 and ticket.get("id"))
        if ticket.get("id"):
            ticket_ids.append(uuid.UUID(ticket["id"]))
            status, _ = call("GET", f"/api/support/tickets/{ticket['id']}", tb)
            check("partner B cannot open partner A ticket", status == 404)

        status, raw = call("POST", "/api/partner/apply", payload={"full_name": "Apply Partner", "phone": "9811100244", "email": f"apply-{tag}@verify.rupeedial.in", "city": "Pune"})
        apply = json.loads(raw) if status == 200 else {}
        check("partner apply works without public API key", status == 200 and apply.get("status") == "pending")

        status, raw = call("POST", "/api/auth/refresh", payload={"refresh_token": a.get("refresh_token")})
        refreshed = json.loads(raw) if status == 200 else {}
        check("partner refresh works", status == 200 and bool(refreshed.get("access_token")))
        status, _ = call("POST", "/api/auth/logout", refreshed.get("access_token"), {"refresh_token": refreshed.get("refresh_token")})
        check("partner logout works", status == 200)
        status, _ = call("GET", "/api/auth/me", refreshed.get("access_token"))
        check("revoked partner session is rejected", status == 401)

        status, _ = call("GET", "/api/leads?source=website&limit=3", admin.get("access_token"))
        check("admin CRM website leads still work", status == 200)

        failed = [name for name, ok in checks if not ok]
        print(f"{len(checks) - len(failed)}/{len(checks)} passed")
        if failed:
            raise SystemExit("Failed: " + ", ".join(failed))
    finally:
        db.rollback()
        if ticket_ids:
            db.query(SupportTicket).filter(SupportTicket.id.in_(ticket_ids)).delete(synchronize_session=False)
        if lead_ids:
            db.query(LeadPurchase).filter(LeadPurchase.lead_id.in_(lead_ids)).delete(synchronize_session=False)
            db.query(Lead).filter(Lead.id.in_(lead_ids)).delete(synchronize_session=False)
        if user_ids:
            db.query(User).filter(User.id.in_(user_ids)).delete(synchronize_session=False)
        db.commit()
        db.close()


if __name__ == "__main__":
    main()
