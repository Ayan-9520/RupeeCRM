"""Read-only partner money figures reused by the mobile dashboard."""

from sqlalchemy.orm import Session

from app.api.payouts import _earned, _locked, _paid
from app.models import PayoutRequest, User


def partner_money(db: Session, user: User) -> dict:
    earned = _earned(db, user.id)
    paid = _paid(db, user.id)
    pending_rows = (
        db.query(PayoutRequest)
        .filter(PayoutRequest.user_id == user.id, PayoutRequest.status == "pending")
        .all()
    )
    pending = float(sum(float(row.amount or 0) for row in pending_rows))
    available = max(0.0, round(earned - _locked(db, user.id), 2))
    return {"earned": earned, "paid": paid, "pending": pending, "available": available}
