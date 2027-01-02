"""Contest tagline, travellers, voucher slabs, visibility, and config history."""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB, UUID

revision: str = "0062_contest_configuration"
down_revision: Union[str, None] = "0061_contest_rewards_centre"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("partner_contests", sa.Column("tagline", sa.String(160), nullable=False, server_default=""))
    op.add_column("partner_contests", sa.Column("description", sa.Text(), nullable=False, server_default=""))
    op.add_column("partner_contests", sa.Column("travel_package", sa.String(240), nullable=False, server_default=""))
    op.add_column("partner_contests", sa.Column("eligible_lenders", JSONB, nullable=False, server_default=sa.text("'[]'::jsonb")))
    op.add_column("partner_contests", sa.Column("eligible_partner_categories", JSONB, nullable=False, server_default=sa.text("'[]'::jsonb")))
    op.add_column("partner_contests", sa.Column("website_visible", sa.Boolean(), nullable=False, server_default=sa.false()))
    op.add_column("partner_contests", sa.Column("mobile_visible", sa.Boolean(), nullable=False, server_default=sa.false()))

    op.add_column("contest_slabs", sa.Column("travellers", sa.Integer(), nullable=False, server_default="1"))
    op.add_column("contest_slabs", sa.Column("reward_kind", sa.String(20), nullable=False, server_default="travel"))
    op.add_column("contest_slabs", sa.Column("min_value", sa.Numeric(14, 2), nullable=False, server_default="0"))
    op.add_column("contest_slabs", sa.Column("max_value", sa.Numeric(14, 2), nullable=False, server_default="0"))
    op.add_column("contest_slabs", sa.Column("voucher_amount", sa.Numeric(14, 2), nullable=False, server_default="0"))
    op.add_column("contest_slabs", sa.Column("voucher_quantity", sa.Integer(), nullable=False, server_default="0"))

    op.create_table(
        "contest_config_revisions",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("contest_id", UUID(as_uuid=True), nullable=False),
        sa.Column("actor_id", UUID(as_uuid=True), nullable=True),
        sa.Column("action", sa.String(40), nullable=False, server_default="update"),
        sa.Column("snapshot", JSONB, nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("ix_contest_config_revisions_contest_id", "contest_config_revisions", ["contest_id"])


def downgrade() -> None:
    op.drop_index("ix_contest_config_revisions_contest_id", table_name="contest_config_revisions")
    op.drop_table("contest_config_revisions")
    op.drop_column("contest_slabs", "voucher_quantity")
    op.drop_column("contest_slabs", "voucher_amount")
    op.drop_column("contest_slabs", "max_value")
    op.drop_column("contest_slabs", "min_value")
    op.drop_column("contest_slabs", "reward_kind")
    op.drop_column("contest_slabs", "travellers")
    op.drop_column("partner_contests", "mobile_visible")
    op.drop_column("partner_contests", "website_visible")
    op.drop_column("partner_contests", "eligible_partner_categories")
    op.drop_column("partner_contests", "eligible_lenders")
    op.drop_column("partner_contests", "travel_package")
    op.drop_column("partner_contests", "description")
    op.drop_column("partner_contests", "tagline")
