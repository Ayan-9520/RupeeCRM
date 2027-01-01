"""HRMS attendance, leave, and payslips stored in PostgreSQL."""

from __future__ import annotations

from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models import HrmsAttendance, HrmsLeave, HrmsPayslip, User
from app.services.pdf_docs import build_pdf

router = APIRouter(prefix="/api/hrms", tags=["hrms"])
ADMIN_ROLES = {"admin", "ceo", "super_admin"}
HR_ROLES = ADMIN_ROLES | {"coordinator"}


def _is_hr(user: User) -> bool:
    return user.role in ADMIN_ROLES or (user.department or "").upper() == "HR"


def _can_manage(user: User) -> bool:
    return _is_hr(user) or user.role in ADMIN_ROLES


def _staff(user: User) -> None:
    if user.role not in {"caller", "coordinator", "admin", "ceo", "super_admin"}:
        raise HTTPException(status_code=403, detail="HRMS is not on this login")


class AttendanceIn(BaseModel):
    user_id: UUID
    day: str = Field(min_length=10, max_length=10)
    status: str = ""


class LeaveIn(BaseModel):
    start_on: str
    end_on: str
    reason: str = ""
    user_id: UUID | None = None


class LeaveReviewIn(BaseModel):
    status: str


class PayslipIn(BaseModel):
    user_id: UUID
    month: str
    basic: float = 0
    allowances: float = 0
    deductions: float = 0


def _leave_out(row: HrmsLeave, name: str = "") -> dict:
    return {
        "id": str(row.id),
        "user_id": str(row.user_id),
        "name": name,
        "from": row.start_on,
        "to": row.end_on,
        "reason": row.reason,
        "status": row.status,
        "created_at": row.created_at.isoformat() if row.created_at else "",
    }


def _payslip_out(row: HrmsPayslip, name: str = "") -> dict:
    return {
        "id": str(row.id),
        "user_id": str(row.user_id),
        "name": name,
        "month": row.month,
        "basic": float(row.basic or 0),
        "allowances": float(row.allowances or 0),
        "deductions": float(row.deductions or 0),
        "net": float(row.net or 0),
        "created_at": row.created_at.isoformat() if row.created_at else "",
    }


@router.get("/staff")
def list_staff(db: Session = Depends(get_db), user: User = Depends(get_current_user)) -> dict:
    _staff(user)
    query = db.query(User).filter(User.role.in_(("caller", "coordinator", "admin", "ceo", "super_admin")), User.is_active.is_(True))
    if not _can_manage(user):
        query = query.filter(User.id == user.id)
    rows = query.order_by(User.full_name.asc()).all()
    return {
        "items": [
            {"id": str(row.id), "full_name": row.full_name, "email": row.email, "role": row.role, "department": row.department}
            for row in rows
        ]
    }


@router.get("/attendance")
def list_attendance(month: str = "", db: Session = Depends(get_db), user: User = Depends(get_current_user)) -> dict:
    _staff(user)
    query = db.query(HrmsAttendance)
    if not _can_manage(user):
        query = query.filter(HrmsAttendance.user_id == user.id)
    if month:
        query = query.filter(HrmsAttendance.day.startswith(month))
    rows = query.all()
    grid: dict[str, dict[str, str]] = {}
    for row in rows:
        grid.setdefault(str(row.user_id), {})[row.day[-2:]] = row.status
    return {"month": month, "grid": grid}


@router.put("/attendance")
def save_attendance(body: AttendanceIn, db: Session = Depends(get_db), user: User = Depends(get_current_user)) -> dict:
    _staff(user)
    if body.user_id != user.id and not _can_manage(user):
        raise HTTPException(status_code=403, detail="You can mark only your own attendance")
    if body.status not in {"", "P", "A", "L"}:
        raise HTTPException(status_code=400, detail="Status must be P, A, L or blank")
    row = db.query(HrmsAttendance).filter(HrmsAttendance.user_id == body.user_id, HrmsAttendance.day == body.day).first()
    if not row:
        row = HrmsAttendance(id=uuid4(), user_id=body.user_id, day=body.day)
        db.add(row)
    row.status = body.status
    row.marked_by = user.id
    db.commit()
    return {"ok": True, "day": body.day, "status": body.status}


@router.get("/leaves")
def list_leaves(db: Session = Depends(get_db), user: User = Depends(get_current_user)) -> dict:
    _staff(user)
    query = db.query(HrmsLeave)
    if not _can_manage(user):
        query = query.filter(HrmsLeave.user_id == user.id)
    rows = query.order_by(HrmsLeave.created_at.desc()).limit(200).all()
    names = {item.id: item.full_name for item in db.query(User).filter(User.id.in_({row.user_id for row in rows} or {user.id})).all()}
    return {"items": [_leave_out(row, names.get(row.user_id, "")) for row in rows]}


@router.post("/leaves")
def create_leave(body: LeaveIn, db: Session = Depends(get_db), user: User = Depends(get_current_user)) -> dict:
    _staff(user)
    target = body.user_id or user.id
    if target != user.id and not _can_manage(user):
        raise HTTPException(status_code=403, detail="You can apply leave only for yourself")
    row = HrmsLeave(id=uuid4(), user_id=target, start_on=body.start_on, end_on=body.end_on, reason=body.reason[:400])
    db.add(row)
    db.commit()
    db.refresh(row)
    return _leave_out(row, user.full_name)


@router.post("/leaves/{leave_id}/review")
def review_leave(leave_id: UUID, body: LeaveReviewIn, db: Session = Depends(get_db), user: User = Depends(get_current_user)) -> dict:
    if not _can_manage(user):
        raise HTTPException(status_code=403, detail="Only HR or admin can review leave")
    if body.status not in {"approved", "rejected"}:
        raise HTTPException(status_code=400, detail="Status must be approved or rejected")
    row = db.query(HrmsLeave).filter(HrmsLeave.id == leave_id).first()
    if not row:
        raise HTTPException(status_code=404, detail="Leave not found")
    row.status = body.status
    row.reviewed_by = user.id
    db.commit()
    return _leave_out(row)


@router.get("/payslips")
def list_payslips(db: Session = Depends(get_db), user: User = Depends(get_current_user)) -> dict:
    _staff(user)
    query = db.query(HrmsPayslip)
    if not _can_manage(user) and (user.department or "").upper() != "ACC" and not user.finance_level:
        query = query.filter(HrmsPayslip.user_id == user.id)
    elif not _can_manage(user):
        query = query.filter(HrmsPayslip.user_id == user.id)
    rows = query.order_by(HrmsPayslip.month.desc()).limit(120).all()
    names = {item.id: item.full_name for item in db.query(User).filter(User.id.in_({row.user_id for row in rows} or {user.id})).all()}
    return {"items": [_payslip_out(row, names.get(row.user_id, "")) for row in rows]}


@router.post("/payslips")
def create_payslip(body: PayslipIn, db: Session = Depends(get_db), user: User = Depends(get_current_user)) -> dict:
    if not _can_manage(user):
        raise HTTPException(status_code=403, detail="Only HR or admin can issue payslips")
    net = round(float(body.basic) + float(body.allowances) - float(body.deductions), 2)
    row = db.query(HrmsPayslip).filter(HrmsPayslip.user_id == body.user_id, HrmsPayslip.month == body.month).first()
    if not row:
        row = HrmsPayslip(id=uuid4(), user_id=body.user_id, month=body.month)
        db.add(row)
    row.basic = body.basic
    row.allowances = body.allowances
    row.deductions = body.deductions
    row.net = net
    row.created_by = user.id
    db.commit()
    db.refresh(row)
    return _payslip_out(row)


@router.get("/payslips/{payslip_id}/pdf")
def payslip_pdf(payslip_id: UUID, db: Session = Depends(get_db), user: User = Depends(get_current_user)) -> Response:
    _staff(user)
    row = db.query(HrmsPayslip).filter(HrmsPayslip.id == payslip_id).first()
    if not row or (row.user_id != user.id and not _can_manage(user)):
        raise HTTPException(status_code=404, detail="Payslip not found")
    owner = db.query(User).filter(User.id == row.user_id).first()
    pdf = build_pdf(
        "RupeeDial salary slip",
        [
            f"Employee: {owner.full_name if owner else ''}",
            f"Month: {row.month}",
            f"Basic: {float(row.basic or 0):.2f}",
            f"Allowances: {float(row.allowances or 0):.2f}",
            f"Deductions: {float(row.deductions or 0):.2f}",
            f"Net: {float(row.net or 0):.2f}",
        ],
    )
    return Response(content=pdf, media_type="application/pdf")
