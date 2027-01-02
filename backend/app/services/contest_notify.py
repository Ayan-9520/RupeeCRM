"""Contest notification queue. External channels stay disabled until providers are authorized."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from uuid import uuid4

from sqlalchemy.orm import Session

from app.models import (
    ContestChannelSetting,
    ContestDeliveryLog,
    ContestEvent,
    ContestEventRule,
    ContestNotifyPref,
    PartnerContest,
    User,
    UserNotification,
)
from app.services.contest_providers import adapter_for

CHANNELS = ("in_app", "email", "sms", "whatsapp", "push")
LIVE_STATUSES = {"published", "active"}
PARTNER_ROLES = {"dsa", "affiliate"}
ADMIN_ROLES = {"admin", "ceo", "super_admin"}
BROADCAST_EVENTS = {"contest_published", "contest_started", "contest_closing", "travel_update"}
EVENT_KEYS = (
    "contest_published",
    "contest_started",
    "milestone_25",
    "milestone_50",
    "milestone_75",
    "milestone_90",
    "achievement",
    "qualification",
    "reward_upgrade",
    "badge_unlock",
    "pending_pdd",
    "pdd_cleared",
    "contest_closing",
    "status_change",
    "winner_approval",
    "winner_announcement",
    "travel_update",
)
TEMPLATES = {
    "en": {
        "contest_published": {"title": "New contest published", "body": "{contest} is now open for partner tracking."},
        "contest_started": {"title": "Contest started", "body": "{contest} has started. Track eligible disbursal in the contest desk."},
        "milestone_25": {"title": "25% contest milestone", "body": "{name} reached 25% of the next reward target in {contest}."},
        "milestone_50": {"title": "50% contest milestone", "body": "{name} reached 50% of the next reward target in {contest}."},
        "milestone_75": {"title": "75% contest milestone", "body": "{name} reached 75% of the next reward target in {contest}."},
        "milestone_90": {"title": "90% contest milestone", "body": "{name} reached 90% of the next reward target in {contest}."},
        "achievement": {"title": "Contest achievement updated", "body": "{name} moved to {amount} disbursed business in {contest}."},
        "qualification": {"title": "Contest qualification reached", "body": "{name} qualified for {reward} in {contest}. Final winner approval is still required."},
        "badge_unlock": {"title": "Contest badge unlocked", "body": "{name} unlocked the {badge} badge in {contest}."},
        "reward_upgrade": {"title": "Higher reward unlocked", "body": "{name} upgraded to {reward} ({destination}) in {contest}."},
        "pending_pdd": {"title": "PDD clearance pending", "body": "{name} has {files} disbursed file(s) waiting for PDD clearance in {contest}. Deadline {deadline}."},
        "pdd_cleared": {"title": "PDD clearance completed", "body": "{name} cleared pending PDD files in {contest}."},
        "contest_closing": {"title": "Contest closing reminder", "body": "{contest} closes on {deadline}. Review remaining eligible business."},
        "status_change": {"title": "Qualification status changed", "body": "{name} contest status is now {status} in {contest}."},
        "winner_approval": {"title": "Final winner approval", "body": "{name} was {status} as a winner for {contest}."},
        "winner_announcement": {"title": "Contest winner decision", "body": "{name} was {status} as a winner for {contest}."},
        "travel_update": {"title": "Approved travel update", "body": "{contest} travel window is {deadline}."},
    },
    "hi": {
        "contest_published": {"title": "नया कॉन्टेस्ट प्रकाशित", "body": "{contest} अब पार्टनर ट्रैकिंग के लिए खुला है।"},
        "contest_started": {"title": "कॉन्टेस्ट शुरू", "body": "{contest} शुरू हो गया है। पात्र डिस्बर्सल कॉन्टेस्ट डेस्क पर देखें।"},
        "milestone_25": {"title": "25% कॉन्टेस्ट माइलस्टोन", "body": "{name} ने {contest} में अगले रिवॉर्ड लक्ष्य का 25% पूरा किया।"},
        "milestone_50": {"title": "50% कॉन्टेस्ट माइलस्टोन", "body": "{name} ने {contest} में अगले रिवॉर्ड लक्ष्य का 50% पूरा किया।"},
        "milestone_75": {"title": "75% कॉन्टेस्ट माइलस्टोन", "body": "{name} ने {contest} में अगले रिवॉर्ड लक्ष्य का 75% पूरा किया।"},
        "milestone_90": {"title": "90% कॉन्टेस्ट माइलस्टोन", "body": "{name} ने {contest} में अगले रिवॉर्ड लक्ष्य का 90% पूरा किया।"},
        "achievement": {"title": "कॉन्टेस्ट उपलब्धि अपडेट", "body": "{name} का {contest} में डिस्बर्स्ड बिज़नेस {amount} हो गया।"},
        "qualification": {"title": "कॉन्टेस्ट योग्यता पूरी", "body": "{name} {contest} में {reward} के लिए योग्य हुए। अंतिम विजेता स्वीकृति अभी बाकी है।"},
        "badge_unlock": {"title": "कॉन्टेस्ट बैज अनलॉक", "body": "{name} ने {contest} में {badge} बैज अनलॉक किया।"},
        "reward_upgrade": {"title": "उच्च रिवॉर्ड अनलॉक", "body": "{name} {contest} में {reward} ({destination}) पर पहुँचे।"},
        "pending_pdd": {"title": "PDD क्लियरेंस लंबित", "body": "{name} के {contest} में {files} डिस्बर्स्ड फ़ाइल PDD की प्रतीक्षा में हैं। अंतिम तिथि {deadline}।"},
        "pdd_cleared": {"title": "PDD क्लियरेंस पूरा", "body": "{name} ने {contest} में लंबित PDD फ़ाइलें क्लियर कीं।"},
        "contest_closing": {"title": "कॉन्टेस्ट समापन अनुस्मारक", "body": "{contest} {deadline} को बंद होगा। शेष पात्र बिज़नेस जाँचें।"},
        "status_change": {"title": "योग्यता स्थिति बदली", "body": "{name} की {contest} स्थिति अब {status} है।"},
        "winner_approval": {"title": "अंतिम विजेता स्वीकृति", "body": "{name} को {contest} के विजेता के रूप में {status} किया गया।"},
        "winner_announcement": {"title": "कॉन्टेस्ट विजेता निर्णय", "body": "{name} को {contest} के विजेता के रूप में {status} किया गया।"},
        "travel_update": {"title": "स्वीकृत यात्रा अपडेट", "body": "{contest} की यात्रा अवधि {deadline} है।"},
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


def ensure_rules(db: Session) -> None:
    existing = {row.event_key for row in db.query(ContestEventRule).all()}
    for key in EVENT_KEYS:
        if key in existing:
            continue
        db.add(ContestEventRule(event_key=key, enabled=True, notify_partner=True, notify_rm=True, notify_admin=True, cooldown_hours=12))
    db.flush()


def channel_map(db: Session) -> dict[str, ContestChannelSetting]:
    ensure_channels(db)
    ensure_rules(db)
    return {row.channel: row for row in db.query(ContestChannelSetting).all()}


def rule_map(db: Session) -> dict[str, ContestEventRule]:
    ensure_rules(db)
    return {row.event_key: row for row in db.query(ContestEventRule).all()}


def pref_for(db: Session, user: User) -> ContestNotifyPref:
    row = db.query(ContestNotifyPref).filter(ContestNotifyPref.user_id == user.id).first()
    if row:
        return row
    row = ContestNotifyPref(user_id=user.id)
    db.add(row)
    db.flush()
    return row


def pref_payload(row: ContestNotifyPref) -> dict:
    return {
        "language": row.language or "en",
        "in_app": bool(row.in_app),
        "opted_out": bool(row.opted_out),
        "email_consent": bool(row.email_consent),
        "sms_consent": bool(row.sms_consent),
        "whatsapp_consent": bool(row.whatsapp_consent),
        "push_consent": bool(row.push_consent),
        "max_per_day": int(row.max_per_day or 20),
    }


def render(event_key: str, values: dict, language: str = "en") -> tuple[str, str]:
    pack = TEMPLATES.get(language) or TEMPLATES["en"]
    template = pack.get(event_key) or TEMPLATES["en"].get(event_key) or {"title": "Contest update", "body": "{contest}"}
    filled = {key: values.get(key, "") for key in ("name", "amount", "contest", "reward", "badge", "destination", "files", "deadline", "status")}
    return template["title"], template["body"].format(**filled)


def notice_link(user: User) -> str:
    if user.role in ADMIN_ROLES:
        return "/dashboard/admin/contests"
    if user.role in PARTNER_ROLES:
        return "/dashboard/contests"
    return "/dashboard/contest-monitor"


def recipients_for(db: Session, partner: User | None, event_key: str, contest: PartnerContest | None = None) -> list[User]:
    rule = rule_map(db).get(event_key)
    users: list[User] = []
    broadcast = event_key in BROADCAST_EVENTS
    partners: list[User] = []
    if broadcast:
        partners = db.query(User).filter(User.role.in_(tuple(PARTNER_ROLES)), User.is_active.is_(True)).all()
    elif partner:
        partners = [partner]
    if not rule or rule.notify_partner:
        users.extend(partners)
    if (not rule or rule.notify_rm) and partners:
        rm_ids = {row.rm1_user_id for row in partners if row.rm1_user_id} | {row.rm2_user_id for row in partners if row.rm2_user_id}
        if rm_ids:
            users.extend(db.query(User).filter(User.id.in_(list(rm_ids)), User.is_active.is_(True)).all())
    if not rule or rule.notify_admin:
        users.extend(db.query(User).filter(User.role.in_(tuple(ADMIN_ROLES)), User.is_active.is_(True)).all())
    seen = set()
    unique = []
    for user in users:
        if user.id in seen:
            continue
        seen.add(user.id)
        unique.append(user)
    return unique


def _today_count(db: Session, user_id) -> int:
    start = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
    return (
        db.query(UserNotification)
        .filter(UserNotification.user_id == user_id, UserNotification.type == "contest", UserNotification.created_at >= start)
        .count()
    )


def _duplicate(db: Session, contest_id, partner_id, event_key: str, fingerprint: str, cooldown_hours: int) -> bool:
    since = datetime.now(timezone.utc) - timedelta(hours=max(1, cooldown_hours))
    rows = (
        db.query(ContestEvent)
        .filter(ContestEvent.contest_id == contest_id, ContestEvent.event_key == event_key, ContestEvent.created_at >= since)
        .all()
    )
    for row in rows:
        payload = row.payload or {}
        if str(payload.get("fingerprint") or "") == fingerprint and str(row.user_id or "") == str(partner_id or ""):
            return True
    return False


def emit_event(
    db: Session,
    *,
    contest_id,
    partner: User | None,
    event_key: str,
    values: dict,
    payload: dict | None = None,
    scheduled_for: datetime | None = None,
) -> ContestEvent | None:
    contest = db.query(PartnerContest).filter(PartnerContest.id == contest_id).first()
    if contest and contest.status not in LIVE_STATUSES and event_key not in {"winner_announcement", "winner_approval", "travel_update"}:
        return None
    rules = rule_map(db)
    rule = rules.get(event_key)
    if rule and not rule.enabled:
        return None
    fingerprint = str((payload or {}).get("fingerprint") or f"{contest_id}:{event_key}:{getattr(partner, 'id', '')}:{values.get('status') or values.get('badge') or values.get('reward') or values.get('deadline') or ''}")
    if _duplicate(db, contest_id, partner.id if partner else None, event_key, fingerprint, int(rule.cooldown_hours if rule else 12)):
        return None
    title, body = render(event_key, values, "en")
    event = ContestEvent(
        id=uuid4(),
        contest_id=contest_id,
        user_id=partner.id if partner else None,
        event_key=event_key,
        title=title,
        body=body,
        payload={**(payload or {}), "fingerprint": fingerprint, "values": values},
    )
    db.add(event)
    db.flush()
    channels = channel_map(db)
    due = scheduled_for is None or scheduled_for <= datetime.now(timezone.utc)
    for user in recipients_for(db, partner, event_key, contest):
        pref = pref_for(db, user)
        local_title, local_body = render(event_key, values, pref.language or "en")
        for channel in CHANNELS:
            setting = channels.get(channel)
            log = ContestDeliveryLog(
                id=uuid4(),
                event_id=event.id,
                user_id=user.id,
                channel=channel,
                status="queued",
                attempts=0,
                language=pref.language or "en",
                scheduled_for=scheduled_for,
            )
            adapter = adapter_for(channel)
            if pref.opted_out or (channel == "in_app" and not pref.in_app):
                log.status = "opted_out"
                log.last_error = "Recipient opted out of contest notices."
                log.attempts = 1
            elif not due:
                log.status = "scheduled"
            elif channel == "in_app" and setting and setting.enabled:
                if _today_count(db, user.id) >= int(pref.max_per_day or 20):
                    log.status = "limited"
                    log.last_error = "Daily contest notification limit reached."
                    log.attempts = 1
                else:
                    db.add(
                        UserNotification(
                            user_id=user.id,
                            type="contest",
                            title=local_title[:200],
                            body=local_body[:500],
                            link=notice_link(user),
                        )
                    )
                    result = adapter.send(recipient=str(user.id), title=local_title, body=local_body)
                    log.status = result.status
                    log.attempts = 1
                    log.provider_ref = result.provider_ref
            else:
                result = adapter.send(recipient=user.email or str(user.id), title=local_title, body=local_body)
                log.status = "disabled"
                log.last_error = result.error
                log.attempts = 1
            db.add(log)
    db.flush()
    return event


def emit_contest_lifecycle(db: Session, contest: PartnerContest, previous_status: str) -> None:
    if contest.status not in LIVE_STATUSES:
        return
    values = {"contest": contest.title, "deadline": contest.end_on or contest.pdd_deadline, "name": "Partner", "status": contest.status}
    if previous_status not in LIVE_STATUSES:
        emit_event(db, contest_id=contest.id, partner=None, event_key="contest_published", values=values, payload={"fingerprint": f"{contest.id}:published"})
    today = datetime.now(timezone.utc).date().isoformat()
    if contest.start_on and contest.start_on <= today:
        emit_event(db, contest_id=contest.id, partner=None, event_key="contest_started", values=values, payload={"fingerprint": f"{contest.id}:started"})
    elif contest.start_on:
        start_at = datetime.fromisoformat(contest.start_on).replace(tzinfo=timezone.utc)
        emit_event(
            db,
            contest_id=contest.id,
            partner=None,
            event_key="contest_started",
            values=values,
            payload={"fingerprint": f"{contest.id}:started"},
            scheduled_for=start_at,
        )
    if contest.end_on:
        end_at = datetime.fromisoformat(contest.end_on).replace(tzinfo=timezone.utc) - timedelta(days=3)
        emit_event(
            db,
            contest_id=contest.id,
            partner=None,
            event_key="contest_closing",
            values=values,
            payload={"fingerprint": f"{contest.id}:closing"},
            scheduled_for=end_at if end_at > datetime.now(timezone.utc) else None,
        )


def process_due(db: Session) -> int:
    now = datetime.now(timezone.utc)
    rows = (
        db.query(ContestDeliveryLog)
        .filter(ContestDeliveryLog.status == "scheduled", ContestDeliveryLog.scheduled_for.isnot(None), ContestDeliveryLog.scheduled_for <= now)
        .all()
    )
    delivered = 0
    events = {row.id: row for row in db.query(ContestEvent).filter(ContestEvent.id.in_([item.event_id for item in rows] or [uuid4()])).all()}
    users = {row.id: row for row in db.query(User).filter(User.id.in_([item.user_id for item in rows] or [uuid4()])).all()}
    channels = channel_map(db)
    for log in rows:
        event = events.get(log.event_id)
        user = users.get(log.user_id)
        if not event or not user:
            log.status = "failed"
            log.last_error = "Scheduled contest notice is missing its event or recipient."
            continue
        contest = db.query(PartnerContest).filter(PartnerContest.id == event.contest_id).first()
        if not contest or contest.status not in LIVE_STATUSES:
            log.status = "cancelled"
            log.last_error = "Contest is no longer published."
            continue
        pref = pref_for(db, user)
        values = (event.payload or {}).get("values") or {"contest": contest.title}
        title, body = render(event.event_key, values, pref.language or "en")
        if pref.opted_out or (log.channel == "in_app" and not pref.in_app):
            log.status = "opted_out"
            log.last_error = "Recipient opted out of contest notices."
            continue
        if log.channel == "in_app" and channels.get("in_app") and channels["in_app"].enabled:
            db.add(UserNotification(user_id=user.id, type="contest", title=title[:200], body=body[:500], link=notice_link(user)))
            log.status = "delivered"
            log.attempts = int(log.attempts or 0) + 1
            log.provider_ref = "in_app"
            delivered += 1
        else:
            result = adapter_for(log.channel).send(recipient=user.email or str(user.id), title=title, body=body)
            log.status = "disabled"
            log.last_error = result.error
            log.attempts = int(log.attempts or 0) + 1
    db.flush()
    return delivered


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


def mock_external_test(db: Session) -> list[dict]:
    results = []
    for channel in ("email", "sms", "whatsapp", "push"):
        result = adapter_for(channel).send(recipient="mock", title="Contest mock", body="External delivery stays disabled.")
        results.append({"channel": channel, "status": "disabled", "live": False, "error": result.error})
    return results
