"""Contest notification queue. External channels stay disabled until providers are authorized."""

from __future__ import annotations

from uuid import uuid4

from sqlalchemy.orm import Session

from app.models import ContestChannelSetting, ContestDeliveryLog, ContestEvent, User, UserNotification
from app.services.contest_providers import adapter_for

CHANNELS = ("in_app", "email", "sms", "whatsapp", "push")
TEMPLATES = {
    "achievement": {
        "title": "Contest achievement updated",
        "body": "{name} moved to {amount} disbursed business in {contest}.",
    },
    "qualification": {
        "title": "Contest qualification reached",
        "body": "{name} qualified for {reward} in {contest}. Final winner approval is still required.",
    },
    "badge_unlock": {
        "title": "Contest badge unlocked",
        "body": "{name} unlocked the {badge} badge in {contest}.",
    },
    "reward_upgrade": {
        "title": "Contest reward upgraded",
        "body": "{name} upgraded to {reward} ({destination}) in {contest}.",
    },
    "pending_pdd": {
        "title": "PDD clearance pending",
        "body": "{name} has {files} disbursed file(s) waiting for PDD clearance in {contest}. Deadline {deadline}.",
    },
    "winner_announcement": {
        "title": "Contest winner decision",
        "body": "{name} was {status} as a winner for {contest}.",
    },
}


def ensure_channels(db: Session) -> None:
    defaults = {
        "in_app": (True, False, "crm", "In-app CRM and Partner App notices are active."),
        "email": (False, False, "", "Email stays queued until SMTP is authorized for contest mail."),
        "sms": (False, False, "", "SMS stays disabled until an authorized provider is configured."),
        "whatsapp": (False, False, "", "WhatsApp stays disabled until an authorized provider is configured."),
        "push": (False, False, "", "Mobile push stays disabled until an authorized provider is configured."),
    }
    existing = {row.channel for row in db.query(ContestChannelSetting).all()}
    for channel, (enabled, live, provider, notes) in defaults.items():
        if channel in existing:
            continue
        db.add(ContestChannelSetting(channel=channel, enabled=enabled, live=live, provider=provider, notes=notes))
    db.flush()


def channel_map(db: Session) -> dict[str, ContestChannelSetting]:
    ensure_channels(db)
    return {row.channel: row for row in db.query(ContestChannelSetting).all()}


def render(event_key: str, values: dict) -> tuple[str, str]:
    template = TEMPLATES.get(event_key) or {"title": "Contest update", "body": "{contest}"}
    return template["title"], template["body"].format(**{key: values.get(key, "") for key in ("name", "amount", "contest", "reward", "badge", "destination", "files", "deadline", "status")})


def recipients_for(db: Session, partner: User | None) -> list[User]:
    users: list[User] = []
    if partner:
        users.append(partner)
        if partner.rm1_user_id:
            rm = db.query(User).filter(User.id == partner.rm1_user_id).first()
            if rm:
                users.append(rm)
    admins = db.query(User).filter(User.role.in_(("admin", "ceo", "super_admin")), User.is_active.is_(True)).all()
    users.extend(admins)
    seen = set()
    unique = []
    for user in users:
        if user.id in seen:
            continue
        seen.add(user.id)
        unique.append(user)
    return unique


def emit_event(
    db: Session,
    *,
    contest_id,
    partner: User | None,
    event_key: str,
    values: dict,
    payload: dict | None = None,
) -> ContestEvent:
    title, body = render(event_key, values)
    event = ContestEvent(
        id=uuid4(),
        contest_id=contest_id,
        user_id=partner.id if partner else None,
        event_key=event_key,
        title=title,
        body=body,
        payload=payload or {},
    )
    db.add(event)
    db.flush()
    channels = channel_map(db)
    for user in recipients_for(db, partner):
        for channel in CHANNELS:
            setting = channels.get(channel)
            log = ContestDeliveryLog(
                id=uuid4(),
                event_id=event.id,
                user_id=user.id,
                channel=channel,
                status="queued",
                attempts=0,
            )
            adapter = adapter_for(channel)
            if channel == "in_app" and setting and setting.enabled:
                db.add(
                    UserNotification(
                        user_id=user.id,
                        type="contest",
                        title=title[:200],
                        body=body[:500],
                        link="/dashboard/admin/contests" if user.role in {"admin", "ceo", "super_admin"} else "/partner/contest",
                    )
                )
                result = adapter.send(recipient=str(user.id), title=title, body=body)
                log.status = result.status
                log.attempts = 1
                log.provider_ref = result.provider_ref
            else:
                result = adapter.send(recipient=user.email or str(user.id), title=title, body=body)
                log.status = "disabled"
                log.last_error = result.error
                log.attempts = 1
            db.add(log)
    db.flush()
    return event


def retry_delivery(db: Session, log: ContestDeliveryLog) -> ContestDeliveryLog:
    channels = channel_map(db)
    setting = channels.get(log.channel)
    log.attempts = int(log.attempts or 0) + 1
    adapter = adapter_for(log.channel)
    if log.channel == "in_app" and setting and setting.enabled:
        result = adapter.send(recipient=str(log.user_id), title="Contest retry", body="")
        log.status = result.status
        log.last_error = ""
        log.provider_ref = result.provider_ref
        return log
    result = adapter.send(recipient=str(log.user_id), title="Contest retry", body="")
    log.status = "disabled"
    log.last_error = result.error or "Retry recorded. External communication remains disabled until provider authorization."
    return log
