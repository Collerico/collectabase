import io
import os
import sqlite3
import subprocess
import sys
import tempfile
import time
import unittest
import zipfile
from contextlib import closing
from pathlib import Path
from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient


class TestDeploymentConfig(unittest.TestCase):
    def test_compose_exposes_independent_persistent_host_paths(self):
        compose_path = Path(__file__).resolve().parents[2] / "docker-compose.yml"
        compose = compose_path.read_text(encoding="utf-8")

        self.assertIn("COLLECTABASE_DATA_DIR", compose)
        self.assertIn("COLLECTABASE_UPLOADS_DIR", compose)
        self.assertIn("COLLECTABASE_BACKUP_DIR", compose)
        self.assertIn("target: /app/data", compose)
        self.assertIn("target: /app/uploads", compose)
        self.assertIn("target: /app/backups", compose)

    def test_runtime_uses_ci_node_version_and_lifespan(self):
        root = Path(__file__).resolve().parents[2]
        dockerfile = (root / "Dockerfile").read_text(encoding="utf-8")
        entrypoint = (root / "entrypoint.sh").read_text(encoding="utf-8")
        main = (root / "backend" / "main.py").read_text(encoding="utf-8")

        self.assertIn("FROM node:26-alpine", dockerfile)
        self.assertIn("FROM python:3.14-slim", dockerfile)
        self.assertIn("RUN npm ci", dockerfile)
        self.assertIn("mkdir -p /app/data /app/uploads /app/backups", dockerfile)
        self.assertIn("mkdir -p /app/data /app/uploads /app/backups", entrypoint)
        self.assertIn("lifespan=lifespan", main)
        self.assertNotIn("@app.on_event", main)


class TestDatabaseConfiguration(unittest.TestCase):
    def test_database_url_environment_override_is_used_outside_docker(self):
        configured_url = "sqlite:////tmp/collectabase-configured.db"
        environment = os.environ | {"DATABASE_URL": configured_url}
        result = subprocess.run(
            [
                sys.executable,
                "-c",
                "from backend.db.session import get_database_url; print(get_database_url())",
            ],
            capture_output=True,
            check=True,
            cwd=Path(__file__).resolve().parents[2],
            env=environment,
            text=True,
        )
        self.assertEqual(result.stdout.strip(), configured_url)


class StorageHealthTests(unittest.TestCase):
    def test_empty_collection_with_available_backup_needs_attention(self):
        from backend.api.routes.settings import _storage_health

        health = _storage_health(total_items=0, wishlist_count=0, db_size_bytes=102400, backup_count=2)

        self.assertEqual(health["state"], "attention")
        self.assertIn("2 backups", health["message"])

    def test_new_empty_collection_without_backup_is_neutral(self):
        from backend.api.routes.settings import _storage_health

        health = _storage_health(total_items=0, wishlist_count=0, db_size_bytes=102400, backup_count=0)

        self.assertEqual(health["state"], "empty")
        self.assertEqual(health["message"], "New or empty collection")


class PlatformCatalogTests(unittest.TestCase):
    def test_known_aliases_and_unknown_platforms_have_stable_identities(self):
        from backend.services.price.platforms import canonicalize_platform, get_known_platforms

        self.assertEqual(canonicalize_platform("PlayStation").key, "playstation")
        self.assertEqual(canonicalize_platform("playstation").label, "PlayStation")
        self.assertEqual(canonicalize_platform("PS1").key, "playstation")
        self.assertEqual(canonicalize_platform("PSX").key, "playstation")
        self.assertEqual(canonicalize_platform("PS5").key, "playstation-5")
        self.assertEqual(canonicalize_platform("Nintendo Switch").label, "Nintendo Switch")
        self.assertEqual(canonicalize_platform("nintendo switch").key, "nintendo-switch")
        self.assertEqual(canonicalize_platform("Switch").key, "nintendo-switch")
        self.assertEqual(canonicalize_platform("GBA").key, "game-boy-advance")
        self.assertEqual(canonicalize_platform("GBC").key, "game-boy-color")
        self.assertEqual(canonicalize_platform("N64").key, "nintendo-64")
        self.assertEqual(canonicalize_platform("NGC").key, "gamecube")
        self.assertEqual(canonicalize_platform("3DS").key, "nintendo-3ds")
        self.assertEqual(canonicalize_platform("DS").key, "nintendo-ds")
        self.assertEqual(canonicalize_platform("Vita").key, "ps-vita")
        self.assertEqual(canonicalize_platform("Xbox Series S").key, "xbox-series-x-s")
        self.assertEqual(canonicalize_platform("Xbox One").key, "xbox-one")
        unknown = canonicalize_platform("Arcade Cabinet")
        self.assertEqual(unknown.key, "arcade-cabinet")
        self.assertEqual(unknown.label, "Arcade Cabinet")

        known = get_known_platforms()
        self.assertTrue(len(known) > 10)
        self.assertTrue(any(p.key == "playstation-5" for p in known))
        self.assertTrue(any(p.scraper_slug == "nintendo-switch" for p in known))


class ApiSmokeTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = Path(tempfile.mkdtemp(prefix="collectabase_test_"))
        db_path = tmp / "games.db"
        uploads_dir = tmp / "uploads"
        uploads_dir.mkdir(parents=True, exist_ok=True)

        os.environ["DATABASE_URL"] = f"sqlite:///{db_path.as_posix()}"
        os.environ["UPLOADS_DIR"] = uploads_dir.as_posix()

        # Provider test modules may import the shared session factory before this
        # class sets its isolated test database; rebind that factory explicitly.
        from sqlalchemy import create_engine
        import backend.db.session as database_session
        from backend.db.session import SessionLocal
        test_engine = create_engine(
            os.environ["DATABASE_URL"], connect_args={"check_same_thread": False}
        )
        cls.test_engine = test_engine
        SessionLocal.configure(bind=test_engine)
        database_session.engine = test_engine

        from backend.main import app
        # Restore swaps the active database file; dispose the same test engine
        # that backs SessionLocal before that atomic replacement.
        from backend.services import backup_service
        backup_service.engine = test_engine

        # API smoke coverage must never call external pricing APIs.
        cls.auto_price_patch = patch(
            "backend.api.routes.games.run_auto_price_on_add",
            new=AsyncMock(return_value={"status": "no_provider"}),
        )
        cls.auto_price_patch.start()
        cls.client = TestClient(app)
        cls.client.__enter__()

    @classmethod
    def tearDownClass(cls):
        cls.client.__exit__(None, None, None)
        cls.auto_price_patch.stop()
        cls.test_engine.dispose()

    def _db_path(self) -> str:
        url = os.environ["DATABASE_URL"]
        if url.startswith("sqlite:///"):
            return url.replace("sqlite:///", "", 1)
        return url

    def _insert_price_catalog(self, *, title: str, platform: str, loose_eur: float):
        with closing(sqlite3.connect(self._db_path())) as con:
            con.execute(
                """
                INSERT INTO price_catalog
                    (pricecharting_id, title, platform, loose_usd, cib_usd, new_usd,
                     loose_eur, cib_eur, new_eur, page_url, scraped_at, changed_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
                """,
                (
                    "",
                    title,
                    platform,
                    None,
                    None,
                    None,
                    float(loose_eur),
                    None,
                    None,
                    None,
                ),
            )
            con.commit()

    def _platform_by_name(self, preferred: str):
        platforms = self.client.get("/api/platforms").json()
        wanted = preferred.strip().lower()
        for platform in platforms:
            if platform["name"].strip().lower() == wanted:
                return platform
        return platforms[0]

    def test_startup_persists_the_current_application_version(self):
        from backend.database import get_db
        from backend.version import APP_VERSION

        with get_db() as db:
            row = db.execute("SELECT value FROM app_meta WHERE key = ?", ("app_version",)).fetchone()
        self.assertEqual(row["value"], APP_VERSION)

    def test_core_routes(self):
        r = self.client.get("/")
        self.assertEqual(r.status_code, 200)

        r = self.client.get("/spa/route/test")
        self.assertEqual(r.status_code, 200)

        r = self.client.get("/api/platforms")
        self.assertEqual(r.status_code, 200)
        platforms = r.json()
        self.assertTrue(len(platforms) > 0)
        from backend.database import DEFAULT_PLATFORMS
        platform_names = {platform["name"] for platform in platforms}
        self.assertTrue({name for name, _manufacturer, _kind in DEFAULT_PLATFORMS}.issubset(platform_names))
        self.assertIn("Atari 2600", platform_names)

        payload = {
            "title": "Smoke Test Game",
            "platform_id": platforms[0]["id"],
            "item_type": "game",
            "is_wishlist": False,
        }
        r = self.client.post("/api/games", json=payload)
        self.assertEqual(r.status_code, 200)
        game_id = r.json()["id"]

        r = self.client.get(f"/api/games/{game_id}")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["id"], game_id)

        updated = payload | {"title": "Smoke Test Updated"}
        r = self.client.put(f"/api/games/{game_id}", json=updated)
        self.assertEqual(r.status_code, 200)

        r = self.client.get("/api/stats")
        self.assertEqual(r.status_code, 200)
        self.assertIn("total_games", r.json())

        r = self.client.get("/api/settings/info")
        self.assertEqual(r.status_code, 200)
        self.assertIn("version", r.json())
        self.assertIn("ebay_include_shipping", r.json())
        self.assertFalse(r.json()["ebay_include_shipping"])

        r = self.client.delete(f"/api/games/{game_id}")
        self.assertEqual(r.status_code, 200)

    def test_auto_price_on_add_is_enabled_by_default_and_respects_explicit_values_and_wishlists(self):
        from backend.api.routes import games as games_route

        info = self.client.get("/api/settings/info")
        self.assertEqual(info.status_code, 200)
        self.assertTrue(info.json()["auto_price_on_add_enabled"])

        platform = self._platform_by_name("NES")
        with patch.object(games_route, "run_auto_price_on_add", new_callable=AsyncMock) as auto_price:
            disabled = self.client.post("/api/settings/price-automation", json={"enabled": False})
            self.assertEqual(disabled.status_code, 200)
            skipped = self.client.post("/api/games", json={
                "title": "Auto Price Disabled Test", "platform_id": platform["id"],
                "item_type": "game", "is_wishlist": False,
            })
            self.assertEqual(skipped.status_code, 200)
            self.assertEqual(skipped.json()["price_update_status"], "skipped")
            auto_price.assert_not_awaited()

            enabled = self.client.post("/api/settings/price-automation", json={"enabled": True})
            self.assertEqual(enabled.status_code, 200)
            blank = self.client.post("/api/games", json={
                "title": "Auto Price Blank Value Test", "platform_id": platform["id"],
                "item_type": "game", "is_wishlist": False,
            })
            self.assertEqual(blank.status_code, 200)
            self.assertEqual(blank.json()["price_update_status"], "queued")
            auto_price.assert_awaited_once_with(blank.json()["id"])

            explicit = self.client.post("/api/games", json={
                "title": "Auto Price Explicit Value Test", "platform_id": platform["id"],
                "item_type": "game", "current_value": 17.5, "is_wishlist": False,
            })
            wishlist = self.client.post("/api/games", json={
                "title": "Auto Price Wishlist Test", "platform_id": platform["id"],
                "item_type": "game", "is_wishlist": True,
            })
            self.assertEqual(explicit.json()["price_update_status"], "skipped")
            self.assertEqual(wishlist.json()["price_update_status"], "skipped")
            auto_price.assert_awaited_once()

        for response in (skipped, blank, explicit, wishlist):
            if response.status_code == 200:
                self.client.delete(f"/api/games/{response.json()['id']}")
        self.client.post("/api/settings/price-automation", json={"enabled": True})

    def test_bulk_price_modes_use_configured_outcomes_and_idempotent_request_ids(self):
        platform = self._platform_by_name("NES")
        existing = self.client.post("/api/games", json={
            "title": "Bulk Existing Value Test", "platform_id": platform["id"],
            "item_type": "game", "current_value": 8.0,
        }).json()["id"]
        missing = self.client.post("/api/games", json={
            "title": "Bulk Missing Value Test", "platform_id": platform["id"],
            "item_type": "game",
        }).json()["id"]
        wishlist = self.client.post("/api/games", json={
            "title": "Bulk Wishlist Test", "platform_id": platform["id"],
            "item_type": "game", "is_wishlist": True,
        }).json()["id"]

        async def fake_price(game, *, eur_rate=None):
            return {
                "status": "priced", "provider": "pricecharting_api", "source": "pricecharting_api",
                "price": 25.0, "history": [{
                    "source": "pricecharting_api", "loose_price": 20.0,
                    "complete_price": 25.0, "new_price": None, "eur_rate": 0.9,
                    "pricecharting_id": "fixture",
                }],
            }

        with patch("backend.price_tracker.fetch_automated_price", new=AsyncMock(side_effect=fake_price)) as fetch:
            response = self.client.post("/api/prices/update-all", json={
                "mode": "missing", "request_id": "api-smoke-missing-only-1",
            })
            self.assertEqual(response.status_code, 200)
            job = response.json()
            for _ in range(50):
                if job["state"] != "running":
                    break
                time.sleep(0.02)
                job = self.client.get(f"/api/jobs/{job['id']}").json()
            self.assertEqual(job["state"], "done", job)
            self.assertEqual(job["success"], 1)
            self.assertEqual(job["pending"], 0)
            self.assertEqual(fetch.await_count, 1)

            repeated = self.client.post("/api/prices/update-all", json={
                "mode": "missing", "request_id": "api-smoke-missing-only-1",
            })
            self.assertEqual(repeated.status_code, 200)
            self.assertEqual(repeated.json()["id"], job["id"])
            self.assertEqual(fetch.await_count, 1)

            all_response = self.client.post("/api/prices/update-all", json={
                "mode": "all", "request_id": "api-smoke-all-1",
            })
            self.assertEqual(all_response.status_code, 200)
            all_job = all_response.json()
            for _ in range(50):
                if all_job["state"] != "running":
                    break
                time.sleep(0.02)
                all_job = self.client.get(f"/api/jobs/{all_job['id']}").json()
            self.assertEqual(all_job["state"], "done")
            self.assertEqual(all_job["success"], 2)

        with closing(sqlite3.connect(self._db_path())) as con:
            values = dict(con.execute(
                "SELECT id, current_value FROM games WHERE id IN (?, ?, ?)",
                (existing, missing, wishlist),
            ).fetchall())
            history_counts = dict(con.execute(
                "SELECT game_id, COUNT(*) FROM price_history WHERE game_id IN (?, ?, ?) GROUP BY game_id",
                (existing, missing, wishlist),
            ).fetchall())
        self.assertEqual(values[existing], 25.0)
        self.assertEqual(values[missing], 25.0)
        self.assertIsNone(values[wishlist])
        self.assertEqual(history_counts[existing], 1)
        self.assertEqual(history_counts[missing], 2)
        self.assertNotIn(wishlist, history_counts)

        by_request = self.client.get("/api/prices/update-requests/api-smoke-all-1")
        self.assertEqual(by_request.status_code, 200)
        self.assertEqual(by_request.json()["id"], all_job["id"])
        with closing(sqlite3.connect(self._db_path())) as con:
            con.execute(
                "DELETE FROM price_history WHERE game_id IN (?, ?, ?)",
                (existing, missing, wishlist),
            )
            con.commit()
        for game_id in (existing, missing, wishlist):
            self.client.delete(f"/api/games/{game_id}")

    def test_admin_endpoints_require_login_when_enabled(self):
        import os

        with patch.dict(os.environ, {"COLLECTABASE_REQUIRE_LOGIN": "true"}):
            denied = self.client.post("/api/prices/update-all", json={
                "mode": "all", "request_id": "login-required-start",
            })
            self.assertEqual(denied.status_code, 401)
            self.assertEqual(denied.json()["detail"]["code"], "unauthorized")

    def test_login_setup_and_logout_flow_when_enabled(self):
        import os
        from backend.services import auth

        with patch.dict(os.environ, {"COLLECTABASE_REQUIRE_LOGIN": "true"}):
            status = self.client.get("/api/auth/status").json()
            self.assertTrue(status["require_login"])
            if not status["initialized"]:
                created = self.client.post(
                    "/api/auth/setup",
                    json={"username": "tester", "password": "correct horse battery"},
                )
                self.assertEqual(created.status_code, 200)

            self.assertFalse(self.client.get("/api/auth/status").json()["authenticated"])
            denied = self.client.get("/api/games")
            self.assertEqual(denied.status_code, 401)

            bad = self.client.post(
                "/api/auth/login", json={"username": "tester", "password": "wrong password"}
            )
            self.assertEqual(bad.status_code, 401)
            auth.reset_attempts()

            good = self.client.post(
                "/api/auth/login",
                json={"username": "tester", "password": "correct horse battery"},
            )
            self.assertEqual(good.status_code, 200)
            self.assertTrue(self.client.get("/api/auth/status").json()["authenticated"])
            self.assertEqual(self.client.get("/api/games").status_code, 200)

            self.assertEqual(self.client.post("/api/auth/logout").status_code, 200)
            self.assertFalse(self.client.get("/api/auth/status").json()["authenticated"])
            self.assertEqual(self.client.get("/api/games").status_code, 401)

    def test_login_rate_limit_after_repeated_failures(self):
        import os
        from backend.services import auth

        auth.reset_attempts()
        try:
            with patch.dict(os.environ, {"COLLECTABASE_REQUIRE_LOGIN": "true"}):
                status = self.client.get("/api/auth/status").json()
                if not status["initialized"]:
                    self.client.post(
                        "/api/auth/setup",
                        json={"username": "tester", "password": "correct horse battery"},
                    )
                    self.client.post("/api/auth/logout")
                codes = []
                for _ in range(auth.MAX_ATTEMPTS):
                    res = self.client.post(
                        "/api/auth/login", json={"username": "tester", "password": "nope"}
                    )
                    codes.append(res.status_code)
                self.assertIn(401, codes)
                limited = self.client.post(
                    "/api/auth/login", json={"username": "tester", "password": "nope"}
                )
                self.assertEqual(limited.status_code, 429)
        finally:
            auth.reset_attempts()

    def test_ebay_shipping_toggle_is_saved_and_defaults_off(self):
        info = self.client.get("/api/settings/info")
        self.assertEqual(info.status_code, 200)
        self.assertFalse(info.json()["ebay_include_shipping"])

        enabled = self.client.post("/api/settings/secrets", json={"ebay_include_shipping": True})
        self.assertEqual(enabled.status_code, 200)
        self.assertIn("ebay_include_shipping", enabled.json()["updated"])
        self.assertTrue(self.client.get("/api/settings/info").json()["ebay_include_shipping"])

        disabled = self.client.post("/api/settings/secrets", json={"ebay_include_shipping": False})
        self.assertEqual(disabled.status_code, 200)
        self.assertFalse(self.client.get("/api/settings/info").json()["ebay_include_shipping"])

    def test_404_for_missing_game(self):
        r = self.client.get("/api/games/999999")
        self.assertEqual(r.status_code, 404)

    def test_409_for_duplicate_game(self):
        platforms = self.client.get("/api/platforms").json()
        payload = {
            "title": "Duplicate Test",
            "platform_id": platforms[0]["id"],
            "item_type": "game",
            "is_wishlist": False,
        }

        first = self.client.post("/api/games", json=payload)
        self.assertEqual(first.status_code, 200)
        game_id = first.json()["id"]

        second = self.client.post("/api/games", json=payload)
        self.assertEqual(second.status_code, 409)

        cleanup = self.client.delete(f"/api/games/{game_id}")
        self.assertEqual(cleanup.status_code, 200)

    def test_region_condition_and_completeness_distinguish_physical_copies(self):
        platforms = self.client.get("/api/platforms").json()
        base = {
            "title": "Region Attribute Test",
            "platform_id": platforms[0]["id"],
            "item_type": "game",
            "is_wishlist": False,
        }
        identical = {
            **base,
            "region": "PAL",
            "condition": "Mint",
            "completeness": "CIB (Complete In Box)",
        }
        created = []
        try:
            first = self.client.post("/api/games", json=identical)
            self.assertEqual(first.status_code, 200)
            created.append(first.json()["id"])

            for attribute, value in (
                ("region", "JP"),
                ("condition", "Good"),
                ("completeness", "Loose"),
            ):
                with self.subTest(attribute=attribute):
                    response = self.client.post("/api/games", json={**identical, attribute: value})
                    self.assertEqual(response.status_code, 200)
                    created.append(response.json()["id"])

            duplicate = self.client.post("/api/games", json=identical)
            self.assertEqual(duplicate.status_code, 409)
        finally:
            for game_id in created:
                self.client.delete(f"/api/games/{game_id}")

    def test_blank_and_missing_optional_attributes_still_count_as_duplicates(self):
        platforms = self.client.get("/api/platforms").json()
        base = {
            "platform_id": platforms[0]["id"],
            "item_type": "game",
            "is_wishlist": False,
        }
        blanks = {"region": "", "condition": "", "completeness": ""}
        created = []
        try:
            explicit = self.client.post(
                "/api/games",
                json={**base, "title": "Blank Attribute Explicit", **blanks},
            )
            self.assertEqual(explicit.status_code, 200)
            created.append(explicit.json()["id"])
            missing = self.client.post(
                "/api/games",
                json={**base, "title": "Blank Attribute Explicit"},
            )
            self.assertEqual(missing.status_code, 409)

            omitted = self.client.post(
                "/api/games",
                json={**base, "title": "Blank Attribute Omitted"},
            )
            self.assertEqual(omitted.status_code, 200)
            created.append(omitted.json()["id"])
            blank_second = self.client.post(
                "/api/games",
                json={**base, "title": "Blank Attribute Omitted", **blanks},
            )
            self.assertEqual(blank_second.status_code, 409)
        finally:
            for game_id in created:
                self.client.delete(f"/api/games/{game_id}")

    def test_400_for_invalid_cover_upload(self):
        files = {"file": ("bad.txt", b"not-an-image", "text/plain")}
        r = self.client.post("/api/upload/cover", files=files)
        self.assertEqual(r.status_code, 400)

    def test_sample_csv_download_round_trips_through_import(self):
        sample = self.client.get("/api/import/csv/sample")
        self.assertEqual(sample.status_code, 200)
        self.assertTrue(sample.content.startswith(b"\xef\xbb\xbf"), "sample must start with a UTF-8 BOM")
        text = sample.content.decode("utf-8-sig")
        self.assertEqual(text.splitlines()[0].split(",")[:2], ["Title", "Platform"])
        self.assertIn("ゼルダの伝説", text)

        imported = self.client.post(
            "/api/import/csv",
            files={"file": ("collectabase_import_sample.csv", sample.content, "text/csv")},
        )
        self.assertEqual(imported.status_code, 200)
        self.assertEqual(imported.json()["imported"], 3)
        self.assertIsNone(imported.json()["errors"])

        titles = {"ゼルダの伝説 時のオカリナ", "Gran Turismo", "Super Mario Bros. 3"}
        for game in self.client.get("/api/games").json():
            if game.get("title") in titles:
                self.client.delete(f"/api/games/{game['id']}")
        remaining = {g.get("title") for g in self.client.get("/api/games").json()}
        self.assertFalse(titles & remaining)

    def test_games_filters(self):
        platforms = self.client.get("/api/platforms").json()
        platform_id = platforms[0]["id"]

        game_payload = {
            "title": "Filter Test Game",
            "platform_id": platform_id,
            "item_type": "game",
            "location": "Archive Shelf A",
            "is_wishlist": False,
        }
        wish_payload = {
            "title": "Filter Test Wishlist",
            "platform_id": platform_id,
            "item_type": "game",
            "is_wishlist": True,
        }

        g = self.client.post("/api/games", json=game_payload)
        w = self.client.post("/api/games", json=wish_payload)
        self.assertEqual(g.status_code, 200)
        self.assertEqual(w.status_code, 200)
        gid = g.json()["id"]
        wid = w.json()["id"]

        filtered_platform = self.client.get(f"/api/games?platform={platform_id}")
        self.assertEqual(filtered_platform.status_code, 200)
        self.assertTrue(any(item["id"] == gid for item in filtered_platform.json()))

        filtered_wishlist = self.client.get("/api/games?wishlist=true")
        self.assertEqual(filtered_wishlist.status_code, 200)
        self.assertTrue(any(item["id"] == wid for item in filtered_wishlist.json()))
        self.assertFalse(any(item["id"] == gid for item in filtered_wishlist.json()))

        filtered_search = self.client.get("/api/games?search=Filter Test Game")
        self.assertEqual(filtered_search.status_code, 200)
        self.assertTrue(any(item["id"] == gid for item in filtered_search.json()))

        filtered_location = self.client.get("/api/games?search=Archive Shelf A")
        self.assertEqual(filtered_location.status_code, 200)
        self.assertTrue(any(item["id"] == gid for item in filtered_location.json()))

        locations = self.client.get("/api/locations")
        self.assertEqual(locations.status_code, 200)
        self.assertTrue(any(item["name"] == "Archive Shelf A" for item in locations.json()))

        self.client.delete(f"/api/games/{gid}")
        self.client.delete(f"/api/games/{wid}")

    def test_game_alt_titles_and_search(self):
        platforms = self.client.get("/api/platforms").json()
        platform_id = platforms[0]["id"]

        create_res = self.client.post("/api/games", json={
            "title": "Asterix: Maximum Gaudium",
            "alt_titles": ["Asterix Mega Madness", "Asterix & Obelix"],
            "platform_id": platform_id,
        })
        self.assertEqual(create_res.status_code, 200)
        game_id = create_res.json()["id"]

        # 1. Fetch game and verify parsed list
        get_res = self.client.get(f"/api/games/{game_id}")
        self.assertEqual(get_res.status_code, 200)
        data = get_res.json()
        self.assertIn("alt_titles_list", data)
        self.assertIn("Asterix Mega Madness", data["alt_titles_list"])

        # 2. Search by primary title
        search_pri = self.client.get("/api/games?search=Maximum Gaudium")
        self.assertEqual(search_pri.status_code, 200)
        self.assertTrue(any(g["id"] == game_id for g in search_pri.json()))

        # 3. Search by alternative title
        search_alt = self.client.get("/api/games?search=Mega Madness")
        self.assertEqual(search_alt.status_code, 200)
        self.assertTrue(any(g["id"] == game_id for g in search_alt.json()))

        # 4. Update alt_titles
        update_res = self.client.put(f"/api/games/{game_id}", json={
            "alt_titles": ["Asterix: Mega Madness US", "Maximum Gaudium DE"],
        })
        self.assertEqual(update_res.status_code, 200)
        updated_data = self.client.get(f"/api/games/{game_id}").json()
        self.assertIn("Asterix: Mega Madness US", updated_data["alt_titles_list"])

        # Cleanup
        self.client.delete(f"/api/games/{game_id}")

    def test_price_catalog_platforms_endpoint(self):
        r = self.client.get("/api/price-catalog/platforms")
        self.assertEqual(r.status_code, 200)
        platforms = r.json()
        self.assertTrue(isinstance(platforms, list))
        self.assertTrue(len(platforms) > 0)
        first = platforms[0]
        self.assertIn("key", first)
        self.assertIn("label", first)
        self.assertIn("scraper_slug", first)
        self.assertIn("count", first)
        # Check that canonical keys exist
        keys = [p["key"] for p in platforms]
        self.assertIn("playstation-5", keys)
        self.assertIn("nintendo-switch", keys)

    def test_lookup_barcode_rejects_invalid_code(self):
        r = self.client.post("/api/lookup/barcode", json={"barcode": "123"})
        self.assertEqual(r.status_code, 400)

    def test_lookup_barcode_returns_existing_game(self):
        platform = self._platform_by_name("xbox one")
        payload = {
            "title": "Barcode Existing Test",
            "platform_id": platform["id"],
            "item_type": "game",
            "barcode": "4005209025098",
            "is_wishlist": False,
        }
        created = self.client.post("/api/games", json=payload)
        self.assertEqual(created.status_code, 200)
        game_id = created.json()["id"]

        with patch(
            "backend.api.routes.lookup.lookup_upcitemdb_barcode",
            new=AsyncMock(return_value={"results": [], "error": None}),
        ):
            r = self.client.post("/api/lookup/barcode", json={"barcode": "4005209025098"})
        self.assertEqual(r.status_code, 200)
        data = r.json()
        self.assertEqual(data.get("normalized_barcode"), "4005209025098")
        self.assertEqual(data.get("existing", {}).get("id"), game_id)

        self.client.delete(f"/api/games/{game_id}")

    def test_fetch_market_price_uses_local_catalog_match(self):
        xbox = self._platform_by_name("xbox one")
        title = "UT Local Match Xbox One White Wireless Controller"
        payload = {
            "title": title,
            "platform_id": xbox["id"],
            "item_type": "console",
            "is_wishlist": False,
        }
        created = self.client.post("/api/games", json=payload)
        self.assertEqual(created.status_code, 200)
        game_id = created.json()["id"]

        self._insert_price_catalog(
            title=title,
            platform=xbox["name"].lower(),
            loose_eur=24.49,
        )

        with (
            patch("backend.price_tracker._fetch_pricecharting_scrape", new=AsyncMock(return_value=None)),
            patch("backend.price_tracker.fetch_ebay_market_price", new=AsyncMock(return_value=None)),
            patch("backend.price_tracker.fetch_rawg_reference", new=AsyncMock(return_value=None)),
        ):
            r = self.client.post(f"/api/games/{game_id}/fetch-market-price")
        self.assertEqual(r.status_code, 200)
        data = r.json()
        self.assertEqual(data.get("source"), "pricecharting")
        self.assertAlmostEqual(float(data.get("market_price")), 24.49, places=2)
        self.assertEqual(data.get("matched_title"), title)

        history = self.client.get(f"/api/games/{game_id}/price-history")
        self.assertEqual(history.status_code, 200)
        entries = history.json()
        self.assertTrue(any(e.get("source") == "pricecharting_local" for e in entries))

        listed = self.client.get("/api/games")
        self.assertEqual(listed.status_code, 200)
        matching_game = next(item for item in listed.json() if item["id"] == game_id)
        self.assertTrue(matching_game.get("last_price_at"))

        self.client.delete(f"/api/games/{game_id}")

    def test_fetch_market_price_rejects_weak_local_match(self):
        xbox = self._platform_by_name("xbox one")
        payload = {
            "title": "UT Non Matching Device ZXQ-771",
            "platform_id": xbox["id"],
            "item_type": "console",
            "is_wishlist": False,
        }
        created = self.client.post("/api/games", json=payload)
        self.assertEqual(created.status_code, 200)
        game_id = created.json()["id"]

        self._insert_price_catalog(
            title="UT Totally Different Sports 2019",
            platform=xbox["name"].lower(),
            loose_eur=199.00,
        )

        with (
            patch("backend.price_tracker._fetch_pricecharting_scrape", new=AsyncMock(return_value=None)),
            patch("backend.price_tracker.fetch_ebay_market_price", new=AsyncMock(return_value=None)),
            patch("backend.price_tracker.fetch_rawg_reference", new=AsyncMock(return_value=None)),
        ):
            r = self.client.post(f"/api/games/{game_id}/fetch-market-price")
        self.assertEqual(r.status_code, 200)
        data = r.json()
        self.assertIn("info", data)
        self.assertEqual(data.get("suggested_action"), "ebay")
        self.assertNotIn("market_price", data)

        self.client.delete(f"/api/games/{game_id}")

    def test_fetch_market_price_prefers_same_platform_match(self):
        xbox = self._platform_by_name("xbox one")
        ps5 = self._platform_by_name("playstation 5")
        shared_title = "UT Multi Platform Shared Title"

        payload = {
            "title": shared_title,
            "platform_id": xbox["id"],
            "item_type": "console",
            "is_wishlist": False,
        }
        created = self.client.post("/api/games", json=payload)
        self.assertEqual(created.status_code, 200)
        game_id = created.json()["id"]

        self._insert_price_catalog(
            title=shared_title,
            platform=ps5["name"].lower(),
            loose_eur=77.00,
        )
        self._insert_price_catalog(
            title=shared_title,
            platform=xbox["name"].lower(),
            loose_eur=33.00,
        )

        with (
            patch("backend.price_tracker._fetch_pricecharting_scrape", new=AsyncMock(return_value=None)),
            patch("backend.price_tracker.fetch_ebay_market_price", new=AsyncMock(return_value=None)),
            patch("backend.price_tracker.fetch_rawg_reference", new=AsyncMock(return_value=None)),
        ):
            r = self.client.post(f"/api/games/{game_id}/fetch-market-price")
        self.assertEqual(r.status_code, 200)
        data = r.json()
        self.assertAlmostEqual(float(data.get("market_price")), 33.00, places=2)
        self.assertEqual(data.get("matched_platform"), xbox["name"].lower())

        self.client.delete(f"/api/games/{game_id}")

    def test_fetch_market_price_uses_alt_title_catalog_match(self):
        ps1 = self._platform_by_name("playstation")
        payload = {
            "title": "Biohazard Director's Cut",
            "alt_titles": ["Resident Evil Director's Cut"],
            "platform_id": ps1["id"],
            "item_type": "game",
            "is_wishlist": False,
        }
        created = self.client.post("/api/games", json=payload)
        self.assertEqual(created.status_code, 200)
        game_id = created.json()["id"]

        self._insert_price_catalog(
            title="Resident Evil Director's Cut",
            platform=ps1["name"],
            loose_eur=49.99,
        )

        with (
            patch("backend.price_tracker._fetch_pricecharting_scrape", new=AsyncMock(return_value=None)),
            patch("backend.price_tracker.fetch_ebay_market_price", new=AsyncMock(return_value=None)),
            patch("backend.price_tracker.fetch_rawg_reference", new=AsyncMock(return_value=None)),
        ):
            r = self.client.post(f"/api/games/{game_id}/fetch-market-price")
        self.assertEqual(r.status_code, 200)
        data = r.json()
        self.assertEqual(data.get("source"), "pricecharting")
        self.assertAlmostEqual(float(data.get("market_price")), 49.99, places=2)
        self.assertEqual(data.get("matched_title"), "Resident Evil Director's Cut")

        self.client.delete(f"/api/games/{game_id}")

    def test_full_backup_round_trip_with_uploads_and_credentials(self):
        platform = self._platform_by_name("xbox one")
        payload = {
            "title": "Backup Round Trip Item",
            "platform_id": platform["id"],
            "item_type": "accessory",
            "cover_url": "/uploads/backup-roundtrip.png",
            "is_wishlist": False,
        }
        created = self.client.post("/api/games", json=payload)
        self.assertEqual(created.status_code, 200)
        game_id = created.json()["id"]

        self._insert_price_catalog(
            title="Backup Catalog Entry",
            platform=platform["name"],
            loose_eur=42.50,
        )

        upload_path = Path(os.environ["UPLOADS_DIR"]) / "backup-roundtrip.png"
        upload_path.write_bytes(b"backup-image-content")
        with closing(sqlite3.connect(self._db_path())) as con:
            con.execute(
                "INSERT INTO app_meta (key, value) VALUES (?, ?)",
                ("cfg:rawg_api_key", "backup-secret-value"),
            )
            con.commit()

        lot = self.client.post(
            "/api/lots",
            json={"name": "Backup round trip lot", "purchase_price_gross": 50},
        )
        self.assertEqual(lot.status_code, 200)
        lot_id = lot.json()["id"]
        item = self.client.post(
            f"/api/lots/{lot_id}/items",
            json={"game_id": game_id, "quantity": 2, "estimated_value": 30},
        )
        self.assertEqual(item.status_code, 200)

        backup = self.client.post(
            "/api/backups/create",
            json={"include_provider_credentials": True, "backup_password": "correct horse battery staple"},
        )
        self.assertEqual(backup.status_code, 200)
        archive_bytes = backup.content
        with zipfile.ZipFile(io.BytesIO(archive_bytes)) as archive:
            names = set(archive.namelist())
            self.assertIn("manifest.json", names)
            self.assertIn("collection.sqlite", names)
            self.assertIn("uploads/backup-roundtrip.png", names)
            self.assertIn("encrypted-secrets.json", names)
            manifest = __import__("json").loads(archive.read("manifest.json"))
            self.assertTrue(manifest["includes"]["price_catalog_cache"])
            self.assertGreaterEqual(manifest["counts"]["price_catalog"], 1)
            snapshot_dir = Path(tempfile.mkdtemp(prefix="collectabase_snapshot_"))
            snapshot_path = snapshot_dir / "collection.sqlite"
            snapshot_path.write_bytes(archive.read("collection.sqlite"))
        with closing(sqlite3.connect(snapshot_path)) as con:
            cleartext_secret = con.execute(
                "SELECT value FROM app_meta WHERE key = ?", ("cfg:rawg_api_key",)
            ).fetchone()
            catalog_entry = con.execute(
                "SELECT loose_eur FROM price_catalog WHERE title = ?", ("Backup Catalog Entry",)
            ).fetchone()
        self.assertIsNone(cleartext_secret)
        self.assertEqual(catalog_entry[0], 42.50)

        inspected = self.client.post(
            "/api/backups/inspect",
            files={"file": ("collectabase-backup.zip", archive_bytes, "application/zip")},
        )
        self.assertEqual(inspected.status_code, 200)
        preview = inspected.json()
        self.assertEqual(preview["counts"]["games"], 1)
        self.assertEqual(preview["counts"]["lots"], 1)
        self.assertTrue(preview["includes_provider_credentials"])

        self.client.delete(f"/api/games/{game_id}")
        upload_path.unlink()
        wrong_password = self.client.post(
            "/api/backups/restore",
            json={
                "restore_token": preview["token"],
                "confirmation": "RESTORE",
                "backup_password": "wrong password value",
            },
        )
        self.assertEqual(wrong_password.status_code, 400)
        self.assertEqual(self.client.get(f"/api/games/{game_id}").status_code, 404)
        restored = self.client.post(
            "/api/backups/restore",
            json={
                "restore_token": preview["token"],
                "confirmation": "RESTORE",
                "backup_password": "correct horse battery staple",
            },
        )
        self.assertEqual(restored.status_code, 200)
        self.assertTrue(restored.json()["safety_backup"])

        game = self.client.get(f"/api/games/{game_id}")
        self.assertEqual(game.status_code, 200)
        self.assertEqual(game.json()["title"], payload["title"])
        self.assertEqual(upload_path.read_bytes(), b"backup-image-content")
        with closing(sqlite3.connect(self._db_path())) as con:
            restored_secret = con.execute(
                "SELECT value FROM app_meta WHERE key = ?", ("cfg:rawg_api_key",)
            ).fetchone()
        self.assertEqual(restored_secret[0], "backup-secret-value")

    def test_automatic_backup_keeps_only_configured_archives(self):
        from backend.services.backup_service import create_automatic_backup

        backup_dir = Path(self._db_path()).parent / "backups"
        backup_dir.mkdir(exist_ok=True)
        expired = backup_dir / "collectabase-auto-backup-20000101T000000Z.zip"
        expired.write_bytes(b"expired-test-backup")

        result = create_automatic_backup(retention=1)
        archive_path = Path(result["path"])
        self.assertTrue(archive_path.exists())
        self.assertEqual(result["retained"], 1)
        self.assertFalse(expired.exists())

        with zipfile.ZipFile(archive_path) as archive:
            self.assertIn("manifest.json", archive.namelist())
            self.assertIn("collection.sqlite", archive.namelist())
            self.assertNotIn("encrypted-secrets.json", archive.namelist())

    def test_automatic_backup_uses_configured_backup_directory(self):
        from backend.services.backup_service import create_automatic_backup

        configured_backup_dir = Path(tempfile.mkdtemp(prefix="collectabase_backup_destination_"))
        with patch.dict(os.environ, {"COLLECTABASE_BACKUP_DIR": str(configured_backup_dir)}):
            result = create_automatic_backup(retention=1)

        archive_path = Path(result["path"])
        self.assertEqual(archive_path.parent, configured_backup_dir)
        self.assertTrue(archive_path.exists())

    def test_settings_info_counts_backups_in_configured_directory(self):
        configured_backup_dir = Path(tempfile.mkdtemp(prefix="collectabase_settings_backups_"))
        (configured_backup_dir / "collectabase-auto-backup-20261005T000000Z.zip").write_bytes(b"backup")

        with patch.dict(os.environ, {"COLLECTABASE_BACKUP_DIR": str(configured_backup_dir)}):
            response = self.client.get("/api/settings/info")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["auto_backup_count"], 1)


    def test_update_all_ebay_tiers_saves_one_snapshot_without_changing_current_value(self):
        platform = self._platform_by_name("PlayStation")
        created = self.client.post("/api/games", json={
            "title": "eBay tier snapshot smoke test",
            "platform_id": platform["id"],
            "item_type": "game",
            "current_value": 123.45,
        })
        self.assertEqual(created.status_code, 200)
        game_id = created.json()["id"]

        saved = self.client.post(f"/api/games/{game_id}/price-history", json={
            "loose_price": 20.0,
            "complete_price": 60.0,
            "new_price": 100.0,
        })

        self.assertEqual(saved.status_code, 200)
        self.assertTrue(saved.json()["ok"])
        history = self.client.get(f"/api/games/{game_id}/price-history").json()
        self.assertEqual(len(history), 1)
        self.assertEqual(history[0]["source"], "ebay_conditions")
        self.assertEqual(history[0]["loose_price"], 20.0)
        self.assertEqual(history[0]["complete_price"], 60.0)
        self.assertEqual(history[0]["new_price"], 100.0)
        refreshed_game = self.client.get(f"/api/games/{game_id}").json()
        self.assertEqual(refreshed_game["current_value"], 123.45)

        empty = self.client.post(f"/api/games/{game_id}/price-history", json={})
        self.assertEqual(empty.status_code, 400)
        negative = self.client.post(f"/api/games/{game_id}/price-history", json={"new_price": -1})
        self.assertEqual(negative.status_code, 400)
        zero = self.client.post(f"/api/games/{game_id}/price-history", json={"new_price": 0})
        self.assertEqual(zero.status_code, 400)
        oversized = self.client.post(f"/api/games/{game_id}/price-history", json={"new_price": 10 ** 400})
        self.assertEqual(oversized.status_code, 400)
        beyond_sqlite_int = self.client.post(f"/api/games/{game_id}/price-history", json={"new_price": 2 ** 63})
        self.assertEqual(beyond_sqlite_int.status_code, 400)
        boolean_true = self.client.post(f"/api/games/{game_id}/price-history", json={"new_price": True})
        self.assertEqual(boolean_true.status_code, 422)
        boolean_false = self.client.post(f"/api/games/{game_id}/price-history", json={"new_price": False})
        self.assertEqual(boolean_false.status_code, 422)
        non_numeric = self.client.post(f"/api/games/{game_id}/price-history", json={"new_price": "not-a-price"})
        self.assertEqual(non_numeric.status_code, 422)
        non_finite = self.client.post(
            f"/api/games/{game_id}/price-history",
            content='{"new_price": NaN}',
            headers={"Content-Type": "application/json"},
        )
        self.assertEqual(non_finite.status_code, 400)
        missing_game = self.client.post("/api/games/999999/price-history", json={"new_price": 10})
        self.assertEqual(missing_game.status_code, 404)
        self.assertEqual(len(self.client.get(f"/api/games/{game_id}/price-history").json()), 1)

        partial_game = self.client.post("/api/games", json={
            "title": "eBay partial tier snapshot smoke test",
            "platform_id": platform["id"],
            "item_type": "game",
            "current_value": 55.0,
        })
        partial_game_id = partial_game.json()["id"]
        partial_saved = self.client.post(
            f"/api/games/{partial_game_id}/price-history",
            json={"complete_price": 72.5},
        )
        self.assertEqual(partial_saved.status_code, 200)
        partial_history = self.client.get(f"/api/games/{partial_game_id}/price-history").json()
        self.assertEqual(len(partial_history), 1)
        self.assertIsNone(partial_history[0]["loose_price"])
        self.assertEqual(partial_history[0]["complete_price"], 72.5)
        self.assertIsNone(partial_history[0]["new_price"])
        self.assertEqual(self.client.get(f"/api/games/{partial_game_id}").json()["current_value"], 55.0)


    def test_price_history_requires_login_when_enabled(self):
        platform = self._platform_by_name("PlayStation")
        created = self.client.post("/api/games", json={
            "title": "eBay tier authorization smoke test",
            "platform_id": platform["id"],
            "item_type": "game",
        })
        game_id = created.json()["id"]
        payload = {"complete_price": 25.0}

        with patch.dict(os.environ, {"COLLECTABASE_REQUIRE_LOGIN": "true"}):
            unauthorized = self.client.post(f"/api/games/{game_id}/price-history", json=payload)
        self.assertEqual(unauthorized.status_code, 401)
        self.assertEqual(self.client.delete(f"/api/games/{game_id}").status_code, 200)

    def test_desktop_endpoints_are_limited_to_the_desktop_build(self):
        import os

        info = self.client.get("/api/system/info").json()
        self.assertFalse(info["desktop"])
        self.assertEqual(self.client.post("/api/system/shutdown").status_code, 404)
        with patch.dict(os.environ, {"COLLECTABASE_DESKTOP": "1"}):
            self.assertTrue(self.client.get("/api/system/info").json()["desktop"])
            refused = self.client.post("/api/system/shutdown")
            self.assertEqual(refused.status_code, 403)

    def test_play_status_rating_and_play_notes_round_trip_and_filter(self):
        platform = self._platform_by_name("PlayStation")
        created = self.client.post("/api/games", json={
            "title": "Play Status Smoke Test",
            "platform_id": platform["id"],
            "item_type": "game",
            "notes": "private general note",
            "play_status": "backlog",
            "personal_rating": 8,
            "play_notes": "Start next weekend",
        })
        self.assertEqual(created.status_code, 200, created.text)
        game_id = created.json()["id"]

        game = self.client.get(f"/api/games/{game_id}").json()
        self.assertEqual(game["play_status"], "backlog")
        self.assertEqual(game["personal_rating"], 8)
        self.assertEqual(game["play_notes"], "Start next weekend")
        self.assertEqual(game["notes"], "private general note")

        backlog = self.client.get("/api/games", params={"play_status": "backlog"}).json()
        self.assertIn(game_id, [row["id"] for row in backlog])
        completed = self.client.get("/api/games", params={"play_status": "completed"}).json()
        self.assertNotIn(game_id, [row["id"] for row in completed])

        updated = self.client.put(f"/api/games/{game_id}", json={
            "play_status": "completed",
            "personal_rating": 0,
            "play_notes": "",
        })
        self.assertEqual(updated.status_code, 200, updated.text)
        game = self.client.get(f"/api/games/{game_id}").json()
        self.assertEqual(game["play_status"], "completed")
        self.assertIsNone(game["personal_rating"])
        self.assertIsNone(game["play_notes"])
        self.assertEqual(game["notes"], "private general note")

        invalid_status = self.client.post("/api/games", json={
            "title": "Invalid Play Status", "platform_id": platform["id"], "play_status": "paused",
        })
        self.assertEqual(invalid_status.status_code, 422)
        for invalid_rating in (11, -1):
            response = self.client.put(f"/api/games/{game_id}", json={"personal_rating": invalid_rating})
            self.assertEqual(response.status_code, 422)

        exported = self.client.get("/api/export/csv")
        self.assertEqual(exported.status_code, 200)
        header = exported.text.splitlines()[0]
        for column in ("Play Status", "Personal Rating", "Play Notes"):
            self.assertIn(column, header)
        self.assertNotIn("Invalid Play Status", exported.text)
        self.assertEqual(self.client.delete(f"/api/games/{game_id}").status_code, 200)

    def test_play_status_csv_validation_and_export_formula_protection(self):
        import csv

        platform = self._platform_by_name("PlayStation")
        created = self.client.post("/api/games", json={
            "title": "Play CSV Formula Test",
            "platform_id": platform["id"],
            "item_type": "game",
            "notes": "=1+1",
            "play_status": "playing",
            "personal_rating": 7,
            "play_notes": "\n=2+2",
        })
        self.assertEqual(created.status_code, 200, created.text)
        game_id = created.json()["id"]

        exported = self.client.get("/api/export/csv")
        rows = list(csv.reader(io.StringIO(exported.text)))
        header = rows[0]
        row = next(entry for entry in rows[1:] if entry[0] == "Play CSV Formula Test")
        self.assertEqual(row[header.index("Notes")], "'=1+1")
        self.assertEqual(row[header.index("Play Notes")], "'\n=2+2")

        invalid = self.client.post("/api/import/csv", files={
            "file": (
                "invalid-play.csv",
                "Title,Platform,Play Status,Personal Rating\n"
                "Play CSV Formula Test,PlayStation,paused,5\n"
                "Bad Rating Row,Brand New Console,backlog,11\n",
                "text/csv",
            )
        })
        self.assertEqual(invalid.status_code, 200, invalid.text)
        body = invalid.json()
        self.assertEqual(body["imported"], 0)
        self.assertEqual(body["skipped_duplicates"], 0)
        self.assertEqual(body["errors"], [
            "Row 2: Invalid play status",
            "Row 3: Invalid personal rating",
        ])
        platforms = {row["name"] for row in self.client.get("/api/platforms").json()}
        self.assertNotIn("Brand New Console", platforms)
        self.assertEqual(self.client.delete(f"/api/games/{game_id}").status_code, 200)

    def test_community_rating_and_card_display_setting(self):
        from backend.api.routes.lookup import _matching_igdb_rating, _normalize_match
        from backend.services.lookup_service import _igdb_rating_value

        self.assertEqual(_igdb_rating_value(97.6), 98)
        self.assertEqual(_igdb_rating_value(41.4), 41)
        self.assertIsNone(_igdb_rating_value(None))
        self.assertEqual(_igdb_rating_value(120), 100)
        item = {"title": "ドラゴンクエスト", "platform_name": "NES"}
        self.assertEqual(_normalize_match("ドラゴンクエスト"), "ドラゴンクエスト")
        self.assertEqual(_matching_igdb_rating(item, [
            {"title": "ドラゴンクエスト", "platforms": ["NES"]},
            {"title": "ドラゴンクエスト", "platforms": ["NES"], "community_rating": 82},
            {"title": "Other Game", "platforms": ["NES"], "community_rating": 99},
        ]), 82)
        self.assertIsNone(_matching_igdb_rating(item, [
            {"title": "ドラゴンクエスト", "platforms": ["PlayStation"], "community_rating": 99},
        ]))

        info = self.client.get("/api/settings/info").json()
        self.assertTrue(info["show_ratings_on_cards"])
        disabled = self.client.post("/api/settings/display-preferences", json={"show_ratings_on_cards": False})
        self.assertEqual(disabled.status_code, 200, disabled.text)
        self.assertFalse(self.client.get("/api/settings/info").json()["show_ratings_on_cards"])
        enabled = self.client.post("/api/settings/display-preferences", json={"show_ratings_on_cards": True})
        self.assertEqual(enabled.status_code, 200, enabled.text)
        self.assertTrue(self.client.get("/api/settings/info").json()["show_ratings_on_cards"])

        platform = self._platform_by_name("PlayStation")
        created = self.client.post("/api/games", json={
            "title": "Community Rating Smoke Test",
            "platform_id": platform["id"],
            "item_type": "game",
            "community_rating": 97,
        })
        self.assertEqual(created.status_code, 200, created.text)
        game_id = created.json()["id"]
        self.assertEqual(self.client.get(f"/api/games/{game_id}").json()["community_rating"], 97)
        for invalid in (101, -2):
            response = self.client.put(f"/api/games/{game_id}", json={"community_rating": invalid})
            self.assertEqual(response.status_code, 422)
        cleared = self.client.put(f"/api/games/{game_id}", json={"community_rating": -1})
        self.assertEqual(cleared.status_code, 200, cleared.text)
        self.assertIsNone(self.client.get(f"/api/games/{game_id}").json()["community_rating"])
        exported = self.client.get("/api/export/csv")
        self.assertIn("Community Rating", exported.text.splitlines()[0])
        self.assertEqual(self.client.delete(f"/api/games/{game_id}").status_code, 200)

    def test_fill_missing_igdb_ratings_job(self):
        platform = self._platform_by_name("PlayStation")
        created = self.client.post("/api/games", json={
            "title": "IGDB Rating Batch Test",
            "platform_id": platform["id"],
            "item_type": "game",
        })
        self.assertEqual(created.status_code, 200, created.text)
        game_id = created.json()["id"]
        lookup = patch(
            "backend.api.routes.lookup.lookup_igdb_title",
            new=AsyncMock(return_value={"results": [{
                "title": "IGDB Rating Batch Test",
                "platforms": ["PlayStation"],
                "community_rating": 86,
            }]}),
        )
        with lookup as mocked:
            started = self.client.post("/api/enrich/ratings", params={"limit": 100})
            self.assertEqual(started.status_code, 200, started.text)
            self.assertGreater(mocked.await_count, 0)
        job_id = started.json()["job_id"]
        job = self.client.get(f"/api/jobs/{job_id}").json()
        self.assertEqual(job["state"], "done")
        self.assertGreaterEqual(job["success"], 1)
        self.assertEqual(self.client.get(f"/api/games/{game_id}").json()["community_rating"], 86)
        self.assertEqual(self.client.post("/api/enrich/ratings", params={"limit": 0}).status_code, 422)
        self.assertEqual(self.client.post("/api/enrich/ratings", params={"limit": 501}).status_code, 422)
        self.assertEqual(self.client.delete(f"/api/games/{game_id}").status_code, 200)

    def test_collection_report_excludes_private_fields_and_includes_estimate(self):
        platform = self._platform_by_name("PlayStation")
        created = self.client.post("/api/games", json={
            "title": "Report Privacy Test",
            "platform_id": platform["id"],
            "item_type": "game",
            "region": "PAL",
            "condition": "Good",
            "completeness": "Loose",
            "quantity": 2,
            "current_value": 30,
            "notes": "SECRET-NOTE",
            "play_notes": "SECRET-PLAY",
            "location": "SECRET-LOCATION",
            "purchase_price": 10,
            "barcode": "SECRET-BARCODE",
            "cover_url": "/uploads/report-cover.jpg",
        })
        self.assertEqual(created.status_code, 200, created.text)
        game_id = created.json()["id"]
        wishlist = self.client.post("/api/games", json={
            "title": "Wishlist Secret Report",
            "platform_id": platform["id"],
            "item_type": "game",
            "is_wishlist": True,
        })
        self.assertEqual(wishlist.status_code, 200, wishlist.text)
        wishlist_id = wishlist.json()["id"]

        report = self.client.get("/api/report/collection")
        self.assertEqual(report.status_code, 200)
        body = report.json()
        row = next(item for item in body["items"] if item["title"] == "Report Privacy Test")
        self.assertEqual(row["estimated_value"], 60.0)
        self.assertEqual(row["quantity"], 2)
        self.assertEqual(row["region"], "PAL")
        self.assertEqual(row["condition"], "Good")
        self.assertEqual(row["completeness"], "Loose")
        self.assertEqual(row["image"], "/uploads/report-cover.jpg")
        self.assertEqual(set(row), {
            "title", "platform", "type", "region", "condition", "completeness",
            "quantity", "estimated_value", "image",
        })
        self.assertNotIn("SECRET", report.text)
        self.assertNotIn("Wishlist Secret Report", report.text)
        self.assertIn("not an insurance appraisal", body["value_note"])
        self.assertGreaterEqual(body["summary"]["total_quantity"], 2)

        csv_response = self.client.get("/api/report/collection.csv")
        self.assertEqual(csv_response.status_code, 200)
        text = csv_response.text
        header = text.splitlines()[0]
        self.assertEqual(
            header,
            "Title,Platform,Type,Region,Condition,Completeness,Quantity,Estimated Value (EUR),Image",
        )
        self.assertNotIn("Not", header)
        self.assertNotIn("Location", header)
        self.assertNotIn("SECRET", text)
        self.assertNotIn("Wishlist Secret Report", text)
        self.assertIn("Report Privacy Test", text)
        self.assertIn("60.00", text)
        self.assertEqual(self.client.delete(f"/api/games/{wishlist_id}").status_code, 200)
        self.assertEqual(self.client.delete(f"/api/games/{game_id}").status_code, 200)


if __name__ == "__main__":
    unittest.main()
