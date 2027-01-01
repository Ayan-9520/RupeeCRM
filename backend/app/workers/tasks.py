"""Celery tasks for the internal RUDRA queue and schedules."""

from __future__ import annotations

import uuid
from datetime import timedelta

import time

from app.db.session import SessionLocal
from app.models import RudraSchedule, RudraTask, User
from app.services import rudra_channels  # noqa: F401
from app.services.rudra_orchestrator import create_command, execute_task, read_settings, utcnow
from app.services.contest_engine import recompute_all
from app.services.rudra_queue import dispatch_task, enqueue_or_run, enqueue_task
from app.workers.celery_app import celery

ADMIN_ROLES = ("admin", "ceo", "super_admin")


@celery.task(name="rudra.run_task")
def run_rudra_task(task_id: str, actor_id: str) -> str:
    db = SessionLocal()
    try:
        task = None
        actor = None
        for _ in range(15):
            task = db.query(RudraTask).filter(RudraTask.id == uuid.UUID(task_id)).first()
            actor = db.query(User).filter(User.id == uuid.UUID(actor_id)).first()
            if task and actor:
                break
            db.rollback()
            time.sleep(0.2)
        if not task or not actor:
            return "missing"
        db.refresh(task)
        execute_task(db, task, actor)
        db.commit()
        children = (
            db.query(RudraTask)
            .filter(RudraTask.parent_task_id == task.id, RudraTask.status == "queued")
            .all()
        )
        child_ids = []
        for child in children:
            dispatch_task(db, child, actor)
            child_ids.append(child.id)
        db.commit()
        for child_id in child_ids:
            if not enqueue_task(child_id, actor.id):
                child = db.query(RudraTask).filter(RudraTask.id == child_id).first()
                if child:
                    execute_task(db, child, actor)
        db.commit()
        return task.status
    finally:
        db.close()


@celery.task(name="rudra.tick_schedules")
def tick_schedules() -> int:
    db = SessionLocal()
    ran = 0
    try:
        control = read_settings(db)
        if control.paused or control.mode == "manual":
            return 0
        actor = (
            db.query(User)
            .filter(User.role.in_(ADMIN_ROLES), User.is_active.is_(True))
            .order_by(User.created_at.asc())
            .first()
        )
        if not actor:
            return 0
        now = utcnow()
        due = (
            db.query(RudraSchedule)
            .filter(RudraSchedule.enabled.is_(True), RudraSchedule.next_run_at <= now)
            .all()
        )
        queued_ids = []
        for schedule in due:
            task = create_command(db, actor, schedule.command_text)
            if task.status == "queued":
                queued_ids.append(task.id)
            schedule.last_run_at = now
            schedule.next_run_at = now + timedelta(minutes=int(schedule.interval_minutes or 1440))
            ran += 1
        db.commit()
        for task_id in queued_ids:
            task = db.query(RudraTask).filter(RudraTask.id == task_id).first()
            if task:
                enqueue_or_run(db, task, actor)
        db.commit()
        return ran
    finally:
        db.close()


@celery.task(name="contest.recompute")
def recompute_contests() -> str:
    db = SessionLocal()
    try:
        recompute_all(db, notify=True)
        return "ok"
    finally:
        db.close()
