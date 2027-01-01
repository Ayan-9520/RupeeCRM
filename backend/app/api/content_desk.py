"""Admin publishing for academy, catalogue, marketing updates, and announcements."""

from __future__ import annotations

from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models import AcademyCourse, CatalogueProduct, CrmAnnouncement, User
from app.services.content_sync import course_payload, ensure_academy, ensure_products, product_payload

router = APIRouter(tags=["content-desk"])
ADMIN_ROLES = {"admin", "ceo", "super_admin"}
AUDIENCES = {"all", "partner", "employee", "customer"}
ROLE_AUDIENCE = {
    "dsa": "partner",
    "affiliate": "partner",
    "caller": "employee",
    "coordinator": "employee",
    "customer": "customer",
}


class CoursePatch(BaseModel):
    title: str | None = Field(default=None, min_length=3, max_length=200)
    tagline: str | None = None
    published: bool | None = None


class ProductPatch(BaseModel):
    name: str | None = Field(default=None, min_length=3, max_length=120)
    benefits: list[str] | None = None
    risks: list[str] | None = None
    published: bool | None = None


class AnnouncementIn(BaseModel):
    title: str = Field(min_length=3, max_length=200)
    body: str = ""
    audience: str = "all"
    published: bool = False


def require_admin(user: User = Depends(get_current_user)) -> User:
    if user.role not in ADMIN_ROLES:
        raise HTTPException(status_code=403, detail="Admin only")
    return user


def _audience_for(user: User) -> str | None:
    if user.role in ADMIN_ROLES:
        return "admin"
    return ROLE_AUDIENCE.get(user.role)


def _announcement_out(row: CrmAnnouncement) -> dict:
    return {
        "id": str(row.id),
        "title": row.title,
        "body": row.body,
        "audience": row.audience,
        "published": row.published,
        "created_at": row.created_at.isoformat() if row.created_at else None,
    }


@router.get("/api/learn/admin/courses")
def admin_courses(db: Session = Depends(get_db), user: User = Depends(require_admin)) -> dict:
    ensure_academy(db)
    rows = db.query(AcademyCourse).order_by(AcademyCourse.title.asc()).all()
    return {"items": [course_payload(row) for row in rows]}


@router.put("/api/learn/admin/courses/{slug}")
def update_course(slug: str, body: CoursePatch, db: Session = Depends(get_db), user: User = Depends(require_admin)) -> dict:
    ensure_academy(db)
    row = db.query(AcademyCourse).filter(AcademyCourse.slug == slug).first()
    if not row:
        raise HTTPException(status_code=404, detail="Course not found")
    if body.title is not None:
        row.title = body.title.strip()
    if body.tagline is not None:
        row.tagline = body.tagline.strip()
    if body.published is not None:
        row.published = body.published
    db.commit()
    db.refresh(row)
    return course_payload(row)


@router.get("/api/catalogue/products")
def admin_products(db: Session = Depends(get_db), user: User = Depends(require_admin)) -> dict:
    ensure_products(db)
    rows = db.query(CatalogueProduct).order_by(CatalogueProduct.sort_order.asc()).all()
    return {"items": [product_payload(row) for row in rows]}


@router.put("/api/catalogue/products/{slug}")
def update_product(slug: str, body: ProductPatch, db: Session = Depends(get_db), user: User = Depends(require_admin)) -> dict:
    ensure_products(db)
    row = db.query(CatalogueProduct).filter(CatalogueProduct.slug == slug).first()
    if not row:
        raise HTTPException(status_code=404, detail="Product not found")
    if body.name is not None:
        row.name = body.name.strip()
    if body.benefits is not None:
        row.benefits = body.benefits
    if body.risks is not None:
        row.risks = body.risks
    if body.published is not None:
        row.published = body.published
    db.commit()
    db.refresh(row)
    return product_payload(row)


@router.get("/api/announcements")
def list_announcements(db: Session = Depends(get_db), user: User = Depends(get_current_user)) -> dict:
    audience = _audience_for(user)
    if not audience:
        raise HTTPException(status_code=403, detail="Not allowed")
    query = db.query(CrmAnnouncement)
    if audience != "admin":
        query = query.filter(CrmAnnouncement.published.is_(True), CrmAnnouncement.audience.in_(("all", audience)))
    rows = query.order_by(CrmAnnouncement.created_at.desc()).limit(50).all()
    return {"items": [_announcement_out(row) for row in rows]}


@router.post("/api/announcements")
def create_announcement(body: AnnouncementIn, db: Session = Depends(get_db), user: User = Depends(require_admin)) -> dict:
    audience = body.audience if body.audience in AUDIENCES else "all"
    row = CrmAnnouncement(
        id=uuid4(),
        title=body.title.strip(),
        body=body.body.strip(),
        audience=audience,
        published=body.published,
        created_by=user.id,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return _announcement_out(row)


@router.put("/api/announcements/{announcement_id}")
def update_announcement(
    announcement_id: UUID,
    body: AnnouncementIn,
    db: Session = Depends(get_db),
    user: User = Depends(require_admin),
) -> dict:
    row = db.query(CrmAnnouncement).filter(CrmAnnouncement.id == announcement_id).first()
    if not row:
        raise HTTPException(status_code=404, detail="Announcement not found")
    row.title = body.title.strip()
    row.body = body.body.strip()
    row.audience = body.audience if body.audience in AUDIENCES else row.audience
    row.published = body.published
    db.commit()
    db.refresh(row)
    return _announcement_out(row)
