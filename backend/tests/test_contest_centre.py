"""Contest command centre, draft isolation, qualification, and disabled external channels."""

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
    checks: list[tuple[str, bool]] = []

    def check(name: str, ok: bool) -> None:
        checks.append((name, ok))
        print(("PASS" if ok else "FAIL"), name)

    admin = login("admin@rupeedial.com", "Admin@12345")
    partner = login("mobile.partner@verify.rupeedial.in", "Mobile@Test2027")
    customer = login("mobile.customer@verify.rupeedial.in", "Mobile@Test2027")

    status, raw = call("GET", "/api/contest-centre/overview", admin)
    overview = json.loads(raw) if status == 200 else {}
    titles = {item.get("title") for item in overview.get("contests", [])}
    check("admin command centre loads", status == 200)
    check("secured draft contest exists", "THE GRAND REWARD CHALLENGE 2027 — Secured Loans" in titles)
    check("used car draft contest exists", "THE GRAND REWARD CHALLENGE 2027 — Used Car Loans" in titles)
    check("both launch contests stay draft", overview.get("draft_locked") is True)
    secured = next((item for item in overview.get("contests", []) if "Secured" in str(item.get("title"))), {})
    check("secured contest keeps configured dates", secured.get("start_on") == "2027-01-01" and secured.get("end_on") == "2027-03-31")
    check("pdd and winner dates configured", secured.get("pdd_deadline") == "2027-04-15" and secured.get("winner_announce_on") == "2027-04-30")
    slabs = secured.get("slabs") or []
    destinations = {str(item.get("reward_destination")) for item in slabs}
    check("draft slabs are configurable", len(slabs) >= 5)
    check("secured slabs use approved destinations", {"Kerala", "Phuket/Krabi", "Tashkent", "Singapore"} <= destinations)
    used = next((item for item in overview.get("contests", []) if "Used Car" in str(item.get("title"))), {})
    voucher = next((item for item in (used.get("slabs") or []) if item.get("reward_kind") == "voucher"), {})
    check("used car voucher bracket is configurable", float(voucher.get("voucher_amount") or 0) == 5000 and float(voucher.get("min_value") or 0) == 7500000)
    badges = ((secured.get("rules") or {}).get("badges") or [])
    check("achievement badges are configurable", any(item.get("key") == "rising_star" for item in badges))
    check("overlap stays disabled by default", (secured.get("rules") or {}).get("allow_overlap") is False)

    status, raw = call("GET", "/api/contests", partner)
    partner_list = json.loads(raw) if status == 200 else {}
    check("partner cannot see draft contests", status == 200 and partner_list.get("items") == [])

    status, raw = call("GET", "/api/contests/dashboard", partner)
    dash = json.loads(raw) if status == 200 else {}
    check("partner dashboard hides draft contests", status == 200 and dash.get("items") == [])

    status, raw = call("GET", "/api/contest-centre/leaderboard", admin)
    boards = json.loads(raw) if status == 200 else {}
    check("contest leaderboards load", status == 200 and len(boards.get("items") or []) >= 2)

    status, _ = call("GET", "/api/contest-centre/overview", partner)
    check("partner cannot open command centre", status == 403)
    status, _ = call("GET", "/api/contests", customer)
    check("customer cannot open contests", status == 403)

    status, raw = call("POST", "/api/contest-centre/recompute", admin)
    check("qualification engine recomputes", status == 200)

    status, raw = call("GET", "/api/contest-centre/matrix", admin)
    matrix = json.loads(raw) if status == 200 else {}
    check("qualification matrix loads", status == 200 and len(matrix.get("items") or []) >= 2)

    status, raw = call("GET", "/api/contest-centre/calc-logs", admin)
    logs = json.loads(raw) if status == 200 else {}
    check("calculation audit logs load", status == 200 and isinstance(logs.get("items"), list))
    status, _ = call("GET", "/api/contest-centre/calc-logs", partner)
    check("partner cannot read calculation logs", status == 403)

    status, raw = call("GET", "/api/contest-centre/notifications", admin)
    notes = json.loads(raw) if status == 200 else {}
    channels = {row.get("channel"): row for row in notes.get("channels") or []}
    check("in-app channel enabled", channels.get("in_app", {}).get("enabled") is True)
    check("sms whatsapp email push stay disabled", all(channels.get(name, {}).get("enabled") is False for name in ("sms", "whatsapp", "email", "push")))

    status, raw = call("PUT", "/api/contest-centre/channels/sms", admin, {"enabled": True})
    check("external channel cannot be enabled", status == 400)

    status, raw = call("GET", "/api/contest-centre/reports.csv", admin)
    check("MIS csv export works", status == 200 and b"contest" in raw)

    status, raw = call("GET", "/api/providers/status", admin)
    providers = json.loads(raw) if status == 200 else {}
    check("provider adapters remain offline", providers.get("whatsapp", {}).get("live") is False and providers.get("sms", {}).get("live") is False)

    failed = [name for name, ok in checks if not ok]
    print(f"{len(checks) - len(failed)}/{len(checks)} passed")
    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
