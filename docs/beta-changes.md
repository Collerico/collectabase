# Beta changes compared with `main`

This branch carries the Beta feature set for the pre-release `1.1.0-beta.1`. The moving branch is for ongoing tests; this tag pins one immutable snapshot.

- Local branch: `beta`
- Prerelease tag: `1.1.0-beta.1` (unprefixed, as requested)
- Base: refreshed `origin/main` at `dcbabf82ac798ca1d573ae66f93054b9ab6fcd0f`
- Worktree: `/home/hermes/projects/collectabase-beta`

## Console catalog and metadata matching

- Added **Atari 2600** as the canonical display name, with `Atari VCS`, `Atari VCS 2600`, and `VCS 2600` aliases.
- Added a migration for existing non-empty platform catalogs. Fresh installs still seed the complete default platform list; the migration deliberately does not insert a lone Atari row into an empty table, which would suppress the existing seed-if-empty routine. Downgrade removes only a row the migration itself inserted, never a pre-existing Atari entry.
- Replaced substring-based metadata platform selection with exact normalized names and explicit aliases. If a provider result maps to several consoles—or duplicate case/format variants exist locally—no arbitrary console is selected; an existing selection is retained only if it is among those matches.
- Added regression coverage for every default platform name plus adjacent console families, particularly PlayStation/PS2, NES/SNES, DS/3DS, Switch/Switch 2, Wii/Wii U, and Game Boy variants.

## Automatic and bulk price updates

- Added a server-side **automatic price-on-add** preference, enabled by default. It schedules a lookup only after creating an owned item with no current value; explicit current values and wishlist entries are left untouched. The preference can be disabled in Settings.
- Automated lookups use the official PriceCharting API when configured and supported, otherwise eBay Browse when configured. They do not use the local price catalog or automatic scraping. A configured provider that returns no usable price does not trigger cross-source fallback.
- The requested completeness tier is preferred when present. Missing tiers fall back only to the same provider's generic value (PriceCharting Loose or eBay's mixed-condition Market median). Existing values are left unchanged if no usable quote is found.
- Added separate **Update entire library** and **Update items without a price** actions. Full refresh overwrites current values; missing-only uses a conditional update so concurrent values are not overwritten. Price-history rows preserve provider and tier provenance.
- Bulk jobs are persisted in SQLite with a stable request ID, one-active-job guard, lease fencing, progress/outcome/pending counts, cancellation, stale-worker reconciliation before a new start, and request-ID recovery. Expired jobs are reaped before the single-active-job guard rejects a new request. Bulk start and cancellation require admin access. The UI persists pending recovery information in session storage before starting and keeps retries idempotent.
- Shared request budgets are reserved in the database across workers: PriceCharting is paced at one request per second and eBay Browse is capped at 4,000 automated Browse requests per UTC day. These limits follow the previous provider review and were not revalidated against provider terms in this release pass.

## Schema and migrations

- `b8c9d0e1f2a3_add_atari_2600_platform.py` adds Atari 2600 to populated installations.
- `c9d0e1f2a3b4_add_bulk_price_job_store.py` adds durable price-job and provider-budget tables.

## Verification recorded locally

- Backend CI command (including the added test modules): **129 tests passed**.
- Frontend: Vite production build passed, `vue-tsc --noEmit` passed, and **27 Node tests passed**.
- Migration/seed coverage: existing populated platform table, fresh default platform seed, and a single Alembic head.
- Provider integrations were exercised with mocks/fixtures; no live price lookup was run.

## Beta release and UI notices

- Application/package version is `1.1.0-beta.1`; the requested unprefixed SemVer tag is accepted by the container publishing workflow. Stable remains `v1.0.0`.
- CI runs on the `beta` branch. A push of the prerelease tag triggers the GHCR image workflow; prerelease tags do not create a `latest` image alias.
- The compact red BETA badge and hover warning appear only on My Collection. A dismissible rollback notice appears there once per browser for this Beta version, using local storage.
- The Compose file, data paths, and existing environment-variable names remain unchanged. Beta can advance the SQLite schema beyond what Stable understands. Before switching, create a full backup including the database and uploaded files. To roll back safely, stop Beta, restore the pre-Beta database and uploads to the same host paths before starting Stable. Do not use Beta’s Restore screen for rollback; it migrates restored backups forward to the Beta schema. Do not start Stable against a Beta-migrated database, and do not run Stable and Beta against the same database concurrently. Changes made after the backup must be exported separately.
