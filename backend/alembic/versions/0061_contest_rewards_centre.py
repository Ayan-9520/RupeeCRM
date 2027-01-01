"""Configurable contest engine, qualification, winners, and notification queues."""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB, UUID

revision: str = "0061_contest_rewards_centre"
down_revision: Union[str, None] = "0060_mobile_content_sync"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("partner_contests", sa.Column("category", sa.String(40), nullable=False, server_default=""))
    op.add_column("partner_contests", sa.Column("pdd_deadline", sa.String(10), nullable=False, server_default=""))
    op.add_column("partner_contests", sa.Column("winner_announce_on", sa.String(10), nullable=False, server_default=""))
    op.add_column("partner_contests", sa.Column("travel_start", sa.String(10), nullable=False, server_default=""))
    op.add_column("partner_contests", sa.Column("travel_end", sa.String(10), nullable=False, server_default=""))
    op.add_column("partner_contests", sa.Column("qualifier_target", sa.Integer(), nullable=False, server_default="50"))
    op.add_column("partner_contests", sa.Column("require_pdd", sa.Boolean(), nullable=False, server_default=sa.true()))
    op.add_column("partner_contests", sa.Column("pdd_stage", sa.String(40), nullable=False, server_default="collected"))
    op.add_column("partner_contests", sa.Column("budget_amount", sa.Numeric(14, 2), nullable=False, server_default="0"))
    op.add_column("partner_contests", sa.Column("rules", JSONB, nullable=False, server_default=sa.text("'{}'::jsonb")))

    op.add_column("contest_slabs", sa.Column("reward_cost", sa.Numeric(14, 2), nullable=False, server_default="0"))
    op.add_column("contest_slabs", sa.Column("badge_key", sa.String(40), nullable=False, server_default=""))
    op.add_column("contest_slabs", sa.Column("qualifier_cap", sa.Integer(), nullable=False, server_default="0"))

    op.create_table(
        "contest_progress",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("contest_id", UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", UUID(as_uuid=True), nullable=False),
        sa.Column("disbursed_amount", sa.Numeric(14, 2), nullable=False, server_default="0"),
        sa.Column("qualified_files", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("pending_pdd_files", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("pending_pdd_amount", sa.Numeric(14, 2), nullable=False, server_default="0"),
        sa.Column("current_slab_id", UUID(as_uuid=True), nullable=True),
        sa.Column("next_slab_id", UUID(as_uuid=True), nullable=True),
        sa.Column("qualification_percent", sa.Numeric(8, 2), nullable=False, server_default="0"),
        sa.Column("rank", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("status", sa.String(30), nullable=False, server_default="tracking"),
        sa.Column("badges", JSONB, nullable=False, server_default=sa.text("'[]'::jsonb")),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("ix_contest_progress_contest_id", "contest_progress", ["contest_id"])
    op.create_index("ix_contest_progress_user_id", "contest_progress", ["user_id"])
    op.create_unique_constraint("uq_contest_progress_user", "contest_progress", ["contest_id", "user_id"])

    op.create_table(
        "contest_winners",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("contest_id", UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", UUID(as_uuid=True), nullable=False),
        sa.Column("slab_id", UUID(as_uuid=True), nullable=True),
        sa.Column("status", sa.String(20), nullable=False, server_default="pending"),
        sa.Column("reward_cost", sa.Numeric(14, 2), nullable=False, server_default="0"),
        sa.Column("notes", sa.Text(), nullable=False, server_default=""),
        sa.Column("decided_by", UUID(as_uuid=True), nullable=True),
        sa.Column("decided_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("ix_contest_winners_contest_id", "contest_winners", ["contest_id"])
    op.create_unique_constraint("uq_contest_winners_user", "contest_winners", ["contest_id", "user_id"])

    op.create_table(
        "contest_events",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("contest_id", UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", UUID(as_uuid=True), nullable=True),
        sa.Column("event_key", sa.String(40), nullable=False),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("body", sa.Text(), nullable=False, server_default=""),
        sa.Column("payload", JSONB, nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("ix_contest_events_contest_id", "contest_events", ["contest_id"])
    op.create_index("ix_contest_events_event_key", "contest_events", ["event_key"])

    op.create_table(
        "contest_delivery_logs",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("event_id", UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", UUID(as_uuid=True), nullable=False),
        sa.Column("channel", sa.String(20), nullable=False),
        sa.Column("status", sa.String(20), nullable=False, server_default="queued"),
        sa.Column("attempts", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("last_error", sa.String(300), nullable=False, server_default=""),
        sa.Column("provider_ref", sa.String(80), nullable=False, server_default=""),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("ix_contest_delivery_logs_event_id", "contest_delivery_logs", ["event_id"])
    op.create_index("ix_contest_delivery_logs_status", "contest_delivery_logs", ["status"])

    op.create_table(
        "contest_channel_settings",
        sa.Column("channel", sa.String(20), primary_key=True),
        sa.Column("enabled", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("live", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("provider", sa.String(40), nullable=False, server_default=""),
        sa.Column("notes", sa.String(240), nullable=False, server_default=""),
    )


def downgrade() -> None:
    op.drop_table("contest_channel_settings")
    op.drop_table("contest_delivery_logs")
    op.drop_table("contest_events")
    op.drop_table("contest_winners")
    op.drop_table("contest_progress")
    op.drop_column("contest_slabs", "qualifier_cap")
    op.drop_column("contest_slabs", "badge_key")
    op.drop_column("contest_slabs", "reward_cost")
    op.drop_column("partner_contests", "rules")
    op.drop_column("partner_contests", "budget_amount")
    op.drop_column("partner_contests", "pdd_stage")
    op.drop_column("partner_contests", "require_pdd")
    op.drop_column("partner_contests", "qualifier_target")
    op.drop_column("partner_contests", "travel_end")
    op.drop_column("partner_contests", "travel_start")
    op.drop_column("partner_contests", "winner_announce_on")
    op.drop_column("partner_contests", "pdd_deadline")
    op.drop_column("partner_contests", "category")
