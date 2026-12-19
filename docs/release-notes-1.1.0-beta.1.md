# Collectabase 1.1.0-beta.1 — Beta pre-release

**Pre-release for testing. It is not a stable release and may contain bugs or regressions.**

## What is included

- Atari 2600 and safer automatic platform matching across the console catalog, including NES/SNES and PlayStation/PS2.
- Optional automatic price lookup after adding an owned item with no current value.
- Full-library price refresh and missing-prices-only mode, with provider provenance, durable job recovery, and progress/cancellation status.
- Provider-aware official API usage: configured PriceCharting API for supported items, otherwise configured eBay Browse. Automated flows do not use the local price catalog or scraping.

## Trying the Beta

- Git branch: `beta` (moving development branch).
- Pinned Beta snapshot: Git tag/release `1.1.0-beta.1`.
- GHCR image: `ghcr.io/collerico/collectabase:1.1.0-beta.1`.

Existing Docker Compose data paths and environment-variable names are unchanged. For an existing checkout, back up first, then switch to `beta` and rebuild the container. Do not run Stable and Beta concurrently against the same database.

## Returning to Stable

Beta can advance the SQLite/Alembic schema beyond the Stable `v1.0.0` code. Before switching, create a full backup including the database and uploaded files. To roll back, stop the Beta container, restore the pre-Beta database and uploaded files to the same host paths, then start Stable. Do not use Beta’s Restore screen for rollback; it migrates restored backups forward to the Beta schema. Do not start Stable against a database already migrated by Beta. Data created after the backup must be exported separately if it needs to be kept.
