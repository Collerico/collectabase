import os
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from contextlib import closing
from pathlib import Path


class StableDatabaseUpgradeTests(unittest.TestCase):
    def _upgrade(self, repo_root, database_url, revision):
        environment = os.environ | {"DATABASE_URL": database_url}
        return subprocess.run(
            [
                sys.executable,
                "-m",
                "alembic",
                "--config",
                str(repo_root / "backend" / "alembic.ini"),
                "upgrade",
                revision,
            ],
            cwd=repo_root,
            env=environment,
            capture_output=True,
            text=True,
        )

    def test_stable_schema_upgrade_preserves_data_and_closes_migration_connections(self):
        repo_root = Path(__file__).resolve().parents[2]

        with tempfile.TemporaryDirectory(prefix="collectabase-stable-upgrade-") as directory:
            database_path = Path(directory) / "collection.sqlite"
            database_url = f"sqlite:///{database_path.as_posix()}"

            # a7b8c9d0e1f2 is the Stable v1.0.0 database head; Beta adds b8 and c9.
            initial = self._upgrade(repo_root, database_url, "a7b8c9d0e1f2")
            self.assertEqual(initial.returncode, 0, initial.stderr)
            with closing(sqlite3.connect(database_path)) as db:
                db.execute(
                    "INSERT INTO platforms (name, manufacturer, type) VALUES (?, ?, ?)",
                    ("Upgrade Fixture", "Test", "Console"),
                )
                platform_id = db.execute(
                    "SELECT id FROM platforms WHERE name = ?", ("Upgrade Fixture",)
                ).fetchone()[0]
                db.execute(
                    "INSERT INTO games (title, platform_id) VALUES (?, ?)",
                    ("Preserved stable game", platform_id),
                )
                db.commit()

            upgrade = self._upgrade(repo_root, database_url, "head")
            self.assertEqual(upgrade.returncode, 0, upgrade.stderr)
            self.assertNotIn("ResourceWarning", upgrade.stderr)
            with closing(sqlite3.connect(database_path)) as db:
                revision = db.execute("SELECT version_num FROM alembic_version").fetchone()[0]
                game = db.execute("SELECT title FROM games").fetchone()[0]
                platforms = {row[0] for row in db.execute("SELECT name FROM platforms")}

            self.assertEqual(revision, "d1a2b3c4d5e6")
            self.assertEqual(game, "Preserved stable game")
            self.assertTrue({"Upgrade Fixture", "Atari 2600"}.issubset(platforms))


if __name__ == "__main__":
    unittest.main()
