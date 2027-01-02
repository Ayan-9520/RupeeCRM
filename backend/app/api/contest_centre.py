"""Contest and Rewards command centre for authorized administrators."""

from __future__ import annotations

import csv
import io
from datetime import datetime, timezone
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response, StreamingResponse
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models import ContestAnalyticsEvent, ContestCalcLog, ContestChannelSetting, ContestDeliveryLog, ContestEvent, ContestEventRule, ContestProgress, ContestWinner, PartnerApplication, PartnerContest, User
from app.services.contest_engine import (
    ADMIN_ROLES,
    board_row,
    command_centre,
    contest_payload,
    ensure_defaults,
    matrix_row,
    recompute_all,
    row_matches,
    slabs_for,
)
from app.services.contest_finance import assumptions_for, finance_dashboard, simulate
from app.services.contest_notify import TEMPLATES, channel_map, emit_event, mock_external_test, process_due, retry_delivery, rule_map

router = APIRouter(prefix="/api/contest-centre", tags=["contest-centre"])


class WinnerDecision(BaseModel):
    status: str = ""
    notes: str = ""
    workflow_stage: str = ""
    travel_docs_status: str = ""
    fulfillment_status: str = ""


class FinanceAssumptionIn(BaseModel):
    budget_rule: str = ""
    budget_percent: float = 0
    budget_cap: float = 0
    gst_percent: float = 18
    dsa_payout_percent: float = 95
    marketing_amount: float = 0
    operating_amount: float = 0
    notes: str = ""


class SimulateIn(BaseModel):
    contest_id: str
    qualifiers: int = 0
    reward_cost: float = 0
    business_volume: float = 0
    lender_payout_percent: float = 1.4
    dsa_payout_percent: float = 95
    marketing_amount: float = 0
    operating_amount: float = 0


class PromoIn(BaseModel):
    contest_id: str
    strip_text: str = ""
    strip_enabled: bool = True
    banner_enabled: bool = True
    popup_enabled: bool = True
    popup_delay_seconds: int = 5
    popup_frequency_hours: int = 24
    floating_trophy: bool = True
    popup_pages: list[str] = []
    cta_text: str = "Explore Contest"
    cta_destination: str = "/contests"
    display_from: str = ""
    display_to: str = ""
    display_priority: int = 1
    public_leaderboard: bool = False
    mobile_banner: bool = True
    destination_images: list[str] = []
    promo_video: str = ""


class ChannelPatch(BaseModel):
    enabled: bool | None = None


def require_admin(user: User = Depends(get_current_user)) -> User:
    if user.role not in ADMIN_ROLES:
        raise HTTPException(status_code=403, detail="Admin only")
    return user


@router.get("/overview")
def overview(db: Session = Depends(get_db), user: User = Depends(require_admin)) -> dict:
    ensure_defaults(db)
    recompute_all(db, notify=False)
    return command_centre(db)


@router.post("/recompute")
def recompute(db: Session = Depends(get_db), user: User = Depends(require_admin)) -> dict:
    recompute_all(db, notify=True)
    return command_centre(db)


def _filters(
    status: str = "",
    product: str = "",
    lender: str = "",
    region: str = "",
    city: str = "",
    rm_id: str = "",
    category: str = "",
    near: str = "",
    date_from: str = "",
    date_to: str = "",
) -> dict:
    return {
        "status": status,
        "product": product,
        "lender": lender,
        "region": region,
        "city": city,
        "rm_id": rm_id,
        "category": category,
        "near": near,
        "date_from": date_from,
        "date_to": date_to,
    }


def _matrix_blocks(db: Session, contest_id: UUID | None, filters: dict) -> list[dict]:
    ensure_defaults(db)
    query = db.query(PartnerContest)
    if contest_id:
        query = query.filter(PartnerContest.id == contest_id)
    items = []
    for contest in query.order_by(PartnerContest.created_at.asc()).all():
        progress = db.query(ContestProgress).filter(ContestProgress.contest_id == contest.id).order_by(ContestProgress.rank.asc()).all()
        users = {row.id: row for row in db.query(User).filter(User.id.in_([item.user_id for item in progress] or [])).all()} if progress else {}
        slabs = {slab.id: slab for slab in slabs_for(db, contest.id)}
        winners = {
            row.user_id: row
            for row in db.query(ContestWinner).filter(ContestWinner.contest_id == contest.id).all()
        }
        events = {}
        for event in db.query(ContestEvent).filter(ContestEvent.contest_id == contest.id).order_by(ContestEvent.created_at.desc()).all():
            if event.user_id and event.user_id not in events:
                events[event.user_id] = event.event_key
        rows = [
            matrix_row(db, contest, row, users.get(row.user_id), slabs, winners.get(row.user_id), events.get(row.user_id, ""))
            for row in progress
        ]
        items.append(
            {
                "contest": contest_payload(db, contest, include_draft_rules=True),
                "rows": [row for row in rows if row_matches(row, filters)],
            }
        )
    db.commit()
    return items


@router.get("/matrix")
def matrix(
    contest_id: UUID | None = None,
    status: str = "",
    product: str = "",
    lender: str = "",
    region: str = "",
    city: str = "",
    rm_id: str = "",
    category: str = "",
    near: str = "",
    date_from: str = "",
    date_to: str = "",
    db: Session = Depends(get_db),
    user: User = Depends(require_admin),
) -> dict:
    return {"items": _matrix_blocks(db, contest_id, _filters(status, product, lender, region, city, rm_id, category, near, date_from, date_to))}


@router.get("/matrix/detail")
def matrix_detail(contest_id: UUID, user_id: UUID, db: Session = Depends(get_db), user: User = Depends(require_admin)) -> dict:
    contest = db.query(PartnerContest).filter(PartnerContest.id == contest_id).first()
    partner = db.query(User).filter(User.id == user_id).first()
    if not contest or not partner:
        raise HTTPException(status_code=404, detail="Qualification row not found")
    progress = db.query(ContestProgress).filter(ContestProgress.contest_id == contest.id, ContestProgress.user_id == partner.id).first()
    if not progress:
        raise HTTPException(status_code=404, detail="Qualification row not found")
    slabs = {slab.id: slab for slab in slabs_for(db, contest.id)}
    winner = db.query(ContestWinner).filter(ContestWinner.contest_id == contest.id, ContestWinner.user_id == partner.id).first()
    row = matrix_row(db, contest, progress, partner, slabs, winner)
    return {
        "contest": contest_payload(db, contest, include_draft_rules=True),
        "row": row,
        "counted": row.get("counted") or [],
        "excluded": row.get("excluded") or [],
    }


def _matrix_table(blocks: list[dict]) -> tuple[list[str], list[list]]:
    headers = [
        "contest",
        "rank",
        "dsa_id",
        "name",
        "rm",
        "city",
        "eligible_business",
        "reversed_business",
        "achievement",
        "current_reward",
        "next_reward",
        "remaining",
        "pdd_pending",
        "status",
        "near_band",
        "approval",
        "reward_cost",
    ]
    rows = []
    for block in blocks:
        for row in block["rows"]:
            rows.append(
                [
                    block["contest"].get("title") or "",
                    row.get("rank") or 0,
                    row.get("dsa_id") or "",
                    row.get("name") or "",
                    row.get("rm_name") or "",
                    row.get("city") or "",
                    row.get("eligible_business") or 0,
                    row.get("reversed_business") or 0,
                    row.get("qualification_percent") or 0,
                    row.get("current_reward") or "",
                    row.get("next_reward") or "",
                    row.get("remaining_target") or 0,
                    row.get("pending_pdd_files") or 0,
                    row.get("status") or "",
                    row.get("near_band") or "",
                    row.get("approval_status") or "",
                    row.get("reward_cost") or 0,
                ]
            )
    return headers, rows


@router.get("/matrix.csv")
def matrix_csv(
    contest_id: UUID | None = None,
    status: str = "",
    product: str = "",
    lender: str = "",
    region: str = "",
    city: str = "",
    rm_id: str = "",
    category: str = "",
    near: str = "",
    date_from: str = "",
    date_to: str = "",
    db: Session = Depends(get_db),
    user: User = Depends(require_admin),
):
    headers, rows = _matrix_table(_matrix_blocks(db, contest_id, _filters(status, product, lender, region, city, rm_id, category, near, date_from, date_to)))
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(headers)
    writer.writerows(rows)
    buffer.seek(0)
    return StreamingResponse(iter([buffer.getvalue()]), media_type="text/csv", headers={"Content-Disposition": "attachment; filename=contest-matrix.csv"})


@router.get("/matrix.xls")
def matrix_xls(
    contest_id: UUID | None = None,
    status: str = "",
    product: str = "",
    lender: str = "",
    region: str = "",
    city: str = "",
    rm_id: str = "",
    category: str = "",
    near: str = "",
    date_from: str = "",
    date_to: str = "",
    db: Session = Depends(get_db),
    user: User = Depends(require_admin),
):
    headers, rows = _matrix_table(_matrix_blocks(db, contest_id, _filters(status, product, lender, region, city, rm_id, category, near, date_from, date_to)))
    cells = "".join(f"<Cell><Data ss:Type=\"String\">{value}</Data></Cell>" for value in headers)
    body = [f"<Row>{cells}</Row>"]
    for row in rows:
        body.append("<Row>" + "".join(f"<Cell><Data ss:Type=\"String\">{value}</Data></Cell>" for value in row) + "</Row>")
    xml = (
        '<?xml version="1.0"?>'
        '<?mso-application progid="Excel.Sheet"?>'
        '<Workbook xmlns="urn:schemas-microsoft-com:office:spreadsheet" xmlns:ss="urn:schemas-microsoft-com:office:spreadsheet">'
        "<Worksheet ss:Name=\"Matrix\"><Table>"
        + "".join(body)
        + "</Table></Worksheet></Workbook>"
    )
    return Response(content=xml, media_type="application/vnd.ms-excel", headers={"Content-Disposition": "attachment; filename=contest-matrix.xls"})


def _pdf_escape(value: str) -> str:
    return str(value).replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


@router.get("/matrix.pdf")
def matrix_pdf(
    contest_id: UUID | None = None,
    status: str = "",
    product: str = "",
    lender: str = "",
    region: str = "",
    city: str = "",
    rm_id: str = "",
    category: str = "",
    near: str = "",
    date_from: str = "",
    date_to: str = "",
    db: Session = Depends(get_db),
    user: User = Depends(require_admin),
):
    headers, rows = _matrix_table(_matrix_blocks(db, contest_id, _filters(status, product, lender, region, city, rm_id, category, near, date_from, date_to)))
    lines = ["Contest qualification matrix", " | ".join(headers[:8])]
    for row in rows[:40]:
        lines.append(" | ".join(str(value) for value in row[:8]))
    content = ["BT /F1 9 Tf 36 800 Td"]
    for index, line in enumerate(lines):
        if index:
            content.append("0 -14 Td")
        content.append(f"({_pdf_escape(line[:110])}) Tj")
    content.append("ET")
    stream = "\n".join(content).encode("latin-1", "replace")
    objects = [
        b"1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj\n",
        b"2 0 obj << /Type /Pages /Kids [3 0 R] /Count 1 >> endobj\n",
        b"3 0 obj << /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >> endobj\n",
        b"4 0 obj << /Length " + str(len(stream)).encode() + b" >> stream\n" + stream + b"\nendstream endobj\n",
        b"5 0 obj << /Type /Font /Subtype /Type1 /BaseFont /Helvetica >> endobj\n",
    ]
    pdf = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for obj in objects:
        offsets.append(len(pdf))
        pdf.extend(obj)
    xref = len(pdf)
    pdf.extend(f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode())
    for offset in offsets[1:]:
        pdf.extend(f"{offset:010d} 00000 n \n".encode())
    pdf.extend(f"trailer << /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF".encode())
    return Response(content=bytes(pdf), media_type="application/pdf", headers={"Content-Disposition": "attachment; filename=contest-matrix.pdf"})


@router.get("/leaderboard")
def leaderboard(
    contest_id: UUID | None = None,
    status: str = "",
    product: str = "",
    lender: str = "",
    region: str = "",
    city: str = "",
    rm_id: str = "",
    category: str = "",
    near: str = "",
    date_from: str = "",
    date_to: str = "",
    db: Session = Depends(get_db),
    user: User = Depends(require_admin),
) -> dict:
    ensure_defaults(db)
    query = db.query(PartnerContest)
    if contest_id:
        query = query.filter(PartnerContest.id == contest_id)
    filters = _filters(status, product, lender, region, city, rm_id, category, near, date_from, date_to)
    items = []
    for contest in query.order_by(PartnerContest.created_at.asc()).all():
        progress = db.query(ContestProgress).filter(ContestProgress.contest_id == contest.id).order_by(ContestProgress.rank.asc()).all()
        users = {row.id: row for row in db.query(User).filter(User.id.in_([item.user_id for item in progress] or [])).all()} if progress else {}
        slabs = {slab.id: slab for slab in slabs_for(db, contest.id)}
        rows = []
        for row in progress:
            item = board_row(db, contest, row, users.get(row.user_id), slabs, user)
            item["counted"] = (row.calc or {}).get("counted") or []
            item["excluded"] = (row.calc or {}).get("excluded") or []
            item["products"] = contest.products or []
            if row_matches(item, filters):
                item.pop("counted", None)
                item.pop("excluded", None)
                rows.append(item)
        items.append(
            {
                "contest_id": str(contest.id),
                "title": contest.title,
                "status": contest.status,
                "tie_break": "Eligible disbursal, then qualified files, then partner name.",
                "rows": rows,
            }
        )
    db.commit()
    return {"items": items}


@router.get("/calc-logs")
def calc_logs(contest_id: UUID | None = None, user_id: UUID | None = None, db: Session = Depends(get_db), user: User = Depends(require_admin)) -> dict:
    query = db.query(ContestCalcLog)
    if contest_id:
        query = query.filter(ContestCalcLog.contest_id == contest_id)
    if user_id:
        query = query.filter(ContestCalcLog.user_id == user_id)
    rows = query.order_by(ContestCalcLog.created_at.desc()).limit(200).all()
    users = {row.id: row for row in db.query(User).filter(User.id.in_([item.user_id for item in rows] or [])).all()} if rows else {}
    contests = {row.id: row for row in db.query(PartnerContest).all()}
    return {
        "items": [
            {
                "id": str(row.id),
                "contest_id": str(row.contest_id),
                "contest": contests.get(row.contest_id).title if contests.get(row.contest_id) else "",
                "user_id": str(row.user_id),
                "name": (users.get(row.user_id).full_name if users.get(row.user_id) else "") or "Partner",
                "dsa_id": (users.get(row.user_id).dsa_id if users.get(row.user_id) else "") or "",
                "action": row.action,
                "before": row.before or {},
                "after": row.after or {},
                "created_at": row.created_at.isoformat() if row.created_at else "",
            }
            for row in rows
        ]
    }


@router.get("/winners")
def winners(db: Session = Depends(get_db), user: User = Depends(require_admin)) -> dict:
    rows = db.query(ContestWinner).order_by(ContestWinner.created_at.desc()).all()
    users = {row.id: row for row in db.query(User).filter(User.id.in_([item.user_id for item in rows] or [])).all()} if rows else {}
    contests = {row.id: row for row in db.query(PartnerContest).all()}
    return {
        "items": [
            {
                "id": str(row.id),
                "contest_id": str(row.contest_id),
                "contest": contests.get(row.contest_id).title if contests.get(row.contest_id) else "",
                "name": (users.get(row.user_id).full_name if users.get(row.user_id) else "") or "Partner",
                "dsa_id": (users.get(row.user_id).dsa_id if users.get(row.user_id) else "") or "",
                "status": row.status,
                "reward_cost": float(row.reward_cost or 0),
                "notes": row.notes,
                "workflow_stage": row.workflow_stage,
                "destination": row.destination,
                "travellers": row.travellers,
                "entitlement": row.entitlement,
                "approved_budget": float(row.approved_budget or 0),
                "travel_docs_status": row.travel_docs_status,
                "fulfillment_status": row.fulfillment_status,
                "finance_approved": bool(row.finance_approved),
                "history": row.history or [],
            }
            for row in rows
        ]
    }


@router.post("/winners/{winner_id}")
def decide_winner(
    winner_id: UUID,
    body: WinnerDecision,
    db: Session = Depends(get_db),
    user: User = Depends(require_admin),
) -> dict:
    row = db.query(ContestWinner).filter(ContestWinner.id == winner_id).first()
    if not row:
        raise HTTPException(status_code=404, detail="Winner record not found")
    if body.status not in {"approved", "rejected", "pending", "cancelled", "reversed"}:
        raise HTTPException(status_code=400, detail="Status must be approved, rejected, pending, cancelled or reversed")
    contest = db.query(PartnerContest).filter(PartnerContest.id == row.contest_id).first()
    if contest and contest.status not in {"published", "active"} and body.status == "approved":
        raise HTTPException(status_code=400, detail="Publish the contest before approving winners")
    if body.status == "approved" and not row.finance_approved:
        raise HTTPException(status_code=400, detail="Finance approval is required before confirming reward expenditure")
    row.status = body.status
    row.notes = body.notes
    if body.status in {"cancelled", "reversed"}:
        row.finance_approved = False
        row.approved_budget = 0
        row.fulfillment_status = body.status
        row.workflow_stage = body.status
    if body.workflow_stage:
        row.workflow_stage = body.workflow_stage
    elif body.status == "approved":
        row.workflow_stage = "approved"
    if body.travel_docs_status:
        row.travel_docs_status = body.travel_docs_status
    if body.fulfillment_status:
        row.fulfillment_status = body.fulfillment_status
    history = list(row.history or [])
    history.append({"status": body.status, "stage": row.workflow_stage, "by": str(user.id), "at": datetime.now(timezone.utc).isoformat(), "notes": body.notes})
    row.history = history
    row.decided_by = user.id
    row.decided_at = datetime.now(timezone.utc)
    partner = db.query(User).filter(User.id == row.user_id).first()
    values = {"name": partner.full_name if partner else "Partner", "contest": contest.title if contest else "", "status": body.status, "deadline": (contest.travel_start or "") + (" to " + contest.travel_end if contest and contest.travel_end else "")}
    emit_event(db, contest_id=row.contest_id, partner=partner, event_key="winner_approval" if body.status == "approved" else "winner_announcement", values=values)
    if body.status == "approved" and contest and (contest.travel_start or contest.travel_end):
        emit_event(db, contest_id=row.contest_id, partner=partner, event_key="travel_update", values=values, payload={"fingerprint": f"{row.contest_id}:{row.user_id}:travel"})
    db.commit()
    return {"id": str(row.id), "status": row.status, "workflow_stage": row.workflow_stage, "finance_approved": row.finance_approved}


@router.post("/winners/{winner_id}/finance")
def finance_approve_winner(winner_id: UUID, db: Session = Depends(get_db), user: User = Depends(require_admin)) -> dict:
    row = db.query(ContestWinner).filter(ContestWinner.id == winner_id).first()
    if not row:
        raise HTTPException(status_code=404, detail="Winner record not found")
    contest = db.query(PartnerContest).filter(PartnerContest.id == row.contest_id).first()
    if contest and contest.status not in {"published", "active"}:
        raise HTTPException(status_code=400, detail="Publish the contest before finance approval")
    progress = db.query(ContestProgress).filter(ContestProgress.contest_id == row.contest_id, ContestProgress.user_id == row.user_id).first()
    if contest and contest.require_pdd and progress and int(progress.pending_pdd_files or 0) > 0:
        raise HTTPException(status_code=400, detail="Clear pending PDD before finance review")
    slab = next((item for item in slabs_for(db, row.contest_id) if item.id == row.slab_id), None)
    row.finance_approved = True
    row.workflow_stage = "finance_review"
    row.approved_budget = float(row.reward_cost or 0)
    row.destination = (slab.reward_destination if slab else row.destination) or ""
    row.travellers = int(slab.travellers or 0) if slab else row.travellers
    row.entitlement = (slab.reward_title if slab else row.entitlement) or ""
    history = list(row.history or [])
    history.append({"status": row.status, "stage": "finance_review", "by": str(user.id), "at": datetime.now(timezone.utc).isoformat(), "notes": "Finance approved reward expenditure. No payment or travel booking was created."})
    row.history = history
    db.commit()
    return {"id": str(row.id), "finance_approved": True, "approved_budget": float(row.approved_budget or 0), "payments_enabled": False}


@router.post("/winners/{winner_id}/advance")
def advance_winner(winner_id: UUID, body: WinnerDecision, db: Session = Depends(get_db), user: User = Depends(require_admin)) -> dict:
    row = db.query(ContestWinner).filter(ContestWinner.id == winner_id).first()
    if not row:
        raise HTTPException(status_code=404, detail="Winner record not found")
    allowed = {"eligibility", "pdd_cleared", "finance_review", "announced", "fulfilled"}
    stage = body.workflow_stage or ""
    if stage not in allowed:
        raise HTTPException(status_code=400, detail="Unknown winner workflow stage")
    if stage in {"announced", "fulfilled"} and row.status != "approved":
        raise HTTPException(status_code=400, detail="Approve the winner before announcement or fulfillment")
    row.workflow_stage = stage
    if body.travel_docs_status:
        row.travel_docs_status = body.travel_docs_status
    if stage == "fulfilled":
        row.fulfillment_status = "completed"
    history = list(row.history or [])
    history.append({"status": row.status, "stage": stage, "by": str(user.id), "at": datetime.now(timezone.utc).isoformat(), "notes": body.notes})
    row.history = history
    db.commit()
    return {"id": str(row.id), "workflow_stage": row.workflow_stage, "fulfillment_status": row.fulfillment_status}


@router.get("/finance")
def finance(db: Session = Depends(get_db), user: User = Depends(require_admin)) -> dict:
    ensure_defaults(db)
    payload = finance_dashboard(db)
    db.commit()
    return payload


@router.put("/finance/{contest_id}")
def save_finance(contest_id: UUID, body: FinanceAssumptionIn, db: Session = Depends(get_db), user: User = Depends(require_admin)) -> dict:
    contest = db.query(PartnerContest).filter(PartnerContest.id == contest_id).first()
    if not contest:
        raise HTTPException(status_code=404, detail="Contest not found")
    rules = dict(contest.rules or {})
    rules["finance"] = body.model_dump()
    contest.rules = rules
    db.commit()
    return {"contest_id": str(contest.id), "assumptions": assumptions_for(contest), "planning_only": True}


@router.post("/finance/simulate")
def simulate_finance(body: SimulateIn, db: Session = Depends(get_db), user: User = Depends(require_admin)) -> dict:
    contest = db.query(PartnerContest).filter(PartnerContest.id == body.contest_id).first()
    if not contest:
        raise HTTPException(status_code=404, detail="Contest not found")
    return simulate(contest, body.model_dump())


@router.get("/promo")
def promo_settings(db: Session = Depends(get_db), user: User = Depends(require_admin)) -> dict:
    ensure_defaults(db)
    items = []
    for contest in db.query(PartnerContest).order_by(PartnerContest.created_at.asc()).all():
        promo = dict((contest.rules or {}).get("website_promo") or {})
        items.append({"contest_id": str(contest.id), "title": contest.title, "status": contest.status, "website_visible": contest.website_visible, "mobile_visible": contest.mobile_visible, "promo": promo})
    db.commit()
    return {"items": items}


@router.put("/promo")
def save_promo(body: PromoIn, db: Session = Depends(get_db), user: User = Depends(require_admin)) -> dict:
    contest = db.query(PartnerContest).filter(PartnerContest.id == body.contest_id).first()
    if not contest:
        raise HTTPException(status_code=404, detail="Contest not found")
    rules = dict(contest.rules or {})
    rules["website_promo"] = body.model_dump(exclude={"contest_id"})
    contest.rules = rules
    db.commit()
    return {"contest_id": str(contest.id), "promo": rules["website_promo"]}


@router.get("/analytics")
def analytics(db: Session = Depends(get_db), user: User = Depends(require_admin)) -> dict:
    rows = db.query(ContestAnalyticsEvent).order_by(ContestAnalyticsEvent.created_at.desc()).limit(2000).all()
    visits = db.query(ContestEvent).filter(ContestEvent.event_key == "website_visit").count()
    counts: dict[str, int] = {}
    sources: dict[str, int] = {}
    devices: dict[str, int] = {}
    daily: dict[str, int] = {}
    for row in rows:
        counts[row.event_key] = counts.get(row.event_key, 0) + 1
        sources[row.source or "website"] = sources.get(row.source or "website", 0) + 1
        devices[row.device or "unknown"] = devices.get(row.device or "unknown", 0) + 1
        day = row.created_at.date().isoformat() if row.created_at else ""
        if day:
            daily[day] = daily.get(day, 0) + 1
    applications = db.query(PartnerApplication).count()
    approved = db.query(User).filter(User.role.in_(("dsa", "affiliate")), User.is_active.is_(True)).count()
    views = counts.get("page_view", 0) + visits
    registrations = counts.get("partner_registration", 0) + applications
    return {
        "events": counts,
        "sources": sources,
        "devices": devices,
        "daily": [{"day": day, "count": daily[day]} for day in sorted(daily)],
        "page_views": views,
        "registrations": registrations,
        "activations": approved,
        "website_to_registration": round((registrations / views) * 100, 2) if views else 0,
        "registration_to_activation": round((approved / registrations) * 100, 2) if registrations else 0,
        "meta_pixel_ready": False,
        "google_tag_ready": False,
        "paid_analytics": False,
    }


@router.get("/notifications")
def notifications(db: Session = Depends(get_db), user: User = Depends(require_admin)) -> dict:
    process_due(db)
    events = db.query(ContestEvent).order_by(ContestEvent.created_at.desc()).limit(80).all()
    logs = db.query(ContestDeliveryLog).order_by(ContestDeliveryLog.created_at.desc()).limit(200).all()
    channels = channel_map(db)
    rules = rule_map(db)
    db.commit()
    return {
        "channels": [
            {
                "channel": row.channel,
                "enabled": row.enabled,
                "live": row.live,
                "provider": row.provider,
                "notes": row.notes,
            }
            for row in channels.values()
        ],
        "templates": TEMPLATES,
        "rules": [
            {
                "event_key": row.event_key,
                "enabled": row.enabled,
                "notify_partner": row.notify_partner,
                "notify_rm": row.notify_rm,
                "notify_admin": row.notify_admin,
                "cooldown_hours": row.cooldown_hours,
            }
            for row in rules.values()
        ],
        "events": [
            {"id": str(row.id), "event_key": row.event_key, "title": row.title, "body": row.body, "created_at": row.created_at.isoformat() if row.created_at else ""}
            for row in events
        ],
        "deliveries": [
            {
                "id": str(row.id),
                "event_id": str(row.event_id),
                "channel": row.channel,
                "status": row.status,
                "attempts": row.attempts,
                "last_error": row.last_error,
                "language": row.language,
                "scheduled_for": row.scheduled_for.isoformat() if row.scheduled_for else "",
            }
            for row in logs
        ],
    }


class EventRulePatch(BaseModel):
    enabled: bool | None = None
    notify_partner: bool | None = None
    notify_rm: bool | None = None
    notify_admin: bool | None = None
    cooldown_hours: int | None = None


@router.put("/event-rules/{event_key}")
def update_event_rule(event_key: str, body: EventRulePatch, db: Session = Depends(get_db), user: User = Depends(require_admin)) -> dict:
    row = db.query(ContestEventRule).filter(ContestEventRule.event_key == event_key).first()
    if not row:
        rule_map(db)
        row = db.query(ContestEventRule).filter(ContestEventRule.event_key == event_key).first()
    if not row:
        raise HTTPException(status_code=404, detail="Event rule not found")
    if body.enabled is not None:
        row.enabled = body.enabled
    if body.notify_partner is not None:
        row.notify_partner = body.notify_partner
    if body.notify_rm is not None:
        row.notify_rm = body.notify_rm
    if body.notify_admin is not None:
        row.notify_admin = body.notify_admin
    if body.cooldown_hours is not None:
        row.cooldown_hours = max(1, min(168, int(body.cooldown_hours)))
    db.commit()
    return {"event_key": row.event_key, "enabled": row.enabled}


@router.post("/notifications/tick")
def tick_notifications(db: Session = Depends(get_db), user: User = Depends(require_admin)) -> dict:
    delivered = process_due(db)
    db.commit()
    return {"delivered": delivered}


@router.post("/notifications/mock-test")
def mock_test(db: Session = Depends(get_db), user: User = Depends(require_admin)) -> dict:
    return {"items": mock_external_test(db), "live": False}


@router.post("/notifications/{log_id}/retry")
def retry(log_id: UUID, db: Session = Depends(get_db), user: User = Depends(require_admin)) -> dict:
    row = db.query(ContestDeliveryLog).filter(ContestDeliveryLog.id == log_id).first()
    if not row:
        raise HTTPException(status_code=404, detail="Delivery log not found")
    retry_delivery(db, row)
    db.commit()
    return {"id": str(row.id), "status": row.status, "attempts": row.attempts, "last_error": row.last_error}


@router.put("/channels/{channel}")
def update_channel(channel: str, body: ChannelPatch, db: Session = Depends(get_db), user: User = Depends(require_admin)) -> dict:
    row = db.query(ContestChannelSetting).filter(ContestChannelSetting.channel == channel).first()
    if not row:
        raise HTTPException(status_code=404, detail="Channel not found")
    if channel != "in_app" and body.enabled:
        raise HTTPException(status_code=400, detail="External contest channels stay disabled until an authorized provider is configured")
    if body.enabled is not None:
        row.enabled = body.enabled
    row.live = False if channel != "in_app" else row.live
    db.commit()
    return {"channel": row.channel, "enabled": row.enabled, "live": row.live}


@router.get("/reports")
def reports(db: Session = Depends(get_db), user: User = Depends(require_admin)) -> dict:
    overview_data = command_centre(db)
    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "summary": overview_data,
        "export": "/api/contest-centre/reports.csv",
    }


@router.get("/reports.csv")
def reports_csv(db: Session = Depends(get_db), user: User = Depends(require_admin)):
    ensure_defaults(db)
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(["contest", "status", "dsa", "name", "rank", "disbursed", "files", "pending_pdd", "qualification", "reward_status"])
    contests = {row.id: row for row in db.query(PartnerContest).all()}
    users = {row.id: row for row in db.query(User).all()}
    for row in db.query(ContestProgress).order_by(ContestProgress.contest_id, ContestProgress.rank).all():
        contest = contests.get(row.contest_id)
        partner = users.get(row.user_id)
        writer.writerow(
            [
                contest.title if contest else "",
                contest.status if contest else "",
                partner.dsa_id if partner else "",
                partner.full_name if partner else "",
                row.rank,
                float(row.disbursed_amount or 0),
                row.qualified_files,
                row.pending_pdd_files,
                float(row.qualification_percent or 0),
                row.status,
            ]
        )
    buffer.seek(0)
    return StreamingResponse(iter([buffer.getvalue()]), media_type="text/csv", headers={"Content-Disposition": "attachment; filename=contest-mis.csv"})
