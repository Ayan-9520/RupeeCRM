"""Contest notification preferences, event rules, and scheduled delivery."""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import UUID

revision: str = "0064_contest_notifications"
down_revision: Union[str, None] = "0063_contest_qualification"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "contest_notify_prefs",
        sa.Column("user_id", UUID(as_uuid=True), primary_key=True),
        sa.Column("language", sa.String(8), nullable=False, server_default="en"),
        sa.Column("in_app", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("opted_out", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("email_consent", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("sms_consent", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("whatsapp_consent", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("push_consent", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("max_per_day", sa.Integer(), nullable=False, server_default="20"),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_table(
        "contest_event_rules",
        sa.Column("event_key", sa.String(40), primary_key=True),
        sa.Column("enabled", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("notify_partner", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("notify_rm", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("notify_admin", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("cooldown_hours", sa.Integer(), nullable=False, server_default="12"),
    )
    op.add_column("contest_delivery_logs", sa.Column("language", sa.String(8), nullable=False, server_default="en"))
    op.add_column("contest_delivery_logs", sa.Column("scheduled_for", sa.DateTime(timezone=True), nullable=True))


def downgrade() -> None:
    op.drop_column("contest_delivery_logs", "scheduled_for")
    op.drop_column("contest_delivery_logs", "language")
    op.drop_table("contest_event_rules")
    op.drop_table("contest_notify_prefs")
