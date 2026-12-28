# Collectabase 1.3.0-beta.1 — Beta pre-release

**Pre-release for testing. It is not a stable release and may contain bugs or regressions.**

## Play status and backlog

- Added three optional fields to every owned item: **Play Status** (`Not set`, `Backlog`, `Playing`, `Completed`, `Abandoned`), **Personal Rating** (1–10) and **Play Notes**. They are independent from the existing general Notes field.
- The item form (Add / Edit) exposes the three fields for non-wishlist entries. The detail page shows the play status, rating and play notes when set.
- My Collection has a new **Play Status** filter with counters for each status, including `Not set`, and cards show a badge for the current play status. Open **Backlog** from the filter to see everything queued next. The sort menu also orders items by **Personal Rating High-Low** or **Low-High**; unrated items stay at the end.
- Existing items keep their data and start with `Not set`, no rating and no play notes.

## API and storage

- `POST /api/games` and `PUT /api/games/{id}` accept `play_status`, `personal_rating` (0 clears the rating on update) and `play_notes` (an empty string clears play notes on update). Invalid statuses or ratings outside 0–10 are rejected with HTTP 422.
- `GET /api/games` accepts `play_status=none|backlog|playing|completed|abandoned` as a filter.
- CSV import and export now carry `Play Status`, `Personal Rating` and `Play Notes` as optional columns; older CSV files without them still import unchanged.
- New Alembic migration `e2f3a4b5c6d7_add_play_status_fields.py` adds the three columns.

## Deployment and version handling

- For a prebuilt GHCR deployment, use `ghcr.io/collerico/collectabase:beta` to follow the latest Beta, or `ghcr.io/collerico/collectabase:1.3.0-beta.1` to pin this release. `latest` remains the Stable channel.
- Back up the database and uploads before switching channels. Beta can migrate the database forward; to roll back, stop Beta and restore the pre-Beta database and uploads before starting Stable. Do not run both channels against the same database.

## Verification

- Backend CI-equivalent suite passed on Python 3.11 and 3.14, including a test for creating, filtering, updating, clearing and rejecting play-status values and for the CSV columns.
- Frontend production build, `vue-tsc --noEmit`, and Node tests passed on Node 26.
- The Stable database upgrade test still restores a pre-Beta database and migrates it to the new head while preserving collection data.
