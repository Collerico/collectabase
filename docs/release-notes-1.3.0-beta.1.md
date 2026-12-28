## Beta notice

This is a pre-release for testing and may contain bugs. It may migrate your SQLite database forward. Back up your database before switching from Stable, restore the pre-Beta backup before returning to Stable, and never run Stable and Beta against the same database.

## Play status and backlog

- Add optional Play Status (Not set, Backlog, Playing, Completed, or Abandoned), Personal Rating (1–10), and Play Notes to owned items. Play Notes are separate from the existing general Notes field.
- Set these fields when adding or editing an item, view them on item details, and filter My Collection by play status with counters and badges.
- Sort by Personal Rating, high-to-low or low-to-high; unrated items remain last.
- The API accepts and validates these fields. Set a rating to `0` to clear it, or clear Play Notes by submitting an empty value. `GET /api/games` supports the `play_status` filter.
- CSV import and export support optional Play Status, Personal Rating, and Play Notes columns; older CSV files remain compatible. Invalid play-status or rating rows now report errors instead of being silently coerced. CSV export neutralizes formula-leading text cells.

## IGDB community ratings

- Store the IGDB community rating (0–100) separately from your Personal Rating. Only the score is stored—no vote counts, dates, or rating history.
- Matching IGDB metadata can fill a missing community rating automatically, using title and platform matches that support Unicode. Existing ratings are not overwritten. Auto-Fetch also updates the rating.
- If selected metadata has no rating, a stale score is cleared after confirmation when a manual value exists.
- My Collection can show Personal Rating on the left and IGDB community rating on the right. Community scores are scaled from 0–100 to 0–10 by rounding (for example, 97 → 10 and 41 → 4), with the number colored from red to green. Ratings appear only when available; tiles with neither rating show no rating display.
- The default-on **Settings > Collection card ratings** option (`show_ratings_on_cards`) controls display of both ratings without changing stored data.
- Add or edit Community Rating manually using either a 0–100 or 1–10 scale. Decimal values on the 1–10 scale convert to 0–100 (8 → 80; 8.5 → 85); leave the field blank to clear it.
- Use **More > IGDB Ratings** (`/ratings`) to fill missing ratings for owned items in background batches. The tool uses a cursor, validates title and platform matches, never overwrites existing ratings, and reports items filled versus items without an IGDB rating.
- CSV supports an optional Community Rating column, validated from 0–100.

## Database migrations

- `e2f3a4b5c6d7`: Play Status, Personal Rating, and Play Notes.
- `f3a4b5c6d7e8`: IGDB community rating.

## Packaging

- No prebuilt Windows executable is included for this Beta; the Windows package is provided only for Stable releases.
- For Beta containers, use `ghcr.io/collerico/collectabase:beta` or pin `1.3.0-beta.1`. The `latest` tag remains Stable.
- Existing Docker paths and environment variables are unchanged.
