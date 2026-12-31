"""Persistent RUDRA queue. Redis/Celery when available, otherwise in-process."""

from __future__ import annotations

from sqlalchemy.orm import Session

from app.core.config import settings
from app.models import RudraApproval, RudraTask, User
from app.services.rudra_orchestrator import execute_task, utcnow


def redis_available() -> bool:
    if settings.rudra_sync_tasks or not settings.redis_ready:
        return False
    try:
        import redis

        client = redis.Redis.from_url(settings.redis_url, socket_connect_timeout=1, socket_timeout=1)
        return bool(client.ping())
    except Exception:
        return False


def queue_status() -> dict:
    available = redis_available()
    return {
        "backend": "celery" if available else "in_process",
        "redis": available,
        "sync_fallback": not available,
        "external_actions_enabled": False,
    }


def enqueue_task(task_id, actor_id) -> bool:
    if not redis_available():
        return False
    try:
        from app.workers.tasks import run_rudra_task

        run_rudra_task.delay(str(task_id), str(actor_id))
        return True
    except Exception:
        return False


def enqueue_or_run(db: Session, task: RudraTask, actor: User) -> RudraTask:
    if task.status != "queued":
        return task
    if enqueue_task(task.id, actor.id):
        return task
    return execute_task(db, task, actor)


def dispatch_task(db: Session, task: RudraTask, actor: User) -> RudraTask:
    if task.requires_approval:
        approval = db.query(RudraApproval).filter(RudraApproval.id == task.approval_id).first() if task.approval_id else None
        if not approval or approval.status != "approved":
            return execute_task(db, task, actor)
    if redis_available():
        task.status = "queued"
        task.queued_at = utcnow()
        task.error = None
        db.flush()
        return task
    return execute_task(db, task, actor)
