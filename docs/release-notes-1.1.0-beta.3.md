# Collectabase 1.1.0-beta.3 — Beta pre-release

**Pre-release for testing. It is not a stable release and may contain bugs or regressions.**

## Platform metadata fixes

- Famicom, Famicon, Family Computer, and Nintendo Family Computer metadata now resolve to NES; Super Famicom and Super Famicon resolve to SNES. The same aliases are applied in the backend price canonicalizer.
- When a metadata result matches several local consoles (for example SNES and NES), the console field stays unset and lists the candidate consoles, instead of silently choosing one.
- Exact platform matching is now guarded by regression tests, so PlayStation 4 metadata cannot resolve to the original PlayStation. This behavior was already in Beta 1.1.0-beta.2; Stable `latest` still uses the older substring matcher.

## Deployment and version handling

- No database schema migration is added by this release. Container startup still applies pending Alembic migrations automatically before serving requests, and the running application version is recorded in the existing `app_meta` table.
- For a prebuilt GHCR deployment, use `ghcr.io/collerico/collectabase:beta` to follow the latest Beta, or `ghcr.io/collerico/collectabase:1.1.0-beta.3` to pin this release. `latest` remains the Stable channel.
- Back up the database and uploads before switching channels. Beta can migrate the database forward; to roll back, stop Beta and restore the pre-Beta database and uploads before starting Stable. Do not run both channels against the same database.

## Verification

- Backend CI-equivalent suite: 138 tests passed on Python 3.11.18 and Python 3.14.10, including the existing Stable-head database upgrade with collection data preserved.
- Frontend clean install, Vite production build, `vue-tsc --noEmit`, and 29 Node tests passed on Node 26.14.0/npm 12.2.3.
- `npm audit` and `pip-audit` reported no known vulnerabilities; `uv pip check` passed.
