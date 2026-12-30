"""CSV upload → a private CRM lead, or a leadboard lead when an admin asks to publish."""

from __future__ import annotations

import csv
import io
import re
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.models import Lead, LeadPurchase, User
from app.plans import default_lead_price
from app.services.leads import mask_phone, normalize_phone

MAX_ROWS = 200
UPLOAD_ROLES = {"ceo", "super_admin", "admin", "dsa", "affiliate", "caller"}
ADMIN_ROLES = {"ceo", "super_admin", "admin"}

PRODUCTS: dict[str, tuple[str, str, str]] = {
    "personal-loan": ("loan", "loan_personal", "personal"),
    "home-loan": ("loan", "home_loan", "home"),
    "lap-loan": ("loan", "loan_lap", "lap"),
    "loan-against-property": ("loan", "loan_lap", "lap"),
    "auto-loan": ("loan", "loan_auto_new", "auto"),
    "msme-loan": ("loan", "loan_msme", "msme"),
    "mudra-loan": ("loan", "loan_mudra", "mudra"),
    "education-loan": ("loan", "education_loan", "education"),
    "machinery-loan": ("loan", "machinery_loan", "machinery"),
    "business-loan": ("loan", "business-loan", "business"),
    "working-capital": ("loan", "working_capital", "working_capital"),
    "working-capital-loan": ("loan", "working_capital", "working_capital"),
    "startup-business-loan": ("loan", "startup_loan", "startup"),
    "cgtmse-loan": ("loan", "cgtmse", "cgtmse"),
    "pmegp-loan": ("loan", "pmegp", "pmegp"),
    "stand-up-india": ("loan", "standup_india", "standup"),
    "subsidy-linked-msme": ("loan", "subsidy_msme", "subsidy"),
    "export-finance": ("loan", "export_finance", "export"),
    "import-finance": ("loan", "import_finance", "import"),
    "lc-bg": ("loan", "lc_bg", "lc_bg"),
    "invoice-financing": ("loan", "invoice_finance", "invoice"),
    "cash-credit": ("loan", "cash_credit", "cash_credit"),
    "overdraft": ("loan", "overdraft", "overdraft"),
    "bnpl": ("loan", "bnpl-pay-later", "bnpl"),
    "credit-card": ("credit_card", "credit_card", "credit_card"),
    "insurance": ("insurance", "insurance", "insurance"),
    "health-insurance": ("insurance", "health_insurance", "health_insurance"),
    "life-insurance": ("insurance", "life_insurance", "life_insurance"),
    "motor-insurance": ("insurance", "motor_insurance", "motor_insurance"),
    "investment": ("investment", "investment", "investment"),
    "mutual-funds": ("investment", "mutual_fund", "mutual_fund"),
}

HEADER_ALIASES = {
    "name": "name",
    "applicant_name": "name",
    "full_name": "name",
    "phone": "phone",
    "mobile": "phone",
    "full_phone": "phone",
    "phone_number": "phone",
    "city": "city",
    "product": "product",
    "product_name": "product",
    "loan_type": "product",
    "loan_amount": "loan_amount",
    "amount": "loan_amount",
    "monthly_income": "monthly_income",
    "income": "monthly_income",
    "employment": "employment",
    "employment_type": "employment",
    "email": "email",
}


def _digits(phone: str) -> str:
    digits = re.sub(r"\D", "", phone or "")
    if digits.startswith("91") and len(digits) == 12:
        digits = digits[2:]
    return digits[-10:] if len(digits) >= 10 else digits


def _money(value: str) -> float:
    cleaned = re.sub(r"[^\d.]", "", value or "")
    if not cleaned:
        return 0
    try:
        return float(cleaned)
    except ValueError:
        return 0


def _product(value: str) -> tuple[str, str, str] | None:
    key = re.sub(r"[^a-z0-9]+", "-", (value or "").strip().lower()).strip("-")
    if key in PRODUCTS:
        return PRODUCTS[key]
    compact = key.replace("-", "")
    if not compact:
        return None
    matches = [
        (known, mapped)
        for known, mapped in PRODUCTS.items()
        if known.replace("-", "") in compact
    ]
    if not matches:
        return None
    matches.sort(key=lambda item: len(item[0]), reverse=True)
    return matches[0][1]


def _row_from_pairs(pairs: list[tuple[str, str]]) -> dict[str, str] | None:
    item = {name: "" for name in ("name", "phone", "city", "product", "loan_amount", "monthly_income", "employment", "email")}
    for header, value in pairs:
        canonical = HEADER_ALIASES.get(re.sub(r"[^a-z0-9]+", "_", (header or "").strip().lower()).strip("_"))
        if canonical:
            item[canonical] = (value or "").strip()
    if any(item.values()):
        return item
    return None


def parse_xlsx(raw: bytes) -> list[dict[str, str]]:
    from openpyxl import load_workbook

    try:
        book = load_workbook(io.BytesIO(raw), read_only=True, data_only=True)
    except Exception as exc:
        raise ValueError("This Excel file could not be read. Save it as .xlsx, or use the CSV sample.") from exc
    sheet = book.active
    if sheet is None:
        raise ValueError("The Excel file has no sheet.")
    rows_iter = sheet.iter_rows(values_only=True)
    try:
        header = next(rows_iter)
    except StopIteration:
        raise ValueError("The file needs a header row: name, phone, city, product.")
    headers = ["" if cell is None else str(cell) for cell in header]
    if not any(headers):
        raise ValueError("The file needs a header row: name, phone, city, product.")
    rows: list[dict[str, str]] = []
    for raw_row in rows_iter:
        pairs = []
        for index, header_name in enumerate(headers):
            cell = raw_row[index] if index < len(raw_row) else None
            if isinstance(cell, bool):
                text = ""
            elif isinstance(cell, int):
                text = str(cell)
            elif isinstance(cell, float) and cell.is_integer():
                text = str(int(cell))
            else:
                text = "" if cell is None else str(cell)
            pairs.append((header_name, text))
        item = _row_from_pairs(pairs)
        if item:
            rows.append(item)
    book.close()
    return rows


def parse_sheet(raw: bytes, filename: str = "") -> list[dict[str, str]]:
    name = (filename or "").lower()
    if name.endswith(".xlsx") or raw[:2] == b"PK":
        return parse_xlsx(raw)
    return parse_csv(raw)


def parse_csv(raw: bytes) -> list[dict[str, str]]:
    text = raw.decode("utf-8-sig", errors="replace")
    reader = csv.DictReader(io.StringIO(text))
    if not reader.fieldnames:
        raise ValueError("The file needs a header row: name, phone, city, product.")
    rows: list[dict[str, str]] = []
    for raw_row in reader:
        item = _row_from_pairs([(header or "", value or "") for header, value in raw_row.items()])
        if item:
            rows.append(item)
    return rows


def publish_admin_leads(db: Session) -> int:
    """Admin uploads belong on the leadboard for every partner, not in the admin's private list."""
    admin_ids = [row[0] for row in db.query(User.id).filter(User.role.in_(tuple(ADMIN_ROLES))).all()]
    if not admin_ids:
        return 0
    purchases = (
        db.query(LeadPurchase)
        .join(Lead, Lead.id == LeadPurchase.lead_id)
        .filter(
            LeadPurchase.buyer_user_id.in_(admin_ids),
            Lead.source.in_(("upload", "manual")),
            Lead.is_marketplace.is_(False),
        )
        .all()
    )
    moved = 0
    for purchase in purchases:
        lead = db.query(Lead).filter(Lead.id == purchase.lead_id).first()
        if not lead:
            continue
        lead.is_marketplace = True
        lead.sale_available = True
        lead.status = "available"
        if not float(lead.price or 0):
            lead.price = default_lead_price(lead.product_category)
        db.delete(purchase)
        moved += 1
    if moved:
        db.commit()
    return moved


def upload_csv(db: Session, user, raw: bytes, campaign: str, publish: bool, filename: str = "") -> dict:
    if user.role not in UPLOAD_ROLES:
        raise PermissionError("Only an admin, partner, or telecaller can upload leads.")
    if user.role in ADMIN_ROLES:
        publish = True
    elif publish:
        raise PermissionError("Only an admin can put an uploaded file on the leadboard.")
    rows = parse_sheet(raw, filename)
    if not rows:
        raise ValueError("The file has no leads.")
    if len(rows) > MAX_ROWS:
        raise ValueError(f"A file can hold {MAX_ROWS} leads. Split the rest into another file.")

    owned_phones = {
        _digits(phone)
        for (phone,) in (
            db.query(Lead.full_phone)
            .join(LeadPurchase, LeadPurchase.lead_id == Lead.id)
            .filter(LeadPurchase.buyer_user_id == user.id)
            .all()
        )
        if _digits(phone)
    }
    board_phones: set[str] = set()
    if publish:
        board_phones = {
            _digits(phone)
            for (phone,) in (
                db.query(Lead.full_phone)
                .filter(Lead.is_marketplace.is_(True), Lead.sale_available.is_(True), Lead.status == "available")
                .all()
            )
            if _digits(phone)
        }

    label = (campaign or "").strip()[:120]
    added = 0
    skipped: list[dict] = []
    seen: set[str] = set()
    now = datetime.now(timezone.utc).isoformat()

    for index, row in enumerate(rows, start=2):
        phone = _digits(row["phone"])
        if not row["name"]:
            skipped.append({"row": index, "reason": "Name is missing"})
            continue
        if len(phone) != 10:
            skipped.append({"row": index, "reason": "Phone must be 10 digits"})
            continue
        if not row["city"]:
            skipped.append({"row": index, "reason": "City is missing"})
            continue
        product = _product(row["product"])
        if not product:
            skipped.append({"row": index, "reason": "Product is required. Use a RupeeDial product such as personal-loan, home-loan, msme-loan, health-insurance, or mutual-funds."})
            continue
        if phone in seen:
            skipped.append({"row": index, "reason": "This phone is repeated in the file"})
            continue
        if phone in owned_phones:
            skipped.append({"row": index, "reason": "This phone is already in your leads"})
            continue
        if publish and phone in board_phones:
            skipped.append({"row": index, "reason": "This phone is already on the leadboard"})
            continue
        seen.add(phone)
        category, subtype, loan_type = product
        on_board = bool(publish)
        lead = Lead(
            applicant_name=row["name"][:200],
            full_phone=normalize_phone(phone),
            masked_phone=mask_phone(phone),
            email=row["email"][:255] or None,
            city=row["city"][:120],
            loan_amount=_money(row["loan_amount"]),
            monthly_income=_money(row["monthly_income"]) or None,
            employment_type=row["employment"][:80] or None,
            loan_type=loan_type[:40],
            product_category=category,
            product_subtype=subtype,
            status="available" if on_board else "sold",
            score="warm",
            price=default_lead_price(category) if on_board else 0,
            source="upload",
            utm_source=user.role,
            utm_medium="sheet",
            utm_campaign=label or None,
            is_marketplace=on_board,
            sale_available=on_board,
            phone_verified=False,
            product_details={"origin": "upload", "campaign": label, "uploaded_by": str(user.id)},
            quality_factors={},
        )
        db.add(lead)
        db.flush()
        if not on_board:
            db.add(
                LeadPurchase(
                    lead_id=lead.id,
                    buyer_user_id=user.id,
                    price_paid=0,
                    pipeline_stage="new",
                    notes=[{"at": now, "text": "Uploaded from a sheet", "by": user.email, "kind": "system"}],
                )
            )
            owned_phones.add(phone)
        else:
            board_phones.add(phone)
        added += 1

    db.commit()
    return {
        "added": added,
        "skipped": skipped,
        "published": bool(publish),
        "campaign": label,
        "source": "upload",
    }
