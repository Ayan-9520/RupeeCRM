"""RUDRA eligibility calculators, document intelligence and lender matching."""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB, UUID

revision: str = "0052_rudra_credit"
down_revision: Union[str, None] = "0051_rudra_leads_knowledge"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "rudra_calc_policies",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("product", sa.String(40), nullable=False),
        sa.Column("max_foir", sa.Float(), nullable=False, server_default="50"),
        sa.Column("max_ltv", sa.Float(), nullable=False, server_default="60"),
        sa.Column("default_rate", sa.Float(), nullable=False, server_default="12"),
        sa.Column("default_tenure", sa.Integer(), nullable=False, server_default="60"),
        sa.Column("min_income", sa.Float(), nullable=False, server_default="0"),
        sa.Column("max_vehicle_age", sa.Integer(), nullable=False, server_default="10"),
        sa.Column("notes", sa.Text(), nullable=False, server_default=""),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.UniqueConstraint("product", name="uq_rudra_calc_policies_product"),
    )
    op.create_table(
        "rudra_calc_runs",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("kind", sa.String(40), nullable=False),
        sa.Column("product", sa.String(40), nullable=False, server_default="lap"),
        sa.Column("inputs", JSONB, nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("outputs", JSONB, nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("actor_user_id", UUID(as_uuid=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("ix_rudra_calc_runs_kind", "rudra_calc_runs", ["kind"])

    op.create_table(
        "rudra_doc_jobs",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("lead_id", UUID(as_uuid=True), nullable=True),
        sa.Column("product", sa.String(40), nullable=False, server_default="lap"),
        sa.Column("doc_slug", sa.String(80), nullable=False, server_default=""),
        sa.Column("file_name", sa.String(200), nullable=False, server_default=""),
        sa.Column("storage_key", sa.String(240), nullable=False, server_default=""),
        sa.Column("mime_type", sa.String(80), nullable=False, server_default=""),
        sa.Column("file_hash", sa.String(64), nullable=False, server_default=""),
        sa.Column("file_size", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("status", sa.String(40), nullable=False, server_default="uploaded"),
        sa.Column("ocr_status", sa.String(40), nullable=False, server_default="pending"),
        sa.Column("extracted_text", sa.Text(), nullable=False, server_default=""),
        sa.Column("extracted_fields", JSONB, nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("review_notes", sa.Text(), nullable=False, server_default=""),
        sa.Column("expires_on", sa.Date(), nullable=True),
        sa.Column("duplicate_of", UUID(as_uuid=True), nullable=True),
        sa.Column("authenticity_claimed", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("created_by", UUID(as_uuid=True), nullable=True),
        sa.Column("reviewed_by", UUID(as_uuid=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("ix_rudra_doc_jobs_lead_id", "rudra_doc_jobs", ["lead_id"])
    op.create_index("ix_rudra_doc_jobs_file_hash", "rudra_doc_jobs", ["file_hash"])
    op.create_index("ix_rudra_doc_jobs_status", "rudra_doc_jobs", ["status"])

    op.create_table(
        "rudra_doc_events",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("job_id", UUID(as_uuid=True), nullable=False),
        sa.Column("action", sa.String(40), nullable=False),
        sa.Column("detail", JSONB, nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("actor_user_id", UUID(as_uuid=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("ix_rudra_doc_events_job_id", "rudra_doc_events", ["job_id"])

    op.create_table(
        "rudra_lender_policies",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("lender_id", UUID(as_uuid=True), nullable=True),
        sa.Column("lender_name", sa.String(160), nullable=False),
        sa.Column("product", sa.String(40), nullable=False, server_default="lap"),
        sa.Column("min_amount", sa.Float(), nullable=False, server_default="0"),
        sa.Column("max_amount", sa.Float(), nullable=False, server_default="0"),
        sa.Column("rate_min", sa.Float(), nullable=False, server_default="0"),
        sa.Column("rate_max", sa.Float(), nullable=False, server_default="0"),
        sa.Column("tenure_min", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("tenure_max", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("max_ltv", sa.Float(), nullable=False, server_default="0"),
        sa.Column("max_foir", sa.Float(), nullable=False, server_default="0"),
        sa.Column("min_income", sa.Float(), nullable=False, server_default="0"),
        sa.Column("max_vehicle_age", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("property_types", JSONB, nullable=False, server_default=sa.text("'[]'::jsonb")),
        sa.Column("documents", JSONB, nullable=False, server_default=sa.text("'[]'::jsonb")),
        sa.Column("cities", JSONB, nullable=False, server_default=sa.text("'[]'::jsonb")),
        sa.Column("payout_note", sa.Text(), nullable=False, server_default=""),
        sa.Column("tat_days", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("source_ref", sa.String(240), nullable=False, server_default=""),
        sa.Column("status", sa.String(20), nullable=False, server_default="draft"),
        sa.Column("effective_from", sa.Date(), nullable=True),
        sa.Column("effective_to", sa.Date(), nullable=True),
        sa.Column("created_by", UUID(as_uuid=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("ix_rudra_lender_policies_product", "rudra_lender_policies", ["product"])
    op.create_index("ix_rudra_lender_policies_status", "rudra_lender_policies", ["status"])

    op.create_table(
        "rudra_match_runs",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("product", sa.String(40), nullable=False, server_default="lap"),
        sa.Column("inputs", JSONB, nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("results", JSONB, nullable=False, server_default=sa.text("'[]'::jsonb")),
        sa.Column("actor_user_id", UUID(as_uuid=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )


def downgrade() -> None:
    op.drop_table("rudra_match_runs")
    op.drop_index("ix_rudra_lender_policies_status", table_name="rudra_lender_policies")
    op.drop_index("ix_rudra_lender_policies_product", table_name="rudra_lender_policies")
    op.drop_table("rudra_lender_policies")
    op.drop_index("ix_rudra_doc_events_job_id", table_name="rudra_doc_events")
    op.drop_table("rudra_doc_events")
    op.drop_index("ix_rudra_doc_jobs_status", table_name="rudra_doc_jobs")
    op.drop_index("ix_rudra_doc_jobs_file_hash", table_name="rudra_doc_jobs")
    op.drop_index("ix_rudra_doc_jobs_lead_id", table_name="rudra_doc_jobs")
    op.drop_table("rudra_doc_jobs")
    op.drop_index("ix_rudra_calc_runs_kind", table_name="rudra_calc_runs")
    op.drop_table("rudra_calc_runs")
    op.drop_table("rudra_calc_policies")
