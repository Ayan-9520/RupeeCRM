"""Document intelligence on top of the existing CRM file store. OCR is not authenticity verification."""

from __future__ import annotations

import hashlib
import re
import shutil
import subprocess
import tempfile
import uuid
from datetime import date, timedelta
from pathlib import Path
from typing import Any

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.models import CustomerDocument, RudraDocEvent, RudraDocJob, User
from app.services.document_files import MAX_BYTES, safe_filename, sniff_mime
from app.services.rudra_orchestrator import audit, read_settings

CHECKLISTS = {
    "lap": (
        ("pan_card", "PAN Card"),
        ("aadhaar_front", "Aadhaar Front"),
        ("aadhaar_back", "Aadhaar Back"),
        ("salary_slip", "Salary Slip or ITR"),
        ("bank_statement", "Bank Statement"),
        ("sale_deed", "Sale Deed or Registry"),
        ("chain_documents", "Chain Documents"),
    ),
    "used_car": (
        ("pan_card", "PAN Card"),
        ("aadhaar_front", "Aadhaar Front"),
        ("aadhaar_back", "Aadhaar Back"),
        ("salary_slip", "Salary Slip or ITR"),
        ("bank_statement", "Bank Statement"),
        ("rc", "Registration Certificate"),
        ("insurance", "Insurance"),
        ("valuation", "Valuation Report"),
    ),
}
PAN_RE = re.compile(r"\b([A-Z]{5}[0-9]{4}[A-Z])\b")
AADHAAR_RE = re.compile(r"\b(\d{4}\s?\d{4}\s?\d{4})\b")
PHONE_RE = re.compile(r"\b([6-9]\d{9})\b")
RECEIVED = {"received", "uploaded", "under_review", "verified"}


def require_writable(db: Session) -> None:
    if read_settings(db).paused:
        raise PermissionError("Emergency pause is on. Document changes are stopped.")


def storage_root() -> Path:
    root = Path(__file__).resolve().parents[1] / "storage_private" / "rudra-documents"
    root.mkdir(parents=True, exist_ok=True)
    return root


def mask_pan(value: str) -> str:
    text = value.upper()
    return text[:2] + "XXXXXX" + text[-2:] if len(text) == 10 else "XXXXXXXXXX"


def mask_aadhaar(value: str) -> str:
    digits = re.sub(r"\D", "", value)
    return f"XXXX XXXX {digits[-4:]}" if len(digits) == 12 else "XXXX XXXX XXXX"


def extract_pdf_text(data: bytes) -> str:
    try:
        from pypdf import PdfReader  # type: ignore
        from io import BytesIO

        reader = PdfReader(BytesIO(data))
        return "\n".join((page.extract_text() or "") for page in reader.pages).strip()
    except Exception:
        pass
    chunks: list[str] = []
    for match in re.finditer(rb"\((?:\\.|[^\\)]){2,}\)\s*Tj", data):
        raw = match.group(0)
        inner = raw[1 : raw.rfind(b")")]
        try:
            chunks.append(inner.decode("latin-1", errors="ignore"))
        except Exception:
            continue
    if chunks:
        return " ".join(chunks)
    text = re.sub(rb"[^\x09\x0a\x0d\x20-\x7e]", b" ", data).decode("latin-1", errors="ignore")
    words = [part for part in text.split() if len(part) > 3][:80]
    return " ".join(words)


def ocr_image(data: bytes, suffix: str) -> tuple[str, str]:
    binary = shutil.which("tesseract")
    if not binary:
        return "", "unavailable"
    with tempfile.TemporaryDirectory() as folder:
        source = Path(folder) / f"scan{suffix}"
        source.write_bytes(data)
        try:
            result = subprocess.run(
                [binary, str(source), "stdout", "-l", "eng"],
                check=False,
                capture_output=True,
                timeout=20,
            )
        except (OSError, subprocess.TimeoutExpired):
            return "", "failed"
    text = (result.stdout or b"").decode("utf-8", errors="ignore").strip()
    return text, "extracted" if text else "empty"


def extract_fields(text: str) -> dict[str, Any]:
    pans = [mask_pan(item) for item in PAN_RE.findall(text.upper())]
    aadhaars = [mask_aadhaar(item) for item in AADHAAR_RE.findall(text)]
    phones = [f"{item[:2]}XXXXXX{item[-2:]}" for item in PHONE_RE.findall(text)]
    return {
        "pan": pans[:3],
        "aadhaar": aadhaars[:3],
        "phone": phones[:3],
        "masked": True,
        "authenticity_verified": False,
    }


def job_out(row: RudraDocJob) -> dict[str, Any]:
    expired = bool(row.expires_on and row.expires_on < date.today())
    soon = bool(row.expires_on and date.today() <= row.expires_on <= date.today() + timedelta(days=30))
    return {
        "id": str(row.id),
        "lead_id": str(row.lead_id) if row.lead_id else None,
        "product": row.product,
        "doc_slug": row.doc_slug,
        "file_name": row.file_name,
        "status": row.status,
        "ocr_status": row.ocr_status,
        "extracted_fields": row.extracted_fields,
        "review_notes": row.review_notes,
        "expires_on": row.expires_on.isoformat() if row.expires_on else None,
        "expired": expired,
        "expiry_soon": soon,
        "duplicate_of": str(row.duplicate_of) if row.duplicate_of else None,
        "authenticity_claimed": False,
        "ocr_is_authenticity": False,
        "created_at": row.created_at.isoformat() if row.created_at else None,
    }


def _event(db: Session, job: RudraDocJob, actor: User | None, action: str, detail: dict | None = None) -> None:
    db.add(RudraDocEvent(job_id=job.id, action=action, detail=detail or {}, actor_user_id=actor.id if actor else None))


def checklist(product: str) -> list[dict[str, str]]:
    items = CHECKLISTS.get(product) or CHECKLISTS["lap"]
    return [{"slug": slug, "label": label} for slug, label in items]


def completeness(db: Session, product: str, lead_id: uuid.UUID | None) -> dict[str, Any]:
    needed = checklist(product)
    present: set[str] = set()
    if lead_id:
        for row in db.query(CustomerDocument).filter(CustomerDocument.lead_id == lead_id).all():
            if row.status in RECEIVED and row.storage_key:
                present.add(row.doc_slug)
        for row in db.query(RudraDocJob).filter(RudraDocJob.lead_id == lead_id, RudraDocJob.status != "rejected").all():
            if row.doc_slug:
                present.add(row.doc_slug)
    missing = [item for item in needed if item["slug"] not in present]
    return {
        "product": product,
        "required": needed,
        "present": sorted(present),
        "missing": missing,
        "complete": not missing,
        "crm_documents_reused": True,
    }


def save_upload(
    db: Session,
    actor: User,
    *,
    product: str,
    doc_slug: str,
    filename: str,
    claimed_mime: str,
    data: bytes,
    lead_id: uuid.UUID | None = None,
    expires_on: date | None = None,
) -> dict[str, Any]:
    require_writable(db)
    if product not in CHECKLISTS:
        raise ValueError("Product must be lap or used_car")
    mime = sniff_mime(data, claimed_mime)
    digest = hashlib.sha256(data).hexdigest()
    duplicate = db.query(RudraDocJob).filter(RudraDocJob.file_hash == digest).order_by(RudraDocJob.created_at.asc()).first()
    job = RudraDocJob(
        lead_id=lead_id,
        product=product,
        doc_slug=doc_slug,
        file_name=safe_filename(filename),
        mime_type=mime,
        file_hash=digest,
        file_size=len(data),
        status="duplicate" if duplicate else "under_review",
        duplicate_of=duplicate.id if duplicate else None,
        expires_on=expires_on,
        authenticity_claimed=False,
        created_by=actor.id,
    )
    db.add(job)
    db.flush()
    key = f"{job.id}/{uuid.uuid4().hex}{Path(safe_filename(filename)).suffix or '.bin'}"
    path = storage_root().joinpath(*key.split("/"))
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    job.storage_key = key

    text = ""
    ocr_status = "skipped"
    if mime == "application/pdf":
        text = extract_pdf_text(data)
        ocr_status = "pdf_text" if text else "pdf_empty"
    elif mime.startswith("image/"):
        suffix = ".jpg" if "jpeg" in mime else ".png" if "png" in mime else ".webp"
        text, ocr_status = ocr_image(data, suffix)
    job.extracted_text = text[:8000]
    job.extracted_fields = extract_fields(text)
    job.ocr_status = ocr_status
    _event(db, job, actor, "uploaded", {"ocr_status": ocr_status, "duplicate": bool(duplicate)})
    audit(db, actor, "rudra_document_upload", "rudra_doc_job", str(job.id), {"product": product, "doc_slug": doc_slug})
    db.commit()
    db.refresh(job)
    out = job_out(job)
    out["completeness"] = completeness(db, product, lead_id)
    out["max_bytes"] = MAX_BYTES
    return out


def review_job(db: Session, actor: User, job_id: uuid.UUID, status: str, notes: str = "") -> dict[str, Any]:
    require_writable(db)
    if status not in {"verified", "rejected", "under_review"}:
        raise ValueError("Review status must be verified, rejected or under_review")
    job = db.get(RudraDocJob, job_id)
    if not job:
        raise KeyError("Document job not found")
    job.status = status
    job.review_notes = (notes or "")[:1000]
    job.reviewed_by = actor.id
    job.authenticity_claimed = False
    _event(db, job, actor, "reviewed", {"status": status})
    audit(db, actor, "rudra_document_review", "rudra_doc_job", str(job.id), {"status": status})
    db.commit()
    db.refresh(job)
    return job_out(job)


def list_jobs(db: Session, product: str | None = None, lead_id: uuid.UUID | None = None) -> dict[str, Any]:
    query = db.query(RudraDocJob).order_by(RudraDocJob.created_at.desc())
    if product:
        query = query.filter(RudraDocJob.product == product)
    if lead_id:
        query = query.filter(RudraDocJob.lead_id == lead_id)
    rows = query.limit(80).all()
    queue = [job_out(row) for row in rows if row.status in {"uploaded", "under_review", "duplicate"}]
    expiry = [job_out(row) for row in rows if row.expires_on and row.expires_on <= date.today() + timedelta(days=30)]
    history = []
    if rows:
        events = (
            db.query(RudraDocEvent)
            .filter(RudraDocEvent.job_id.in_([row.id for row in rows[:20]]))
            .order_by(RudraDocEvent.created_at.desc())
            .limit(40)
            .all()
        )
        history = [
            {"id": str(item.id), "job_id": str(item.job_id), "action": item.action, "detail": item.detail, "created_at": item.created_at.isoformat() if item.created_at else None}
            for item in events
        ]
    chosen = product or "lap"
    return {
        "jobs": [job_out(row) for row in rows],
        "review_queue": queue,
        "expiry_reminders": expiry,
        "history": history,
        "checklist": checklist(chosen),
        "completeness": completeness(db, chosen, lead_id),
        "ocr_available": bool(shutil.which("tesseract")),
        "note": "OCR and PDF text extraction help review. They do not prove a document is genuine.",
    }


def read_job_file(db: Session, job_id: uuid.UUID) -> tuple[bytes, str, str]:
    job = db.get(RudraDocJob, job_id)
    if not job or not job.storage_key:
        raise HTTPException(status_code=404, detail="File not found")
    path = storage_root().joinpath(*job.storage_key.split("/")).resolve()
    if storage_root().resolve() not in path.parents or not path.is_file():
        raise HTTPException(status_code=404, detail="File not found")
    return path.read_bytes(), job.mime_type, job.file_name
