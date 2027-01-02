# Beta changes compared with `main`

This branch prepares the next Beta pre-release, `1.3.0-beta.2`. The moving branch is for ongoing tests; each tag pins one immutable snapshot.

- Target branch: `beta`
- Next prerelease tag: `1.3.0-beta.2`
- Base: `origin/beta` at `543e156` (Beta 1.3.0-beta.1)

## Collection report

- Added **More → Collection Report** (`/report`): a printable HTML report with a print / save-as-PDF button and a CSV download.
- The report lists owned items only (wishlist excluded) with title, platform, type, region, condition, completeness, quantity, local cover image when available and estimated value with quantity multiplication.
- Private data is excluded by design: general notes, play notes, storage location, purchase price/date, barcode and credentials are never returned by the report endpoints.
- Estimated values are clearly labelled as an estimate based on stored current values, not an insurance appraisal. The summary shows entries, physical item count and total estimate.
- Endpoints: `GET /api/report/collection` (JSON) and `GET /api/report/collection.csv`; CSV text cells use the existing formula-safe escaping.
- No database migration is added.
