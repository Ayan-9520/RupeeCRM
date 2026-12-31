"""RUDRA lead desk, knowledge engine, conversation memory and chatbot."""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB, UUID

revision: str = "0051_rudra_leads_knowledge"
down_revision: Union[str, None] = "0050_rudra_campaigns"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "rudra_lead_ops",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("lead_id", UUID(as_uuid=True), nullable=False),
        sa.Column("owner_user_id", UUID(as_uuid=True), nullable=True),
        sa.Column("assigned_user_id", UUID(as_uuid=True), nullable=True),
        sa.Column("consent", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("consent_source", sa.String(40), nullable=False, server_default=""),
        sa.Column("opt_out", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("opt_out_reason", sa.String(200), nullable=False, server_default=""),
        sa.Column("followup_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("score_points", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("score_label", sa.String(20), nullable=False, server_default="cold"),
        sa.Column("score_factors", JSONB, nullable=False, server_default=sa.text("'[]'::jsonb")),
        sa.Column("product_class", sa.String(40), nullable=False, server_default=""),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.UniqueConstraint("lead_id", name="uq_rudra_lead_ops_lead_id"),
    )
    op.create_index("ix_rudra_lead_ops_assigned_user_id", "rudra_lead_ops", ["assigned_user_id"])

    op.create_table(
        "rudra_lead_events",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("lead_id", UUID(as_uuid=True), nullable=False),
        sa.Column("action", sa.String(40), nullable=False),
        sa.Column("detail", JSONB, nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("actor_user_id", UUID(as_uuid=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("ix_rudra_lead_events_lead_id", "rudra_lead_events", ["lead_id"])

    op.create_table(
        "rudra_lead_tasks",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("lead_id", UUID(as_uuid=True), nullable=False),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("status", sa.String(20), nullable=False, server_default="pending"),
        sa.Column("assigned_user_id", UUID(as_uuid=True), nullable=True),
        sa.Column("due_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_by", UUID(as_uuid=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("ix_rudra_lead_tasks_lead_id", "rudra_lead_tasks", ["lead_id"])

    op.create_table(
        "rudra_knowledge",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("product", sa.String(40), nullable=False, server_default="lap"),
        sa.Column("category", sa.String(60), nullable=False),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("body", sa.Text(), nullable=False, server_default=""),
        sa.Column("tags", JSONB, nullable=False, server_default=sa.text("'[]'::jsonb")),
        sa.Column("source_ref", sa.String(240), nullable=False, server_default=""),
        sa.Column("status", sa.String(20), nullable=False, server_default="draft"),
        sa.Column("version", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("effective_from", sa.Date(), nullable=True),
        sa.Column("effective_to", sa.Date(), nullable=True),
        sa.Column("approved_by", UUID(as_uuid=True), nullable=True),
        sa.Column("created_by", UUID(as_uuid=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("ix_rudra_knowledge_product", "rudra_knowledge", ["product"])
    op.create_index("ix_rudra_knowledge_status", "rudra_knowledge", ["status"])
    op.execute("CREATE INDEX ix_rudra_knowledge_fts ON rudra_knowledge USING GIN (to_tsvector('simple', coalesce(title, '') || ' ' || coalesce(body, '')))")

    op.create_table(
        "rudra_knowledge_versions",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("article_id", UUID(as_uuid=True), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("body", sa.Text(), nullable=False, server_default=""),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("ix_rudra_knowledge_versions_article_id", "rudra_knowledge_versions", ["article_id"])

    op.create_table(
        "rudra_conversations",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("channel", sa.String(40), nullable=False, server_default="chatbot"),
        sa.Column("language", sa.String(20), nullable=False, server_default="en"),
        sa.Column("phone", sa.String(30), nullable=False, server_default=""),
        sa.Column("lead_id", UUID(as_uuid=True), nullable=True),
        sa.Column("consent", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("opt_out", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("product", sa.String(40), nullable=False, server_default=""),
        sa.Column("summary", sa.Text(), nullable=False, server_default=""),
        sa.Column("escalated", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("ix_rudra_conversations_phone", "rudra_conversations", ["phone"])

    op.create_table(
        "rudra_messages",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("conversation_id", UUID(as_uuid=True), nullable=False),
        sa.Column("role", sa.String(20), nullable=False),
        sa.Column("body", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("ix_rudra_messages_conversation_id", "rudra_messages", ["conversation_id"])

    op.create_table(
        "rudra_memory",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("phone", sa.String(30), nullable=False),
        sa.Column("lead_id", UUID(as_uuid=True), nullable=True),
        sa.Column("requirements", sa.Text(), nullable=False, server_default=""),
        sa.Column("product_preference", sa.String(40), nullable=False, server_default=""),
        sa.Column("pending_documents", JSONB, nullable=False, server_default=sa.text("'[]'::jsonb")),
        sa.Column("followup_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("preferences", JSONB, nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.UniqueConstraint("phone", name="uq_rudra_memory_phone"),
    )


def downgrade() -> None:
    op.drop_table("rudra_memory")
    op.drop_index("ix_rudra_messages_conversation_id", table_name="rudra_messages")
    op.drop_table("rudra_messages")
    op.drop_index("ix_rudra_conversations_phone", table_name="rudra_conversations")
    op.drop_table("rudra_conversations")
    op.drop_index("ix_rudra_knowledge_versions_article_id", table_name="rudra_knowledge_versions")
    op.drop_table("rudra_knowledge_versions")
    op.execute("DROP INDEX IF EXISTS ix_rudra_knowledge_fts")
    op.drop_index("ix_rudra_knowledge_status", table_name="rudra_knowledge")
    op.drop_index("ix_rudra_knowledge_product", table_name="rudra_knowledge")
    op.drop_table("rudra_knowledge")
    op.drop_index("ix_rudra_lead_tasks_lead_id", table_name="rudra_lead_tasks")
    op.drop_table("rudra_lead_tasks")
    op.drop_index("ix_rudra_lead_events_lead_id", table_name="rudra_lead_events")
    op.drop_table("rudra_lead_events")
    op.drop_index("ix_rudra_lead_ops_assigned_user_id", table_name="rudra_lead_ops")
    op.drop_table("rudra_lead_ops")
