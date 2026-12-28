# Collectabase 1.2.0-beta.2

Beta patch on top of 1.2.0-beta.1.

## Fixed

- The Settings storage card now measures the database file through the same resolved path the application uses everywhere else. Containers that do not set `DATABASE_URL` previously reported `Unknown` and showed “Storage needs attention” even when the database was present and healthy.

## Unchanged from 1.2.0-beta.1

- `COLLECTABASE_REQUIRE_LOGIN=true` enables the single-user login; without it the app stays open. First setup is completed from a local or private network, and later logins work from any network.
- Passwords are stored as salted scrypt hashes; sessions use an HttpOnly cookie and hashed server-side tokens.
- `ADMIN_API_KEY` remains removed.
- Password recovery: `docker exec -it collectabase python -m backend.cli reset-password`.

## Upgrade notes

- No new schema revision: databases already on `1.2.0-beta.1` stay on `d1a2b3c4d5e6`.
- Immutable image: `ghcr.io/collerico/collectabase:1.2.0-beta.2`; the moving `beta` tag follows it.
