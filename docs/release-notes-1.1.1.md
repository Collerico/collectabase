# Collectabase 1.1.1

Patch release for the Stable channel.

## Fixed

- The Settings storage card now measures the database file through the same resolved path the application uses everywhere else. Containers that do not set `DATABASE_URL` previously reported `Unknown` and showed “Storage needs attention” even when the database was present and healthy.

## Compatibility

- No schema change: existing databases keep their current Alembic revision.
- Paths, volumes, environment variables and the Docker Compose file are unchanged.
- Immutable image: `ghcr.io/collerico/collectabase:1.1.1`; `latest` follows the Stable channel.
