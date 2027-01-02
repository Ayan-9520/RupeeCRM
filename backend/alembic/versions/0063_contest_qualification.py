"""Contest qualification snapshots and calculation audit trail."""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB, UUID

revision: str = "0063_contest_qualification"
down_revision: Union[str, None] = "0062_contest_configuration"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("contest_progress", sa.Column("calc", JSONB, nullable=False, server_default=sa.text("'{}'::jsonb")))
    op.create_table(
        "contest_calc_logs",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("contest_id", UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", UUID(as_uuid=True), nullable=False),
        sa.Column("action", sa.String(40), nullable=False, server_default="recompute"),
        sa.Column("before", JSONB, nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("after", JSONB, nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("ix_contest_calc_logs_contest_id", "contest_calc_logs", ["contest_id"])
    op.create_index("ix_contest_calc_logs_user_id", "contest_calc_logs", ["user_id"])


def downgrade() -> None:
    op.drop_index("ix_contest_calc_logs_user_id", table_name="contest_calc_logs")
    op.drop_index("ix_contest_calc_logs_contest_id", table_name="contest_calc_logs")
    op.drop_table("contest_calc_logs")
    op.drop_column("contest_progress", "calc")
