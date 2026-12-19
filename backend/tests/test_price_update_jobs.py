import contextlib
import importlib.util
from pathlib import Path
import unittest
from unittest.mock import patch

from alembic.migration import MigrationContext
from alembic.operations import Operations
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool



def _migration(name):
    path = Path(__file__).parents[1] / "alembic" / "versions" / name
    spec = importlib.util.spec_from_file_location(path.stem, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class DurablePriceJobTests(unittest.TestCase):
    def setUp(self):
        from backend.database import LegacyDBWrapper
        from backend import price_update_jobs as jobs_module
        from backend.services.price import api_limits as limits_module
        self.jobs = jobs_module
        self.limits = limits_module
        self.LegacyDBWrapper = LegacyDBWrapper
        self.engine = create_engine(
            "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
        )
        self.sessions = sessionmaker(bind=self.engine)
        with self.engine.begin() as connection:
            connection.exec_driver_sql(
                "CREATE TABLE platforms (id INTEGER PRIMARY KEY, name TEXT UNIQUE, manufacturer TEXT, type TEXT)"
            )
            connection.exec_driver_sql("CREATE TABLE games (id INTEGER PRIMARY KEY, platform_id INTEGER)")
            connection.exec_driver_sql(
                "INSERT INTO platforms (name, manufacturer, type) VALUES ('PlayStation', 'Sony', 'Console')"
            )
            _migration('b8c9d0e1f2a3_add_atari_2600_platform.py')
            connection.exec_driver_sql(
                "ALTER TABLE games ADD COLUMN current_value REAL"
            )
            connection.exec_driver_sql(
                "ALTER TABLE games ADD COLUMN is_wishlist INTEGER NOT NULL DEFAULT 0"
            )
            connection.exec_driver_sql(
                "CREATE TABLE price_history (id INTEGER PRIMARY KEY, game_id INTEGER NOT NULL, source TEXT, loose_price REAL, complete_price REAL, new_price REAL, eur_rate REAL, pricecharting_id TEXT)"
            )
            connection.exec_driver_sql(
                "CREATE TABLE app_meta (key TEXT PRIMARY KEY, value TEXT, updated_at TEXT)"
            )
            with Operations.context(MigrationContext.configure(connection)):
                _migration('c9d0e1f2a3b4_add_bulk_price_job_store.py').upgrade()
            connection.exec_driver_sql(
                "INSERT INTO games (id, platform_id, current_value) VALUES (1, 1, NULL), (2, 1, 11.0)"
            )

        @contextlib.contextmanager
        def db_context():
            session = self.sessions()
            try:
                yield self.LegacyDBWrapper(session)
            finally:
                session.close()

        self.db_context = db_context
        self.jobs_patch = patch.object(self.jobs, "get_db", self.db_context)
        self.limits_patch = patch.object(self.limits, "get_db", self.db_context)
        self.jobs_patch.start()
        self.limits_patch.start()

    def tearDown(self):
        self.jobs_patch.stop()
        self.limits_patch.stop()
        self.engine.dispose()

    def _items(self, count=1):
        return [
            {"id": index + 1, "title": f"Game {index + 1}", "item_type": "game", "platform_name": "PlayStation", "completeness": "Loose"}
            for index in range(count)
        ]

    def test_same_request_id_returns_the_existing_job_without_a_second_claim(self):
        first, created, token = self.jobs.create_or_get_job("req-1", "all", self._items())
        second, created_again, token_again = self.jobs.create_or_get_job("req-1", "all", self._items())
        self.assertTrue(created)
        self.assertFalse(created_again)
        self.assertEqual(first["id"], second["id"])
        self.assertIsNotNone(token)
        self.assertIsNone(token_again)
        with self.assertRaises(ValueError):
            self.jobs.create_or_get_job("req-1", "missing", self._items())

    def test_new_request_reaps_expired_job_before_single_active_guard(self):
        old, _, _ = self.jobs.create_or_get_job("req-expired-active", "all", self._items(2))
        with self.db_context() as db:
            db.execute(
                "UPDATE bulk_price_jobs SET heartbeat_at = 0 WHERE id = ?", (old["id"],)
            )
            db.commit()
        new_job, created, token = self.jobs.create_or_get_job("req-fresh-after-expiry", "missing", self._items())
        self.assertTrue(created)
        self.assertIsNotNone(token)
        self.assertEqual(new_job["state"], "running")
        self.assertEqual(self.jobs.get_job(old["id"])["state"], "error")

    def test_only_one_bulk_job_can_be_running_at_a_time(self):
        self.jobs.create_or_get_job("req-active-1", "all", self._items())
        with self.assertRaisesRegex(ValueError, "already running"):
            self.jobs.create_or_get_job("req-active-2", "missing", self._items())

    def test_completed_price_and_history_commit_with_job_counters_atomically(self):
        job, created, token = self.jobs.create_or_get_job("req-2", "all", self._items())
        result = {
            "price": 24.5,
            "history": [{"source": "pricecharting_api", "loose_price": 20.0, "complete_price": 24.5, "new_price": None, "eur_rate": 0.9, "pricecharting_id": "pc-1"}],
        }
        updated = self.jobs.commit_job_outcome(job["id"], token, 1, outcome="success", result=result)
        self.assertEqual(updated["state"], "done")
        self.assertEqual(updated["success"], 1)
        self.assertEqual(updated["pending"], 0)
        with self.db_context() as db:
            game = db.execute("SELECT current_value FROM games WHERE id = 1").fetchone()
            history = db.execute("SELECT source, loose_price, complete_price FROM price_history WHERE game_id = 1").fetchall()
        self.assertEqual(game["current_value"], 24.5)
        self.assertEqual([(row["source"], row["loose_price"], row["complete_price"]) for row in history], [("pricecharting_api", 20.0, 24.5)])

    def test_missing_only_race_skips_without_history_or_overwrite(self):
        job, _, token = self.jobs.create_or_get_job("req-3", "missing", self._items())
        with self.db_context() as db:
            db.execute("UPDATE games SET current_value = 18 WHERE id = 1")
            db.commit()
        updated = self.jobs.commit_job_outcome(
            job["id"], token, 1, outcome="success", result={"price": 24.5, "history": []}, only_missing=True
        )
        self.assertEqual(updated["state"], "done")
        self.assertEqual(updated["skipped"], 1)
        with self.db_context() as db:
            current = db.execute("SELECT current_value FROM games WHERE id = 1").fetchone()["current_value"]
            count = db.execute("SELECT COUNT(*) AS n FROM price_history WHERE game_id = 1").fetchone()["n"]
        self.assertEqual(current, 18)
        self.assertEqual(count, 0)

    def test_fatal_finish_preserves_unprocessed_items_as_pending(self):
        job, _, token = self.jobs.create_or_get_job("req-4", "all", self._items(2))
        self.jobs.commit_job_outcome(job["id"], token, 1, outcome="skipped")
        failed = self.jobs.finish_job(job["id"], token, error="provider failure")
        self.assertEqual(failed["state"], "error")
        self.assertEqual(failed["visited"], 1)
        self.assertEqual(failed["pending"], 1)

    def test_expired_lease_is_reconciled_and_late_worker_cannot_write(self):
        job, _, token = self.jobs.create_or_get_job("req-5", "all", self._items(2))
        fixed_now = 10_000.0
        with self.db_context() as db:
            db.execute("UPDATE bulk_price_jobs SET heartbeat_at = ? WHERE id = ?", (fixed_now - self.jobs.LEASE_SECONDS, job["id"]))
            db.commit()
        with patch.object(self.jobs.time, "time", return_value=fixed_now):
            reconciled = self.jobs.get_job(job["id"])
            self.assertEqual(reconciled["state"], "error")
            self.assertEqual(reconciled["pending"], 2)
            with self.assertRaises(self.jobs.JobLeaseLost):
                self.jobs.commit_job_outcome(job["id"], token, 1, outcome="success", result={"price": 50, "history": []})
        with self.db_context() as db:
            value = db.execute("SELECT current_value FROM games WHERE id = 1").fetchone()["current_value"]
        self.assertIsNone(value)

    def test_cancel_revokes_lease_and_counts_remaining_work_as_pending(self):
        job, _, token = self.jobs.create_or_get_job("req-6", "all", self._items(2))
        cancelled = self.jobs.cancel_job(job["id"])
        self.assertEqual(cancelled["state"], "cancelled")
        self.assertEqual(cancelled["pending"], 2)
        with self.assertRaises(self.jobs.JobLeaseLost):
            self.jobs.commit_job_outcome(job["id"], token, 1, outcome="skipped")

    def test_shared_daily_quota_reservation_stops_at_limit(self):
        self.assertTrue(self.limits.reserve_daily_api_request("ebay_browse", 2, usage_day="2099-01-01"))
        self.assertTrue(self.limits.reserve_daily_api_request("ebay_browse", 2, usage_day="2099-01-01"))
        self.assertFalse(self.limits.reserve_daily_api_request("ebay_browse", 2, usage_day="2099-01-01"))
        self.assertEqual(self.limits.get_daily_api_usage("ebay_browse", usage_day="2099-01-01"), 2)

    def test_shared_rate_limit_reserves_serial_slots(self):
        first_wait = self.limits.reserve_rate_limit_slot("pricecharting", 1.0, now=100.0)
        second_wait = self.limits.reserve_rate_limit_slot("pricecharting", 1.0, now=100.1)
        self.assertEqual(first_wait, 0)
        self.assertAlmostEqual(second_wait, 0.9)


if __name__ == "__main__":
    unittest.main()
