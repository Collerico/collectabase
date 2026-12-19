# Collectabase 1.1.0-beta.2 — Beta pre-release

**Pre-release for testing. It is not a stable release and may contain bugs or regressions.**

## Dependency refresh

- Updated the Python runtime base to Python 3.14 and the frontend build base to Node 26.
- Updated FastAPI, Starlette, SQLAlchemy, Alembic, HTTPX, Uvicorn, multipart, BeautifulSoup, APScheduler, and related runtime packages to current stable releases; dependencies are pinned in generated runtime and test locks.
- Added `httpx2` only to the backend test lock. Starlette's current TestClient deprecates its HTTPX adapter; the new adapter removes that warning.
- Updated the frontend to Vite 8, `@vitejs/plugin-vue` 6, Vue Router 5, Pinia 4, and current compatible packages. TypeScript is 6.0.3, the newest version accepted by the current Vue language tooling; TypeScript 7 has an incompatible peer constraint.
- Updated GitHub Actions and Docker actions to current major releases using the Node 24 action runtime. CI installs Node 26 and tests Python 3.11 and 3.14.

## Database and version handling

- This dependency refresh adds no database schema migration. Existing `alembic_version` remains authoritative for schema revisions, and container startup applies pending Alembic migrations automatically before serving requests.
- After successful startup, Collectabase records the running application version in the existing `app_meta` table and logs version transitions. No new schema revision or Docker path/environment-variable change is required.
- For a prebuilt GHCR deployment, use `ghcr.io/collerico/collectabase:beta` to follow the latest Beta, or `ghcr.io/collerico/collectabase:1.1.0-beta.2` to pin this release. `latest` remains the Stable channel. The source Compose file continues to use `build: .` for local development.
- Back up the database and uploads before switching channels. Beta can migrate the database forward; to roll back, stop Beta and restore the pre-Beta database and uploads before starting Stable. Do not run both channels against the same database.
- Since Beta 1.1.0-beta.1 did not record an application version, the first 1.1.0-beta.2 startup on an existing Beta 1.1.0-beta.1 database records its current version as the initial value; subsequent upgrades can report the previous version.

## Verification

- Backend CI-equivalent suite: 136 tests passed on Python 3.11.18 and Python 3.14.10, including an existing Stable-head database upgrade with collection data preserved.
- Frontend clean install, Vite production build, `vue-tsc --noEmit`, and 26 Node tests passed on Node 26.14.0/npm 12.2.3.
- `npm audit` and `pip-audit` reported no known vulnerabilities; `uv pip check` passed.
- Alembic upgraded a fresh SQLite database to `c9d0e1f2a3b4`; existing migration/seed regression tests passed.
- Local Docker image builds should be verified by the GitHub container workflow before publication.
