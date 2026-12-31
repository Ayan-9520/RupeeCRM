"""Admin loan knowledge. Drafts stay unpublished until an admin approves them."""

from __future__ import annotations

import uuid
from datetime import date
from typing import Any

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.models import RudraKnowledge, RudraKnowledgeVersion, User
from app.services.rudra_orchestrator import audit, read_settings

CATEGORIES = (
    "features",
    "advantages",
    "risks",
    "eligibility",
    "rates",
    "charges",
    "emi",
    "documents",
    "lender_policy",
    "process",
    "faq",
    "objections",
    "comparison",
    "scripts",
)

SEED = (
    ("lap", "features", "LAP product outline", "Loan Against Property is a secured loan against eligible property. Exact lender features must be published from a sourced policy."),
    ("lap", "documents", "LAP document checklist", "Typical papers include identity, income, bank statements and property documents. The final lender list can differ."),
    ("lap", "faq", "LAP FAQ", "RUDRA can explain the process. It cannot guarantee approval or invent a lender rate."),
    ("used_car", "features", "Used Car Loan outline", "A used car loan funds an eligible pre-owned vehicle. Vehicle age and lender policy must come from an approved source."),
    ("used_car", "documents", "Used Car Loan documents", "Typical papers include identity, income, bank statements and vehicle papers. The final lender list can differ."),
    ("used_car", "faq", "Used Car Loan FAQ", "RUDRA can explain the process. It cannot guarantee approval or invent a lender rate."),
)


def require_writable(db: Session) -> None:
    if read_settings(db).paused:
        raise PermissionError("Emergency pause is on. Knowledge changes are stopped.")


def article_out(row: RudraKnowledge) -> dict[str, Any]:
    expired = bool(row.effective_to and row.effective_to < date.today() and row.status == "published")
    return {
        "id": str(row.id),
        "product": row.product,
        "category": row.category,
        "title": row.title,
        "body": row.body,
        "tags": row.tags or [],
        "source_ref": row.source_ref,
        "status": row.status,
        "version": row.version,
        "effective_from": row.effective_from.isoformat() if row.effective_from else None,
        "effective_to": row.effective_to.isoformat() if row.effective_to else None,
        "expired": expired,
    }


def seed_drafts(db: Session) -> None:
    if db.query(RudraKnowledge).count():
        return
    for product, category, title, body in SEED:
        db.add(
            RudraKnowledge(
                product=product,
                category=category,
                title=title,
                body=body,
                tags=[product, category],
                source_ref="Internal outline. Not a lender policy.",
                status="draft",
            )
        )
    db.commit()


def list_articles(db: Session, product: str | None = None, status: str | None = None) -> dict[str, Any]:
    seed_drafts(db)
    query = db.query(RudraKnowledge).order_by(RudraKnowledge.updated_at.desc())
    if product:
        query = query.filter(RudraKnowledge.product == product)
    if status:
        query = query.filter(RudraKnowledge.status == status)
    rows = query.all()
    alerts = [article_out(row) for row in rows if article_out(row)["expired"]]
    return {"articles": [article_out(row) for row in rows], "expired_alerts": alerts, "search": "postgresql_full_text"}


def save_article(db: Session, actor: User, body: dict[str, Any], article_id: uuid.UUID | None = None) -> dict[str, Any]:
    require_writable(db)
    product = str(body.get("product") or "lap")
    if product not in {"lap", "used_car"}:
        raise ValueError("Product must be LAP or Used Car Loan")
    category = str(body.get("category") or "faq")
    title = str(body.get("title") or "").strip()
    text_body = str(body.get("body") or "").strip()
    if len(title) < 3 or len(text_body) < 8:
        raise ValueError("Title and body are required")
    if article_id:
        row = db.query(RudraKnowledge).filter(RudraKnowledge.id == article_id).first()
        if not row:
            raise KeyError("Article not found")
        db.add(RudraKnowledgeVersion(article_id=row.id, version=row.version, title=row.title, body=row.body, status=row.status))
        row.version += 1
        row.status = "draft"
        row.approved_by = None
    else:
        row = RudraKnowledge(created_by=actor.id)
        db.add(row)
    row.product = product
    row.category = category
    row.title = title[:200]
    row.body = text_body
    row.tags = body.get("tags") or [product, category]
    row.source_ref = str(body.get("source_ref") or "")[:240]
    if body.get("effective_from"):
        row.effective_from = date.fromisoformat(str(body["effective_from"])[:10])
    if body.get("effective_to"):
        row.effective_to = date.fromisoformat(str(body["effective_to"])[:10])
    db.flush()
    audit(db, actor, "knowledge_saved", "rudra_knowledge", str(row.id), {"status": row.status, "version": row.version})
    db.commit()
    db.refresh(row)
    return article_out(row)


def publish_article(db: Session, actor: User, article_id: uuid.UUID) -> dict[str, Any]:
    require_writable(db)
    row = db.query(RudraKnowledge).filter(RudraKnowledge.id == article_id).first()
    if not row:
        raise KeyError("Article not found")
    if not row.source_ref.strip():
        raise ValueError("A source reference is required before publishing")
    row.status = "published"
    row.approved_by = actor.id
    audit(db, actor, "knowledge_published", "rudra_knowledge", str(row.id), {"version": row.version})
    db.commit()
    db.refresh(row)
    return article_out(row)


def search_published(db: Session, query: str, product: str | None = None) -> list[dict[str, Any]]:
    seed_drafts(db)
    q = (query or "").strip()
    sql = """
        SELECT id FROM rudra_knowledge
        WHERE status = 'published'
          AND (effective_to IS NULL OR effective_to >= CURRENT_DATE)
          AND (:product = '' OR product = :product)
          AND (:q = '' OR to_tsvector('simple', coalesce(title, '') || ' ' || coalesce(body, '')) @@ plainto_tsquery('simple', :q)
               OR title ILIKE :like OR body ILIKE :like)
        ORDER BY updated_at DESC
        LIMIT 8
    """
    rows = db.execute(text(sql), {"q": q, "like": f"%{q}%", "product": product or ""}).fetchall()
    ids = [row[0] for row in rows]
    articles = db.query(RudraKnowledge).filter(RudraKnowledge.id.in_(ids)).all() if ids else []
    return [article_out(row) for row in articles]


def versions(db: Session, article_id: uuid.UUID) -> list[dict[str, Any]]:
    rows = db.query(RudraKnowledgeVersion).filter(RudraKnowledgeVersion.article_id == article_id).order_by(RudraKnowledgeVersion.version.desc()).all()
    return [{"version": row.version, "title": row.title, "status": row.status, "created_at": row.created_at.isoformat() if row.created_at else None} for row in rows]
