"""Phase 6: partner payout requests (manual bank settle)."""

from __future__ import annotations

import re
from datetime import date, datetime, timezone
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import Response
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.session import get_db
from app.entitlements import has_module
from app.models import InvoiceApproval, Lead, LeadPurchase, LoanCase, PayoutRequest, User
from app.plans import PAYOUT_MIN
from app.services.audit import write_audit
from app.services.pdf_docs import build_pdf
from app.services.commission import get_percent, rate_fraction
from app.services.invoice_flow import (
    STAGE_LABELS,
    STAGES,
    is_staff,
    log_step,
    notify_stage,
    status_for,
    gst_lines,
    tax_breakup,
    tax_settings,
)

GSTIN_RE = re.compile(r"^[0-9]{2}[A-Z0-9]{13}$")


def _require_unique_utr(db: Session, ref: str, request_id: UUID) -> None:
    taken = (
        db.query(PayoutRequest.id)
        .filter(PayoutRequest.utr == ref, PayoutRequest.id != request_id, PayoutRequest.status == "paid")
        .first()
    )
    if taken:
        raise HTTPException(status_code=400, detail="This payment reference is already on a settled invoice")

router = APIRouter(prefix="/api/payouts", tags=["payouts"])

ADMIN_ROLES = {"admin", "ceo", "super_admin"}
HELD_STATUSES = ("pending", "approved", "processing", "query", "paid")


def _bank_complete(bank: dict | None) -> bool:
    b = bank or {}
    return bool(
        (b.get("account_holder") or "").strip()
        and (b.get("account_number") or "").strip()
        and (b.get("ifsc") or "").strip()
        and (b.get("bank_name") or "").strip()
    )


def _disbursed_purchases(db: Session, user_id: UUID) -> list[LeadPurchase]:
    rows = (
        db.query(LeadPurchase)
        .filter(LeadPurchase.buyer_user_id == user_id)
        .all()
    )
    return [row for row in rows if row.converted or row.pipeline_stage == "disbursed"]


def _case_base(db: Session, purchase: LeadPurchase) -> float:
    case = db.query(LoanCase).filter(LoanCase.lead_purchase_id == purchase.id).first()
    if case is not None:
        from app.services.loan_cases import disbursed_base
        released = disbursed_base(case)
        if released > 0:
            return released
    if purchase.deal_value:
        return float(purchase.deal_value)
    lead = db.query(Lead).filter(Lead.id == purchase.lead_id).first()
    return float(lead.loan_amount or 0) if lead else 0.0


def _earned(db: Session, user_id: UUID) -> float:
    """Eligible commission on disbursed cases, not the loan amount."""
    total = sum(_case_base(db, row) * rate_fraction(db) for row in _disbursed_purchases(db, user_id))
    return round(float(total), 2)


def _locked(db: Session, user_id: UUID) -> float:
    rows = (
        db.query(PayoutRequest)
        .filter(
            PayoutRequest.user_id == user_id,
            PayoutRequest.status.in_(HELD_STATUSES),
        )
        .all()
    )
    return float(sum(float(r.amount or 0) for r in rows))


def _taken_case_ids(db: Session, user_id: UUID) -> set[str]:
    rows = (
        db.query(PayoutRequest)
        .filter(PayoutRequest.user_id == user_id, PayoutRequest.status.in_(HELD_STATUSES))
        .all()
    )
    taken: set[str] = set()
    for row in rows:
        for case_id in (row.bank_snapshot or {}).get("case_ids") or []:
            taken.add(str(case_id))
    return taken


def _paid(db: Session, user_id: UUID) -> float:
    rows = (
        db.query(PayoutRequest)
        .filter(PayoutRequest.user_id == user_id, PayoutRequest.status.in_(("approved", "paid")))
        .all()
    )
    return float(sum(float(r.amount or 0) for r in rows))


class BankIn(BaseModel):
    account_holder: str = ""
    account_number: str = ""
    ifsc: str = ""
    bank_name: str = ""
    pan: str = ""
    gstin: str = ""
    gst_treatment: str = ""
    gst_supply: str = ""


class BankOut(BaseModel):
    account_holder: str = ""
    account_number: str = ""
    ifsc: str = ""
    bank_name: str = ""
    pan: str = ""
    gstin: str = ""
    gst_treatment: str = ""
    gst_supply: str = ""
    complete: bool = False


class SummaryOut(BaseModel):
    earned: float
    paid_out: float
    pending: float
    available: float
    payout_min: int
    bank: BankOut
    can_request: bool
    kyc_verified: bool = False
    policy: str = "Invoices use 1% of the disbursed case value. Lead wallet credits are not paid out."


class RequestIn(BaseModel):
    amount: float = Field(gt=0)
    note: str | None = None


class RequestOut(BaseModel):
    id: UUID
    user_id: UUID
    amount: float
    status: str
    bank_snapshot: dict
    note: str | None = None
    rejection_reason: str | None = None
    utr: str | None = None
    created_at: datetime | None = None
    reviewed_at: datetime | None = None
    user_email: str | None = None
    user_name: str | None = None
    stage: str | None = None
    stage_label: str | None = None
    queried_stage: str | None = None
    gst_amount: float | None = None
    tds_amount: float | None = None
    net_payable: float | None = None
    payment_mode: str | None = None
    payment_bank: str | None = None
    payment_date: date | None = None
    paid_amount: float | None = None

    model_config = {"from_attributes": True}


class HistoryOut(BaseModel):
    stage: str
    stage_label: str
    action: str
    comment: str | None = None
    actor_name: str | None = None
    created_at: datetime | None = None


class ResubmitIn(BaseModel):
    comment: str | None = Field(default=None, max_length=2000)


class AdminActionIn(BaseModel):
    action: str = Field(pattern="^(approve|reject|paid|processing|query)$")
    utr: str | None = None
    rejection_reason: str | None = None


class InvoiceCaseOut(BaseModel):
    purchase_id: UUID
    lead_id: UUID | None = None
    applicant_name: str
    product: str
    city: str
    disbursed: float
    commission: float
    invoiced: bool
    lender_percent: float = 0
    lender_payout: float = 0
    agreement_percent: float = 0


class InvoiceCentreOut(BaseModel):
    rate: float
    expected: float
    pending: float
    invoice_raised: float
    approved: float
    processing: float
    paid: float
    rejected: float
    cases: list[InvoiceCaseOut]
    requests: list[RequestOut]


def _to_out(r: PayoutRequest, user: User | None = None) -> RequestOut:
    return RequestOut(
        id=r.id,
        user_id=r.user_id,
        amount=float(r.amount),
        status=r.status,
        bank_snapshot=r.bank_snapshot or {},
        note=r.note,
        rejection_reason=r.rejection_reason,
        utr=r.utr,
        created_at=r.created_at,
        reviewed_at=r.reviewed_at,
        user_email=user.email if user else None,
        user_name=user.full_name if user else None,
        stage=r.stage,
        stage_label=STAGE_LABELS.get(r.stage or "") if r.stage else None,
        queried_stage=r.queried_stage,
        gst_amount=r.gst_amount,
        tds_amount=r.tds_amount,
        net_payable=r.net_payable,
        payment_mode=r.payment_mode,
        payment_bank=r.payment_bank,
        payment_date=r.payment_date,
        paid_amount=r.paid_amount,
    )


def history_out(db: Session, request_id: UUID) -> list[HistoryOut]:
    rows = (
        db.query(InvoiceApproval)
        .filter(InvoiceApproval.request_id == request_id)
        .order_by(InvoiceApproval.created_at.asc())
        .all()
    )
    return [
        HistoryOut(
            stage=h.stage,
            stage_label=STAGE_LABELS.get(h.stage, h.stage),
            action=h.action,
            comment=h.comment,
            actor_name=h.actor_name,
            created_at=h.created_at,
        )
        for h in rows
    ]


@router.get("/summary", response_model=SummaryOut)
def payout_summary(db: Session = Depends(get_db), user: User = Depends(get_current_user)) -> SummaryOut:
    bank = dict(user.payout_bank or {})
    earned = _earned(db, user.id)
    paid = _paid(db, user.id)
    pending_rows = (
        db.query(PayoutRequest)
        .filter(PayoutRequest.user_id == user.id, PayoutRequest.status == "pending")
        .all()
    )
    pending = float(sum(float(r.amount or 0) for r in pending_rows))
    available = max(0.0, round(earned - _locked(db, user.id), 2))
    complete = _bank_complete(bank)
    can = (
        (has_module(user, "payouts") or user.role in ADMIN_ROLES)
        and complete
        and available >= PAYOUT_MIN
        and pending == 0
        and (user.kyc_verified or user.role in ADMIN_ROLES)
    )
    # Mask account number in response except last 4
    acct = bank.get("account_number") or ""
    masked = (("*" * max(0, len(acct) - 4)) + acct[-4:]) if acct else ""
    return SummaryOut(
        earned=earned,
        paid_out=paid,
        pending=pending,
        available=available,
        payout_min=PAYOUT_MIN,
        bank=BankOut(
            account_holder=bank.get("account_holder") or "",
            account_number=masked,
            ifsc=bank.get("ifsc") or "",
            bank_name=bank.get("bank_name") or "",
            pan=bank.get("pan") or "",
            gstin=bank.get("gstin") or "",
            gst_treatment=bank.get("gst_treatment") or "",
        gst_supply=bank.get("gst_supply") or "",
            complete=complete,
        ),
        can_request=can,
        kyc_verified=bool(user.kyc_verified),
        policy=f"Invoices use {get_percent(db):g}% of the disbursed case value. Lead wallet credits are not paid out.",
    )


@router.get("/bank", response_model=BankOut)
def get_bank(user: User = Depends(get_current_user)) -> BankOut:
    bank = dict(user.payout_bank or {})
    return BankOut(
        account_holder=bank.get("account_holder") or "",
        account_number=bank.get("account_number") or "",
        ifsc=bank.get("ifsc") or "",
        bank_name=bank.get("bank_name") or "",
        pan=bank.get("pan") or "",
        gstin=bank.get("gstin") or "",
        gst_treatment=bank.get("gst_treatment") or "",
        gst_supply=bank.get("gst_supply") or "",
        complete=_bank_complete(bank),
    )


@router.put("/bank", response_model=BankOut)
def put_bank(
    body: BankIn,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> BankOut:
    ifsc = (body.ifsc or "").strip().upper()
    data = {
        "account_holder": (body.account_holder or "").strip(),
        "account_number": (body.account_number or "").strip().replace(" ", ""),
        "ifsc": ifsc,
        "bank_name": (body.bank_name or "").strip(),
        "pan": (body.pan or "").strip().upper(),
        "gstin": (body.gstin or "").strip().upper().replace(" ", ""),
        "gst_treatment": (body.gst_treatment or "").strip().lower(),
        "gst_supply": (body.gst_supply or "").strip().lower(),
    }
    if data["gst_supply"] not in {"", "intra", "inter"}:
        raise HTTPException(status_code=400, detail="GST supply must be intra-state, inter-state, or left blank")
    if data["gst_treatment"] not in {"", "exclusive", "inclusive", "none"}:
        raise HTTPException(status_code=400, detail="GST treatment must be exclusive, inclusive, or none")
    if data["gstin"] and not GSTIN_RE.match(data["gstin"]):
        raise HTTPException(status_code=400, detail="GSTIN must be 15 characters, e.g. 07ABCDE1234F1Z5")
    user.payout_bank = data
    db.commit()
    db.refresh(user)
    return BankOut(**data, complete=_bank_complete(data))


@router.get("/requests", response_model=list[RequestOut])
def list_my_requests(db: Session = Depends(get_db), user: User = Depends(get_current_user)) -> list[RequestOut]:
    rows = (
        db.query(PayoutRequest)
        .filter(PayoutRequest.user_id == user.id)
        .order_by(PayoutRequest.created_at.desc())
        .limit(50)
        .all()
    )
    return [_to_out(r, user) for r in rows]


@router.post("/requests", response_model=RequestOut)
def create_request(
    body: RequestIn,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> RequestOut:
    if not (has_module(user, "payouts") or user.role in ADMIN_ROLES):
        raise HTTPException(status_code=403, detail="Payouts not enabled on your plan")
    if not user.kyc_verified and user.role not in ADMIN_ROLES:
        raise HTTPException(status_code=403, detail="KYC verification required before first payout")
    bank = dict(user.payout_bank or {})
    if not _bank_complete(bank):
        raise HTTPException(status_code=400, detail="Complete bank details in Settings first")
    amount = float(body.amount)
    if amount < PAYOUT_MIN:
        raise HTTPException(status_code=400, detail=f"Minimum payout is ₹{PAYOUT_MIN}")
    earned = _earned(db, user.id)
    pending_rows = (
        db.query(PayoutRequest)
        .filter(PayoutRequest.user_id == user.id, PayoutRequest.status == "pending")
        .all()
    )
    if pending_rows:
        raise HTTPException(status_code=400, detail="You already have a pending payout request")
    pending = float(sum(float(r.amount or 0) for r in pending_rows))
    available = max(0.0, round(earned - _locked(db, user.id), 2))
    if amount > available + 0.01:
        raise HTTPException(status_code=400, detail=f"Available balance is ₹{available:.0f}")

    row = PayoutRequest(
        id=uuid4(),
        user_id=user.id,
        amount=amount,
        status="pending",
        bank_snapshot=bank,
        note=(body.note or "").strip() or None,
    )
    db.add(row)
    write_audit(
        db,
        action="payout_request",
        actor_user_id=user.id,
        entity_type="payout_request",
        entity_id=str(row.id),
        detail={"amount": amount},
    )
    db.commit()
    db.refresh(row)
    return _to_out(row, user)


def _share(db: Session, purchase: LeadPurchase, partner: User) -> tuple[float, float, float, float]:
    """Loan base, lender percent, lender payout, partner share.

    The partner percent is the one stored on the case when the file was opened.
    A later change to the partner's agreement does not rewrite this file or its invoice.
    """
    case = db.query(LoanCase).filter(LoanCase.lead_purchase_id == purchase.id).first()
    base = _case_base(db, purchase)
    lender_percent = float(case.receivable_percent or 0) if case else 0
    lender_payout = round(base * lender_percent / 100, 2)
    agreement = float(case.payable_percent or 0) if case else 0
    share = round(lender_payout * agreement / 100, 2) if agreement else 0
    return lender_percent, lender_payout, agreement, share


def reprice_invoice(db: Session, row: PayoutRequest, partner: User) -> None:
    """Rebuild the partner share after a subvented lender payout changes. Both confirms are cleared."""
    snap = dict(row.bank_snapshot or {})
    lines = []
    for raw_id in snap.get("case_ids") or []:
        purchase = db.query(LeadPurchase).filter(LeadPurchase.id == raw_id).first()
        if purchase is None:
            continue
        lender_percent, lender_payout, agreement, share = _share(db, purchase, partner)
        lines.append(
            {
                "purchase_id": str(purchase.id),
                "lender_percent": lender_percent,
                "lender_payout": lender_payout,
                "agreement_percent": agreement,
                "share": share,
            }
        )
    amount = round(sum(line["share"] for line in lines), 2)
    bank = (partner.payout_bank or {}) if partner else {}
    gst, tds, net = tax_breakup(db, amount, bank.get("gstin"), bank.get("gst_treatment"))
    if row.status != "paid" and row.stage != "paid":
        gst_pct, _tds_pct = tax_settings(db)
        snap["gst_lines"] = gst_lines(amount, gst, gst_pct, bank.get("gst_treatment"), bank.get("gst_supply"))
    snap["lines"] = lines
    snap["lender_payout_total"] = round(sum(line["lender_payout"] for line in lines), 2)
    snap["agreement_percent"] = float(partner.agreement_percent or 0)
    for key in ("lender_confirmed_at", "lender_confirmed_by", "invoice_confirmed_at", "invoice_confirmed_by"):
        snap.pop(key, None)
    row.bank_snapshot = snap
    row.amount = amount
    row.gst_amount = gst
    row.tds_amount = tds
    row.net_payable = net


def _sum_status(rows: list[PayoutRequest], *statuses: str) -> float:
    return round(sum(float(row.amount or 0) for row in rows if row.status in statuses), 2)


@router.get("/centre", response_model=InvoiceCentreOut)
def invoice_centre(db: Session = Depends(get_db), user: User = Depends(get_current_user)) -> InvoiceCentreOut:
    purchases = _disbursed_purchases(db, user.id)
    taken = _taken_case_ids(db, user.id)
    cases: list[InvoiceCaseOut] = []
    for purchase in purchases:
        lead = db.query(Lead).filter(Lead.id == purchase.lead_id).first()
        disbursed = _case_base(db, purchase)
        lender_percent, lender_payout, agreement, share = _share(db, purchase, user)
        cases.append(
            InvoiceCaseOut(
                purchase_id=purchase.id,
                lead_id=purchase.lead_id,
                applicant_name=lead.applicant_name if lead else "Case",
                product=(lead.product_subtype if lead and lead.product_subtype else "Loan"),
                city=lead.city if lead else "",
                disbursed=disbursed,
                commission=share,
                invoiced=str(purchase.id) in taken,
                lender_percent=lender_percent,
                lender_payout=lender_payout,
                agreement_percent=agreement,
            )
        )
    requests = (
        db.query(PayoutRequest)
        .filter(PayoutRequest.user_id == user.id)
        .order_by(PayoutRequest.created_at.desc())
        .limit(50)
        .all()
    )
    expected = round(sum(item.commission for item in cases), 2)
    pending = round(sum(item.commission for item in cases if not item.invoiced), 2)
    return InvoiceCentreOut(
        rate=(float(user.agreement_percent or 0) / 100),
        expected=expected,
        pending=pending,
        invoice_raised=_sum_status(requests, "pending"),
        approved=_sum_status(requests, "approved"),
        processing=_sum_status(requests, "processing"),
        paid=_sum_status(requests, "paid"),
        rejected=_sum_status(requests, "rejected", "query"),
        cases=cases,
        requests=[_to_out(row, user) for row in requests],
    )


@router.post("/invoices", response_model=RequestOut)
def raise_invoice(
    purchase_id: UUID | None = Query(default=None),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> RequestOut:
    if not (has_module(user, "payouts") or user.role in ADMIN_ROLES):
        raise HTTPException(status_code=403, detail="Payouts not enabled on your plan")
    if not user.kyc_verified and user.role not in ADMIN_ROLES:
        raise HTTPException(status_code=403, detail="KYC verification required before the first invoice")
    bank = dict(user.payout_bank or {})
    if not _bank_complete(bank):
        raise HTTPException(status_code=400, detail="Add bank details before raising an invoice")
    if purchase_id is None:
        raise HTTPException(status_code=400, detail="Choose one case. Each disbursed case gets its own invoice.")

    if not user.agreement_percent or not 50 <= float(user.agreement_percent) <= 95:
        raise HTTPException(status_code=400, detail="Your agreement percent is not set. Ask RupeeDial to enter it, from 50 to 95.")
    taken = _taken_case_ids(db, user.id)
    selected = [row for row in _disbursed_purchases(db, user.id) if str(row.id) not in taken]
    if purchase_id is not None:
        selected = [row for row in selected if row.id == purchase_id]
        if not selected:
            raise HTTPException(status_code=400, detail="That case is not waiting for an invoice")
    if not selected:
        raise HTTPException(status_code=400, detail="No disbursed cases are waiting for an invoice")
    lines = []
    for row in selected:
        lender_percent, lender_payout, agreement, share = _share(db, row, user)
        if lender_payout <= 0 or share <= 0:
            continue
        lines.append(
            {
                "purchase_id": str(row.id),
                "lender_percent": lender_percent,
                "lender_payout": lender_payout,
                "agreement_percent": agreement,
                "share": share,
            }
        )
    if not lines:
        raise HTTPException(status_code=400, detail="A disbursed case has no lender payout yet. The company confirms that figure first.")
    disbursed_total = round(sum(_case_base(db, row) for row in selected), 2)
    lender_total = round(sum(line["lender_payout"] for line in lines), 2)
    amount = round(sum(line["share"] for line in lines), 2)
    if amount <= 0:
        raise HTTPException(status_code=400, detail="Eligible commission is zero")

    invoice_number = f"RD-INV-{datetime.now(timezone.utc).strftime('%Y%m%d')}-{uuid4().hex[:6].upper()}"
    snapshot = dict(bank)
    snapshot["invoice_number"] = invoice_number
    snapshot["case_ids"] = [line["purchase_id"] for line in lines]
    snapshot["lines"] = lines
    snapshot["disbursed_total"] = disbursed_total
    snapshot["lender_payout_total"] = lender_total
    snapshot["agreement_percent"] = lines[0]["agreement_percent"]
    snapshot["commission_rate"] = float(lines[0]["agreement_percent"]) / 100
    gst, tds, net = tax_breakup(db, amount, bank.get("gstin"), bank.get("gst_treatment"))
    gst_pct, _tds_pct = tax_settings(db)
    snapshot["gst_lines"] = gst_lines(amount, gst, gst_pct, bank.get("gst_treatment"), bank.get("gst_supply"))
    row = PayoutRequest(
        id=uuid4(),
        user_id=user.id,
        amount=amount,
        status="pending",
        stage="rm1",
        gst_amount=gst,
        tds_amount=tds,
        net_payable=net,
        bank_snapshot=snapshot,
        note=f"Invoice {invoice_number}",
    )
    db.add(row)
    log_step(db, row, "rm1", "submitted", user)
    notify_stage(db, row, user)
    write_audit(
        db,
        action="invoice_raised",
        actor_user_id=user.id,
        entity_type="payout_request",
        entity_id=str(row.id),
        detail={"amount": amount, "invoice_number": invoice_number, "cases": len(selected)},
    )
    db.commit()
    db.refresh(row)
    return _to_out(row, user)


@router.get("/invoices/{request_id}/history", response_model=list[HistoryOut])
def invoice_history(
    request_id: UUID,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> list[HistoryOut]:
    row = db.query(PayoutRequest).filter(PayoutRequest.id == request_id).first()
    if not row or (row.user_id != user.id and not is_staff(user)):
        raise HTTPException(status_code=404, detail="Invoice not found")
    return history_out(db, row.id)


@router.post("/invoices/{request_id}/resubmit", response_model=RequestOut)
def resubmit_invoice(
    request_id: UUID,
    body: ResubmitIn,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> RequestOut:
    row = db.query(PayoutRequest).filter(PayoutRequest.id == request_id, PayoutRequest.user_id == user.id).first()
    if not row:
        raise HTTPException(status_code=404, detail="Invoice not found")
    if row.stage != "query":
        raise HTTPException(status_code=400, detail="Only an invoice with a query can be resubmitted")
    bank = dict(user.payout_bank or {})
    if not _bank_complete(bank):
        raise HTTPException(status_code=400, detail="Add bank details before resubmitting")
    snapshot = dict(row.bank_snapshot or {})
    snapshot.update({k: bank.get(k) or "" for k in ("account_holder", "account_number", "ifsc", "bank_name", "pan", "gstin")})
    row.bank_snapshot = snapshot
    row.gst_amount, row.tds_amount, row.net_payable = tax_breakup(db, float(row.amount or 0), bank.get("gstin"), bank.get("gst_treatment"))
    stage = row.queried_stage if row.queried_stage in STAGES else "rm1"
    row.stage = stage
    row.status = status_for(stage)
    row.queried_stage = None
    log_step(db, row, stage, "resubmitted", user, body.comment)
    notify_stage(db, row, user)
    db.commit()
    db.refresh(row)
    return _to_out(row, user)


@router.get("/admin/requests", response_model=list[RequestOut])
def admin_list(
    status_filter: str | None = Query(default=None, alias="status"),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> list[RequestOut]:
    if user.role not in ADMIN_ROLES:
        raise HTTPException(status_code=403, detail="Admin only")
    q = db.query(PayoutRequest)
    if status_filter and status_filter != "all":
        q = q.filter(PayoutRequest.status == status_filter)
    rows = q.order_by(PayoutRequest.created_at.desc()).limit(100).all()
    out = []
    for r in rows:
        u = db.query(User).filter(User.id == r.user_id).first()
        out.append(_to_out(r, u))
    return out


@router.post("/admin/requests/{request_id}", response_model=RequestOut)
def admin_action(
    request_id: UUID,
    body: AdminActionIn,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> RequestOut:
    if user.role not in ADMIN_ROLES:
        raise HTTPException(status_code=403, detail="Admin only")
    row = db.query(PayoutRequest).filter(PayoutRequest.id == request_id).first()
    if not row:
        raise HTTPException(status_code=404, detail="Request not found")
    if row.status == "paid" or row.stage == "paid":
        raise HTTPException(status_code=400, detail="This invoice is already settled")
    if row.stage:
        raise HTTPException(status_code=409, detail="This invoice follows the approval chain. Open Invoice approvals.")
    previous = row.status
    if body.action == "approve":
        if row.status not in {"pending", "query"}:
            raise HTTPException(status_code=400, detail="Only a raised or queried invoice can be approved")
        row.status = "approved"
        row.utr = (body.utr or "").strip() or row.utr
    elif body.action == "processing":
        if row.status != "approved":
            raise HTTPException(status_code=400, detail="Approve the invoice before payment processing")
        row.status = "processing"
    elif body.action == "paid":
        if row.status not in {"approved", "processing"}:
            raise HTTPException(status_code=400, detail="Approve the invoice before marking it paid")
        ref = (body.utr or "").strip()
        if len(ref) < 4:
            raise HTTPException(status_code=400, detail="Enter the payment reference (UTR) before marking this invoice paid")
        _require_unique_utr(db, ref, row.id)
        row.status = "paid"
        row.utr = ref
        if row.paid_amount is None:
            row.paid_amount = row.net_payable if row.net_payable is not None else row.amount
    elif body.action == "query":
        if row.status not in {"pending", "approved"}:
            raise HTTPException(status_code=400, detail="Query is only for a raised or approved invoice")
        row.status = "query"
        row.rejection_reason = (body.rejection_reason or "").strip() or "Query from admin"
    elif body.action == "reject":
        if row.status not in {"pending", "query"}:
            raise HTTPException(status_code=400, detail="Only a raised or queried invoice can be rejected")
        row.status = "rejected"
        row.rejection_reason = (body.rejection_reason or "").strip() or "Rejected"
    else:
        raise HTTPException(status_code=400, detail="Unknown payout action")
    row.reviewed_by = user.id
    row.reviewed_at = datetime.now(timezone.utc)
    write_audit(
        db,
        action="payout_status",
        actor_user_id=user.id,
        entity_type="payout_request",
        entity_id=str(row.id),
        detail={"from": previous, "to": row.status, "utr": row.utr if row.status == "paid" else None},
    )
    db.commit()
    db.refresh(row)
    u = db.query(User).filter(User.id == row.user_id).first()
    return _to_out(row, u)


def _statement_payload(db: Session, user: User, request_id: UUID) -> dict:
    row = db.query(PayoutRequest).filter(PayoutRequest.id == request_id).first()
    if not row or (row.user_id != user.id and user.role not in ADMIN_ROLES):
        raise HTTPException(status_code=404, detail="Statement not found")
    owner = db.query(User).filter(User.id == row.user_id).first() or user
    return {
        "id": str(row.id),
        "amount": float(row.amount or 0),
        "status": row.status,
        "created_at": row.created_at.isoformat() if row.created_at else "",
        "payment_enabled": False,
        "invoice_no": f"RD-INV-{str(row.id)[:8].upper()}",
        "note": "This is a CRM statement. Live bank payment is disabled in development.",
        "lines": [
            f"Partner: {owner.full_name}",
            f"DSA: {owner.dsa_id or '-'}",
            f"Invoice: RD-INV-{str(row.id)[:8].upper()}",
            f"Amount: {float(row.amount or 0):.2f}",
            f"Status: {row.status}",
            "Live payment: disabled",
        ],
    }


@router.get("/requests/{request_id}/statement")
def payout_statement(
    request_id: UUID,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict:
    return _statement_payload(db, user, request_id)


@router.get("/requests/{request_id}/statement.pdf")
def payout_statement_pdf(
    request_id: UUID,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> Response:
    payload = _statement_payload(db, user, request_id)
    pdf = build_pdf("RupeeDial payout statement", payload["lines"] + [payload["note"]])
    return Response(
        content=pdf,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="rupeedial-statement-{payload["invoice_no"]}.pdf"'},
    )


@router.get("/requests/{request_id}/invoice.pdf")
def payout_invoice_pdf(
    request_id: UUID,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> Response:
    payload = _statement_payload(db, user, request_id)
    pdf = build_pdf("RupeeDial partner invoice", payload["lines"] + ["This invoice does not trigger a live payment."])
    return Response(
        content=pdf,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="rupeedial-invoice-{payload["invoice_no"]}.pdf"'},
    )
