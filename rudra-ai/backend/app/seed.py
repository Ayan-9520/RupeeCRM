from sqlalchemy.orm import Session

from app.auth import hash_password
from app.config import settings
from app.models import Setting, User


def seed(db: Session) -> None:
    if not db.query(User).filter(User.email == settings.admin_email).first():
        db.add(
            User(
                email=settings.admin_email,
                full_name="RUDRA Admin",
                password_hash=hash_password(settings.admin_password),
                role="admin",
            )
        )
    if not db.get(Setting, 1):
        db.add(Setting(id=1, mode="supervised", paused=False))
    db.commit()
