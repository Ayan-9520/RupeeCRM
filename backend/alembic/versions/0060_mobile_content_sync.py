"""Academy courses, customer catalogue products, and CRM announcements."""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB, UUID

revision: str = "0060_mobile_content_sync"
down_revision: Union[str, None] = "0059_mobile_hrms_privacy"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "academy_courses",
        sa.Column("slug", sa.String(80), primary_key=True),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("tagline", sa.Text(), nullable=False, server_default=""),
        sa.Column("category", sa.String(40), nullable=False, server_default="loan"),
        sa.Column("product", sa.String(80), nullable=False, server_default=""),
        sa.Column("badge", sa.String(80), nullable=False, server_default=""),
        sa.Column("points", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("modules", JSONB, nullable=False, server_default=sa.text("'[]'::jsonb")),
        sa.Column("published", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("ix_academy_courses_published", "academy_courses", ["published"])

    op.create_table(
        "catalogue_products",
        sa.Column("slug", sa.String(40), primary_key=True),
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column("benefits", JSONB, nullable=False, server_default=sa.text("'[]'::jsonb")),
        sa.Column("risks", JSONB, nullable=False, server_default=sa.text("'[]'::jsonb")),
        sa.Column("published", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("ix_catalogue_products_published", "catalogue_products", ["published"])

    op.create_table(
        "crm_announcements",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("body", sa.Text(), nullable=False, server_default=""),
        sa.Column("audience", sa.String(20), nullable=False, server_default="all"),
        sa.Column("published", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("created_by", UUID(as_uuid=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("ix_crm_announcements_audience", "crm_announcements", ["audience"])
    op.create_index("ix_crm_announcements_published", "crm_announcements", ["published"])


def downgrade() -> None:
    op.drop_index("ix_crm_announcements_published", table_name="crm_announcements")
    op.drop_index("ix_crm_announcements_audience", table_name="crm_announcements")
    op.drop_table("crm_announcements")
    op.drop_index("ix_catalogue_products_published", table_name="catalogue_products")
    op.drop_table("catalogue_products")
    op.drop_index("ix_academy_courses_published", table_name="academy_courses")
    op.drop_table("academy_courses")
