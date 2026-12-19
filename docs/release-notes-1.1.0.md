# Collectabase 1.1.0

Stable release, promoted from `1.1.0-beta.4`. This is the first stable release since `v1.0.0`.

## New features

- **Atari 2600 support** — the console is now part of the default platform list, with metadata matching for its regional and provider aliases.
- **Automatic pricing when adding a game** — a new item can be priced immediately on save using the configured provider, without opening the Price Browser first.
- **Bulk price updates** — Settings offers a full refresh that overwrites current values and a missing-only fill that only writes items without a price. Jobs report per-item progress and can be followed from the UI.
- **Exact console matching** — metadata autofill now maps provider platform names to exact canonical platforms and explicit aliases (for example Famicom → NES and Super Famicom → SNES). Substring matching is gone, so `PlayStation 2` and `PlayStation`, or `NES` and `SNES`, can no longer be confused.
- **Physical-copy duplicate detection** — a copy is identified by title, platform, type, region, condition, and completeness. A PAL and a JP copy, or a Mint and a Good copy, are distinct entries; identical entries still return a 409 warning and can be forced.
- **CSV import improvements** — UTF-8 (with or without BOM) is accepted with a Latin-1 fallback, headers are matched case- and space-insensitively, Japanese and accented titles round-trip, and the same physical-copy duplicate rule applies. A **Download sample CSV** button and `GET /api/import/csv/sample` provide a working template.

## Security and reliability

- Static file serving now uses Starlette `StaticFiles` instead of custom filesystem handling, with traversal, symlink, and null-byte regression coverage.
- CSV import errors return controlled messages while details stay in server logs.
- PriceCharting links are parsed with an allowlisted host set and validated into origin-relative product paths.

## Dependency and runtime updates

- updated Node.js from 20 to 26
- updated Python from 3.11 to 3.14
- updated FastAPI from 0.133.1 to 0.165.0
- updated cryptography from >=44.0.0 to 50.0.2
- updated Starlette from 1.3.1 to 1.10.0
- updated SQLAlchemy from >=2.0.25 to 2.1.9
- updated Alembic from 1.13.1 to 1.20.1
- updated HTTPX from 0.26.0 to 0.29.0
- updated Uvicorn from 0.27.0 to 0.55.0
- updated python-multipart from 0.0.31 to 0.0.34
- updated beautifulsoup4 from 4.12.3 to 4.15.0
- updated APScheduler from 3.10.4 to 3.11.3
- updated python-dotenv from 1.2.2 to 1.2.4
- updated Vite from 6.4.4 to 8.4.0
- updated Vue from 3.5.42 to 3.5.46
- updated Vue Router from 4.2.0 to 5.6.0
- updated Pinia from 3.0.4 to 4.1.0
- updated Chart.js from 4.4.0 to 4.6.2
- updated vue-chartjs from 5.3.0 to 5.3.7
- updated @zxing/browser from 0.1.5 to 0.2.1
- updated @vitejs/plugin-vue from 5.2.4 to 6.0.11
- updated @vue/tsconfig from 0.9.0 to 0.9.1
- replaced @tsconfig/node20 20.1.9 with @tsconfig/node26 26.0.2
- updated TypeScript from 5.9.3 to 6.0.3
- updated vue-tsc from 3.2.5 to 3.3.14

## Upgrade notes

- No database schema migration is required beyond the existing startup Alembic upgrades. Paths and environment variables are unchanged.
- Back up the database and uploads before changing channels. To roll back to `v1.0.0`, stop the container and restore that backup before starting the older image; the downgrade itself is not automated.

## Fork changes versus upstream

This release is published by the `Collerico/collectabase` fork of [`TheDachlatte007/collectabase`](https://github.com/TheDachlatte007/collectabase). Compared with upstream it adds security hardening for file serving, imports, and PriceCharting URL validation; refreshed dependencies and runtimes; expanded eBay price tracking with marketplace-aware searches, shipping opt-in, and condition-aware estimates; the CSV import tooling described above; and Unraid Stable/Beta templates backed by GHCR image publishing.
