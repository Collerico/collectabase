# Collectabase 1.3.0-beta.1 — Beta pre-release

**Pre-release for testing. It is not a stable release and may contain bugs or regressions.**

## Play status and backlog

- Added three optional fields to every owned item: **Play Status** (`Not set`, `Backlog`, `Playing`, `Completed`, `Abandoned`), **Personal Rating** (1–10) and **Play Notes**. They are independent from the existing general Notes field.
- The item form (Add / Edit) exposes the three fields for non-wishlist entries. The detail page shows the play status, rating and play notes when set.
- My Collection has a new **Play Status** filter with counters for each status, including `Not set`, and cards show a badge for the current play status. Open **Backlog** from the filter to see everything queued next. The sort menu also orders items by **Personal Rating High-Low** or **Low-High**; unrated items stay at the end.
- Existing items keep their data and start with `Not set`, no rating and no play notes.

## IGDB community rating on collection cards

- Games can store the IGDB community rating (0–100 from IGDB user votes); only the score is kept, without vote counts, dates or history. The existing IGDB lookup on Add/Edit and **Auto-Fetch Cover** on the item page fill it when available; selecting a different IGDB result without a rating clears the previous score. The Add/Edit form also shows an editable **Community Rating** field with a **0-100 / 1-10** scale selector: values entered on the 1–10 scale are converted to the stored 0–100 scale (8 → 80, 8.5 → 85).
- My Collection optionally shows, on each card, the **Personal Rating on the left** and the **IGDB community rating on the right**, scaled from 0–100 to 0–10 by rounding (97 → 10, 41 → 4), with the number coloured from red to green.
- A new setting under Automation, **Collection card ratings**, is enabled by default and can hide both ratings without deleting or changing any data (`POST /api/settings/display-preferences`, `show_ratings_on_cards` in `/api/settings/info`).
- CSV export/import carries an optional `Community Rating` column.
- Existing items keep their data; select IGDB metadata in Edit, use **Auto-Fetch Cover** on the item page, or open **More → IGDB Ratings** to fill missing IGDB ratings for owned items in batches. The menu page runs a background job, starts from where the previous run stopped, and never touches existing personal ratings or items that already have a community rating.

## API and storage

- `POST /api/games` and `PUT /api/games/{id}` accept `play_status`, `personal_rating` (0 clears the rating on update) and `play_notes` (an empty string clears play notes on update). `community_rating` accepts 0–100; `-1` clears it on update. Invalid statuses or out-of-range ratings are rejected with HTTP 422.
- `GET /api/games` accepts `play_status=none|backlog|playing|completed|abandoned` as a filter.
- CSV import and export now carry `Play Status`, `Personal Rating` and `Play Notes` as optional columns; older CSV files without them still import unchanged.
- New Alembic migration `e2f3a4b5c6d7_add_play_status_fields.py` adds the three columns; `f3a4b5c6d7e8_add_community_rating.py` adds the IGDB `community_rating` column.

## Deployment and version handling

- For a prebuilt GHCR deployment, use `ghcr.io/collerico/collectabase:beta` to follow the latest Beta, or `ghcr.io/collerico/collectabase:1.3.0-beta.1` to pin this release. `latest` remains the Stable channel.
- Back up the database and uploads before switching channels. Beta can migrate the database forward; to roll back, stop Beta and restore the pre-Beta database and uploads before starting Stable. Do not run both channels against the same database.

## Verification

- Backend CI-equivalent suite passed on Python 3.11 and 3.14, including a test for creating, filtering, updating, clearing and rejecting play-status values and for the CSV columns.
- Frontend production build, `vue-tsc --noEmit`, and Node tests passed on Node 26.
- The Stable database upgrade test still restores a pre-Beta database and migrates it to the new head while preserving collection data.
