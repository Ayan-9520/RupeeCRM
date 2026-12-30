"""RUDRA task queue, approvals, audit and control settings. Does not change CRM money tables."""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB, UUID

revision: str = "0047_rudra_ops"
down_revision: Union[str, None] = "0046_scheme_targets"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "rudra_settings",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("mode", sa.String(20), nullable=False, server_default="supervised"),
        sa.Column("paused", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("updated_by", UUID(as_uuid=True), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_table(
        "rudra_tasks",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("command_text", sa.Text(), nullable=False),
        sa.Column("intent", sa.String(60), nullable=False),
        sa.Column("agent_id", sa.String(40), nullable=False),
        sa.Column("channel", sa.String(40), nullable=False, server_default="company"),
        sa.Column("status", sa.String(30), nullable=False, server_default="queued"),
        sa.Column("requires_approval", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("approval_id", UUID(as_uuid=True), nullable=True),
        sa.Column("result", JSONB, nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("error", sa.Text(), nullable=True),
        sa.Column("retry_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("cost_units", sa.Numeric(12, 4), nullable=False, server_default="0"),
        sa.Column("created_by", UUID(as_uuid=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_rudra_tasks_status", "rudra_tasks", ["status"])
    op.create_table(
        "rudra_approvals",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("task_id", UUID(as_uuid=True), nullable=True),
        sa.Column("action_type", sa.String(60), nullable=False),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("status", sa.String(20), nullable=False, server_default="pending"),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column("requested_by", UUID(as_uuid=True), nullable=True),
        sa.Column("decided_by", UUID(as_uuid=True), nullable=True),
        sa.Column("decided_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("execution_result", JSONB, nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("ix_rudra_approvals_status", "rudra_approvals", ["status"])
    op.create_table(
        "rudra_audit",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("actor_user_id", UUID(as_uuid=True), nullable=True),
        sa.Column("action", sa.String(80), nullable=False),
        sa.Column("entity_type", sa.String(40), nullable=True),
        sa.Column("entity_id", sa.String(80), nullable=True),
        sa.Column("detail", JSONB, nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("ix_rudra_audit_created", "rudra_audit", ["created_at"])


def downgrade() -> None:
    op.drop_index("ix_rudra_audit_created", table_name="rudra_audit")
    op.drop_table("rudra_audit")
    op.drop_index("ix_rudra_approvals_status", table_name="rudra_approvals")
    op.drop_table("rudra_approvals")
    op.drop_index("ix_rudra_tasks_status", table_name="rudra_tasks")
    op.drop_table("rudra_tasks")
    op.drop_table("rudra_settings")
