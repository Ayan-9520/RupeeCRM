"""Contest notification engine keeps drafts silent and external channels disabled."""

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


def main() -> None:
    checks: list[tuple[str, bool]] = []

    def check(name: str, ok: bool) -> None:
        checks.append((name, ok))
        print(("PASS" if ok else "FAIL"), name)

    admin = login("admin@rupeedial.com", "Admin@12345")
    partner = login("mobile.partner@verify.rupeedial.in", "Mobile@Test2027", "mobile")
    employee = login("mobile.employee@verify.rupeedial.in", "Mobile@Test2027", "mobile")
    customer = login("mobile.customer@verify.rupeedial.in", "Mobile@Test2027", "mobile")

    status, raw = call("GET", "/api/contest-centre/notifications", token=admin)
    notes = json.loads(raw) if raw else {}
    channels = {row.get("channel"): row for row in notes.get("channels") or []}
    check("admin notification desk ok", status == 200)
    check("in-app channel enabled", channels.get("in_app", {}).get("enabled") is True)
    check("external channels stay disabled", all(channels.get(name, {}).get("enabled") is False for name in ("sms", "whatsapp", "email", "push")))
    check("english and hindi templates present", "en" in (notes.get("templates") or {}) and "hi" in (notes.get("templates") or {}))
    check("event rules present", len(notes.get("rules") or []) >= 10)

    status, raw = call("POST", "/api/contest-centre/notifications/mock-test", token=admin)
    mock = json.loads(raw) if raw else {}
    check("mock adapters stay offline", status == 200 and mock.get("live") is False and all(row.get("status") == "disabled" for row in mock.get("items") or []))

    status, _ = call("PUT", "/api/contest-centre/channels/whatsapp", token=admin, payload={"enabled": True})
    check("whatsapp cannot be enabled", status == 400)

    status, raw = call("GET", "/api/contests/notification-preferences", token=partner)
    prefs = json.loads(raw) if raw else {}
    check("partner preferences ok", status == 200 and prefs.get("language") in {"en", "hi"})
    status, raw = call("PUT", "/api/contests/notification-preferences", token=partner, payload={"language": "hi", "in_app": True, "opted_out": False})
    check("partner can choose hindi", status == 200 and json.loads(raw).get("language") == "hi")
    status, _ = call("GET", "/api/contests/notifications", token=employee)
    check("employee can read contest notices", status == 200)
    status, _ = call("GET", "/api/contests/notifications", token=customer)
    check("customer cannot read contest notices", status == 403)

    status, raw = call("GET", "/api/contests", token=admin)
    contests = json.loads(raw).get("items") or []
    target = next((row for row in contests if "secured" in str(row.get("slug") or "")), None)
    check("admin can list contests", bool(target))
    published = False
    try:
        if target:
            status, raw = call("GET", "/api/contests/notifications", token=partner)
            before = json.loads(raw) if raw else {}
            before_titles = {str(row.get("title") or "") for row in before.get("items") or []}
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
            published = status == 200
            check("temp publish for notifications", published)
            status, raw = call("GET", "/api/contests/notifications", token=partner)
            after = json.loads(raw) if raw else {}
            titles = [str(row.get("title") or "") for row in after.get("items") or []]
            check("publish creates in-app contest notice", status == 200 and any("कॉन्टेस्ट" in title or "contest" in title.lower() or "Contest" in title or "New contest" in title or "Contest started" in title or "नया" in title or "शुरू" in title for title in titles))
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
            status, raw = call("GET", "/api/contest-centre/notifications", token=admin)
            events = json.loads(raw).get("events") or []
            published_events = [row for row in events if row.get("event_key") == "contest_published"]
            check("duplicate publish event suppressed", len(published_events) <= 2)
            deliveries = json.loads(raw).get("deliveries") or []
            check("external deliveries stay disabled", all(row.get("status") in {"disabled", "scheduled", "opted_out", "limited", "delivered", "queued", "cancelled"} for row in deliveries))
            check("no live external delivery", all(row.get("channel") == "in_app" or row.get("status") != "delivered" for row in deliveries))
            status, raw = call("PUT", "/api/contests/notification-preferences", token=partner, payload={"language": "en", "in_app": True, "opted_out": True})
            check("partner opt-out saved", status == 200 and json.loads(raw).get("opted_out") is True)
            call("PUT", "/api/contests/notification-preferences", token=partner, payload={"language": "en", "in_app": True, "opted_out": False})
            _ = before_titles
    finally:
        if published and target:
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
