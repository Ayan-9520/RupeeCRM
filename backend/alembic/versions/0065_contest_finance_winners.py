"""Contest winner workflow fields and finance approval."""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB, UUID

revision: str = "0065_contest_finance_winners"
down_revision: Union[str, None] = "0064_contest_notifications"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("contest_winners", sa.Column("workflow_stage", sa.String(40), nullable=False, server_default="provisional"))
    op.add_column("contest_winners", sa.Column("destination", sa.String(120), nullable=False, server_default=""))
    op.add_column("contest_winners", sa.Column("travellers", sa.Integer(), nullable=False, server_default="0"))
    op.add_column("contest_winners", sa.Column("entitlement", sa.String(200), nullable=False, server_default=""))
    op.add_column("contest_winners", sa.Column("approved_budget", sa.Numeric(14, 2), nullable=False, server_default="0"))
    op.add_column("contest_winners", sa.Column("travel_docs_status", sa.String(40), nullable=False, server_default="pending"))
    op.add_column("contest_winners", sa.Column("fulfillment_status", sa.String(40), nullable=False, server_default="pending"))
    op.add_column("contest_winners", sa.Column("finance_approved", sa.Boolean(), nullable=False, server_default=sa.false()))
    op.add_column("contest_winners", sa.Column("history", JSONB, nullable=False, server_default=sa.text("'[]'::jsonb")))
    op.create_table(
        "contest_analytics_events",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("contest_id", UUID(as_uuid=True), nullable=True),
        sa.Column("event_key", sa.String(40), nullable=False),
        sa.Column("path", sa.String(160), nullable=False, server_default=""),
        sa.Column("source", sa.String(40), nullable=False, server_default="website"),
        sa.Column("device", sa.String(20), nullable=False, server_default="unknown"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("ix_contest_analytics_events_event_key", "contest_analytics_events", ["event_key"])
    op.create_index("ix_contest_analytics_events_created_at", "contest_analytics_events", ["created_at"])


def downgrade() -> None:
    op.drop_index("ix_contest_analytics_events_created_at", table_name="contest_analytics_events")
    op.drop_index("ix_contest_analytics_events_event_key", table_name="contest_analytics_events")
    op.drop_table("contest_analytics_events")
    op.drop_column("contest_winners", "history")
    op.drop_column("contest_winners", "finance_approved")
    op.drop_column("contest_winners", "fulfillment_status")
    op.drop_column("contest_winners", "travel_docs_status")
    op.drop_column("contest_winners", "approved_budget")
    op.drop_column("contest_winners", "entitlement")
    op.drop_column("contest_winners", "travellers")
    op.drop_column("contest_winners", "destination")
    op.drop_column("contest_winners", "workflow_stage")
