"""Collectabase maintenance CLI (run inside the container).

Usage:
    python -m backend.cli reset-password
"""

from __future__ import annotations

import argparse
import getpass
import sqlite3
import sys
from pathlib import Path

from .services.auth import hash_password


def _sqlite_path(url: str) -> Path:
    if not url.startswith("sqlite:///"):
        raise SystemExit("reset-password supports SQLite databases only.")
    raw = url[len("sqlite:///"):]
    return Path(raw)


def reset_password() -> int:
    from .db.session import get_database_url

    path = _sqlite_path(get_database_url())
    if not path.exists():
        print(f"Database not found: {path}", file=sys.stderr)
        return 1
    password = getpass.getpass("New password: ")
    confirm = getpass.getpass("Confirm new password: ")
    if password != confirm:
        print("Passwords do not match.", file=sys.stderr)
        return 1
    if len(password) < 10:
        print("Password must be at least 10 characters.", file=sys.stderr)
        return 1
    values = hash_password(password)
    connection = sqlite3.connect(path)
    try:
        try:
            row = connection.execute("SELECT id FROM auth_users ORDER BY id LIMIT 1").fetchone()
        except sqlite3.OperationalError:
            print(
                "Login tables are missing. Start this version once so migrations run, then retry.",
                file=sys.stderr,
            )
            return 1
        if not row:
            print("No account exists yet. Enable COLLECTABASE_REQUIRE_LOGIN and use the setup page.", file=sys.stderr)
            return 1
        connection.execute(
            "UPDATE auth_users SET password_hash = ?, password_salt = ?, kdf_n = ?, kdf_r = ?, kdf_p = ? WHERE id = ?",
            (
                values["password_hash"],
                values["password_salt"],
                values["kdf_n"],
                values["kdf_r"],
                values["kdf_p"],
                row[0],
            ),
        )
        connection.execute("DELETE FROM auth_sessions")
        connection.commit()
    finally:
        connection.close()
    print("Password updated. All sessions were signed out.")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="collectabase")
    subparsers = parser.add_subparsers(dest="command", required=True)
    subparsers.add_parser("reset-password", help="Set a new login password and sign out all sessions")
    args = parser.parse_args(argv)
    if args.command == "reset-password":
        return reset_password()
    parser.print_help()
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
