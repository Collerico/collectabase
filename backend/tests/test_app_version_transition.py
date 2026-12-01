import sqlite3
import unittest

from backend.database import record_app_version_transition


class AppVersionTransitionTests(unittest.TestCase):
    def setUp(self):
        self.connection = sqlite3.connect(":memory:")
        self.connection.execute(
            "CREATE TABLE app_meta (key TEXT PRIMARY KEY, value TEXT, updated_at TEXT)"
        )

    def tearDown(self):
        self.connection.close()

    def _value(self, key):
        row = self.connection.execute(
            "SELECT value FROM app_meta WHERE key = ?", (key,)
        ).fetchone()
        return row[0] if row else None

    def test_initial_start_records_current_version_without_claiming_a_prior_version(self):
        previous = record_app_version_transition(self.connection, "1.1.0-beta.2")

        self.assertIsNone(previous)
        self.assertEqual(self._value("app_version"), "1.1.0-beta.2")
        self.assertIsNone(self._value("previous_app_version"))

    def test_upgrade_records_the_previous_and_current_app_versions(self):
        self.connection.execute(
            "INSERT INTO app_meta (key, value, updated_at) VALUES (?, ?, CURRENT_TIMESTAMP)",
            ("app_version", "1.1.0-beta.1"),
        )
        self.connection.commit()

        previous = record_app_version_transition(self.connection, "1.1.0-beta.2")

        self.assertEqual(previous, "1.1.0-beta.1")
        self.assertEqual(self._value("previous_app_version"), "1.1.0-beta.1")
        self.assertEqual(self._value("app_version"), "1.1.0-beta.2")

    def test_same_version_start_is_idempotent(self):
        self.connection.execute(
            "INSERT INTO app_meta (key, value, updated_at) VALUES (?, ?, 'before')",
            ("app_version", "1.1.0-beta.2"),
        )
        self.connection.commit()

        previous = record_app_version_transition(self.connection, "1.1.0-beta.2")

        self.assertIsNone(previous)
        updated_at = self.connection.execute(
            "SELECT updated_at FROM app_meta WHERE key = 'app_version'"
        ).fetchone()[0]
        self.assertEqual(updated_at, "before")


if __name__ == "__main__":
    unittest.main()
