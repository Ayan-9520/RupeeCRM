"""Celery app for internal RUDRA tasks. External send, call and payment stay blocked."""

from celery import Celery

from app.core.config import settings

broker = settings.redis_url.strip() or "redis://redis:6379/0"

celery = Celery("rudra", broker=broker, backend=broker)
celery.conf.update(
    timezone="UTC",
    enable_utc=True,
    task_acks_late=True,
    worker_prefetch_multiplier=1,
    task_time_limit=60,
    task_soft_time_limit=45,
    task_reject_on_worker_lost=True,
    beat_schedule={
        "rudra-schedules": {
            "task": "rudra.tick_schedules",
            "schedule": 60.0,
        },
        "contest-recompute": {
            "task": "contest.recompute",
            "schedule": 300.0,
        },
    },
    imports=("app.workers.tasks",),
)
