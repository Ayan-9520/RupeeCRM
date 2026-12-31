"""RUDRA Phase 1 access: platform admins only. Creates temporary users, then deletes them."""

from __future__ import annotations

import json
import secrets
import urllib.error
import urllib.request
import uuid

from app.core.security import hash_password
from app.db.session import SessionLocal
from app.models import User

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
    status, body = call("POST", "/api/auth/login", payload={"email": email, "password": password})
    if status != 200:
        raise RuntimeError(f"login failed for {email}: {status}")
    return json.loads(body)["access_token"]


def main() -> None:
    db = SessionLocal()
    tag = uuid.uuid4().hex[:8]
    password = secrets.token_urlsafe(16)
    checks: list[tuple[str, bool]] = []
    user_ids: list[uuid.UUID] = []

    def check(name: str, ok: bool) -> None:
        checks.append((name, bool(ok)))
        print(("PASS" if ok else "FAIL"), name)

    roles = [
        ("admin", True),
        ("ceo", True),
        ("super_admin", True),
        ("dsa", False),
        ("caller", False),
        ("coordinator", False),
        ("affiliate", False),
        ("lender", False),
    ]

    try:
        users: dict[str, User] = {}
        for role, _allowed in roles:
            user = User(
                email=f"rudra-{role}-{tag}@verify.rupeedial.in",
                full_name=f"Rudra {role}",
                password_hash=hash_password(password),
                role=role,
                is_active=True,
            )
            db.add(user)
            users[role] = user
        db.flush()
        user_ids = [user.id for user in users.values()]
        db.commit()

        status, _body = call("GET", "/api/rudra/overview")
        check("signed out overview is 401", status == 401)

        status, _body = call("GET", "/api/health")
        check("existing health stays open", status == 200)

        for role, allowed in roles:
            token = login(users[role].email, password)
            status, body = call("GET", "/api/rudra/overview", token=token)
            if allowed:
                payload = json.loads(body) if status == 200 else {}
                check(f"{role} can open RUDRA overview", status == 200 and payload.get("live_business_data") is True)
                check(f"{role} overview has live totals", isinstance(payload.get("metrics", {}).get("total_leads"), int))
            else:
                check(f"{role} is blocked from RUDRA overview", status == 403)

        admin_token = login(users["admin"].email, password)
        status, body = call("GET", "/api/auth/me", token=admin_token)
        check("existing admin session still works", status == 200 and json.loads(body).get("role") == "admin")
    finally:
        if user_ids:
            db.query(User).filter(User.id.in_(user_ids)).delete(synchronize_session=False)
            db.commit()
        db.close()

    failed = [name for name, ok in checks if not ok]
    print(f"{len(checks) - len(failed)}/{len(checks)} passed")
    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
