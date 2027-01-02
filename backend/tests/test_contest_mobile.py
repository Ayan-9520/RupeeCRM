"""Partner mobile contest dashboard hides drafts and returns engagement data."""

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
    status, raw = call("POST", "/api/auth/login", payload={"email": email, "password": password, "client": "mobile"})
    body = json.loads(raw) if raw else {}
    if status != 200:
        raise RuntimeError(f"login failed {email} {status} {raw}")
    return body["access_token"]


def main() -> None:
    checks: list[tuple[str, bool]] = []

    def check(name: str, ok: bool) -> None:
        checks.append((name, ok))
        print(("PASS" if ok else "FAIL"), name)

    partner = login("mobile.partner@verify.rupeedial.in", "Mobile@Test2027")
    customer = login("mobile.customer@verify.rupeedial.in", "Mobile@Test2027")
    admin = login("admin@rupeedial.com", "Admin@12345")

    status, raw = call("GET", "/api/contests/dashboard", token=partner)
    dash = json.loads(raw) if raw else {}
    check("partner dashboard ok", status == 200)
    check("draft contests hidden from partner", int(dash.get("published") or 0) == 0 and not dash.get("items"))

    status, _ = call("GET", "/api/contests/dashboard", token=customer)
    check("customer cannot open contest dashboard", status == 403)

    status, raw = call("GET", "/api/contests", token=admin)
    contests = json.loads(raw).get("items") or []
    target = next((row for row in contests if "secured" in str(row.get("slug") or "")), None)
    check("admin can list contests", bool(target))

    if target:
        status, _ = call("GET", f"/api/contests/{target['id']}", token=partner)
        check("draft contest detail hidden", status == 404)
        status, _ = call(
            "PUT",
            f"/api/contests/{target['id']}",
            token=admin,
            payload={
                "title": target["title"],
                "status": "published",
                "start_on": target.get("start_on") or "",
                "end_on": target.get("end_on") or "",
                "products": target.get("products") or [],
                "terms": target.get("terms") or "",
                "website_visible": True,
                "mobile_visible": True,
            },
        )
        check("temp publish for mobile", status == 200)
        status, raw = call("GET", "/api/contests/dashboard", token=partner)
        live = json.loads(raw) if raw else {}
        item = (live.get("items") or [None])[0] or {}
        blob = json.dumps(live)
        check("published contest appears on mobile dashboard", status == 200 and live.get("published") == 1)
        check("engagement payload present", bool(item.get("engagement")) and "journey" in (item.get("engagement") or {}))
        check("partner payload hides costs", "reward_cost\": 0" in blob or '"reward_cost": 0' in blob)
        check("partner payload hides budget", float(item.get("budget_amount") or 0) == 0)
        status, raw = call("GET", f"/api/contests/{target['id']}/leaderboard", token=partner)
        board = json.loads(raw) if raw else {}
        check("partner leaderboard ok", status == 200 and "items" in board)
        if board.get("items"):
            other = next((row for row in board["items"] if not row.get("is_self")), None)
            check("other partner DSA IDs stay hidden", other is None or not other.get("dsa_id"))
        else:
            check("other partner DSA IDs stay hidden", True)
        status, raw = call("GET", "/api/contests/notifications", token=partner)
        check("contest notifications ok", status == 200 and "items" in json.loads(raw))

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
        status, raw = call("GET", "/api/contests/dashboard", token=partner)
        restored = json.loads(raw) if raw else {}
        check("contest returned to draft", int(restored.get("published") or 0) == 0)

    failed = [name for name, ok in checks if not ok]
    print(f"{len(checks) - len(failed)}/{len(checks)} passed")
    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
