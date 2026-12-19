"""add durable bulk price jobs and shared provider budgets

Revision ID: c9d0e1f2a3b4
Revises: b8c9d0e1f2a3
"""

from alembic import op
import sqlalchemy as sa

revision = "c9d0e1f2a3b4"
down_revision = "b8c9d0e1f2a3"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "bulk_price_jobs",
        sa.Column("id", sa.String(), primary_key=True),
        sa.Column("request_id", sa.String(), nullable=False, unique=True),
        sa.Column("mode", sa.String(), nullable=False),
        sa.Column("state", sa.String(), nullable=False),
        sa.Column("total", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("progress", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("visited", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("success", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("failed", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("skipped", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("pending", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("started_at", sa.String(), nullable=False),
        sa.Column("heartbeat_at", sa.Float(), nullable=False),
        sa.Column("finished_at", sa.String()),
        sa.Column("error", sa.String()),
        sa.Column("lease_token", sa.String()),
        sa.Column("items_json", sa.Text(), nullable=False),
    )
    op.create_index("idx_bulk_price_jobs_state", "bulk_price_jobs", ["state"])
    op.create_index(
        "uq_bulk_price_jobs_one_running",
        "bulk_price_jobs",
        ["state"],
        unique=True,
        sqlite_where=sa.text("state = 'running'"),
    )
    op.create_table(
        "price_provider_rate_limits",
        sa.Column("provider", sa.String(), primary_key=True),
        sa.Column("next_allowed_at", sa.Float(), nullable=False),
    )
    op.create_table(
        "price_provider_daily_usage",
        sa.Column("provider", sa.String(), primary_key=True),
        sa.Column("usage_day", sa.String(), primary_key=True),
        sa.Column("used", sa.Integer(), nullable=False, server_default="0"),
    )


def downgrade() -> None:
    op.drop_table("price_provider_daily_usage")
    op.drop_table("price_provider_rate_limits")
    op.drop_index("uq_bulk_price_jobs_one_running", table_name="bulk_price_jobs")
    op.drop_index("idx_bulk_price_jobs_state", table_name="bulk_price_jobs")
    op.drop_table("bulk_price_jobs")
