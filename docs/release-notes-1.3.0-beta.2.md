## Collection Report

Added **More → Collection Report** (`/report`), a printable HTML report with **Print / Save PDF** and CSV download.

- Lists owned items (excluding wishlist entries) with title, platform, type, region, condition, completeness, quantity, and a local cover image when available.
- Shows estimated value per item using the stored current value multiplied by quantity, plus totals for entries, physical items, and estimated value. Estimates are based on stored current values and are not an insurance appraisal.
- Excludes notes, play notes, storage locations, purchase details, barcodes, credentials, and remote images. CSV follows the same privacy rules and neutralizes formula-leading text cells.

## Beta notes

- This pre-release is for testing. Back up your database before switching from Stable. The beta may migrate it forward; restore your backup before returning to Stable.
- Do not run Stable and Beta against the same database at the same time.
- Use `ghcr.io/collerico/collectabase:beta` or pin `1.3.0-beta.2`. The `latest` tag remains Stable; existing Docker paths and environment variables are unchanged.
- No database migration was added in this release. A prebuilt Windows executable is available for Stable only.
