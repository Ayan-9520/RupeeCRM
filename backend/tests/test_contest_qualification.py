"""Contest qualification from CRM disbursements, reversal, overlap, and badges."""

from __future__ import annotations

import json
import urllib.error
import urllib.request
import uuid

from app.core.security import hash_password
from app.db.session import SessionLocal
from app.models import ContestCalcLog, ContestProgress, ContestWinner, Lead, LeadPurchase, LoanCase, PartnerContest, User
from app.services.contest_engine import ensure_defaults, measure_partner, recompute_contest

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
    status, raw = call("POST", "/api/auth/login", payload={"email": email, "password": password, "client": "web"})
    body = json.loads(raw) if raw else {}
    if status != 200:
        raise RuntimeError(f"login failed {email} {status} {raw}")
    return body["access_token"]


def main() -> None:
    db = SessionLocal()
    tag = uuid.uuid4().hex[:8]
    checks: list[tuple[str, bool]] = []
    partner = None
    lead = None
    purchase = None
    case = None
    extra = None

    def check(name: str, ok: bool) -> None:
        checks.append((name, bool(ok)))
        print(("PASS" if ok else "FAIL"), name)

    try:
        ensure_defaults(db)
        db.commit()
        secured = db.query(PartnerContest).filter(PartnerContest.slug == "grand-reward-challenge-2027-secured").first()
        used = db.query(PartnerContest).filter(PartnerContest.slug == "grand-reward-challenge-2027-used-car").first()
        check("launch contests stay draft", bool(secured and used and secured.status == "draft" and used.status == "draft"))
        check("badge catalog is configurable", bool((secured.rules or {}).get("badges")))
        check("overlap stays off by default", (secured.rules or {}).get("allow_overlap") is False)

        partner = User(
            email=f"contest-m3-{tag}@verify.rupeedial.in",
            full_name="Contest M3 Partner",
            password_hash=hash_password("Mobile@Test2027"),
            role="dsa",
            dsa_id=f"RD-M3-{tag[:4]}",
            is_active=True,
        )
        db.add(partner)
        db.flush()
        lead = Lead(
            applicant_name="Contest M3 Applicant",
            full_phone=f"98111{tag[:5]}",
            masked_phone="98XXXXXX11",
            loan_type="lap",
            product_subtype="Loan Against Property",
            loan_amount=30000000,
        )
        db.add(lead)
        db.flush()
        purchase = LeadPurchase(
            lead_id=lead.id,
            buyer_user_id=partner.id,
            pipeline_stage="disbursed",
            converted=True,
            deal_value=999,
        )
        db.add(purchase)
        db.flush()
        case = LoanCase(
            deal_no=f"M3-{tag}",
            stage="disbursed",
            loan_type="LAP",
            partner_user_id=partner.id,
            lead_purchase_id=purchase.id,
            client_name="Contest M3 Applicant",
            loan_amount=30000000,
            sanctioned_amount=28000000,
            disbursements=[{"date": "2027-01-15", "amount": 30000000, "reference": f"M3-{tag}"}],
            bank_name="HDFC Bank",
        )
        db.add(case)
        db.commit()

        pending = measure_partner(db, secured, partner)
        check("disbursed file waits for PDD", pending["status"] == "pending_pdd" and pending["disbursed_amount"] == 0)
        check("pending amount uses case disbursement lines", pending["pending_pdd_amount"] == 30000000)

        case.stage = "collected"
        purchase.pipeline_stage = "collected"
        db.commit()
        qualified = measure_partner(db, secured, partner)
        check("collected PDD counts the case once", qualified["qualified_files"] == 1)
        check("qualification uses disbursement lines, not deal value", qualified["disbursed_amount"] == 30000000)
        check("calc snapshot records loan case source", (qualified.get("calc") or {}).get("source") == "loan_case_disbursements")
        check("rising star badge unlocks at 25 percent", "rising_star" in qualified["badges"])
        check("used car contest ignores LAP file", measure_partner(db, used, partner)["disbursed_amount"] == 0)

        recompute_contest(db, secured, notify=False)
        db.commit()
        progress = db.query(ContestProgress).filter(ContestProgress.contest_id == secured.id, ContestProgress.user_id == partner.id).first()
        first_dates = dict((progress.calc or {}).get("badge_dates") or {})
        check("earned badges persist on progress", progress is not None and "rising_star" in (progress.badges or []))
        check("badge achievement date is stored", bool(first_dates.get("rising_star")))
        recompute_contest(db, secured, notify=False)
        db.commit()
        db.refresh(progress)
        check("badge dates stay stable on recompute", ((progress.calc or {}).get("badge_dates") or {}).get("rising_star") == first_dates.get("rising_star"))

        extra = PartnerContest(
            slug=f"overlap-m3-{tag}",
            title=f"Overlap M3 {tag}",
            status="draft",
            start_on="2027-01-01",
            end_on="2027-03-31",
            products=["Loan Against Property", "LAP"],
            require_pdd=True,
            pdd_stage="collected",
            rules={"allow_overlap": False, "badges": (secured.rules or {}).get("badges") or []},
        )
        db.add(extra)
        db.commit()
        secured_amount = measure_partner(db, secured, partner)["disbursed_amount"]
        extra_amount = measure_partner(db, extra, partner)["disbursed_amount"]
        check("overlap off counts the file in only one contest", (secured_amount == 30000000) ^ (extra_amount == 30000000))
        extra.rules = {**(extra.rules or {}), "allow_overlap": True}
        secured.rules = {**(secured.rules or {}), "allow_overlap": True}
        db.commit()
        check(
            "overlap on lets both contests count the file",
            measure_partner(db, secured, partner)["disbursed_amount"] == 30000000
            and measure_partner(db, extra, partner)["disbursed_amount"] == 30000000,
        )
        secured.rules = {**(secured.rules or {}), "allow_overlap": False}
        db.commit()

        case.stage = "disbursed"
        purchase.pipeline_stage = "disbursed"
        db.commit()
        recompute_contest(db, secured, notify=False)
        db.commit()
        winner = db.query(ContestWinner).filter(ContestWinner.contest_id == secured.id, ContestWinner.user_id == partner.id).first()
        check("PDD reversal drops qualified amount", measure_partner(db, secured, partner)["disbursed_amount"] == 0)

        case.stage = "collected"
        purchase.pipeline_stage = "collected"
        case.flag = "cancelled"
        db.commit()
        cancelled = measure_partner(db, secured, partner)
        check("cancelled case is excluded", cancelled["disbursed_amount"] == 0 and any(item.get("reason") == "cancelled" for item in (cancelled.get("calc") or {}).get("excluded") or []))

        logs = db.query(ContestCalcLog).filter(ContestCalcLog.contest_id == secured.id, ContestCalcLog.user_id == partner.id).count()
        check("calculation audit trail is written", logs >= 1)

        admin = login("admin@rupeedial.com", "Admin@12345")
        partner_token = login("mobile.partner@verify.rupeedial.in", "Mobile@Test2027")
        status, raw = call("GET", "/api/contest-centre/calc-logs", admin)
        payload = json.loads(raw) if status == 200 else {}
        check("admin can read calculation logs", status == 200 and isinstance(payload.get("items"), list))
        status, _ = call("GET", "/api/contest-centre/calc-logs", partner_token)
        check("partner cannot read calculation logs", status == 403)
        status, raw = call("GET", "/api/contest-centre/overview", admin)
        overview = json.loads(raw) if status == 200 else {}
        check("overview keeps launch contests draft", overview.get("draft_locked") is True)
        status, raw = call("GET", "/api/contests/dashboard", partner_token)
        dash = json.loads(raw) if status == 200 else {}
        check("draft contests stay hidden from partners", status == 200 and dash.get("items") == [])
        check("winner approval is not auto-granted", winner is None or winner.status != "approved")
    finally:
        if extra:
            db.query(ContestProgress).filter(ContestProgress.contest_id == extra.id).delete()
            db.query(ContestCalcLog).filter(ContestCalcLog.contest_id == extra.id).delete()
            db.query(ContestWinner).filter(ContestWinner.contest_id == extra.id).delete()
            db.delete(extra)
        if partner:
            db.query(ContestProgress).filter(ContestProgress.user_id == partner.id).delete()
            db.query(ContestCalcLog).filter(ContestCalcLog.user_id == partner.id).delete()
            db.query(ContestWinner).filter(ContestWinner.user_id == partner.id).delete()
        if case:
            db.delete(case)
        if purchase:
            db.delete(purchase)
        if lead:
            db.delete(lead)
        if partner:
            db.delete(partner)
        secured = db.query(PartnerContest).filter(PartnerContest.slug == "grand-reward-challenge-2027-secured").first()
        if secured:
            secured.rules = {**(secured.rules or {}), "allow_overlap": False}
            secured.status = "draft"
        db.commit()
        db.close()

    failed = [name for name, ok in checks if not ok]
    print(f"{len(checks) - len(failed)}/{len(checks)} passed")
    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
