"""CRM contest leaderboard, qualification matrix, filters, drill-down, and exports."""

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
            return res.status, res.read(), dict(res.headers)
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read(), dict(exc.headers)


def login(email: str, password: str) -> str:
    status, raw, _ = call("POST", "/api/auth/login", payload={"email": email, "password": password, "client": "web"})
    body = json.loads(raw) if raw else {}
    if status != 200:
        raise RuntimeError(f"login failed {email} {status} {raw}")
    return body["access_token"]


def main() -> None:
    checks: list[tuple[str, bool]] = []

    def check(name: str, ok: bool) -> None:
        checks.append((name, bool(ok)))
        print(("PASS" if ok else "FAIL"), name)

    admin = login("admin@rupeedial.com", "Admin@12345")
    partner = login("mobile.partner@verify.rupeedial.in", "Mobile@Test2027")
    customer = login("mobile.customer@verify.rupeedial.in", "Mobile@Test2027")

    status, raw, _ = call("GET", "/api/contest-centre/leaderboard", admin)
    boards = json.loads(raw) if status == 200 else {}
    items = boards.get("items") or []
    first = items[0] if items else {}
    row = (first.get("rows") or [{}])[0]
    check("admin contest leaderboards load", status == 200 and len(items) >= 2)
    check("leaderboard rows include rank movement and achievement", "rank_delta" in row and "qualification_percent" in row and "remaining_target" in row)
    check("leaderboard keeps deterministic tie-break text", "qualified files" in str(first.get("tie_break") or "").lower())
    check("draft contests remain visible to admin leaderboard", all(item.get("status") == "draft" for item in items if "Grand Reward Challenge 2027 —" in str(item.get("title"))))

    status, raw, _ = call("GET", "/api/contest-centre/leaderboard?status=pending_pdd", admin)
    filtered = json.loads(raw) if status == 200 else {}
    pending_rows = [item for board in filtered.get("items") or [] for item in board.get("rows") or []]
    check("leaderboard status filter works", status == 200 and all(item.get("status") == "pending_pdd" for item in pending_rows))

    status, raw, _ = call("GET", "/api/contest-centre/matrix", admin)
    matrix = json.loads(raw) if status == 200 else {}
    blocks = matrix.get("items") or []
    sample = ((blocks[0] or {}).get("rows") or [{}])[0] if blocks else {}
    check("qualification matrix loads", status == 200 and len(blocks) >= 2)
    check("matrix includes RM, eligible, reversed, and approval fields", all(key in sample for key in ("rm_name", "eligible_business", "reversed_business", "approval_status", "near_band", "user_id")))

    contest_id = (blocks[0].get("contest") or {}).get("id") if blocks else ""
    user_id = sample.get("user_id") or ""
    status, raw, _ = call("GET", f"/api/contest-centre/matrix/detail?contest_id={contest_id}&user_id={user_id}", admin)
    detail = json.loads(raw) if status == 200 else {}
    check("admin can drill into eligible case records", status == 200 and "counted" in detail and "excluded" in detail)
    check("drill-down hides customer phone and commission", "phone" not in json.dumps(detail) and "payable" not in json.dumps(detail).lower())

    status, raw, headers = call("GET", "/api/contest-centre/matrix.csv", admin)
    check("matrix csv export works", status == 200 and b"eligible_business" in raw)
    status, raw, _ = call("GET", "/api/contest-centre/matrix.xls", admin)
    check("matrix excel export works", status == 200 and b"Workbook" in raw)
    status, raw, _ = call("GET", "/api/contest-centre/matrix.pdf", admin)
    check("matrix pdf export works", status == 200 and raw.startswith(b"%PDF"))

    status, _, _ = call("GET", "/api/contest-centre/matrix", partner)
    check("partner cannot open admin matrix", status == 403)
    status, _, _ = call("GET", "/api/contest-centre/leaderboard", partner)
    check("partner cannot open admin contest leaderboard", status == 403)
    status, _, _ = call("GET", "/api/contest-centre/matrix.pdf", customer)
    check("customer cannot export contest matrix", status == 403)

    status, raw, _ = call("GET", "/api/contests/dashboard", partner)
    dash = json.loads(raw) if status == 200 else {}
    check("partner dashboard still hides draft contests", status == 200 and dash.get("items") == [])

    status, raw, _ = call("GET", "/api/contest-centre/overview", admin)
    overview = json.loads(raw) if status == 200 else {}
    check("launch contests stay draft", overview.get("draft_locked") is True)

    failed = [name for name, ok in checks if not ok]
    print(f"{len(checks) - len(failed)}/{len(checks)} passed")
    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
