"""Rule-based RUDRA recommendations and exceptions. No paid model is called."""

from __future__ import annotations

from sqlalchemy.orm import Session

from app.models import RudraApproval, RudraTask
from app.services.rudra_metrics import live_metrics


def recommendations(db: Session, metrics: dict | None = None) -> list[dict]:
    metrics = metrics or live_metrics(db)
    items: list[dict] = []
    pending_docs = int(metrics.get("pending_documents") or 0)
    if pending_docs:
        items.append({
            "id": "pending_docs",
            "title": "Review pending documents",
            "command": "Identify pending documents",
            "reason": f"{pending_docs} documents are pending, rejected or missing.",
        })
    unclassified = int((metrics.get("channels") or {}).get("unclassified", {}).get("cases") or 0)
    if unclassified:
        items.append({
            "id": "unclassified_cases",
            "title": "Confirm unclassified case sources",
            "command": "Prepare direct business performance report",
            "reason": f"{unclassified} cases have no verified channel. They stay unclassified.",
        })
    pending = db.query(RudraApproval).filter(RudraApproval.status == "pending").count()
    if pending:
        items.append({
            "id": "pending_approvals",
            "title": "Clear pending approvals",
            "command": "Review campaign performance",
            "reason": f"{pending} restricted actions are waiting for a backend decision.",
        })
    failed = db.query(RudraTask).filter(RudraTask.status == "failed").count()
    if failed:
        items.append({
            "id": "failed_tasks",
            "title": "Retry failed internal tasks",
            "command": "Generate monthly MIS",
            "reason": f"{failed} RUDRA tasks failed and can be retried from the queue.",
        })
    if not items:
        items.append({
            "id": "monthly_mis",
            "title": "Generate the current MIS",
            "command": "Generate monthly MIS",
            "reason": "No open exception is stored. A deterministic MIS can be generated from live CRM figures.",
        })
    return items


def exceptions(db: Session, metrics: dict | None = None) -> list[dict]:
    metrics = metrics or live_metrics(db)
    items: list[dict] = []
    unclassified_cases = int((metrics.get("channels") or {}).get("unclassified", {}).get("cases") or 0)
    if unclassified_cases:
        items.append({
            "id": "unclassified_cases",
            "severity": "medium",
            "title": "Unclassified cases",
            "count": unclassified_cases,
            "note": "These files are not treated as DSA business until a source is confirmed.",
        })
    pending_docs = int(metrics.get("pending_documents") or 0)
    if pending_docs:
        items.append({
            "id": "pending_documents",
            "severity": "medium",
            "title": "Pending documents",
            "count": pending_docs,
            "note": "Documents are pending, rejected or missing.",
        })
    failed = db.query(RudraTask).filter(RudraTask.status.in_(("failed", "paused"))).count()
    if failed:
        items.append({
            "id": "blocked_tasks",
            "severity": "high",
            "title": "Blocked RUDRA tasks",
            "count": failed,
            "note": "Failed or paused tasks stay in the internal queue.",
        })
    queued = db.query(RudraTask).filter(RudraTask.status.in_(("queued", "running"))).count()
    if queued:
        items.append({
            "id": "open_queue",
            "severity": "low",
            "title": "Open queue",
            "count": queued,
            "note": "Internal tasks are queued or running.",
        })
    return items
