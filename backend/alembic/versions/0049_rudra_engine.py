"""Persistent RUDRA engine, stored channel attribution, agents, schedules and handoffs."""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB, UUID

revision: str = "0049_rudra_engine"
down_revision: Union[str, None] = "0048_rudra_foundation"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

AGENTS = (
    ("campaign", "Campaign Agent"),
    ("lead", "Lead Agent"),
    ("calling", "Calling Agent"),
    ("loan", "Loan Processing Agent"),
    ("document", "Document Agent"),
    ("lender", "Lender Matching Agent"),
    ("login", "Login Desk Agent"),
    ("approval", "Approval Agent"),
    ("finance", "Finance Agent"),
    ("mis", "MIS Agent"),
)


def upgrade() -> None:
    op.add_column("leads", sa.Column("business_channel", sa.String(40), nullable=False, server_default="unclassified"))
    op.create_index("ix_leads_business_channel", "leads", ["business_channel"])
    op.add_column("loan_cases", sa.Column("business_channel", sa.String(40), nullable=False, server_default="unclassified"))
    op.create_index("ix_loan_cases_business_channel", "loan_cases", ["business_channel"])

    op.execute(
        """
        UPDATE leads SET business_channel = CASE
            WHEN lower(coalesce(source, '')) LIKE '%rudra%' THEN 'rudra_direct'
            WHEN lower(coalesce(source, '')) IN ('self', 'self business', 'direct', 'sales', 'human', 'zsm', 'asm') THEN 'human_direct'
            WHEN lower(coalesce(source, '')) IN ('partner_referral', 'connector', 'dsa', 'partner') THEN 'dsa_partner'
            ELSE 'unclassified'
        END
        """
    )
    op.execute(
        """
        UPDATE loan_cases SET business_channel = CASE
            WHEN lower(coalesce(lead_source, '')) LIKE '%rudra%' THEN 'rudra_direct'
            WHEN lower(coalesce(lead_source, '')) IN ('self', 'self business', 'direct', 'sales', 'human', 'zsm', 'asm') THEN 'human_direct'
            WHEN partner_user_id IS NOT NULL OR lower(coalesce(lead_source, '')) IN ('connector', 'dsa', 'partner') THEN 'dsa_partner'
            ELSE 'unclassified'
        END
        """
    )

    op.add_column("rudra_tasks", sa.Column("parent_task_id", UUID(as_uuid=True), nullable=True))
    op.add_column("rudra_tasks", sa.Column("handoff_from_agent", sa.String(40), nullable=True))
    op.add_column("rudra_tasks", sa.Column("queued_at", sa.DateTime(timezone=True), nullable=True))

    op.create_table(
        "rudra_agents",
        sa.Column("id", sa.String(40), primary_key=True),
        sa.Column("title", sa.String(80), nullable=False),
        sa.Column("enabled", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("status", sa.String(30), nullable=False, server_default="idle"),
        sa.Column("last_task_id", UUID(as_uuid=True), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_table(
        "rudra_schedules",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("name", sa.String(80), nullable=False, unique=True),
        sa.Column("intent", sa.String(60), nullable=False),
        sa.Column("command_text", sa.String(200), nullable=False),
        sa.Column("interval_minutes", sa.Integer(), nullable=False, server_default="1440"),
        sa.Column("enabled", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("last_run_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("next_run_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_table(
        "rudra_handoffs",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("from_task_id", UUID(as_uuid=True), nullable=False),
        sa.Column("to_task_id", UUID(as_uuid=True), nullable=False),
        sa.Column("from_agent", sa.String(40), nullable=False),
        sa.Column("to_agent", sa.String(40), nullable=False),
        sa.Column("reason", sa.String(200), nullable=False, server_default=""),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )

    for agent_id, title in AGENTS:
        op.execute(sa.text("INSERT INTO rudra_agents (id, title, enabled, status) VALUES (:id, :title, true, 'idle')").bindparams(id=agent_id, title=title))

    op.execute(
        """
        INSERT INTO rudra_schedules (id, name, intent, command_text, interval_minutes, enabled, next_run_at)
        VALUES
            ('11111111-1111-4111-8111-111111111111', 'daily_mis', 'monthly_mis', 'Generate monthly MIS', 1440, true, NOW() + INTERVAL '1 day'),
            ('22222222-2222-4222-8222-222222222222', 'exception_scan', 'exception_scan', 'Scan business exceptions', 360, true, NOW() + INTERVAL '6 hours')
        """
    )


def downgrade() -> None:
    op.drop_table("rudra_handoffs")
    op.drop_table("rudra_schedules")
    op.drop_table("rudra_agents")
    op.drop_column("rudra_tasks", "queued_at")
    op.drop_column("rudra_tasks", "handoff_from_agent")
    op.drop_column("rudra_tasks", "parent_task_id")
    op.drop_index("ix_loan_cases_business_channel", table_name="loan_cases")
    op.drop_column("loan_cases", "business_channel")
    op.drop_index("ix_leads_business_channel", table_name="leads")
    op.drop_column("leads", "business_channel")
