# Collectabase 1.2.0-beta.1

This Beta replaces the optional `ADMIN_API_KEY` with a single-user login that can be turned on per instance. It is the first step toward removing the credential warning reported by GitHub code scanning.

## Login protection

- Set `COLLECTABASE_REQUIRE_LOGIN=true` to require a login before collection data, settings, backups and uploaded files are served. Without the variable the app stays fully open and reachable, with no network restriction, as before.
- The first start with login enabled opens an in-app setup page in the Collectabase style. Setup is limited to local or private networks so a public visitor cannot claim the account; later logins work from any network. You choose the username and password; no default account or generated password exists, and nothing is written to environment variables or logs.
- Passwords are stored as salted scrypt hashes. Sessions use an HttpOnly, SameSite=Strict cookie and hashed server-side tokens; repeated failed logins are rate-limited.
- Existing collections are kept as they are: enabling the flag only puts the login page in front of the data. Disabling and re-enabling the flag reuses the same account.
- Password changes are available in Settings and sign out every session.

## Removed

- `ADMIN_API_KEY` and the `X-Admin-Key` header are gone. Administrative endpoints now rely on the session (or remain open when login is disabled). The Unraid template and Compose example expose `COLLECTABASE_REQUIRE_LOGIN` instead.

## Password recovery

Reset a forgotten password from the container shell:

```bash
docker exec -it collectabase python -m backend.cli reset-password
```

The command prompts for a new password, stores only its hash, and signs out all sessions.

## Upgrade notes

- Database migration `d1a2b3c4d5e6` adds the `auth_users` and `auth_sessions` tables and leaves existing data untouched.
- Beta can advance the SQLite schema beyond Stable. Back up the database and uploads before switching channels, and do not run Stable and Beta against the same database.
- Immutable image tags: `ghcr.io/collerico/collectabase:1.2.0-beta.1`; the moving `beta` tag points to the latest pre-release. `latest` remains the Stable channel.
