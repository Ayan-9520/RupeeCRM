"""Seed the RUDRA control row so GET endpoints do not insert it."""

from typing import Sequence, Union

from alembic import op

revision: str = "0048_rudra_foundation"
down_revision: Union[str, None] = "0047_rudra_ops"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute(
        """
        INSERT INTO rudra_settings (id, mode, paused)
        VALUES (1, 'supervised', false)
        ON CONFLICT (id) DO NOTHING
        """
    )


def downgrade() -> None:
    # Keep the control row. Rolling back this revision must not delete live RUDRA settings.
    pass
