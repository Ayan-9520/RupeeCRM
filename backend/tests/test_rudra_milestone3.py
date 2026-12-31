"""Milestone 3: campaign drafts, CSV import, manual spend, disabled Meta adapters."""

from __future__ import annotations

import hashlib
import hmac
import json
import time
import secrets
import urllib.error
import urllib.request
import uuid

from app.core.config import settings
from app.core.security import hash_password
from app.db.session import SessionLocal
from app.models import Lead, RudraCampaign, RudraCampaignExpense, RudraCampaignLead, RudraMetaEvent, User
from app.services.rudra_campaigns import store_webhook_events
from app.services.rudra_meta import fetch_insights, fetch_lead, meta_status, valid_signature

API = "http://127.0.0.1:8000"


def call(method: str, path: str, token: str | None = None, payload: dict | None = None, raw: bytes | None = None, headers: dict | None = None):
    hdrs = dict(headers or {})
    data = raw
    if token:
        hdrs["Authorization"] = f"Bearer {token}"
    if payload is not None:
        data = json.dumps(payload).encode()
        hdrs["Content-Type"] = "application/json"
    req = urllib.request.Request(API + path, data=data, headers=hdrs, method=method)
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


def upload_csv(token: str, campaign_id: str, content: str):
    boundary = "----RudraM3Boundary"
    body = (
        f"--{boundary}\r\n"
        'Content-Disposition: form-data; name="file"; filename="leads.csv"\r\n'
        "Content-Type: text/csv\r\n\r\n"
        f"{content}\r\n"
        f"--{boundary}--\r\n"
    ).encode()
    return call(
        "POST",
        f"/api/rudra/campaigns/{campaign_id}/import",
        token=token,
        raw=body,
        headers={"Content-Type": f"multipart/form-data; boundary={boundary}"},
    )


def main() -> None:
    checks: list[tuple[str, bool]] = []

    def check(name: str, ok: bool) -> None:
        checks.append((name, bool(ok)))
        print(("PASS" if ok else "FAIL"), name)

    status_payload = meta_status()
    check("meta live stays disabled by default", status_payload["live"] is False and status_payload["provider_called"] is False)
    check("graph adapter does not call provider", fetch_lead("x")["provider_called"] is False)
    check("insights stay unavailable", fetch_insights("x")["status"] == "unavailable")
    check("signature fails without secret", valid_signature(b"{}", "sha256=abc") is False)

    db = SessionLocal()
    tag = uuid.uuid4().hex[:8]
    password = secrets.token_urlsafe(16)
    user_ids: list[uuid.UUID] = []
    campaign_ids: list[uuid.UUID] = []
    lead_ids: list[uuid.UUID] = []
    try:
        admin = User(email=f"rudra-m3-admin-{tag}@verify.rupeedial.in", full_name="Rudra M3 Admin", password_hash=hash_password(password), role="admin", is_active=True)
        partner = User(email=f"rudra-m3-dsa-{tag}@verify.rupeedial.in", full_name="Rudra M3 Partner", password_hash=hash_password(password), role="dsa", is_active=True)
        db.add_all([admin, partner])
        db.flush()
        user_ids = [admin.id, partner.id]
        db.commit()

        partner_token = login(partner.email, password)
        status, _ = call("GET", "/api/rudra/campaigns", token=partner_token)
        check("partner cannot read campaigns", status == 403)

        token = login(admin.email, password)
        status, body = call("GET", "/api/rudra/integrations", token=token)
        integrations = json.loads(body) if status == 200 else {}
        check("integrations report meta disabled", status == 200 and integrations.get("meta", {}).get("live") is False)

        status, body = call(
            "POST",
            "/api/rudra/campaigns",
            token=token,
            payload={
                "name": f"LAP Synthetic {tag}",
                "product": "lap",
                "platform": "facebook",
                "budget": 10000,
                "target_leads": 20,
                "target_cpl": 400,
                "creative_brief": "Internal LAP draft. Do not publish.",
            },
        )
        campaign = json.loads(body) if status == 200 else {}
        check("campaign draft is stored", status == 200 and campaign.get("status") == "draft")
        campaign_id = campaign.get("id")
        if campaign_id:
            campaign_ids.append(uuid.UUID(campaign_id))

        status, body = call("POST", f"/api/rudra/campaigns/{campaign_id}/publish", token=token)
        published = json.loads(body) if status == 200 else {}
        check("publish does not start live ads", status == 200 and published.get("published") is False and published.get("live_ads") is False)

        phone = f"97{int(tag[:8], 16) % 100000000:08d}"
        csv_text = "applicant_name,full_phone,email,city,state,product,loan_amount,consent\n"
        csv_text += f"Synthetic LAP,{phone},lap{tag}@verify.rupeedial.in,Pune,MH,lap,2500000,yes\n"
        csv_text += f"No Consent,96{int(tag[:8], 16) % 100000000:08d},bad,Pune,MH,lap,100000,no\n"
        status, body = upload_csv(token, campaign_id, csv_text)
        imported = json.loads(body) if status == 200 else {}
        check("csv import stores consented lead", status == 200 and imported.get("imported") == 1)
        check("csv import rejects missing consent", any("Consent" in (row.get("reason") or "") for row in imported.get("rejected") or []))

        status, body = upload_csv(token, campaign_id, csv_text)
        again = json.loads(body) if status == 200 else {}
        check("duplicate csv row is detected", status == 200 and again.get("duplicates") == 1)

        status, body = call(
            "POST",
            f"/api/rudra/campaigns/{campaign_id}/expenses",
            token=token,
            payload={"amount": 1500, "note": "Synthetic manual spend"},
        )
        expense = json.loads(body) if status == 200 else {}
        check("manual expense is stored", status == 200 and expense.get("data_origin") == "manual")

        status, body = call("GET", "/api/rudra/marketing", token=token)
        marketing = json.loads(body) if status == 200 else {}
        check("marketing dashboard is live", status == 200 and marketing.get("live_ads") is False)
        check("marketing uses manual spend", (marketing.get("totals") or {}).get("spend_source") == "manual")
        check("provider metrics stay unavailable", (marketing.get("facebook") or {}).get("provider") == "unavailable")
        check("lap product bucket is present", isinstance((marketing.get("products") or {}).get("lap"), dict))

        status, body = call("GET", "/api/rudra/finance", token=token)
        finance = json.loads(body) if status == 200 else {}
        check("finance shows stored campaign expenses", status == 200 and finance.get("campaign_expenses_status") == "manual")

        status, _ = call("GET", "/api/public/meta/facebook?hub.mode=subscribe&hub.verify_token=wrong&hub.challenge=123")
        check("webhook verify fails without configured token", status == 403)

        payload = {"object": "page", "entry": [{"id": "1", "changes": [{"field": "leadgen", "value": {"leadgen_id": f"lg-{tag}", "ad_id": "ad-1", "campaign_id": "cmp-1"}}]}]}
        raw = json.dumps(payload).encode()
        status, _ = call("POST", "/api/public/meta/facebook", raw=raw, headers={"Content-Type": "application/json"})
        check("unsigned webhook is rejected", status == 403)

        held = store_webhook_events(db, "facebook", payload)
        check("webhook event is stored without live sync", held.get("live") is False and held.get("provider_called") is False and held.get("stored") == 1)
        dup = store_webhook_events(db, "facebook", payload)
        check("duplicate webhook is ignored", dup.get("duplicates") == 1)
        secret = settings.meta_app_secret.strip()
        if secret:
            digest = hmac.new(secret.encode(), raw, hashlib.sha256).hexdigest()
            status, body = call("POST", "/api/public/meta/facebook", raw=raw, headers={"Content-Type": "application/json", "X-Hub-Signature-256": f"sha256={digest}"})
            signed = json.loads(body) if status == 200 else {}
            check("signed webhook stays offline", status == 200 and signed.get("live") is False)

        status, body = call("POST", "/api/rudra/meta/retry", token=token)
        retried = json.loads(body) if status == 200 else {}
        check("held events can be retried without provider call", status == 200 and retried.get("provider_called") is False)

        status, body = call("GET", "/api/rudra/meta/history", token=token)
        history = json.loads(body) if status == 200 else {}
        check("sync history is stored", status == 200 and isinstance(history.get("runs"), list))

        status, body = call("POST", "/api/rudra/commands", token=token, payload={"command": "Review campaign performance"})
        task = json.loads(body) if status == 200 else {}
        if task.get("id") and task.get("status") in {"queued", "running"}:
            for _ in range(25):
                poll_status, poll_body = call("GET", f"/api/rudra/tasks/{task['id']}", token=token)
                task = json.loads(poll_body) if poll_status == 200 else task
                if task.get("status") not in {"queued", "running"}:
                    break
                time.sleep(0.3)
        check("campaign review uses stored campaigns", status == 200 and task.get("status") == "completed" and (task.get("result") or {}).get("status") == "ready")

        leads = db.query(Lead).filter(Lead.full_phone.contains(phone[-10:])).all()
        lead_ids = [lead.id for lead in leads]
        check("imported lead stays off marketplace", all(lead.is_marketplace is False for lead in leads) if leads else False)
        check("imported lead is attributed to rudra", all("rudra" in (lead.source or "") for lead in leads) if leads else False)
    finally:
        if campaign_ids:
            db.query(RudraCampaignLead).filter(RudraCampaignLead.campaign_id.in_(campaign_ids)).delete(synchronize_session=False)
            db.query(RudraCampaignExpense).filter(RudraCampaignExpense.campaign_id.in_(campaign_ids)).delete(synchronize_session=False)
            db.query(RudraCampaign).filter(RudraCampaign.id.in_(campaign_ids)).delete(synchronize_session=False)
        if lead_ids:
            db.query(Lead).filter(Lead.id.in_(lead_ids)).delete(synchronize_session=False)
        db.query(RudraMetaEvent).filter(RudraMetaEvent.leadgen_id == f"lg-{tag}").delete(synchronize_session=False)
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
