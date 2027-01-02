"""Public website contest feed hides drafts and internal costs."""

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

    status, raw = call("GET", "/api/public/contests")
    feed = json.loads(raw) if raw else {}
    check("public feed ok", status == 200)
    check("draft contests stay hidden", int(feed.get("published") or 0) == 0 and not feed.get("items"))
    leaked = json.dumps(feed)
    check("public feed hides budget", "budget_amount" not in leaked and "reward_cost" not in leaked)

    admin = login("admin@rupeedial.com", "Admin@12345")
    status, raw = call("GET", "/api/contests", token=admin)
    contests = json.loads(raw).get("items") or json.loads(raw)
    if isinstance(contests, dict):
        contests = contests.get("items") or []
    target = next((row for row in contests if "secured" in str(row.get("slug") or "")), contests[0] if contests else None)
    check("admin can list contests", bool(target))

    if target:
        status, raw = call("GET", f"/api/public/contests/{target['slug']}")
        check("draft slug is not public", status == 404)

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
        check("temp publish for website feed", status == 200)
        status, raw = call("GET", "/api/public/contests")
        live = json.loads(raw) if raw else {}
        item = (live.get("items") or [None])[0] or {}
        check("published contest appears", status == 200 and live.get("published") == 1)
        check("published payload has slabs", bool(item.get("slabs")))
        blob = json.dumps(live)
        check("published payload hides costs", "budget_amount" not in blob and "reward_cost" not in blob and "voucher_code" not in blob)
        status, raw = call("GET", f"/api/public/contests/{target['slug']}")
        check("published slug is public", status == 200)
        status, raw = call("POST", "/api/public/contests/visit", payload={"path": "/contests", "slug": target["slug"], "source": "website"})
        check("visit stored", status == 200 and json.loads(raw).get("stored") is True)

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
        status, raw = call("GET", "/api/public/contests")
        restored = json.loads(raw) if raw else {}
        check("contest returned to draft", int(restored.get("published") or 0) == 0)

    failed = [name for name, ok in checks if not ok]
    print(f"{len(checks) - len(failed)}/{len(checks)} passed")
    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
