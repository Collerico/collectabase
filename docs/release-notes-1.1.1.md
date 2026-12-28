# Collectabase 1.1.1

Patch release for the Stable channel.

## Fixed

- The Settings storage card now measures the database file through the same resolved path the application uses everywhere else. Containers that do not set `DATABASE_URL` previously reported `Unknown` and showed “Storage needs attention” even when the database was present and healthy.

## Windows package

This release also provides a Windows 11 build that runs without Docker:

- `CollectabaseSetup-1.1.1.exe` — setup with two modes: standard (`C:\Program Files\Collectabase`, data in `%LOCALAPPDATA%\Collectabase`) or portable (chosen folder, data inside `<folder>\data`). The installer adds a Start menu entry and asks on uninstall whether to keep the data folder.
- `Collectabase-portable-1.1.1.zip` — unpacked application; data defaults to `%LOCALAPPDATA%\Collectabase`.
- `SHA256SUMS.txt` — checksums for both files.

The setup is not code-signed, so Windows SmartScreen can show “Windows protected your PC”. Download only from this release and verify the SHA-256 before running. The cautious alternative is building the installer from source; see [docs/windows-desktop.md](https://github.com/Collerico/collectabase/blob/main/docs/windows-desktop.md).

The application listens only on `127.0.0.1`, starts on port 1337 and moves to the next free port when needed. Stop it with the **Quit** button in the top-right corner or the tray icon → **Exit**; closing the browser tab alone does not stop the server. There is no auto-update and no background service.

## Compatibility

- No schema change: existing databases keep their current Alembic revision.
- Paths, volumes, environment variables and the Docker Compose file are unchanged.
- Immutable image: `ghcr.io/collerico/collectabase:1.1.1`; `latest` follows the Stable channel.
