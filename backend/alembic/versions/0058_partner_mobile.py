"""Partner contests, marketing assets, support tickets, and notification preferences."""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB, UUID

revision: str = "0058_partner_mobile"
down_revision: Union[str, None] = "0057_auth_sessions"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "partner_contests",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("slug", sa.String(80), nullable=False),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("status", sa.String(20), nullable=False, server_default="draft"),
        sa.Column("start_on", sa.String(10), nullable=False, server_default=""),
        sa.Column("end_on", sa.String(10), nullable=False, server_default=""),
        sa.Column("products", JSONB, nullable=False, server_default=sa.text("'[]'::jsonb")),
        sa.Column("terms", sa.Text(), nullable=False, server_default=""),
        sa.Column("created_by", UUID(as_uuid=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("ix_partner_contests_slug", "partner_contests", ["slug"], unique=True)
    op.create_index("ix_partner_contests_status", "partner_contests", ["status"])

    op.create_table(
        "contest_slabs",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("contest_id", UUID(as_uuid=True), nullable=False),
        sa.Column("label", sa.String(120), nullable=False, server_default=""),
        sa.Column("metric", sa.String(40), nullable=False, server_default="disbursement_amount"),
        sa.Column("target_value", sa.Numeric(14, 2), nullable=False, server_default="0"),
        sa.Column("reward_title", sa.String(160), nullable=False, server_default=""),
        sa.Column("reward_destination", sa.String(160), nullable=False, server_default=""),
        sa.Column("voucher_code", sa.String(80), nullable=False, server_default=""),
        sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
    )
    op.create_index("ix_contest_slabs_contest_id", "contest_slabs", ["contest_id"])

    op.create_table(
        "marketing_assets",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("kind", sa.String(40), nullable=False),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("product", sa.String(80), nullable=False, server_default=""),
        sa.Column("body", sa.Text(), nullable=False, server_default=""),
        sa.Column("file_url", sa.String(500), nullable=False, server_default=""),
        sa.Column("approved", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("created_by", UUID(as_uuid=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("ix_marketing_assets_kind", "marketing_assets", ["kind"])
    op.create_index("ix_marketing_assets_approved", "marketing_assets", ["approved"])

    op.create_table(
        "support_tickets",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("user_id", UUID(as_uuid=True), nullable=False),
        sa.Column("subject", sa.String(200), nullable=False),
        sa.Column("body", sa.Text(), nullable=False, server_default=""),
        sa.Column("status", sa.String(20), nullable=False, server_default="open"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("ix_support_tickets_user_id", "support_tickets", ["user_id"])
    op.create_index("ix_support_tickets_status", "support_tickets", ["status"])

    op.create_table(
        "notification_preferences",
        sa.Column("user_id", UUID(as_uuid=True), primary_key=True),
        sa.Column("leads", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("cases", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("payouts", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("contests", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("marketing", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )


def downgrade() -> None:
    op.drop_table("notification_preferences")
    op.drop_index("ix_support_tickets_status", table_name="support_tickets")
    op.drop_index("ix_support_tickets_user_id", table_name="support_tickets")
    op.drop_table("support_tickets")
    op.drop_index("ix_marketing_assets_approved", table_name="marketing_assets")
    op.drop_index("ix_marketing_assets_kind", table_name="marketing_assets")
    op.drop_table("marketing_assets")
    op.drop_index("ix_contest_slabs_contest_id", table_name="contest_slabs")
    op.drop_table("contest_slabs")
    op.drop_index("ix_partner_contests_status", table_name="partner_contests")
    op.drop_index("ix_partner_contests_slug", table_name="partner_contests")
    op.drop_table("partner_contests")
