"""Lead list/detail/create authorization and mobile session checks.

Creates synthetic users and leads, then deletes only those rows.
"""

from __future__ import annotations

import json
import secrets
import urllib.error
import urllib.request
import uuid

from app.core.security import hash_password
from app.db.session import SessionLocal
from app.models import AuthSession, Lead, LeadPurchase, User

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


def login(email: str, password: str, client: str = "web") -> dict:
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

    def check(name: str, ok: bool) -> None:
        checks.append((name, bool(ok)))
        print(("PASS" if ok else "FAIL"), name)

    try:
        admin = db.query(User).filter(User.email == "admin@rupeedial.com").first()
        if not admin:
            raise SystemExit("Admin user missing")

        partner = User(
            email=f"acl-partner-{tag}@verify.rupeedial.in",
            full_name="ACL Partner",
            password_hash=hash_password(password),
            role="dsa",
            wallet_balance=500,
        )
        other = User(
            email=f"acl-other-{tag}@verify.rupeedial.in",
            full_name="ACL Other",
            password_hash=hash_password(password),
            role="dsa",
            wallet_balance=500,
        )
        customer = User(
            email=f"acl-customer-{tag}@verify.rupeedial.in",
            full_name="ACL Customer",
            password_hash=hash_password(password),
            role="customer",
            phone="9811100011",
        )
        caller = User(
            email=f"acl-caller-{tag}@verify.rupeedial.in",
            full_name="ACL Caller",
            password_hash=hash_password(password),
            role="caller",
        )
        db.add_all([partner, other, customer, caller])
        db.flush()
        user_ids += [partner.id, other.id, customer.id, caller.id]

        market = Lead(
            applicant_name="ACL Market",
            full_phone="9811100099",
            masked_phone="98XXXXXX99",
            email="secret-market@verify.rupeedial.in",
            city="Pune",
            price=149,
            is_marketplace=True,
            sale_available=True,
            status="available",
            source="website",
        )
        owned = Lead(
            applicant_name="ACL Owned",
            full_phone="9811100088",
            masked_phone="98XXXXXX88",
            email=customer.email,
            city="Pune",
            price=149,
            is_marketplace=False,
            sale_available=False,
            status="sold",
            source="eligibility",
        )
        foreign = Lead(
            applicant_name="ACL Foreign",
            full_phone="9811100077",
            masked_phone="98XXXXXX77",
            email="foreign@verify.rupeedial.in",
            city="Pune",
            price=149,
            is_marketplace=False,
            sale_available=False,
            status="sold",
            source="manual",
        )
        db.add_all([market, owned, foreign])
        db.flush()
        lead_ids += [market.id, owned.id, foreign.id]
        purchase = LeadPurchase(lead_id=owned.id, buyer_user_id=partner.id, price_paid=149, assigned_caller_id=caller.id)
        other_purchase = LeadPurchase(lead_id=foreign.id, buyer_user_id=other.id, price_paid=149)
        db.add_all([purchase, other_purchase])
        db.commit()

        admin_login = login("admin@rupeedial.com", "Admin@12345")
        partner_login = login(partner.email, password)
        other_login = login(other.email, password)
        customer_login = login(customer.email, password)
        caller_login = login(caller.email, password)
        mobile_login = login(partner.email, password, client="mobile")

        check("web login still returns access token", admin_login.get("_status") == 200 and bool(admin_login.get("access_token")))
        check("login also returns refresh token", bool(partner_login.get("refresh_token")))
        check("mobile login returns short expiry", mobile_login.get("expires_in") == 1800)

        admin_token = admin_login.get("access_token")
        partner_token = partner_login.get("access_token")
        other_token = other_login.get("access_token")
        customer_token = customer_login.get("access_token")
        caller_token = caller_login.get("access_token")
        mobile_token = mobile_login.get("access_token")
        mobile_refresh = mobile_login.get("refresh_token")

        status, raw = call("GET", "/api/leads", customer_token)
        customer_ids = {item["id"] for item in json.loads(raw).get("items", [])} if status == 200 else set()
        check("customer list excludes foreign leads", status == 200 and str(foreign.id) not in customer_ids and str(market.id) not in customer_ids)
        check("customer list includes own application", str(owned.id) in customer_ids)

        status, raw = call("GET", f"/api/leads/{foreign.id}", customer_token)
        check("customer cannot open another person's lead", status == 404)
        status, raw = call("GET", f"/api/leads/{owned.id}", customer_token)
        check("customer can open own application lead", status == 200)

        status, raw = call("GET", "/api/leads?board=true", partner_token)
        board = json.loads(raw).get("items", []) if status == 200 else []
        market_row = next((item for item in board if item["id"] == str(market.id)), None)
        check("partner can browse marketplace", status == 200 and market_row is not None)
        check(
            "marketplace hides full phone and email",
            bool(market_row) and market_row.get("full_phone") == "98XXXXXX99" and not market_row.get("email"),
        )

        status, raw = call("GET", "/api/leads", partner_token)
        partner_ids = {item["id"] for item in json.loads(raw).get("items", [])} if status == 200 else set()
        check("partner list is limited to purchased leads", status == 200 and str(owned.id) in partner_ids and str(foreign.id) not in partner_ids)

        status, _ = call("GET", f"/api/leads/{foreign.id}", partner_token)
        check("partner cannot open another partner's lead", status == 404)
        status, raw = call("GET", f"/api/leads/{owned.id}", partner_token)
        owned_body = json.loads(raw) if status == 200 else {}
        check("partner sees purchased lead phone", status == 200 and owned_body.get("full_phone") == "9811100088")

        status, raw = call("GET", f"/api/leads/{market.id}", partner_token)
        market_detail = json.loads(raw) if status == 200 else {}
        check("unpurchased marketplace detail stays masked", status == 200 and market_detail.get("full_phone") == "98XXXXXX99")

        status, _ = call("GET", "/api/leads?board=true", caller_token)
        check("caller cannot browse marketplace", status == 200 and json.loads(call("GET", "/api/leads?board=true", caller_token)[1]).get("total") == 0)
        status, raw = call("GET", "/api/leads", caller_token)
        caller_ids = {item["id"] for item in json.loads(raw).get("items", [])} if status == 200 else set()
        check("caller sees assigned lead only", str(owned.id) in caller_ids and str(foreign.id) not in caller_ids)

        status, _ = call(
            "POST",
            "/api/leads",
            partner_token,
            {"applicant_name": "Should Fail", "full_phone": "9811100066", "city": "Pune", "is_marketplace": False},
        )
        check("partner cannot create a lead", status == 403)
        status, _ = call(
            "POST",
            "/api/leads",
            customer_token,
            {"applicant_name": "Should Fail", "full_phone": "9811100055", "city": "Pune", "is_marketplace": False},
        )
        check("customer cannot create a lead", status == 403)

        status, raw = call("GET", "/api/leads?source=website&limit=5", admin_token)
        check("admin can still list website leads", status == 200)
        status, _ = call("GET", "/api/leads?source=website&limit=5", partner_token)
        check("partner cannot list website leads", status == 403)

        status, raw = call("POST", "/api/auth/refresh", payload={"refresh_token": mobile_refresh})
        refreshed = json.loads(raw) if status == 200 else {}
        check("refresh issues a new access token", status == 200 and bool(refreshed.get("access_token")))
        status, _ = call("GET", "/api/auth/me", refreshed.get("access_token"))
        check("refreshed token resolves /me", status == 200)

        status, _ = call("POST", "/api/auth/logout", mobile_token, {"refresh_token": refreshed.get("refresh_token")})
        check("logout succeeds", status == 200)
        status, _ = call("GET", "/api/auth/me", refreshed.get("access_token"))
        check("revoked mobile session cannot call /me", status == 401)
        status, _ = call("POST", "/api/auth/refresh", payload={"refresh_token": refreshed.get("refresh_token")})
        check("revoked refresh token is rejected", status == 401)

        status, _ = call("GET", "/api/cases", customer_token)
        check("customer cannot open partner cases", status in (401, 403))
        status, _ = call("GET", "/api/payouts/admin/requests", partner_token)
        check("partner cannot open admin payouts", status == 403)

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
            db.query(AuthSession).filter(AuthSession.user_id.in_(user_ids)).delete(synchronize_session=False)
            db.query(User).filter(User.id.in_(user_ids)).delete(synchronize_session=False)
        db.commit()
        db.close()


if __name__ == "__main__":
    main()
