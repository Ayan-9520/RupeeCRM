"""Internal telecalling desk. Manual dispositions only. No automated calls."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any

from sqlalchemy.orm import Session

from app.models import Lead, RudraCallLog, RudraCallScript, RudraLeadOps, User
from app.services.leads import mask_phone
from app.services.rudra_adapters import calling_adapter_status
from app.services.rudra_channels import lead_channel, stored_or_computed
from app.services.rudra_leads import classify_product, ops_for, set_consent, set_followup
from app.services.rudra_orchestrator import audit, read_settings

DISPOSITIONS = ("connected", "interested", "callback", "not_reachable", "not_interested", "wrong_number", "do_not_contact")
DEFAULT_SCRIPTS = (
    {
        "product": "lap",
        "title": "LAP first call",
        "body": "Confirm the enquiry, city, property ownership and required amount. Do not promise approval, rate or disbursal. Record consent before any follow-up.",
    },
    {
        "product": "used_car",
        "title": "Used car first call",
        "body": "Confirm the vehicle, city, required amount and income documents. Do not promise approval or a final EMI. Record consent before any follow-up.",
    },
)


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def require_writable(db: Session) -> None:
    if read_settings(db).paused:
        raise PermissionError("Emergency pause is on. Telecalling changes are stopped.")


def ensure_scripts(db: Session) -> list[RudraCallScript]:
    rows = db.query(RudraCallScript).all()
    if rows:
        return rows
    for item in DEFAULT_SCRIPTS:
        db.add(RudraCallScript(product=item["product"], title=item["title"], body=item["body"], status="approved"))
    db.commit()
    return db.query(RudraCallScript).all()


def _is_rudra(lead: Lead) -> bool:
    channel = stored_or_computed(lead.business_channel, lead_channel(lead.source))
    return channel == "rudra_direct" or str(lead.source or "").startswith("rudra")


def _callers(db: Session) -> list[User]:
    return db.query(User).filter(User.role == "caller", User.is_active.is_(True)).order_by(User.full_name.asc()).all()


def _log_out(row: RudraCallLog) -> dict[str, Any]:
    return {
        "id": str(row.id),
        "lead_id": str(row.lead_id),
        "caller_user_id": str(row.caller_user_id) if row.caller_user_id else None,
        "kind": row.kind,
        "disposition": row.disposition,
        "interest": row.interest,
        "note": row.note,
        "callback_at": row.callback_at.isoformat() if row.callback_at else None,
        "placed": False,
        "provider_called": False,
        "created_at": row.created_at.isoformat() if row.created_at else None,
    }


def _lead_row(db: Session, lead: Lead) -> dict[str, Any]:
    ops = ops_for(db, lead)
    last = db.query(RudraCallLog).filter(RudraCallLog.lead_id == lead.id).order_by(RudraCallLog.created_at.desc()).first()
    missed = bool(ops.followup_at and ops.followup_at < utcnow() and not ops.opt_out)
    return {
        "id": str(lead.id),
        "applicant_name": lead.applicant_name,
        "masked_phone": lead.masked_phone or mask_phone(lead.full_phone),
        "city": lead.city,
        "product": ops.product_class or classify_product(lead),
        "score": ops.score_label,
        "score_points": ops.score_points,
        "assigned_user_id": str(ops.assigned_user_id) if ops.assigned_user_id else None,
        "consent": ops.consent,
        "opt_out": ops.opt_out,
        "followup_at": ops.followup_at.isoformat() if ops.followup_at else None,
        "missed_callback": missed,
        "last_disposition": last.disposition if last else "",
        "interest": last.interest if last else "",
    }


def desk(db: Session) -> dict[str, Any]:
    scripts = ensure_scripts(db)
    leads = [lead for lead in db.query(Lead).order_by(Lead.created_at.desc()).limit(200).all() if _is_rudra(lead)]
    rows = [_lead_row(db, lead) for lead in leads]
    db.commit()
    queue = [row for row in rows if not row["opt_out"]]
    queue.sort(key=lambda item: (-int(item["score_points"] or 0), item["applicant_name"]))
    dnc = [row for row in rows if row["opt_out"]]
    alerts = [{"id": row["id"], "title": f"Pending callback: {row['applicant_name']}", "followup_at": row["followup_at"]} for row in rows if row["missed_callback"]]
    logs = db.query(RudraCallLog).order_by(RudraCallLog.created_at.desc()).limit(40).all()
    callers = _callers(db)
    productivity = []
    for caller in callers:
        caller_logs = [row for row in logs if row.caller_user_id == caller.id]
        interested = sum(1 for row in caller_logs if row.interest == "interested" or row.disposition == "interested")
        productivity.append(
            {
                "id": str(caller.id),
                "name": caller.full_name,
                "assigned": sum(1 for row in rows if row["assigned_user_id"] == str(caller.id)),
                "dispositions": len(caller_logs),
                "interested": interested,
                "conversion_percent": round((interested / len(caller_logs)) * 100, 1) if caller_logs else 0,
            }
        )
    return {
        "queue": queue[:80],
        "do_not_contact": dnc,
        "scripts": [{"id": str(row.id), "product": row.product, "title": row.title, "body": row.body, "status": row.status} for row in scripts if row.status == "approved"],
        "callers": [{"id": str(row.id), "name": row.full_name} for row in callers],
        "history": [_log_out(row) for row in logs],
        "alerts": alerts,
        "productivity": productivity,
        "supervisor": {
            "queue": len(queue),
            "do_not_contact": len(dnc),
            "pending_callbacks": len(alerts),
            "interested": sum(1 for row in rows if row["interest"] == "interested" or row["last_disposition"] == "interested"),
        },
        "adapter": calling_adapter_status(),
        "placed": False,
        "note": "This desk records manual dispositions and mock sessions. Existing CRM call queue and TeleSales stay unchanged. No automated call is placed.",
    }


def assign_caller(db: Session, actor: User, lead_id: uuid.UUID, caller_id: uuid.UUID) -> dict[str, Any]:
    require_writable(db)
    lead = db.get(Lead, lead_id)
    if not lead or not _is_rudra(lead):
        raise KeyError("RUDRA lead not found")
    caller = db.query(User).filter(User.id == caller_id, User.role == "caller", User.is_active.is_(True)).first()
    if not caller:
        raise ValueError("Choose an active telecaller")
    ops = ops_for(db, lead)
    if ops.opt_out:
        raise PermissionError("This lead is on the do-not-contact list")
    ops.assigned_user_id = caller.id
    db.add(RudraCallLog(lead_id=lead.id, caller_user_id=caller.id, kind="assign", note="Telecaller assigned", created_by=actor.id))
    audit(db, actor, "rudra_call_assign", "lead", str(lead.id), {"caller_user_id": str(caller.id), "placed": False})
    db.commit()
    return _lead_row(db, lead)


def save_disposition(db: Session, actor: User, lead_id: uuid.UUID, body: dict[str, Any]) -> dict[str, Any]:
    require_writable(db)
    lead = db.get(Lead, lead_id)
    if not lead or not _is_rudra(lead):
        raise KeyError("RUDRA lead not found")
    ops = ops_for(db, lead)
    disposition = str(body.get("disposition") or "")
    if disposition not in DISPOSITIONS:
        raise ValueError("Unknown disposition")
    if ops.opt_out and disposition != "do_not_contact":
        raise PermissionError("This lead is on the do-not-contact list")
    if not ops.consent and disposition not in {"not_reachable", "wrong_number", "do_not_contact"}:
        raise PermissionError("Consent is required before a connected disposition")
    callback_at = None
    if body.get("callback_at"):
        callback_at = datetime.fromisoformat(str(body["callback_at"]).replace("Z", "+00:00"))
        set_followup(db, actor, lead.id, callback_at.isoformat())
        ops = ops_for(db, lead)
    interest = "interested" if disposition == "interested" else "not_interested" if disposition == "not_interested" else ""
    if disposition == "do_not_contact":
        set_consent(db, actor, lead.id, False, True, str(body.get("note") or "Do not contact"))
        ops = ops_for(db, lead)
    row = RudraCallLog(
        lead_id=lead.id,
        caller_user_id=ops.assigned_user_id,
        kind="manual",
        disposition=disposition,
        interest=interest,
        note=str(body.get("note") or "")[:400],
        callback_at=callback_at,
        placed=False,
        provider_called=False,
        created_by=actor.id,
    )
    db.add(row)
    audit(db, actor, "rudra_call_disposition", "lead", str(lead.id), {"disposition": disposition, "placed": False})
    db.commit()
    db.refresh(row)
    return _log_out(row)


def mock_session(db: Session, actor: User, lead_id: uuid.UUID) -> dict[str, Any]:
    require_writable(db)
    lead = db.get(Lead, lead_id)
    if not lead or not _is_rudra(lead):
        raise KeyError("RUDRA lead not found")
    ops = ops_for(db, lead)
    if ops.opt_out:
        raise PermissionError("This lead is on the do-not-contact list")
    row = RudraCallLog(
        lead_id=lead.id,
        caller_user_id=ops.assigned_user_id,
        kind="mock",
        disposition="",
        note="Mock AI calling session. No call was placed.",
        placed=False,
        provider_called=False,
        created_by=actor.id,
    )
    db.add(row)
    audit(db, actor, "rudra_call_mock", "lead", str(lead.id), {"placed": False, "provider_called": False})
    db.commit()
    db.refresh(row)
    return {**_log_out(row), "adapter": calling_adapter_status(), "session": "mock"}


def place_call_blocked() -> dict[str, Any]:
    raise PermissionError("Automated calling is disabled. Use a manual disposition or a mock session.")
