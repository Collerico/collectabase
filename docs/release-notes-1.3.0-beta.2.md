## Beta notice

This is a pre-release for testing and may contain bugs. It may migrate your SQLite database forward. Back up your database before switching from Stable, restore the pre-Beta backup before returning to Stable, and never run Stable and Beta against the same database.

## Collection report

- Added **More → Collection Report** (`/report`), a printable report for documenting your collection: use the **Print / Save PDF** button or download the CSV.
- Each owned item lists title, platform, type, region, condition, completeness, quantity, its local cover image when available, and an estimated value. Wishlist entries are excluded.
- The summary shows entries, physical item count and total estimated value. Values are explicitly labelled as an estimate based on stored current values, not an insurance appraisal.
- Private information is left out: general notes, play notes, storage locations, purchase price and date, barcode and credentials are not included in the report or its CSV.
- CSV export supports the same privacy rules and neutralizes formula-leading text cells.

## Packaging

- No prebuilt Windows executable is included for this Beta; the Windows package is provided only for Stable releases.
- For Beta containers, use `ghcr.io/collerico/collectabase:beta` or pin `1.3.0-beta.2`. The `latest` tag remains Stable.
- Existing Docker paths and environment variables are unchanged; no database migration is added by this Beta.
