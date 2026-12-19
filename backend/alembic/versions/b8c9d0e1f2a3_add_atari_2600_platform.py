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
    # Fresh installs rely on DEFAULT_PLATFORMS seeding after migrations.
    if not existing_platforms:
        return

    existing = connection.execute(
        sa.text("SELECT id FROM platforms WHERE name = 'Atari 2600'")
    ).fetchone()
    if existing:
        return

    inserted = connection.execute(
        sa.text(
            "INSERT OR IGNORE INTO platforms (name, manufacturer, type) "
            "VALUES (:name, :manufacturer, :platform_type) RETURNING id"
        ),
        {"name": "Atari 2600", "manufacturer": "Atari", "platform_type": "Console"},
    ).fetchone()
    if inserted:
        connection.execute(
            sa.text(
                "INSERT OR REPLACE INTO app_meta (key, value, updated_at) "
                "VALUES (:key, :value, CURRENT_TIMESTAMP)"
            ),
            {"key": "migration_b8c9d0e1f2a3_atari_2600_id", "value": str(inserted[0])},
        )


def downgrade() -> None:
    connection = op.get_bind()
    marker = connection.execute(
        sa.text("SELECT value FROM app_meta WHERE key = 'migration_b8c9d0e1f2a3_atari_2600_id'")
    ).scalar_one_or_none()
    if marker is None:
        return
    try:
        platform_id = int(marker)
    except (TypeError, ValueError):
        return

    deleted = connection.execute(
        sa.text(
            "DELETE FROM platforms WHERE id = :id AND name = 'Atari 2600' "
            "AND id NOT IN (SELECT platform_id FROM games WHERE platform_id IS NOT NULL) "
            "RETURNING id"
        ),
        {"id": platform_id},
    ).fetchone()
    if deleted or not connection.execute(
        sa.text("SELECT 1 FROM platforms WHERE id = :id"), {"id": platform_id}
    ).fetchone():
        connection.execute(
            sa.text("DELETE FROM app_meta WHERE key = 'migration_b8c9d0e1f2a3_atari_2600_id'")
        )
