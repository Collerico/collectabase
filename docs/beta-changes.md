# Beta changes compared with `main`

This branch prepares the next Beta pre-release, `1.2.0-beta.2`. The moving branch is for ongoing tests; each tag pins one immutable snapshot.

- Target branch: `beta`
- Local preparation branch: `fix/storage-beta-2`
- Next prerelease tag: `1.2.0-beta.2` (unprefixed)
- Base: `origin/beta` at `ce331d1` (tag `1.2.0-beta.1`)
- Worktree: `/home/hermes/projects/collectabase-platform-autofill`

## Console catalog and metadata matching

- Added **Atari 2600** as the canonical display name, with `Atari VCS`, `Atari VCS 2600`, and `VCS 2600` aliases.
- Added a migration for existing non-empty platform catalogs. Fresh installs still seed the complete default platform list; the migration deliberately does not insert a lone Atari row into an empty table, which would suppress the existing seed-if-empty routine. Downgrade removes only a row the migration itself inserted, never a pre-existing Atari entry.
- Replaced substring-based metadata platform selection with exact normalized names and explicit aliases. If a provider result maps to several consoles—or duplicate case/format variants exist locally—no arbitrary console is selected; an existing selection is retained only if it is among those matches.
- Added regression coverage for every default platform name plus adjacent console families, particularly PlayStation/PS2, NES/SNES, DS/3DS, Switch/Switch 2, Wii/Wii U, and Game Boy variants.

## Automatic and bulk price updates

- Added a server-side **automatic price-on-add** preference, enabled by default. It schedules a lookup only after creating an owned item with no current value; explicit current values and wishlist entries are left untouched. The preference can be disabled in Settings.
- Automated lookups use the official PriceCharting API when configured and supported, otherwise eBay Browse when configured. They do not use the local price catalog or automatic scraping. A configured provider that returns no usable price does not trigger cross-source fallback.
- The requested completeness tier is preferred when present. Missing tiers fall back only to the same provider's generic value (PriceCharting Loose or eBay's mixed-condition Market median). Existing values are left unchanged if no usable quote is found.
- Added separate **Update entire library** and **Update items without a price** actions. Full refresh overwrites current values; missing-only uses a conditional update so concurrent values are not overwritten. Price-history rows preserve provider and tier provenance.
- Bulk jobs are persisted in SQLite with a stable request ID, one-active-job guard, lease fencing, progress/outcome/pending counts, cancellation, stale-worker reconciliation before a new start, and request-ID recovery. Expired jobs are reaped before the single-active-job guard rejects a new request. Bulk start and cancellation require admin access. The UI persists pending recovery information in session storage before starting and keeps retries idempotent.
- Shared request budgets are reserved in the database across workers: PriceCharting is paced at one request per second and eBay Browse is capped at 4,000 automated Browse requests per UTC day. These limits follow the previous provider review and were not revalidated against provider terms in this release pass.

## Dependency refresh

- Updated the backend runtime to current stable FastAPI/Starlette, SQLAlchemy/Alembic, HTTPX, Uvicorn, multipart, dotenv, cryptography, BeautifulSoup, and APScheduler releases. `requirements.txt` and `requirements-test.txt` are compiled, pinned locks sourced from the corresponding `.in` files.
- Added `httpx2` only to the test lock. Current Starlette deprecates its TestClient adapter for `httpx`; selecting `httpx2` removes that warning without shipping the test adapter in the runtime image.
- Updated the frontend to Vite 8, `@vitejs/plugin-vue` 6, Vue Router 5, Pinia 4, ZXing Browser 0.2, and current compatible Vue/Chart.js tooling. TypeScript is pinned to 6.0.3, the latest 6.x release; the installed Volar TypeScript adapter declares `<7`, and `vue-tsc --noEmit` fails with TypeScript 7.0.2.
- Updated the Docker build to Node 26 and Python 3.14; CI tests both Python 3.11 and 3.14. GitHub Actions and Docker actions now use current major releases whose action runtimes are Node 24, removing the Node 20 deprecation warning.
- NPM and Python dependency audits report no known vulnerabilities in the resolved updated trees.

## Schema and migrations

- `b8c9d0e1f2a3_add_atari_2600_platform.py` adds Atari 2600 to populated installations.
- `c9d0e1f2a3b4_add_bulk_price_job_store.py` adds durable price-job and provider-budget tables.
- `d1a2b3c4d5e6_add_auth_tables.py` adds the single-user login tables.

The dependency refresh does not alter application models or require a new database migration. The existing startup path applies any pending Alembic revisions automatically before serving requests. Alembic's `alembic_version` table remains the source of truth for schema state; the application version is recorded in the existing `app_meta` table after a successful startup migration. This adds no schema revision. The first release that records an application version cannot infer the previous version for Beta 1.1.0-beta.1 installs, because that release did not store it; subsequent starts record the previous and current version and log the transition.

## Beta 3 platform metadata fixes

- Famicom, Famicon, Family Computer, and Nintendo Family Computer metadata now resolve to NES; Super Famicom and Super Famicon resolve to SNES in both the frontend matcher and the backend price canonicalizer.
- When a metadata result matches several local consoles (for example SNES and NES), the console field stays unset and lists the candidate consoles instead of choosing arbitrarily.
- Regression tests lock in exact platform matching, so PlayStation 4 metadata cannot resolve to the original PlayStation.

## Beta 4 collection and CSV changes

- Duplicate detection now identifies a physical copy by title, platform, type, region, condition, and completeness. A PAL and a JP copy of the same game are no longer reported as duplicates, and the same rule applies to CSV imports.
- CSV import decodes UTF-8 with or without a BOM (Excel exports) and falls back to Latin-1 only when needed, so Japanese, Chinese, Cyrillic, and accented titles import correctly. Header names are matched case-insensitively and may contain leading/trailing spaces.
- Added a **Download sample CSV** action and `GET /api/import/csv/sample`, returning a UTF-8 BOM example with a Japanese title, a PAL row, and empty optional fields.
- The README and Import page now document the CSV columns, required fields, quoting rules, the duplicate identity, and the `Wishlist` flag.

## Beta 1 (1.2.0) login protection

- New `COLLECTABASE_REQUIRE_LOGIN=true` switches on a single-user login. With the flag unset the app stays fully open with no login and no network restriction; enabling it over an existing collection only adds the login in front and keeps all data.
- First start with login enabled shows an in-app setup page (styled like Collectabase) to create the one account. Setup is accepted only from a local or private network so a public visitor cannot claim the account; later logins work from any network. There are no default credentials, no generated password and nothing secret in environment variables or logs: only a salted scrypt hash is stored in the database.
- Sessions use an HttpOnly, SameSite=Strict cookie backed by a database table of hashed tokens. Login attempts are rate-limited; password changes sign out every session.
- The old `ADMIN_API_KEY` mechanism is removed. The authenticated session covers administrative actions, and the legacy key is no longer read from the environment or sent by the UI.
- Password recovery is CLI-only: `docker exec -it collectabase python -m backend.cli reset-password` prompts for a new password and invalidates all sessions. It is documented in the README.
- Migration `d1a2b3c4d5e6_add_auth_tables.py` creates `auth_users` and `auth_sessions`; no existing table or row is modified.

## Verification recorded locally

- Backend CI command: **145 tests passed on both Python 3.11.18 and 3.14.10**; Alembic upgraded fresh and Stable-head SQLite databases through the single head `d1a2b3c4d5e6`, preserving collection data and without the previous SQLAlchemy deprecation warnings.
- Frontend: clean `npm ci`, Vite 8 production build, `vue-tsc --noEmit`, and **29 Node tests passed** on Node 26.14.0/npm 12.2.3.
- `npm audit` and `pip-audit` reported zero vulnerabilities; `uv pip check` passed.
- Migration/seed coverage: existing populated platform table, fresh default platform seed, and the application-version transition record without adding a DB migration.
- Provider integrations were exercised with mocks/fixtures; no live price lookup was run.
- Docker is not installed on the VM, so the updated image build has not been exercised locally. No GitHub Actions run is available because this preparation branch has not been pushed.

## Beta release and UI notices

- Application/package version is `1.2.0-beta.2`; the requested unprefixed SemVer tag is accepted by the container publishing workflow. Stable remains `v1.0.0`.
- CI runs on the `beta` branch. Each prerelease version tag triggers the GHCR publisher and moves the mutable `beta` alias; immutable tags such as `1.2.0-beta.2` remain available for pinning. `latest` is emitted only from the default/main branch, and prereleases do not move the stable `major.minor` alias.
- The compact red BETA badge and hover warning appear only on My Collection. A dismissible rollback notice appears there once per browser for the active Beta version, using local storage.
- The Compose file, data paths, and existing environment-variable names remain unchanged. Beta can advance the SQLite schema beyond what Stable understands. Before switching, create a full backup including the database and uploaded files. To roll back safely, stop Beta, restore the pre-Beta database and uploads to the same host paths before starting Stable. Do not use Beta’s Restore screen for rollback; it migrates restored backups forward to the Beta schema. Do not start Stable against a Beta-migrated database, and do not run Stable and Beta against the same database concurrently. Changes made after the backup must be exported separately.
