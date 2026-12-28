# Beta changes compared with `main`

This branch prepares the next Beta pre-release, `1.3.0-beta.1`. The moving branch is for ongoing tests; each tag pins one immutable snapshot.

- Target branch: `beta`
- Next prerelease tag: `1.3.0-beta.1` (unprefixed)
- Base: `origin/beta` at `6c36c81` (Stable 1.2.0 plus follow-up fixes)

## Play status and backlog

- Added optional `play_status` (`none`, `backlog`, `playing`, `completed`, `abandoned`), `personal_rating` (1–10) and `play_notes` to owned items, separate from general Notes.
- Migration `e2f3a4b5c6d7_add_play_status_fields.py` adds the columns with `play_status` defaulting to `none`.
- API validation rejects unknown statuses and ratings outside 0–10 (0 clears a rating; an empty string clears play notes). List filtering by `play_status` and CSV import/export columns are included.
- The Add/Edit form exposes the fields; the detail page shows them; My Collection adds a Play Status filter with counters, card badges and Personal Rating High-Low / Low-High sorting (unrated last).

## IGDB community rating on collection cards

- Added nullable `community_rating` (0–100) filled from IGDB `rating` during metadata selection or Auto-Fetch; only the score is stored; `-1` on update clears it.
- On collection cards the personal rating appears on the left and the IGDB community rating on the right, scaled 0–10 by rounding, coloured from red to green.
- Display is optional through the default-on **Collection card ratings** setting (`show_ratings_on_cards`), which hides both ratings without touching data.
- CSV import/export carries an optional `Community Rating` column.
- Added **More → IGDB Ratings** (`/ratings`, `POST /api/enrich/ratings?limit=…`), a background job that fills missing community ratings for owned items in batches. A stored cursor resumes from the previous run; missing ratings are reported, and existing personal or community ratings are left unchanged.
