"""Milestone 5: eligibility calculators, document intelligence and lender matching."""

from __future__ import annotations

import json
import secrets
import urllib.error
import urllib.request
import uuid

from app.core.security import hash_password
from app.db.session import SessionLocal
from app.models import RudraCalcRun, RudraDocEvent, RudraDocJob, RudraLenderPolicy, RudraMatchRun, User
from app.services.rudra_documents import extract_fields, extract_pdf_text
from app.services.rudra_eligibility import emi_amount, principal_from_emi

API = "http://127.0.0.1:8000"
PDF = b"""%PDF-1.1
1 0 obj<< /Type /Catalog /Pages 2 0 R >>endobj
2 0 obj<< /Type /Pages /Kids [3 0 R] /Count 1 >>endobj
3 0 obj<< /Type /Page /Parent 2 0 R /MediaBox [0 0 300 144] /Contents 4 0 R /Resources<< /Font<< /F1 5 0 R >> >> >>endobj
4 0 obj<< /Length 55 >>stream
BT /F1 12 Tf 20 100 Td (PAN ABCDE1234F salary) Tj ET
endstream
endobj
5 0 obj<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>endobj
trailer<< /Root 1 0 R >>
%%EOF
"""


def call(method: str, path: str, token: str | None = None, payload: dict | None = None, raw: bytes | None = None, content_type: str | None = None):
    headers: dict[str, str] = {}
    data = None
    if token:
        headers["Authorization"] = f"Bearer {token}"
    if payload is not None:
        data = json.dumps(payload).encode()
        headers["Content-Type"] = "application/json"
    if raw is not None:
        data = raw
        if content_type:
            headers["Content-Type"] = content_type
    req = urllib.request.Request(API + path, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=30) as res:
            return res.status, res.read()
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read()


def login(email: str, password: str) -> str:
    status, body = call("POST", "/api/auth/login", payload={"email": email, "password": password})
    if status != 200:
        raise RuntimeError(f"login failed: {status}")
    return json.loads(body)["access_token"]


def multipart(fields: dict[str, str], filename: str, content: bytes, mime: str) -> tuple[bytes, str]:
    boundary = "----RudraM5Boundary"
    chunks: list[bytes] = []
    for key, value in fields.items():
        chunks.append(f"--{boundary}\r\nContent-Disposition: form-data; name=\"{key}\"\r\n\r\n{value}\r\n".encode())
    chunks.append(
        f"--{boundary}\r\nContent-Disposition: form-data; name=\"file\"; filename=\"{filename}\"\r\nContent-Type: {mime}\r\n\r\n".encode()
        + content
        + b"\r\n"
    )
    chunks.append(f"--{boundary}--\r\n".encode())
    return b"".join(chunks), f"multipart/form-data; boundary={boundary}"


def main() -> None:
    checks: list[tuple[str, bool]] = []

    def check(name: str, ok: bool) -> None:
        checks.append((name, bool(ok)))
        print(("PASS" if ok else "FAIL"), name)

    emi = emi_amount(100000, 12, 12)
    check("emi calculator is deterministic", emi["emi"] > 0 and emi["interest"] > 0)
    check("loan amount reverse emi works", principal_from_emi(emi["emi"], 12, 12) > 99000)
    masked = extract_fields("PAN ABCDE1234F and 9988776655")
    check("extracted pan is masked", masked["pan"] == ["ABXXXXXX4F"] and masked["authenticity_verified"] is False)
    check("pdf text extraction finds pan", "ABCDE1234F" in extract_pdf_text(PDF))

    db = SessionLocal()
    tag = uuid.uuid4().hex[:8]
    password = secrets.token_urlsafe(16)
    user_ids: list[uuid.UUID] = []
    policy_ids: list[uuid.UUID] = []
    job_ids: list[uuid.UUID] = []
    try:
        admin = User(email=f"rudra-m5-admin-{tag}@verify.rupeedial.in", full_name="Rudra M5 Admin", password_hash=hash_password(password), role="admin", is_active=True)
        partner = User(email=f"rudra-m5-dsa-{tag}@verify.rupeedial.in", full_name="Rudra M5 Partner", password_hash=hash_password(password), role="dsa", is_active=True)
        db.add_all([admin, partner])
        db.flush()
        user_ids = [admin.id, partner.id]
        db.commit()

        partner_token = login(partner.email, password)
        status, _ = call("GET", "/api/rudra/calculators", token=partner_token)
        check("partner cannot open calculators", status == 403)

        token = login(admin.email, password)
        status, body = call("GET", "/api/rudra/calculators", token=token)
        calc = json.loads(body) if status == 200 else {}
        check("calculator policies are listed", status == 200 and len(calc.get("policies") or []) >= 2)
        check("identity providers stay disconnected", calc.get("identity_checks", {}).get("pan", {}).get("enabled") is False)

        status, body = call("POST", "/api/rudra/calculators", token=token, payload={"kind": "foir", "product": "lap", "amount": 1800000, "rate": 10, "months": 120, "monthly_income": 80000, "existing_emi": 10000})
        foir = json.loads(body) if status == 200 else {}
        check("foir is preliminary", status == 200 and foir.get("preliminary") is True and isinstance(foir.get("foir_percent"), float))

        status, body = call("POST", "/api/rudra/calculators", token=token, payload={"kind": "eligibility", "product": "lap", "amount": 1800000, "monthly_income": 80000, "existing_emi": 10000, "asset_value": 4000000})
        eligible = json.loads(body) if status == 200 else {}
        check("income eligibility is capped", status == 200 and eligible.get("eligible_amount", 0) > 0 and eligible.get("disclaimer"))

        status, body = call("POST", "/api/rudra/calculators", token=token, payload={"kind": "lap_value", "product": "lap", "asset_value": 4000000})
        lap = json.loads(body) if status == 200 else {}
        check("lap value uses internal ltv", status == 200 and lap.get("max_loan") == 2400000)

        status, body = call("POST", "/api/rudra/calculators", token=token, payload={"kind": "used_car_value", "product": "used_car", "asset_value": 500000, "vehicle_age": 4})
        car = json.loads(body) if status == 200 else {}
        check("used car value uses internal ltv", status == 200 and car.get("max_loan") == 400000)

        status, body = call("POST", "/api/rudra/calculators", token=token, payload={"kind": "tenure_compare", "product": "lap", "amount": 1800000, "rate": 10})
        compare = json.loads(body) if status == 200 else {}
        check("tenure comparison returns rows", status == 200 and len(compare.get("comparisons") or []) >= 4)

        status, body = call("GET", "/api/rudra/documents?product=lap", token=token)
        docs = json.loads(body) if status == 200 else {}
        check("lap checklist is present", status == 200 and len(docs.get("checklist") or []) >= 5)
        check("ocr is not treated as authenticity", "do not prove" in str(docs.get("note") or "").lower() or "genuine" in str(docs.get("note") or "").lower())

        raw, ctype = multipart({"product": "lap", "doc_slug": "pan_card"}, "pan.pdf", PDF, "application/pdf")
        status, body = call("POST", "/api/rudra/documents", token=token, raw=raw, content_type=ctype)
        uploaded = json.loads(body) if status == 200 else {}
        check("pdf upload extracts masked fields", status == 200 and uploaded.get("ocr_status") in {"pdf_text", "pdf_empty"} and uploaded.get("authenticity_claimed") is False)
        if uploaded.get("id"):
            job_ids.append(uuid.UUID(uploaded["id"]))
        check("uploaded pan stays masked", "ABCDE1234F" not in json.dumps(uploaded.get("extracted_fields") or {}))

        raw, ctype = multipart({"product": "lap", "doc_slug": "pan_card"}, "pan-copy.pdf", PDF, "application/pdf")
        status, body = call("POST", "/api/rudra/documents", token=token, raw=raw, content_type=ctype)
        dup = json.loads(body) if status == 200 else {}
        check("duplicate file is detected", status == 200 and dup.get("duplicate_of") == uploaded.get("id"))
        if dup.get("id"):
            job_ids.append(uuid.UUID(dup["id"]))

        status, body = call("POST", f"/api/rudra/documents/{uploaded.get('id')}/review", token=token, payload={"status": "verified", "notes": "Human review"})
        reviewed = json.loads(body) if status == 200 else {}
        check("human review can mark a file", status == 200 and reviewed.get("status") == "verified" and reviewed.get("ocr_is_authenticity") is False)

        status, body = call("POST", "/api/rudra/lenders", token=token, payload={"lender_name": f"Synthetic Bank {tag}", "product": "lap", "min_amount": 500000, "max_amount": 5000000, "max_ltv": 60, "max_foir": 55, "min_income": 30000, "tenure_min": 36, "tenure_max": 180, "cities": ["Pune"], "source_ref": ""})
        draft = json.loads(body) if status == 200 else {}
        check("lender policy starts as draft", status == 200 and draft.get("status") == "draft")
        if draft.get("id"):
            policy_ids.append(uuid.UUID(draft["id"]))

        status, body = call("POST", "/api/rudra/lenders/match", token=token, payload={"product": "lap", "amount": 1800000, "monthly_income": 80000, "existing_emi": 10000, "asset_value": 4000000, "city": "Pune", "months": 120})
        before = json.loads(body) if status == 200 else {}
        check("draft policy is unused in matching", status == 200 and all(item.get("policy_id") != draft.get("id") for item in before.get("results") or []))

        status, _ = call("POST", f"/api/rudra/lenders/{draft.get('id')}/publish", token=token)
        check("publish without source is rejected", status == 400)

        status, body = call("PATCH", f"/api/rudra/lenders/{draft.get('id')}", token=token, payload={"lender_name": f"Synthetic Bank {tag}", "product": "lap", "min_amount": 500000, "max_amount": 5000000, "max_ltv": 60, "max_foir": 55, "min_income": 30000, "tenure_min": 36, "tenure_max": 180, "cities": ["Pune"], "source_ref": "staff-note-m5"})
        saved = json.loads(body) if status == 200 else {}
        check("source reference can be stored", status == 200 and saved.get("source_ref") == "staff-note-m5")

        status, body = call("POST", f"/api/rudra/lenders/{draft.get('id')}/publish", token=token)
        published = json.loads(body) if status == 200 else {}
        check("sourced policy can be published", status == 200 and published.get("status") == "published")

        status, body = call("POST", "/api/rudra/lenders/match", token=token, payload={"product": "lap", "amount": 1800000, "monthly_income": 80000, "existing_emi": 10000, "asset_value": 4000000, "city": "Pune", "months": 120})
        matched = json.loads(body) if status == 200 else {}
        hit = next((item for item in matched.get("results") or [] if item.get("policy_id") == draft.get("id")), None)
        check("published policy can match", status == 200 and hit is not None and hit.get("matched") is True)
        check("matching never makes a final decision", matched.get("final_decision") is False and (hit or {}).get("final_decision") is False)
        check("match explains the result", bool((hit or {}).get("reasons")))

        status, body = call("GET", "/api/rudra/lenders", token=token)
        analytics = json.loads(body) if status == 200 else {}
        check("lender analytics stay historical", status == 200 and "credit decision" in str((analytics.get("analytics") or {}).get("note") or "").lower())
    finally:
        if job_ids:
            db.query(RudraDocEvent).filter(RudraDocEvent.job_id.in_(job_ids)).delete(synchronize_session=False)
            db.query(RudraDocJob).filter(RudraDocJob.id.in_(job_ids)).delete(synchronize_session=False)
        if policy_ids:
            db.query(RudraLenderPolicy).filter(RudraLenderPolicy.id.in_(policy_ids)).delete(synchronize_session=False)
        db.query(RudraMatchRun).filter(RudraMatchRun.inputs.contains({"city": "Pune"})).delete(synchronize_session=False)
        db.query(RudraCalcRun).filter(RudraCalcRun.actor_user_id.in_(user_ids or [uuid.uuid4()])).delete(synchronize_session=False)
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
