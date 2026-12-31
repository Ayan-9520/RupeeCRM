"""RUDRA finance ledger, forecasts, MIS exports and pilot management."""

from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from fastapi.responses import Response
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models import User
from app.services.rudra_ledger import import_expenses, ledger, review_expense, save_budget, save_clawback, save_expense
from app.services.rudra_reports import REPORT_KINDS, export_report, forecast, pilot_dashboard, save_pilot, save_report, simulate

router = APIRouter(tags=["rudra-finance"])
ADMIN_ROLES = {"admin", "ceo", "super_admin"}


def require_admin(user: User = Depends(get_current_user)) -> User:
    if user.role not in ADMIN_ROLES:
        raise HTTPException(status_code=403, detail="Admin only")
    return user


def _http(exc: Exception) -> HTTPException:
    if isinstance(exc, PermissionError):
        return HTTPException(status_code=409, detail=str(exc))
    if isinstance(exc, KeyError):
        return HTTPException(status_code=404, detail=str(exc))
    return HTTPException(status_code=400, detail=str(exc))


class ExpenseIn(BaseModel):
    category: str = "other"
    amount: float
    spent_on: str | None = None
    channel: str = "unclassified"
    product: str = ""
    campaign_id: str | None = None
    note: str = ""


class ReviewIn(BaseModel):
    decision: str


class ClawbackIn(BaseModel):
    amount: float
    reason: str = ""
    case_id: str | None = None


class BudgetIn(BaseModel):
    period: str
    category: str
    amount: float


class PilotIn(BaseModel):
    targets: dict[str, float] | None = None
    advertising_budget: float | None = None
    raw_leads: float | None = None
    qualified_leads: float | None = None
    logins: float | None = None
    disbursements: float | None = None
    lap_revenue: float | None = None
    used_car_revenue: float | None = None
    dsa_targets: float | None = None
    operating_expense_budget: float | None = None
    profitability_target: float | None = None


class SimulateIn(BaseModel):
    raw_leads: float = 0
    qualify_rate: float = 0
    login_rate: float = 0
    disburse_rate: float = 0
    avg_ticket: float = 0
    commission_rate: float = 0
    advertising_budget: float = 0


class ReportIn(BaseModel):
    kind: str = "monthly_mis"


@router.get("/api/rudra/ledger")
def get_ledger(_admin: User = Depends(require_admin), db: Session = Depends(get_db)) -> dict:
    return ledger(db)


@router.post("/api/rudra/ledger")
def post_expense(body: ExpenseIn, admin: User = Depends(require_admin), db: Session = Depends(get_db)) -> dict:
    try:
        return save_expense(db, admin, body.model_dump())
    except (ValueError, PermissionError) as exc:
        raise _http(exc) from exc


@router.post("/api/rudra/ledger/import")
async def post_import(admin: User = Depends(require_admin), db: Session = Depends(get_db), file: UploadFile = File(...)) -> dict:
    try:
        return import_expenses(db, admin, file.filename or "expenses.csv", await file.read())
    except (ValueError, PermissionError) as exc:
        raise _http(exc) from exc


@router.post("/api/rudra/ledger/{expense_id}/review")
def post_review(expense_id: UUID, body: ReviewIn, admin: User = Depends(require_admin), db: Session = Depends(get_db)) -> dict:
    try:
        return review_expense(db, admin, expense_id, body.decision)
    except (ValueError, PermissionError, KeyError) as exc:
        raise _http(exc) from exc


@router.post("/api/rudra/clawbacks")
def post_clawback(body: ClawbackIn, admin: User = Depends(require_admin), db: Session = Depends(get_db)) -> dict:
    try:
        return save_clawback(db, admin, body.model_dump())
    except (ValueError, PermissionError) as exc:
        raise _http(exc) from exc


@router.post("/api/rudra/budgets")
def post_budget(body: BudgetIn, admin: User = Depends(require_admin), db: Session = Depends(get_db)) -> dict:
    try:
        return save_budget(db, admin, body.model_dump())
    except (ValueError, PermissionError) as exc:
        raise _http(exc) from exc


@router.get("/api/rudra/forecast")
def get_forecast(_admin: User = Depends(require_admin), db: Session = Depends(get_db)) -> dict:
    return forecast(db)


@router.get("/api/rudra/pilot")
def get_pilot(_admin: User = Depends(require_admin), db: Session = Depends(get_db)) -> dict:
    return pilot_dashboard(db)


@router.post("/api/rudra/pilot")
def post_pilot(body: PilotIn, admin: User = Depends(require_admin), db: Session = Depends(get_db)) -> dict:
    try:
        return save_pilot(db, admin, body.model_dump())
    except (ValueError, PermissionError) as exc:
        raise _http(exc) from exc


@router.post("/api/rudra/pilot/simulate")
def post_simulate(body: SimulateIn, _admin: User = Depends(require_admin)) -> dict:
    return simulate(body.model_dump())


@router.get("/api/rudra/reports")
def get_reports(_admin: User = Depends(require_admin)) -> dict:
    return {"kinds": list(REPORT_KINDS), "formats": ["csv", "xlsx", "pdf"]}


@router.post("/api/rudra/reports")
def post_report(body: ReportIn, admin: User = Depends(require_admin), db: Session = Depends(get_db)) -> dict:
    try:
        return save_report(db, admin, body.kind)
    except (ValueError, PermissionError) as exc:
        raise _http(exc) from exc


@router.get("/api/rudra/reports/export")
def get_export(kind: str = "monthly_mis", fmt: str = Query(default="csv", alias="format"), _admin: User = Depends(require_admin), db: Session = Depends(get_db)) -> Response:
    try:
        data, mime, name = export_report(db, kind, fmt)
    except ValueError as exc:
        raise _http(exc) from exc
    return Response(content=data, media_type=mime, headers={"Content-Disposition": f'attachment; filename="{name}"'})
