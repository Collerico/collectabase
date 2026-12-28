# Collectabase 1.2.0

Stable release that replaces the legacy `ADMIN_API_KEY` with an optional single-user login and brings the Windows desktop package to version 1.2.0.

## Login protection

- `COLLECTABASE_REQUIRE_LOGIN=true` enables a single-user login in front of collection data, settings, backups and uploaded files. Without it the app stays open as before.
- The first start with the gate enabled shows an in-app setup page to create the only account. There are no default credentials and nothing secret in environment variables or logs: only a salted scrypt hash is stored in the database. Setup is accepted from a local or private network; later logins work from any network.
- Sessions use an HttpOnly cookie and hashed server-side tokens; repeated failed logins are rate-limited. Password changes sign out every session.
- `ADMIN_API_KEY` and the `X-Admin-Key` header are removed from the backend, frontend, Compose example and Unraid template. The Unraid template exposes `COLLECTABASE_REQUIRE_LOGIN` instead.
- Password recovery is CLI-only: `docker exec -it collectabase python -m backend.cli reset-password` (or `Collectabase.exe --data-dir <folder> --reset-password` on Windows).

## Fixed

- The Settings storage card now reads the database size through the configured database path. Containers without `DATABASE_URL` no longer report `Unknown` / “Storage needs attention” when the database is healthy.
- Console matching maps Famicom and Family Computer metadata to NES, Super Famicom to SNES, and selects the correct PlayStation generation.
- CSV import supports UTF-8 titles in Japanese and other languages, documents the column format, detects duplicate physical copies by title, platform, type, region, condition and completeness, and provides a downloadable sample file.

## Windows package

Version 1.2.0 includes the Windows 11 installer and portable ZIP built from this release, with the login gate available. The setup offers standard (`Program Files`, data in `%LOCALAPPDATA%\Collectabase`) and portable (chosen folder, data inside `<folder>\data`) modes, warns about cloud-synced folders, and asks on uninstall whether to keep the data folder. Details, SmartScreen notes and build-from-source steps are in [docs/windows-desktop.md](https://github.com/Collerico/collectabase/blob/main/docs/windows-desktop.md).

## Upgrade notes

- Migration `d1a2b3c4d5e6` adds `auth_users` and `auth_sessions`; existing tables and rows are untouched.
- Existing installations keep opening without a login until `COLLECTABASE_REQUIRE_LOGIN` is set. Enabling it later keeps the collection and only adds the login page in front.
- Docker paths, volumes and environment variables are unchanged. If you previously set `ADMIN_API_KEY`, it is now ignored and can be removed.
- Windows 1.1.1 packages remain available; the 1.2.0 package is required for the login gate on Windows.
- Images: `ghcr.io/collerico/collectabase:1.2.0`, `1.2`, and `latest`; the moving `beta` tag remains on the Beta channel.
