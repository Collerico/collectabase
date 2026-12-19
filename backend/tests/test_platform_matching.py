import importlib.util
import unittest
from pathlib import Path

from alembic.migration import MigrationContext
from alembic.operations import Operations
from sqlalchemy import create_engine

from backend.services.price.platforms import canonicalize_platform, get_known_platforms


def _load_atari_migration():
    path = Path(__file__).parents[1] / "alembic" / "versions" / "b8c9d0e1f2a3_add_atari_2600_platform.py"
    spec = importlib.util.spec_from_file_location("atari_platform_migration", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class PlatformIdentityTests(unittest.TestCase):
    def test_atari_2600_is_a_default_platform(self):
        from backend.database import DEFAULT_PLATFORMS
        self.assertIn(("Atari 2600", "Atari", "Console"), DEFAULT_PLATFORMS)

    def test_atari_vcs_names_resolve_to_the_canonical_2600_identity(self):
        expected = canonicalize_platform("Atari 2600")
        for alias in ("Atari 2600", "Atari VCS", "Atari VCS 2600", "VCS 2600"):
            with self.subTest(alias=alias):
                self.assertEqual(canonicalize_platform(alias), expected)

    def test_famicom_names_resolve_to_the_nes_identity(self):
        expected = canonicalize_platform("NES")
        for alias in ("Famicom", "Famicon", "Nintendo Famicom", "Family Computer", "Nintendo Family Computer"):
            with self.subTest(alias=alias):
                self.assertEqual(canonicalize_platform(alias), expected)

    def test_super_famicom_names_resolve_to_the_snes_identity(self):
        expected = canonicalize_platform("SNES")
        for alias in ("Super Famicom", "Super Famicon"):
            with self.subTest(alias=alias):
                self.assertEqual(canonicalize_platform(alias), expected)

    def test_canonical_database_platforms_have_distinct_platform_identities(self):
        from backend.database import DEFAULT_PLATFORMS
        identities = {
            canonicalize_platform(name).key: canonicalize_platform(name).label
            for name, _manufacturer, _kind in DEFAULT_PLATFORMS
        }
        self.assertEqual(len(identities), len(DEFAULT_PLATFORMS))
        self.assertEqual(identities[canonicalize_platform("NES").key], "NES")
        self.assertEqual(identities[canonicalize_platform("SNES").key], "SNES")
        self.assertNotEqual(canonicalize_platform("NES").key, canonicalize_platform("SNES").key)
        self.assertNotEqual(canonicalize_platform("PlayStation").key, canonicalize_platform("PlayStation 2").key)

    def test_atari_is_listed_for_manual_catalog_platform_selection(self):
        identity = canonicalize_platform("Atari VCS")
        self.assertIn(identity, get_known_platforms())
        self.assertEqual(identity.scraper_slug, "atari-2600")

    def test_migration_downgrade_preserves_a_preexisting_atari_platform(self):
        from sqlalchemy import create_engine
        engine = create_engine("sqlite://")
        with engine.begin() as connection:
            connection.exec_driver_sql(
                "CREATE TABLE platforms (id INTEGER PRIMARY KEY, name TEXT UNIQUE, manufacturer TEXT, type TEXT)"
            )
            connection.exec_driver_sql("CREATE TABLE games (id INTEGER PRIMARY KEY, platform_id INTEGER)")
            connection.exec_driver_sql("CREATE TABLE app_meta (key TEXT PRIMARY KEY, value TEXT, updated_at TEXT)")
            connection.exec_driver_sql(
                "INSERT INTO platforms (name, manufacturer, type) VALUES ('Atari 2600', 'Custom Atari', 'Console')"
            )
            connection.exec_driver_sql(
                "INSERT INTO platforms (name, manufacturer, type) VALUES ('PlayStation', 'Sony', 'Console')"
            )
            with Operations.context(MigrationContext.configure(connection)):
                migration = _load_atari_migration()
                migration.upgrade()
                migration.downgrade()
            row = connection.exec_driver_sql(
                "SELECT manufacturer FROM platforms WHERE name = 'Atari 2600'"
            ).fetchone()
            self.assertEqual(row[0], "Custom Atari")
        engine.dispose()

    def test_migration_downgrade_removes_only_the_row_it_inserted(self):
        from sqlalchemy import create_engine
        engine = create_engine("sqlite://")
        with engine.begin() as connection:
            connection.exec_driver_sql(
                "CREATE TABLE platforms (id INTEGER PRIMARY KEY, name TEXT UNIQUE, manufacturer TEXT, type TEXT)"
            )
            connection.exec_driver_sql("CREATE TABLE games (id INTEGER PRIMARY KEY, platform_id INTEGER)")
            connection.exec_driver_sql("CREATE TABLE app_meta (key TEXT PRIMARY KEY, value TEXT, updated_at TEXT)")
            connection.exec_driver_sql(
                "INSERT INTO platforms (name, manufacturer, type) VALUES ('PlayStation', 'Sony', 'Console')"
            )
            with Operations.context(MigrationContext.configure(connection)):
                migration = _load_atari_migration()
                migration.upgrade()
                migration.downgrade()
            count = connection.exec_driver_sql(
                "SELECT COUNT(*) FROM platforms WHERE name = 'Atari 2600'"
            ).scalar_one()
            self.assertEqual(count, 0)
        engine.dispose()

    def test_migration_adds_atari_to_an_existing_nonempty_platform_table(self):
        engine = create_engine("sqlite://")
        with engine.begin() as connection:
            connection.exec_driver_sql(
                "CREATE TABLE platforms (id INTEGER PRIMARY KEY, name TEXT UNIQUE, manufacturer TEXT, type TEXT)"
            )
            connection.exec_driver_sql("CREATE TABLE games (id INTEGER PRIMARY KEY, platform_id INTEGER)")
            connection.exec_driver_sql("CREATE TABLE app_meta (key TEXT PRIMARY KEY, value TEXT, updated_at TEXT)")
            connection.exec_driver_sql(
                "INSERT INTO platforms (name, manufacturer, type) VALUES ('PlayStation', 'Sony', 'Console')"
            )
            with Operations.context(MigrationContext.configure(connection)):
                _load_atari_migration().upgrade()
            rows = connection.exec_driver_sql(
                "SELECT name, manufacturer, type FROM platforms ORDER BY name"
            ).fetchall()
            self.assertEqual(rows, [
                ("Atari 2600", "Atari", "Console"),
                ("PlayStation", "Sony", "Console"),
            ])
        engine.dispose()


if __name__ == "__main__":
    unittest.main()
