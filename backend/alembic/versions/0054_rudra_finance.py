"""RUDRA expense ledger, forecasts, MIS reports and JFM 2027 pilot."""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB, UUID

revision: str = "0054_rudra_finance"
down_revision: Union[str, None] = "0053_rudra_workflows"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "rudra_expenses",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("category", sa.String(40), nullable=False),
        sa.Column("amount", sa.Float(), nullable=False, server_default="0"),
        sa.Column("spent_on", sa.Date(), nullable=False),
        sa.Column("channel", sa.String(40), nullable=False, server_default="unclassified"),
        sa.Column("product", sa.String(40), nullable=False, server_default=""),
        sa.Column("campaign_id", UUID(as_uuid=True), nullable=True),
        sa.Column("note", sa.String(240), nullable=False, server_default=""),
        sa.Column("status", sa.String(20), nullable=False, server_default="pending"),
        sa.Column("data_origin", sa.String(20), nullable=False, server_default="manual"),
        sa.Column("created_by", UUID(as_uuid=True), nullable=True),
        sa.Column("reviewed_by", UUID(as_uuid=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("ix_rudra_expenses_category", "rudra_expenses", ["category"])
    op.create_index("ix_rudra_expenses_status", "rudra_expenses", ["status"])
    op.create_index("ix_rudra_expenses_spent_on", "rudra_expenses", ["spent_on"])

    op.create_table(
        "rudra_clawbacks",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("case_id", UUID(as_uuid=True), nullable=True),
        sa.Column("amount", sa.Float(), nullable=False, server_default="0"),
        sa.Column("reason", sa.String(240), nullable=False, server_default=""),
        sa.Column("status", sa.String(20), nullable=False, server_default="open"),
        sa.Column("created_by", UUID(as_uuid=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )

    op.create_table(
        "rudra_budgets",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("period", sa.String(20), nullable=False),
        sa.Column("category", sa.String(40), nullable=False),
        sa.Column("amount", sa.Float(), nullable=False, server_default="0"),
        sa.UniqueConstraint("period", "category", name="uq_rudra_budgets_period_category"),
    )

    op.create_table(
        "rudra_pilot",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("name", sa.String(80), nullable=False, server_default="JFM 2027"),
        sa.Column("start_on", sa.Date(), nullable=False),
        sa.Column("end_on", sa.Date(), nullable=False),
        sa.Column("products", JSONB, nullable=False, server_default=sa.text("'[]'::jsonb")),
        sa.Column("targets", JSONB, nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )

    op.create_table(
        "rudra_reports",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("kind", sa.String(40), nullable=False),
        sa.Column("period", sa.String(20), nullable=False, server_default=""),
        sa.Column("payload", JSONB, nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("created_by", UUID(as_uuid=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("ix_rudra_reports_kind", "rudra_reports", ["kind"])


def downgrade() -> None:
    op.drop_index("ix_rudra_reports_kind", table_name="rudra_reports")
    op.drop_table("rudra_reports")
    op.drop_table("rudra_pilot")
    op.drop_table("rudra_budgets")
    op.drop_table("rudra_clawbacks")
    op.drop_index("ix_rudra_expenses_spent_on", table_name="rudra_expenses")
    op.drop_index("ix_rudra_expenses_status", table_name="rudra_expenses")
    op.drop_index("ix_rudra_expenses_category", table_name="rudra_expenses")
    op.drop_table("rudra_expenses")
