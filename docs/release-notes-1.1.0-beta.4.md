# Collectabase 1.1.0-beta.4 — Beta pre-release

**Pre-release for testing. It is not a stable release and may contain bugs or regressions.**

## Collection identity and duplicate detection

- A physical copy is now identified by title, platform, type, region, condition, and completeness. A PAL and a JP copy of the same game are no longer reported as duplicates, and the same rule applies to CSV imports.
- Blank and missing optional attributes compare equal, so legacy entries without region/condition still match a new entry that leaves them empty.

## CSV import

- UTF-8 with or without a BOM is accepted (Excel exports work directly), with a Latin-1 fallback only when the file is not valid UTF-8. Japanese, Chinese, Cyrillic, and accented titles import correctly.
- Header names are matched case-insensitively and tolerate leading/trailing spaces. Fields containing commas, quotes, or line breaks must be double-quoted.
- New **Download sample CSV** button and `GET /api/import/csv/sample`, returning a UTF-8 BOM example with a Japanese title, a PAL row, and empty optional fields.
- The README and the Import page document the columns, required fields, quoting rules, duplicate identity, and the `Wishlist` flag (`yes`/`true`/`1`).

## Deployment and version handling

- No database schema migration is added by this release. Container startup still applies pending Alembic migrations automatically, and the running application version is recorded in the existing `app_meta` table.
- For a prebuilt GHCR deployment, use `ghcr.io/collerico/collectabase:beta` to follow the latest Beta, or `ghcr.io/collerico/collectabase:1.1.0-beta.4` to pin this release. `latest` remains the Stable channel.
- Back up the database and uploads before switching channels. Beta can migrate the database forward; to roll back, stop Beta and restore the pre-Beta database and uploads before starting Stable. Do not run both channels against the same database.

## Verification

- Backend CI-equivalent suite: 143 tests passed on Python 3.11.18 and Python 3.14.10, including the existing Stable-head database upgrade with collection data preserved.
- Frontend clean install, Vite production build, `vue-tsc --noEmit`, and 29 Node tests passed on Node 26.14.0/npm 12.2.3.
- New CSV tests cover UTF-8 BOM plus Japanese titles, uppercase headers, quoted commas, and a full sample-download round trip.
- `npm audit` and `pip-audit` reported no known vulnerabilities; `uv pip check` passed.
