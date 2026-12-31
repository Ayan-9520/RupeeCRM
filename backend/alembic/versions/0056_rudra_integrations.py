"""RUDRA integration catalogue. External providers stay disconnected."""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import UUID

revision: str = "0056_rudra_integrations"
down_revision: Union[str, None] = "0055_rudra_comms"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "rudra_integrations",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("provider", sa.String(40), nullable=False),
        sa.Column("mode", sa.String(20), nullable=False, server_default="disconnected"),
        sa.Column("credential_mask", sa.String(20), nullable=False, server_default=""),
        sa.Column("webhook_configured", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("budget_limit", sa.Float(), nullable=False, server_default="0"),
        sa.Column("usage_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("last_error", sa.String(240), nullable=False, server_default=""),
        sa.Column("disabled", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("updated_by", UUID(as_uuid=True), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.UniqueConstraint("provider", name="uq_rudra_integrations_provider"),
    )


def downgrade() -> None:
    op.drop_table("rudra_integrations")
