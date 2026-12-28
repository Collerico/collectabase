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
