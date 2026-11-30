"""add Atari 2600 to existing platform catalogs

Revision ID: b8c9d0e1f2a3
Revises: a7b8c9d0e1f2
"""

from alembic import op
import sqlalchemy as sa

revision = "b8c9d0e1f2a3"
down_revision = "a7b8c9d0e1f2"
branch_labels = None
depends_on = None


def upgrade() -> None:
    connection = op.get_bind()
    existing_platforms = connection.execute(sa.text("SELECT COUNT(*) FROM platforms")).scalar_one()
    # Fresh installs rely on DEFAULT_PLATFORMS seeding after migrations. Adding a
    # single row here would make init_db believe the table was already seeded.
    if existing_platforms:
        connection.execute(
            sa.text(
                "INSERT OR IGNORE INTO platforms (name, manufacturer, type) "
                "VALUES (:name, :manufacturer, :platform_type)"
            ),
            {"name": "Atari 2600", "manufacturer": "Atari", "platform_type": "Console"},
        )


def downgrade() -> None:
    connection = op.get_bind()
    connection.execute(
        sa.text(
            "DELETE FROM platforms WHERE name = 'Atari 2600' "
            "AND id NOT IN (SELECT platform_id FROM games WHERE platform_id IS NOT NULL)"
        )
    )
