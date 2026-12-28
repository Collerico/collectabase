"""add personal play status, rating and play notes

Revision ID: e2f3a4b5c6d7
Revises: d1a2b3c4d5e6
"""

from alembic import op
import sqlalchemy as sa

revision = "e2f3a4b5c6d7"
down_revision = "d1a2b3c4d5e6"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "games",
        sa.Column("play_status", sa.String(), nullable=False, server_default="none"),
    )
    op.add_column("games", sa.Column("personal_rating", sa.Integer(), nullable=True))
    op.add_column("games", sa.Column("play_notes", sa.Text(), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("games") as batch:
        batch.drop_column("play_notes")
        batch.drop_column("personal_rating")
        batch.drop_column("play_status")
