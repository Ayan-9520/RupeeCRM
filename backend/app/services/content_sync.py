"""Seed and read CRM-published mobile content from the shared database."""

from __future__ import annotations

from sqlalchemy.orm import Session

from app.models import AcademyCourse, CatalogueProduct
from app.services.course_library import course_out, list_courses as catalog

DEFAULT_PRODUCTS = (
    {
        "slug": "lap",
        "name": "Loan Against Property",
        "benefits": ["Higher ticket size against eligible property", "Longer tenure options depending on lender policy"],
        "risks": ["Property can be at risk if repayments fail", "Approval, rate, and LTV stay with the lender"],
        "sort_order": 1,
    },
    {
        "slug": "used-car",
        "name": "Used Car Loan",
        "benefits": ["Finance against an eligible used vehicle", "Tenure depends on vehicle age and lender rules"],
        "risks": ["Vehicle age and RC status can reduce eligibility", "Approval is never guaranteed"],
        "sort_order": 2,
    },
)


def ensure_academy(db: Session) -> None:
    existing = {row[0] for row in db.query(AcademyCourse.slug).all()}
    added = False
    for item in catalog():
        if not item or item["slug"] in existing:
            continue
        db.add(
            AcademyCourse(
                slug=item["slug"],
                title=item["title"],
                tagline=item["tagline"],
                category=item["category"],
                product=item["product"],
                badge=item["badge"],
                points=int(item["points"] or 0),
                modules=item["modules"],
                published=True,
            )
        )
        added = True
    if "grand-reward-challenge-2027" not in existing:
        db.add(
            AcademyCourse(
                slug="grand-reward-challenge-2027",
                title="Grand Reward Challenge 2027",
                tagline="Contest explanation, qualification rules, PDD and FAQs.",
                category="contest",
                product="contest",
                badge="Contest Ready",
                points=20,
                modules=[
                    {"title": "Contest explanation", "body": "The Grand Reward Challenge tracks eligible partner disbursal after authorized publish."},
                    {"title": "Qualification rules", "body": "Qualification uses CRM disbursement records and the published slab targets."},
                    {"title": "Product training", "body": "Secured loans and used-car loans stay on their own contest tracks."},
                    {"title": "PDD requirements", "body": "Pending PDD files must be cleared before final qualification."},
                    {"title": "FAQs", "body": "Winners are never auto-approved. Travel is not booked from this lesson."},
                ],
                published=True,
            )
        )
        added = True
    if added:
        db.commit()


def course_payload(row: AcademyCourse) -> dict:
    fallback = course_out(row.slug) or {}
    modules = row.modules or fallback.get("modules") or []
    return {
        "slug": row.slug,
        "title": row.title,
        "badge": row.badge or fallback.get("badge") or "",
        "points": row.points or fallback.get("points") or 0,
        "tagline": row.tagline,
        "summary": row.tagline,
        "category": row.category,
        "product": row.product,
        "modules": modules,
        "video_mode": "in_app_lesson",
        "published": row.published,
    }


def published_courses(db: Session) -> list[dict]:
    ensure_academy(db)
    rows = db.query(AcademyCourse).filter(AcademyCourse.published.is_(True)).order_by(AcademyCourse.title.asc()).all()
    return [course_payload(row) for row in rows]


def published_course(db: Session, slug: str) -> dict | None:
    ensure_academy(db)
    row = db.query(AcademyCourse).filter(AcademyCourse.slug == slug).first()
    if not row or not row.published:
        return None
    return course_payload(row)


def ensure_products(db: Session) -> None:
    existing = {row[0] for row in db.query(CatalogueProduct.slug).all()}
    added = False
    for item in DEFAULT_PRODUCTS:
        if item["slug"] in existing:
            continue
        db.add(
            CatalogueProduct(
                slug=item["slug"],
                name=item["name"],
                benefits=item["benefits"],
                risks=item["risks"],
                published=True,
                sort_order=item["sort_order"],
            )
        )
        added = True
    if added:
        db.commit()


def product_payload(row: CatalogueProduct) -> dict:
    return {
        "id": row.slug,
        "name": row.name,
        "benefits": row.benefits or [],
        "risks": row.risks or [],
        "published": row.published,
    }


def published_products(db: Session) -> list[dict]:
    ensure_products(db)
    rows = (
        db.query(CatalogueProduct)
        .filter(CatalogueProduct.published.is_(True))
        .order_by(CatalogueProduct.sort_order.asc(), CatalogueProduct.name.asc())
        .all()
    )
    return [product_payload(row) for row in rows]
