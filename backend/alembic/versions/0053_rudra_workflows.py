"""RUDRA Direct Business and DSA Business workflows."""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB, UUID

revision: str = "0053_rudra_workflows"
down_revision: Union[str, None] = "0052_rudra_credit"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "rudra_direct_files",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("lead_id", UUID(as_uuid=True), nullable=False),
        sa.Column("case_id", UUID(as_uuid=True), nullable=True),
        sa.Column("owner_user_id", UUID(as_uuid=True), nullable=True),
        sa.Column("stage", sa.String(40), nullable=False, server_default="received"),
        sa.Column("product", sa.String(40), nullable=False, server_default="lap"),
        sa.Column("eligibility_done", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("documents_done", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("matching_done", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("login_prepared", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("human_review", sa.String(20), nullable=False, server_default="pending"),
        sa.Column("external_submitted", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("revenue_amount", sa.Float(), nullable=False, server_default="0"),
        sa.Column("exception", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("exception_note", sa.Text(), nullable=False, server_default=""),
        sa.Column("stage_changed_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.UniqueConstraint("lead_id", name="uq_rudra_direct_files_lead_id"),
    )
    op.create_index("ix_rudra_direct_files_stage", "rudra_direct_files", ["stage"])

    op.create_table(
        "rudra_direct_events",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("file_id", UUID(as_uuid=True), nullable=False),
        sa.Column("action", sa.String(40), nullable=False),
        sa.Column("from_stage", sa.String(40), nullable=False, server_default=""),
        sa.Column("to_stage", sa.String(40), nullable=False, server_default=""),
        sa.Column("detail", JSONB, nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("actor_user_id", UUID(as_uuid=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("ix_rudra_direct_events_file_id", "rudra_direct_events", ["file_id"])

    op.create_table(
        "rudra_direct_tasks",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("file_id", UUID(as_uuid=True), nullable=False),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("stage", sa.String(40), nullable=False, server_default=""),
        sa.Column("status", sa.String(20), nullable=False, server_default="pending"),
        sa.Column("owner_user_id", UUID(as_uuid=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("ix_rudra_direct_tasks_file_id", "rudra_direct_tasks", ["file_id"])

    op.create_table(
        "rudra_partner_ops",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("application_id", UUID(as_uuid=True), nullable=False),
        sa.Column("checklist", JSONB, nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("agreement_status", sa.String(40), nullable=False, server_default="pending"),
        sa.Column("training_status", sa.String(40), nullable=False, server_default="pending"),
        sa.Column("assessment_score", sa.Integer(), nullable=True),
        sa.Column("activation_requested", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("support_note", sa.Text(), nullable=False, server_default=""),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.UniqueConstraint("application_id", name="uq_rudra_partner_ops_application_id"),
    )


def downgrade() -> None:
    op.drop_table("rudra_partner_ops")
    op.drop_index("ix_rudra_direct_tasks_file_id", table_name="rudra_direct_tasks")
    op.drop_table("rudra_direct_tasks")
    op.drop_index("ix_rudra_direct_events_file_id", table_name="rudra_direct_events")
    op.drop_table("rudra_direct_events")
    op.drop_index("ix_rudra_direct_files_stage", table_name="rudra_direct_files")
    op.drop_table("rudra_direct_files")
