"""HRMS tables, customer consent, deletion requests, and mock OTP challenges."""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import UUID

revision: str = "0059_mobile_hrms_privacy"
down_revision: Union[str, None] = "0058_partner_mobile"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "hrms_attendance",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("user_id", UUID(as_uuid=True), nullable=False),
        sa.Column("day", sa.String(10), nullable=False),
        sa.Column("status", sa.String(4), nullable=False, server_default=""),
        sa.Column("marked_by", UUID(as_uuid=True), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("ix_hrms_attendance_user_id", "hrms_attendance", ["user_id"])
    op.create_index("ix_hrms_attendance_day", "hrms_attendance", ["day"])
    op.create_unique_constraint("uq_hrms_attendance_user_day", "hrms_attendance", ["user_id", "day"])

    op.create_table(
        "hrms_leaves",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("user_id", UUID(as_uuid=True), nullable=False),
        sa.Column("start_on", sa.String(10), nullable=False),
        sa.Column("end_on", sa.String(10), nullable=False),
        sa.Column("reason", sa.String(400), nullable=False, server_default=""),
        sa.Column("status", sa.String(20), nullable=False, server_default="pending"),
        sa.Column("reviewed_by", UUID(as_uuid=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("ix_hrms_leaves_user_id", "hrms_leaves", ["user_id"])
    op.create_index("ix_hrms_leaves_status", "hrms_leaves", ["status"])

    op.create_table(
        "hrms_payslips",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("user_id", UUID(as_uuid=True), nullable=False),
        sa.Column("month", sa.String(7), nullable=False),
        sa.Column("basic", sa.Numeric(12, 2), nullable=False, server_default="0"),
        sa.Column("allowances", sa.Numeric(12, 2), nullable=False, server_default="0"),
        sa.Column("deductions", sa.Numeric(12, 2), nullable=False, server_default="0"),
        sa.Column("net", sa.Numeric(12, 2), nullable=False, server_default="0"),
        sa.Column("created_by", UUID(as_uuid=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("ix_hrms_payslips_user_id", "hrms_payslips", ["user_id"])
    op.create_unique_constraint("uq_hrms_payslips_user_month", "hrms_payslips", ["user_id", "month"])

    op.create_table(
        "customer_consents",
        sa.Column("user_id", UUID(as_uuid=True), primary_key=True),
        sa.Column("privacy", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("marketing", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("credit_check", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )

    op.create_table(
        "account_deletion_requests",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("user_id", UUID(as_uuid=True), nullable=False),
        sa.Column("reason", sa.String(400), nullable=False, server_default=""),
        sa.Column("status", sa.String(20), nullable=False, server_default="pending"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("ix_account_deletion_requests_user_id", "account_deletion_requests", ["user_id"])

    op.create_table(
        "otp_challenges",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("phone", sa.String(20), nullable=False),
        sa.Column("code_hash", sa.String(64), nullable=False),
        sa.Column("purpose", sa.String(40), nullable=False, server_default="login"),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("consumed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("ix_otp_challenges_phone", "otp_challenges", ["phone"])


def downgrade() -> None:
    op.drop_index("ix_otp_challenges_phone", table_name="otp_challenges")
    op.drop_table("otp_challenges")
    op.drop_index("ix_account_deletion_requests_user_id", table_name="account_deletion_requests")
    op.drop_table("account_deletion_requests")
    op.drop_table("customer_consents")
    op.drop_constraint("uq_hrms_payslips_user_month", "hrms_payslips", type_="unique")
    op.drop_index("ix_hrms_payslips_user_id", table_name="hrms_payslips")
    op.drop_table("hrms_payslips")
    op.drop_index("ix_hrms_leaves_status", table_name="hrms_leaves")
    op.drop_index("ix_hrms_leaves_user_id", table_name="hrms_leaves")
    op.drop_table("hrms_leaves")
    op.drop_constraint("uq_hrms_attendance_user_day", "hrms_attendance", type_="unique")
    op.drop_index("ix_hrms_attendance_day", table_name="hrms_attendance")
    op.drop_index("ix_hrms_attendance_user_id", table_name="hrms_attendance")
    op.drop_table("hrms_attendance")
