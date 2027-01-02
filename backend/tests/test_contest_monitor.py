"""Department-authorized contest monitoring hides drafts, costs, and unassigned DSAs."""

from __future__ import annotations

import json
import urllib.error
import urllib.request
from uuid import uuid4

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


def user_id(token: str, email: str) -> str:
    status, raw = call("GET", "/api/users", token=token)
    if status != 200:
        raise RuntimeError(f"users list failed {status} {raw}")
    items = json.loads(raw).get("items") or []
    row = next((item for item in items if str(item.get("email") or "").lower() == email.lower()), None)
    if not row:
        raise RuntimeError(f"user not found {email}")
    return str(row["id"])


def main() -> None:
    checks: list[tuple[str, bool]] = []

    def check(name: str, ok: bool) -> None:
        checks.append((name, ok))
        print(("PASS" if ok else "FAIL"), name)

    admin = login("admin@rupeedial.com", "Admin@12345")
    partner = login("mobile.partner@verify.rupeedial.in", "Mobile@Test2027", "mobile")
    employee = login("mobile.employee@verify.rupeedial.in", "Mobile@Test2027", "mobile")
    ops = login("mobile.ops@verify.rupeedial.in", "Mobile@Test2027", "mobile")
    hr = login("mobile.hr@verify.rupeedial.in", "Mobile@Test2027", "mobile")

    status, _ = call("GET", "/api/contest-monitor", token=partner)
    check("partner cannot open contest monitor", status == 403)
    status, _ = call("GET", "/api/contest-monitor", token=hr)
    check("HR cannot open contest monitor", status == 403)

    status, raw = call("GET", "/api/contest-monitor", token=admin)
    draft = json.loads(raw) if raw else {}
    check("admin monitor ok while drafts", status == 200)
    check("draft contests hidden from monitor", int(draft.get("published") or 0) == 0 and not draft.get("partners"))

    status, raw = call("GET", "/api/contests", token=admin)
    contests = json.loads(raw).get("items") or []
    target = next((row for row in contests if "secured" in str(row.get("slug") or "")), None)
    check("admin can list contests", bool(target))

    rm_email = f"monitor.rm.{uuid4().hex[:8]}@verify.rupeedial.in"
    rm_id = ""
    partner_id = user_id(admin, "mobile.partner@verify.rupeedial.in")
    published = False
    try:
        if target:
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
            check("temp publish for monitor", published)

            status, raw = call(
                "POST",
                "/api/users",
                token=admin,
                payload={"full_name": "Monitor RM", "email": rm_email, "role": "coordinator", "department": "SALES"},
            )
            created = json.loads(raw) if raw else {}
            check("temp RM login created", status == 200 and created.get("temporary_password"))
            rm_id = user_id(admin, rm_email)
            status, _ = call("PUT", f"/api/invoice-approvals/setup/{rm_id}", token=admin, payload={"finance_level": "rm"})
            check("temp RM seat assigned", status == 200)
            status, _ = call(
                "PUT",
                f"/api/invoice-approvals/setup/{partner_id}",
                token=admin,
                payload={"rm1_user_id": rm_id},
            )
            check("partner assigned to temp RM", status == 200)

            rm = login(rm_email, created["temporary_password"], "mobile")
            status, raw = call("GET", "/api/contest-monitor", token=rm)
            monitor = json.loads(raw) if raw else {}
            blob = json.dumps(monitor)
            names = {str(row.get("user_id") or "") for row in monitor.get("partners") or []}
            check("RM monitor ok", status == 200 and int(monitor.get("published") or 0) >= 1)
            check("RM sees assigned partner", partner_id in names)
            check("RM can create follow-up", bool(monitor.get("can_follow_up")))
            check("monitor hides reward cost", "reward_cost" not in blob)
            check("monitor hides counted files", "counted" not in blob)
            check("monitor hides budget", "budget_amount" not in blob)

            status, raw = call("GET", "/api/contest-monitor", token=employee)
            sales = json.loads(raw) if raw else {}
            sales_ids = {str(row.get("user_id") or "") for row in sales.get("partners") or []}
            check("SALES employee monitor ok", status == 200)
            check("unassigned SALES desk does not see RM partner", partner_id not in sales_ids)
            check("SALES employee cannot create follow-up", sales.get("can_follow_up") is False)

            status, raw = call("GET", "/api/contest-monitor", token=ops)
            check("OPS monitor ok", status == 200 and "partners" in json.loads(raw or b"{}"))

            status, raw = call(
                "POST",
                "/api/contest-monitor/followups",
                token=rm,
                payload={
                    "contest_id": target["id"],
                    "partner_id": partner_id,
                    "title": "Call assigned DSA",
                    "note": "Near qualification check",
                },
            )
            follow = json.loads(raw) if raw else {}
            check("RM follow-up created", status == 200 and follow.get("id"))
            status, _ = call(
                "POST",
                "/api/contest-monitor/followups",
                token=employee,
                payload={
                    "contest_id": target["id"],
                    "partner_id": partner_id,
                    "title": "Should fail",
                    "note": "not assigned",
                },
            )
            check("SALES employee follow-up blocked", status == 403)
            if follow.get("id"):
                status, raw = call("POST", f"/api/contest-monitor/followups/{follow['id']}/done", token=rm)
                check("RM follow-up closed", status == 200 and json.loads(raw).get("status") == "done")

            status, raw = call("GET", "/api/contest-monitor", token=admin)
            admin_view = json.loads(raw) if raw else {}
            check("admin monitor lists live contest", status == 200 and int(admin_view.get("published") or 0) >= 1)
            check("admin payload hides reward cost", "reward_cost" not in json.dumps(admin_view))
    finally:
        if partner_id:
            call("PUT", f"/api/invoice-approvals/setup/{partner_id}", token=admin, payload={"rm1_user_id": None})
        if rm_id:
            call("PUT", f"/api/invoice-approvals/setup/{rm_id}", token=admin, payload={"finance_level": None})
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
        status, raw = call("GET", "/api/contest-monitor", token=admin)
        restored = json.loads(raw) if raw else {}
        check("contest returned to draft", int(restored.get("published") or 0) == 0)

    failed = [name for name, ok in checks if not ok]
    print(f"{len(checks) - len(failed)}/{len(checks)} passed")
    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
