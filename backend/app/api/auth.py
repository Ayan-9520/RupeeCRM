import hashlib
import secrets
from datetime import datetime, timedelta, timezone
from uuid import UUID, uuid4

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request, status
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.rate_limit import check_rate_limit
from app.core.security import (
    create_access_token,
    decode_token,
    hash_password,
    hash_refresh_token,
    password_fingerprint,
    verify_password,
)
from app.services.audit import write_audit
from app.services.mailer import notify_password_issued, send_email
from app.services.partners import generate_temp_password, remember_issued_password
from app.db.session import get_db
from app.models import AuthSession, OtpChallenge, User
from app.services.leads import normalize_phone
from app.schemas import LoginIn, LogoutIn, RefreshIn, TokenOut, UserOut, UserUpdateIn
from app.api.deps import get_current_user

router = APIRouter(prefix="/api/auth", tags=["auth"])


def _issue_session(db: Session, user: User, client: str, device_label: str) -> tuple[str, str, int]:
    mobile = client == "mobile"
    minutes = settings.mobile_access_token_expire_minutes if mobile else settings.access_token_expire_minutes
    refresh = secrets.token_urlsafe(48)
    session = AuthSession(
        id=uuid4(),
        user_id=user.id,
        refresh_token_hash=hash_refresh_token(refresh),
        device_label=(device_label or "")[:120],
        client=client[:40],
        expires_at=datetime.now(timezone.utc) + timedelta(days=settings.refresh_token_expire_days),
        last_used_at=datetime.now(timezone.utc),
    )
    db.add(session)
    db.flush()
    extra = {"role": user.role, "email": user.email}
    if mobile:
        extra["sid"] = str(session.id)
    token = create_access_token(str(user.id), extra, expire_minutes=minutes)
    db.commit()
    return token, refresh, minutes * 60


@router.post("/login", response_model=TokenOut)
def login(body: LoginIn, request: Request, db: Session = Depends(get_db)) -> TokenOut:
    check_rate_limit(request, limit=10, window_sec=300, scope="login")
    user = db.query(User).filter(User.email == body.email.lower()).first()
    if not user or not verify_password(body.password, user.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password")
    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Account disabled")
    from app.services.joining_credit import grant_joining_credit

    grant_joining_credit(db, user)
    allowed = {
        "admin",
        "ceo",
        "super_admin",
        "dsa",
        "caller",
        "coordinator",
        "affiliate",
        "lender",
        "customer",
    }
    if user.role not in allowed:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Login not allowed for this role yet")
    client = (body.client or "web").strip().lower() or "web"
    token, refresh, expires_in = _issue_session(db, user, client, body.device_label or "")
    write_audit(
        db,
        action="login",
        actor_user_id=user.id,
        entity_type="user",
        entity_id=str(user.id),
        detail={"client": client},
        commit=True,
    )
    return TokenOut(
        access_token=token,
        role=user.role,
        full_name=user.full_name,
        email=user.email,
        refresh_token=refresh,
        expires_in=expires_in,
    )


@router.post("/refresh", response_model=TokenOut)
def refresh_session(body: RefreshIn, request: Request, db: Session = Depends(get_db)) -> TokenOut:
    check_rate_limit(request, limit=30, window_sec=300, scope="refresh")
    digest = hash_refresh_token(body.refresh_token)
    session = db.query(AuthSession).filter(AuthSession.refresh_token_hash == digest).first()
    now = datetime.now(timezone.utc)
    expires = session.expires_at if session else None
    if expires is not None and expires.tzinfo is None:
        expires = expires.replace(tzinfo=timezone.utc)
    if not session or session.revoked_at is not None or (expires is not None and expires <= now):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Session expired")
    user = db.query(User).filter(User.id == session.user_id).first()
    if not user or not user.is_active:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User inactive")
    new_refresh = secrets.token_urlsafe(48)
    session.refresh_token_hash = hash_refresh_token(new_refresh)
    session.last_used_at = now
    mobile = session.client == "mobile"
    minutes = settings.mobile_access_token_expire_minutes if mobile else settings.access_token_expire_minutes
    extra = {"role": user.role, "email": user.email}
    if mobile:
        extra["sid"] = str(session.id)
    token = create_access_token(str(user.id), extra, expire_minutes=minutes)
    db.commit()
    return TokenOut(
        access_token=token,
        role=user.role,
        full_name=user.full_name,
        email=user.email,
        refresh_token=new_refresh,
        expires_in=minutes * 60,
    )


@router.post("/logout")
def logout(
    body: LogoutIn | None = None,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict:
    now = datetime.now(timezone.utc)
    payload_refresh = (body.refresh_token if body else None) or ""
    if payload_refresh:
        digest = hash_refresh_token(payload_refresh)
        session = (
            db.query(AuthSession)
            .filter(AuthSession.refresh_token_hash == digest, AuthSession.user_id == user.id)
            .first()
        )
        if session and session.revoked_at is None:
            session.revoked_at = now
    else:
        rows = (
            db.query(AuthSession)
            .filter(AuthSession.user_id == user.id, AuthSession.revoked_at.is_(None), AuthSession.client == "mobile")
            .all()
        )
        for session in rows:
            session.revoked_at = now
    write_audit(
        db,
        action="logout",
        actor_user_id=user.id,
        entity_type="user",
        entity_id=str(user.id),
        detail={},
    )
    db.commit()
    return {"success": True}


@router.get("/me", response_model=UserOut)
def me(user: User = Depends(get_current_user)) -> User:
    return user


@router.get("/sessions")
def list_sessions(db: Session = Depends(get_db), user: User = Depends(get_current_user)) -> dict:
    rows = (
        db.query(AuthSession)
        .filter(AuthSession.user_id == user.id)
        .order_by(AuthSession.created_at.desc())
        .limit(40)
        .all()
    )
    return {
        "items": [
            {
                "id": str(row.id),
                "device_label": row.device_label,
                "client": row.client,
                "created_at": row.created_at.isoformat() if row.created_at else "",
                "last_used_at": row.last_used_at.isoformat() if row.last_used_at else "",
                "revoked": bool(row.revoked_at),
            }
            for row in rows
        ]
    }


@router.post("/sessions/{session_id}/revoke")
def revoke_session(session_id: UUID, db: Session = Depends(get_db), user: User = Depends(get_current_user)) -> dict:
    row = db.query(AuthSession).filter(AuthSession.id == session_id, AuthSession.user_id == user.id).first()
    if not row:
        raise HTTPException(status_code=404, detail="Session not found")
    row.revoked_at = datetime.now(timezone.utc)
    db.commit()
    return {"success": True}


class OtpRequestIn(BaseModel):
    phone: str = Field(min_length=10, max_length=20)


class OtpVerifyIn(BaseModel):
    challenge_id: UUID
    code: str = Field(min_length=4, max_length=8)
    device_label: str = "RupeeDial mobile"


@router.post("/otp/request")
def request_otp(body: OtpRequestIn, request: Request, db: Session = Depends(get_db)) -> dict:
    check_rate_limit(request, limit=6, window_sec=300, scope="otp_request")
    if settings.app_env == "production" or not settings.mobile_otp_mock:
        raise HTTPException(status_code=503, detail="Live OTP is not enabled")
    phone = normalize_phone(body.phone)
    code = f"{secrets.randbelow(1000000):06d}"
    challenge = OtpChallenge(
        id=uuid4(),
        phone=phone,
        code_hash=hashlib.sha256(code.encode()).hexdigest(),
        purpose="login",
        expires_at=datetime.now(timezone.utc) + timedelta(minutes=10),
    )
    db.add(challenge)
    db.commit()
    return {
        "challenge_id": str(challenge.id),
        "mock": True,
        "mock_code": code,
        "sms_sent": False,
        "note": "Mock OTP only. No SMS was sent.",
    }


@router.post("/otp/verify", response_model=TokenOut)
def verify_otp(body: OtpVerifyIn, request: Request, db: Session = Depends(get_db)) -> TokenOut:
    check_rate_limit(request, limit=10, window_sec=300, scope="otp_verify")
    challenge = db.query(OtpChallenge).filter(OtpChallenge.id == body.challenge_id).first()
    now = datetime.now(timezone.utc)
    if not challenge or challenge.consumed_at is not None:
        raise HTTPException(status_code=400, detail="OTP challenge is invalid")
    expires = challenge.expires_at if challenge.expires_at.tzinfo else challenge.expires_at.replace(tzinfo=timezone.utc)
    if expires <= now:
        raise HTTPException(status_code=400, detail="OTP expired")
    if hashlib.sha256(body.code.encode()).hexdigest() != challenge.code_hash:
        raise HTTPException(status_code=400, detail="OTP does not match")
    user = db.query(User).filter(User.phone == challenge.phone, User.role == "customer", User.is_active.is_(True)).first()
    if not user:
        digits = "".join(ch for ch in challenge.phone if ch.isdigit())[-10:]
        user = (
            db.query(User)
            .filter(User.role == "customer", User.is_active.is_(True), User.phone.ilike(f"%{digits}"))
            .first()
        )
    if not user:
        raise HTTPException(status_code=404, detail="No customer account is linked to this mobile")
    challenge.consumed_at = now
    token, refresh, expires_in = _issue_session(db, user, "mobile", body.device_label)
    return TokenOut(
        access_token=token,
        token_type="bearer",
        role=user.role,
        full_name=user.full_name,
        email=user.email,
        refresh_token=refresh,
        expires_in=expires_in,
    )


class ChangePasswordIn(BaseModel):
    current_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=8, max_length=128)


@router.post("/change-password")
def change_password(
    body: ChangePasswordIn,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict:
    if not verify_password(body.current_password, user.password_hash):
        raise HTTPException(status_code=400, detail="Current password is incorrect")
    if body.new_password == body.current_password:
        raise HTTPException(status_code=400, detail="New password must be different")
    user.password_hash = hash_password(body.new_password)
    remember_issued_password(db, user, body.new_password)
    db.add(user)
    db.commit()
    return {"success": True}


class ForgotPasswordIn(BaseModel):
    email: EmailStr


class ResetPasswordIn(BaseModel):
    token: str = Field(min_length=10, max_length=2000)
    new_password: str = Field(min_length=8, max_length=128)


FORGOT_REPLY = {
    "success": True,
    "message": "If that email has an account, the new password is on its way. Admin receives a copy.",
}


@router.post("/forgot-password")
def forgot_password(
    body: ForgotPasswordIn,
    request: Request,
    background: BackgroundTasks,
    db: Session = Depends(get_db),
) -> dict:
    check_rate_limit(request, limit=5, window_sec=300, scope="forgot")
    if not settings.smtp_enabled:
        raise HTTPException(status_code=503, detail="Email reset is not set up yet. Ask your admin to reset your password.")
    user = db.query(User).filter(User.email == body.email.lower().strip()).first()
    if user and user.is_active:
        temp = generate_temp_password()
        user.password_hash = hash_password(temp)
        remember_issued_password(db, user, temp)
        db.commit()
        background.add_task(notify_password_issued, user.email, user.full_name or "there", temp, "Forgot password", None)
    return FORGOT_REPLY


@router.post("/reset-password")
def reset_password_with_token(body: ResetPasswordIn, request: Request, db: Session = Depends(get_db)) -> dict:
    check_rate_limit(request, limit=10, window_sec=300, scope="reset")
    invalid = HTTPException(status_code=400, detail="This reset link is invalid or has expired. Request a new one.")
    payload = decode_token(body.token)
    if not payload or payload.get("purpose") != "password_reset":
        raise invalid
    try:
        user_id = UUID(str(payload.get("sub")))
    except (TypeError, ValueError):
        raise invalid
    user = db.query(User).filter(User.id == user_id).first()
    if not user or not user.is_active or payload.get("pwf") != password_fingerprint(user.password_hash):
        raise invalid
    user.password_hash = hash_password(body.new_password)
    from app.services.partners import remember_issued_password

    remember_issued_password(db, user, body.new_password)
    db.commit()
    return {"success": True, "message": "Password updated. Sign in with your new password."}


@router.post("/smtp-test")
def smtp_test(user: User = Depends(get_current_user)) -> dict:
    if user.role not in {"admin", "ceo", "super_admin"}:
        raise HTTPException(status_code=403, detail="Admin only")
    if not settings.smtp_enabled:
        raise HTTPException(status_code=503, detail="SMTP_USER / SMTP_PASSWORD are not set in backend/.env")
    ok = send_email(user.email, "RupeeDial SMTP test", "SMTP is working. Password reset emails will be delivered.")
    if not ok:
        raise HTTPException(
            status_code=502,
            detail="Email could not be sent. Check SMTP_USER / SMTP_PASSWORD in backend/.env, then run: docker compose -f docker-compose.prod.yml logs api --tail 30",
        )
    return {"success": True, "message": f"Test email sent to {user.email}"}


@router.patch("/me", response_model=UserOut)
def update_me(
    body: UserUpdateIn,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> User:
    if body.full_name is not None:
        name = body.full_name.strip()
        if len(name) < 2:
            raise HTTPException(status_code=400, detail="full_name too short")
        user.full_name = name
    if body.phone is not None:
        phone = body.phone.strip()
        user.phone = phone or None
    db.add(user)
    db.commit()
    db.refresh(user)
    return user
