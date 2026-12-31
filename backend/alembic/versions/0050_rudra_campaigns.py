"""RUDRA campaign desk, Meta webhook events, spend and sync history."""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB, UUID

revision: str = "0050_rudra_campaigns"
down_revision: Union[str, None] = "0049_rudra_engine"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "rudra_campaigns",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("name", sa.String(160), nullable=False),
        sa.Column("product", sa.String(40), nullable=False, server_default="lap"),
        sa.Column("platform", sa.String(40), nullable=False, server_default="manual"),
        sa.Column("status", sa.String(30), nullable=False, server_default="draft"),
        sa.Column("campaign_ext_id", sa.String(80), nullable=False, server_default=""),
        sa.Column("adset_id", sa.String(80), nullable=False, server_default=""),
        sa.Column("ad_id", sa.String(80), nullable=False, server_default=""),
        sa.Column("lead_source", sa.String(80), nullable=False, server_default="rudra_campaign"),
        sa.Column("budget", sa.Numeric(14, 2), nullable=False, server_default="0"),
        sa.Column("target_leads", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("target_cpl", sa.Numeric(14, 2), nullable=False, server_default="0"),
        sa.Column("creative_brief", sa.Text(), nullable=False, server_default=""),
        sa.Column("impressions", sa.Integer(), nullable=True),
        sa.Column("clicks", sa.Integer(), nullable=True),
        sa.Column("impressions_source", sa.String(20), nullable=False, server_default="unavailable"),
        sa.Column("clicks_source", sa.String(20), nullable=False, server_default="unavailable"),
        sa.Column("spend_source", sa.String(20), nullable=False, server_default="unavailable"),
        sa.Column("created_by", UUID(as_uuid=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("ix_rudra_campaigns_product", "rudra_campaigns", ["product"])
    op.create_index("ix_rudra_campaigns_status", "rudra_campaigns", ["status"])

    op.create_table(
        "rudra_campaign_leads",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("campaign_id", UUID(as_uuid=True), nullable=False),
        sa.Column("lead_id", UUID(as_uuid=True), nullable=False),
        sa.Column("platform", sa.String(40), nullable=False, server_default="manual"),
        sa.Column("campaign_ext_id", sa.String(80), nullable=False, server_default=""),
        sa.Column("adset_id", sa.String(80), nullable=False, server_default=""),
        sa.Column("ad_id", sa.String(80), nullable=False, server_default=""),
        sa.Column("leadgen_id", sa.String(80), nullable=False, server_default=""),
        sa.Column("consent", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("consent_source", sa.String(40), nullable=False, server_default="manual"),
        sa.Column("data_origin", sa.String(20), nullable=False, server_default="manual"),
        sa.Column("duplicate", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.UniqueConstraint("campaign_id", "lead_id", name="uq_rudra_campaign_leads_campaign_lead"),
    )
    op.create_index("ix_rudra_campaign_leads_campaign_id", "rudra_campaign_leads", ["campaign_id"])
    op.create_index("ix_rudra_campaign_leads_lead_id", "rudra_campaign_leads", ["lead_id"])
    op.create_index("ix_rudra_campaign_leads_leadgen_id", "rudra_campaign_leads", ["leadgen_id"])

    op.create_table(
        "rudra_campaign_expenses",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("campaign_id", UUID(as_uuid=True), nullable=False),
        sa.Column("amount", sa.Numeric(14, 2), nullable=False),
        sa.Column("spent_on", sa.Date(), nullable=False),
        sa.Column("note", sa.String(240), nullable=False, server_default=""),
        sa.Column("data_origin", sa.String(20), nullable=False, server_default="manual"),
        sa.Column("created_by", UUID(as_uuid=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("ix_rudra_campaign_expenses_campaign_id", "rudra_campaign_expenses", ["campaign_id"])

    op.create_table(
        "rudra_meta_events",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("event_key", sa.String(160), nullable=False),
        sa.Column("platform", sa.String(40), nullable=False),
        sa.Column("status", sa.String(30), nullable=False, server_default="received"),
        sa.Column("payload", JSONB, nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("campaign_ext_id", sa.String(80), nullable=False, server_default=""),
        sa.Column("adset_id", sa.String(80), nullable=False, server_default=""),
        sa.Column("ad_id", sa.String(80), nullable=False, server_default=""),
        sa.Column("leadgen_id", sa.String(80), nullable=False, server_default=""),
        sa.Column("retry_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("last_error", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("processed_at", sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint("event_key", name="uq_rudra_meta_events_event_key"),
    )
    op.create_index("ix_rudra_meta_events_status", "rudra_meta_events", ["status"])

    op.create_table(
        "rudra_sync_runs",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("kind", sa.String(40), nullable=False),
        sa.Column("status", sa.String(30), nullable=False),
        sa.Column("detail", JSONB, nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )


def downgrade() -> None:
    op.drop_table("rudra_sync_runs")
    op.drop_index("ix_rudra_meta_events_status", table_name="rudra_meta_events")
    op.drop_table("rudra_meta_events")
    op.drop_index("ix_rudra_campaign_expenses_campaign_id", table_name="rudra_campaign_expenses")
    op.drop_table("rudra_campaign_expenses")
    op.drop_index("ix_rudra_campaign_leads_leadgen_id", table_name="rudra_campaign_leads")
    op.drop_index("ix_rudra_campaign_leads_lead_id", table_name="rudra_campaign_leads")
    op.drop_index("ix_rudra_campaign_leads_campaign_id", table_name="rudra_campaign_leads")
    op.drop_table("rudra_campaign_leads")
    op.drop_index("ix_rudra_campaigns_status", table_name="rudra_campaigns")
    op.drop_index("ix_rudra_campaigns_product", table_name="rudra_campaigns")
    op.drop_table("rudra_campaigns")
