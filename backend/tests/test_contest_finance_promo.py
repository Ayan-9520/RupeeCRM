"""Contest finance, winner workflow, promo manager, and privacy-respecting analytics."""

from __future__ import annotations

import json
import urllib.error
import urllib.request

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
        with urllib.request.urlopen(req, timeout=40) as res:
            return res.status, res.read()
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read()


def login(email: str, password: str, client: str = "web") -> str:
    status, raw = call("POST", "/api/auth/login", payload={"email": email, "password": password, "client": client})
    body = json.loads(raw) if raw else {}
    if status != 200:
        raise RuntimeError(f"login failed {email} {status} {raw}")
    return body["access_token"]


def restore(admin: str, target: dict) -> None:
    call(
        "PUT",
        f"/api/contests/{target['id']}",
        token=admin,
        payload={
            "title": target["title"],
            "status": "draft",
            "start_on": target.get("start_on") or "",
            "end_on": target.get("end_on") or "",
            "products": target.get("products") or [],
            "terms": target.get("terms") or "",
            "website_visible": False,
            "mobile_visible": False,
        },
    )


def main() -> None:
    checks: list[tuple[str, bool]] = []

    def check(name: str, ok: bool) -> None:
        checks.append((name, ok))
        print(("PASS" if ok else "FAIL"), name)

    admin = login("admin@rupeedial.com", "Admin@12345")
    partner = login("mobile.partner@verify.rupeedial.in", "Mobile@Test2027", "mobile")
    customer = login("mobile.customer@verify.rupeedial.in", "Mobile@Test2027", "mobile")

    status, raw = call("GET", "/api/contest-centre/finance", token=admin)
    finance = json.loads(raw) if raw else {}
    check("finance dashboard ok", status == 200 and bool(finance.get("items")))
    check("payments stay disabled", finance.get("payments_enabled") is False and finance.get("travel_booking_enabled") is False)
    check("assumptions stay planning only", finance.get("assumptions_are_planning_only") is True)
    secured = next((row for row in finance.get("items") or [] if "secured" in str(row.get("category") or "") or "secured" in str(row.get("title") or "").lower()), (finance.get("items") or [None])[0])
    used = next((row for row in finance.get("items") or [] if "used" in str(row.get("category") or "") or "used" in str(row.get("title") or "").lower()), None)
    check("secured planning percent present", bool(secured) and float((secured.get("assumptions") or {}).get("budget_percent") or 0) == 2.25)
    check("used-car planning cap present", bool(used) and float((used.get("assumptions") or {}).get("budget_cap") or 0) == 2000000)
    check("partner cannot read finance", call("GET", "/api/contest-centre/finance", token=partner)[0] == 403)
    check("customer cannot read finance", call("GET", "/api/contest-centre/finance", token=customer)[0] == 403)

    status, raw = call(
        "POST",
        "/api/contest-centre/finance/simulate",
        token=admin,
        payload={"contest_id": secured["contest_id"], "qualifiers": 10, "reward_cost": 30000, "business_volume": 100000000, "lender_payout_percent": 1.4, "dsa_payout_percent": 95},
    )
    sim = json.loads(raw) if raw else {}
    check("scenario simulation ok", status == 200 and sim.get("planning_only") is True and sim.get("payments_enabled") is False)

    status, raw = call("PUT", f"/api/contest-centre/finance/{secured['contest_id']}", token=admin, payload={"budget_rule": "percent_of_gross_lender_payout", "budget_percent": 2.25, "gst_percent": 18, "dsa_payout_percent": 95, "notes": "Draft planning assumption"})
    check("planning assumptions saved", status == 200 and json.loads(raw).get("planning_only") is True)

    status, raw = call("GET", "/api/contest-centre/promo", token=admin)
    promo = json.loads(raw) if raw else {}
    check("promo manager ok", status == 200 and bool(promo.get("items")))
    target = next((row for row in promo.get("items") or [] if "secured" in str(row.get("title") or "").lower()), (promo.get("items") or [None])[0])
    status, raw = call(
        "PUT",
        "/api/contest-centre/promo",
        token=admin,
        payload={
            "contest_id": target["contest_id"],
            "strip_text": "The Grand Reward Challenge 2027 — Explore Exciting Travel Rewards.",
            "strip_enabled": True,
            "banner_enabled": True,
            "popup_enabled": True,
            "popup_delay_seconds": 5,
            "popup_frequency_hours": 24,
            "floating_trophy": True,
            "cta_text": "Explore Contest",
            "cta_destination": "/contests",
            "display_priority": 1,
            "mobile_banner": True,
        },
    )
    check("promo settings saved", status == 200)

    status, raw = call("GET", "/api/contest-centre/analytics", token=admin)
    analytics = json.loads(raw) if raw else {}
    check("analytics dashboard ok", status == 200)
    check("paid analytics stay off", analytics.get("paid_analytics") is False and analytics.get("meta_pixel_ready") is False and analytics.get("google_tag_ready") is False)
    check("partner cannot read analytics", call("GET", "/api/contest-centre/analytics", token=partner)[0] == 403)

    status, raw = call("GET", "/api/marketing/assets", token=admin)
    assets = json.loads(raw).get("items") or json.loads(raw) if raw else []
    if isinstance(assets, dict):
        assets = assets.get("items") or []
    titles = {str(row.get("title") or "") for row in assets}
    check("contest marketing assets present", "Contest brochure" in titles and "Contest destination creative" in titles)

    status, raw = call("GET", "/api/learn/courses", token=partner)
    courses = json.loads(raw).get("items") or []
    check("contest learn course present", any(row.get("slug") == "grand-reward-challenge-2027" for row in courses))

    status, raw = call("GET", "/api/contests", token=admin)
    contests = json.loads(raw).get("items") or []
    live = next((row for row in contests if row.get("id") == target["contest_id"]), None)
    check("admin can list contests", bool(live))
    try:
        if live:
            call(
                "PUT",
                f"/api/contests/{live['id']}",
                token=admin,
                payload={
                    "title": live["title"],
                    "status": "published",
                    "start_on": live.get("start_on") or "",
                    "end_on": live.get("end_on") or "",
                    "products": live.get("products") or [],
                    "terms": live.get("terms") or "",
                    "website_visible": True,
                    "mobile_visible": True,
                },
            )
            status, raw = call("GET", "/api/public/contests")
            feed = json.loads(raw) if raw else {}
            check("published promo includes CTA", status == 200 and (feed.get("promo") or {}).get("cta_text") == "Explore Contest")
            status, raw = call("POST", "/api/public/contests/visit", payload={"path": "/", "slug": live.get("slug") or "", "source": "website", "event_key": "banner_impression", "device": "desktop"})
            check("analytics event stored", status == 200 and json.loads(raw).get("stored") is True)
            status, raw = call("GET", "/api/contest-centre/winners", token=admin)
            winners = json.loads(raw).get("items") or []
            check("winner list includes workflow fields", status == 200 and (not winners or "workflow_stage" in winners[0]))
            if winners:
                status, raw = call("POST", f"/api/contest-centre/winners/{winners[0]['id']}", token=admin, payload={"status": "approved"})
                check("winner approval requires finance", status == 400)
    finally:
        if live:
            restore(admin, live)
        status, raw = call("GET", "/api/public/contests")
        restored = json.loads(raw) if raw else {}
        check("contest returned to draft", int(restored.get("published") or 0) == 0)

    failed = [name for name, ok in checks if not ok]
    print(f"{len(checks) - len(failed)}/{len(checks)} passed")
    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
