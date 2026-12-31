"""RUDRA telecalling desk, WhatsApp workflow and disabled provider adapters."""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB, UUID

revision: str = "0055_rudra_comms"
down_revision: Union[str, None] = "0054_rudra_finance"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "rudra_call_scripts",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("product", sa.String(40), nullable=False),
        sa.Column("title", sa.String(160), nullable=False),
        sa.Column("body", sa.Text(), nullable=False, server_default=""),
        sa.Column("status", sa.String(20), nullable=False, server_default="approved"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("ix_rudra_call_scripts_product", "rudra_call_scripts", ["product"])

    op.create_table(
        "rudra_call_logs",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("lead_id", UUID(as_uuid=True), nullable=False),
        sa.Column("caller_user_id", UUID(as_uuid=True), nullable=True),
        sa.Column("kind", sa.String(20), nullable=False, server_default="manual"),
        sa.Column("disposition", sa.String(40), nullable=False, server_default=""),
        sa.Column("interest", sa.String(20), nullable=False, server_default=""),
        sa.Column("note", sa.String(400), nullable=False, server_default=""),
        sa.Column("callback_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("placed", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("provider_called", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("created_by", UUID(as_uuid=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("ix_rudra_call_logs_lead_id", "rudra_call_logs", ["lead_id"])
    op.create_index("ix_rudra_call_logs_caller_user_id", "rudra_call_logs", ["caller_user_id"])

    op.create_table(
        "rudra_wa_templates",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("kind", sa.String(40), nullable=False),
        sa.Column("product", sa.String(40), nullable=False, server_default=""),
        sa.Column("title", sa.String(160), nullable=False),
        sa.Column("body", sa.Text(), nullable=False, server_default=""),
        sa.Column("status", sa.String(20), nullable=False, server_default="draft"),
        sa.Column("created_by", UUID(as_uuid=True), nullable=True),
        sa.Column("reviewed_by", UUID(as_uuid=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("ix_rudra_wa_templates_kind", "rudra_wa_templates", ["kind"])
    op.create_index("ix_rudra_wa_templates_status", "rudra_wa_templates", ["status"])

    op.create_table(
        "rudra_wa_messages",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("lead_id", UUID(as_uuid=True), nullable=True),
        sa.Column("template_id", UUID(as_uuid=True), nullable=True),
        sa.Column("kind", sa.String(40), nullable=False, server_default="manual"),
        sa.Column("body", sa.Text(), nullable=False, server_default=""),
        sa.Column("status", sa.String(20), nullable=False, server_default="draft"),
        sa.Column("consent", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("copied", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("sent", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("provider_called", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("created_by", UUID(as_uuid=True), nullable=True),
        sa.Column("reviewed_by", UUID(as_uuid=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("ix_rudra_wa_messages_status", "rudra_wa_messages", ["status"])
    op.create_index("ix_rudra_wa_messages_lead_id", "rudra_wa_messages", ["lead_id"])


def downgrade() -> None:
    op.drop_index("ix_rudra_wa_messages_lead_id", table_name="rudra_wa_messages")
    op.drop_index("ix_rudra_wa_messages_status", table_name="rudra_wa_messages")
    op.drop_table("rudra_wa_messages")
    op.drop_index("ix_rudra_wa_templates_status", table_name="rudra_wa_templates")
    op.drop_index("ix_rudra_wa_templates_kind", table_name="rudra_wa_templates")
    op.drop_table("rudra_wa_templates")
    op.drop_index("ix_rudra_call_logs_caller_user_id", table_name="rudra_call_logs")
    op.drop_index("ix_rudra_call_logs_lead_id", table_name="rudra_call_logs")
    op.drop_table("rudra_call_logs")
    op.drop_index("ix_rudra_call_scripts_product", table_name="rudra_call_scripts")
    op.drop_table("rudra_call_scripts")
