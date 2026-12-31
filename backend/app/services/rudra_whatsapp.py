"""Internal WhatsApp workflow. Official API stays disabled. Messages are copied, never sent."""

from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy.orm import Session

from app.models import Lead, RudraWaMessage, RudraWaTemplate, User
from app.services.rudra_adapters import whatsapp_adapter_status
from app.services.rudra_leads import ops_for
from app.services.rudra_orchestrator import audit, read_settings

TEMPLATE_KINDS = ("product", "document", "application", "partner", "campaign")
DEFAULT_TEMPLATES = (
    {
        "kind": "product",
        "product": "lap",
        "title": "LAP product information",
        "body": "Namaste {{name}}. Loan Against Property depends on lender policy, property papers and income. This is not an approval. Reply if you want a callback.",
    },
    {
        "kind": "product",
        "product": "used_car",
        "title": "Used car product information",
        "body": "Namaste {{name}}. Used car loan eligibility depends on lender policy, vehicle papers and income. This is not an approval. Reply if you want a callback.",
    },
    {
        "kind": "document",
        "product": "",
        "title": "Document reminder",
        "body": "Namaste {{name}}. Please share the pending papers listed by your executive. Do not send OTPs or passwords.",
    },
    {
        "kind": "application",
        "product": "",
        "title": "Application update",
        "body": "Namaste {{name}}. Your file is under internal review. A lender decision is not promised in this message.",
    },
    {
        "kind": "partner",
        "product": "",
        "title": "Partner onboarding",
        "body": "Namaste {{name}}. Partner onboarding stays on the Partner Applications desk. Login is created only after review.",
    },
)


def require_writable(db: Session) -> None:
    if read_settings(db).paused:
        raise PermissionError("Emergency pause is on. WhatsApp workflow changes are stopped.")


def ensure_templates(db: Session) -> list[RudraWaTemplate]:
    rows = db.query(RudraWaTemplate).all()
    if rows:
        return rows
    for item in DEFAULT_TEMPLATES:
        db.add(RudraWaTemplate(kind=item["kind"], product=item["product"], title=item["title"], body=item["body"], status="approved"))
    db.commit()
    return db.query(RudraWaTemplate).all()


def template_out(row: RudraWaTemplate) -> dict[str, Any]:
    return {"id": str(row.id), "kind": row.kind, "product": row.product, "title": row.title, "body": row.body, "status": row.status}


def message_out(row: RudraWaMessage) -> dict[str, Any]:
    return {
        "id": str(row.id),
        "lead_id": str(row.lead_id) if row.lead_id else None,
        "template_id": str(row.template_id) if row.template_id else None,
        "kind": row.kind,
        "body": row.body,
        "status": row.status,
        "consent": row.consent,
        "copied": row.copied,
        "sent": False,
        "provider_called": False,
    }


def desk(db: Session) -> dict[str, Any]:
    templates = ensure_templates(db)
    messages = db.query(RudraWaMessage).order_by(RudraWaMessage.created_at.desc()).limit(60).all()
    return {
        "templates": [template_out(row) for row in templates],
        "drafts": [message_out(row) for row in messages if row.status in {"draft", "pending"}],
        "queue": [message_out(row) for row in messages if row.status == "queued"],
        "history": [message_out(row) for row in messages],
        "adapter": whatsapp_adapter_status(),
        "sent": False,
        "note": "Approved messages can be copied for permitted manual communication. Official WhatsApp Business API stays disabled. No bulk or unofficial send is available.",
    }


def save_template(db: Session, actor: User, body: dict[str, Any]) -> dict[str, Any]:
    require_writable(db)
    kind = str(body.get("kind") or "product")
    if kind not in TEMPLATE_KINDS:
        raise ValueError("Unknown template kind")
    title = str(body.get("title") or "").strip()
    text = str(body.get("body") or "").strip()
    if len(title) < 3 or len(text) < 8:
        raise ValueError("Title and body are required")
    row = RudraWaTemplate(kind=kind, product=str(body.get("product") or "")[:40], title=title[:160], body=text, status="draft", created_by=actor.id)
    db.add(row)
    audit(db, actor, "rudra_wa_template", "rudra_wa_template", None, {"status": "draft", "sent": False})
    db.commit()
    db.refresh(row)
    return template_out(row)


def review_template(db: Session, actor: User, template_id: uuid.UUID, decision: str) -> dict[str, Any]:
    require_writable(db)
    if decision not in {"approved", "rejected"}:
        raise ValueError("Decision must be approved or rejected")
    row = db.get(RudraWaTemplate, template_id)
    if not row:
        raise KeyError("Template not found")
    row.status = decision
    row.reviewed_by = actor.id
    audit(db, actor, "rudra_wa_template_review", "rudra_wa_template", str(row.id), {"decision": decision, "sent": False})
    db.commit()
    db.refresh(row)
    return template_out(row)


def draft_message(db: Session, actor: User, body: dict[str, Any]) -> dict[str, Any]:
    require_writable(db)
    lead = None
    consent = False
    if body.get("lead_id"):
        lead = db.get(Lead, uuid.UUID(str(body["lead_id"])))
        if not lead:
            raise KeyError("Lead not found")
        ops = ops_for(db, lead)
        if ops.opt_out:
            raise PermissionError("This lead has opted out")
        if not ops.consent:
            raise PermissionError("Consent is required before a WhatsApp draft")
        consent = True
    template = None
    text = str(body.get("body") or "").strip()
    kind = str(body.get("kind") or "manual")
    if body.get("template_id"):
        template = db.get(RudraWaTemplate, uuid.UUID(str(body["template_id"])))
        if not template:
            raise KeyError("Template not found")
        if template.status != "approved":
            raise PermissionError("Only an approved template can be drafted")
        text = template.body.replace("{{name}}", lead.applicant_name if lead else "Customer")
        kind = template.kind
    if len(text) < 8:
        raise ValueError("Message body is required")
    row = RudraWaMessage(
        lead_id=lead.id if lead else None,
        template_id=template.id if template else None,
        kind=kind,
        body=text,
        status="pending",
        consent=consent,
        copied=False,
        sent=False,
        provider_called=False,
        created_by=actor.id,
    )
    db.add(row)
    audit(db, actor, "rudra_wa_draft", "rudra_wa_message", None, {"sent": False})
    db.commit()
    db.refresh(row)
    return message_out(row)


def review_message(db: Session, actor: User, message_id: uuid.UUID, decision: str) -> dict[str, Any]:
    require_writable(db)
    if decision not in {"approved", "rejected"}:
        raise ValueError("Decision must be approved or rejected")
    row = db.get(RudraWaMessage, message_id)
    if not row:
        raise KeyError("Message not found")
    row.status = "queued" if decision == "approved" else "rejected"
    row.reviewed_by = actor.id
    row.sent = False
    row.provider_called = False
    audit(db, actor, "rudra_wa_review", "rudra_wa_message", str(row.id), {"decision": decision, "sent": False})
    db.commit()
    db.refresh(row)
    return message_out(row)


def copy_message(db: Session, actor: User, message_id: uuid.UUID) -> dict[str, Any]:
    require_writable(db)
    row = db.get(RudraWaMessage, message_id)
    if not row:
        raise KeyError("Message not found")
    if row.status not in {"queued", "approved"}:
        raise PermissionError("Only an approved message can be copied")
    if row.lead_id:
        lead = db.get(Lead, row.lead_id)
        if lead:
            ops = ops_for(db, lead)
            if ops.opt_out:
                raise PermissionError("This lead has opted out")
            if not ops.consent:
                raise PermissionError("Consent is required before copy")
    row.copied = True
    row.sent = False
    audit(db, actor, "rudra_wa_copy", "rudra_wa_message", str(row.id), {"copied": True, "sent": False})
    db.commit()
    db.refresh(row)
    return {**message_out(row), "copy_text": row.body, "manual_only": True}


def send_blocked() -> dict[str, Any]:
    raise PermissionError("WhatsApp sending is disabled. Copy an approved message for permitted manual use.")
