"""Single-user local authentication: password hashing, sessions and the login flag."""

from __future__ import annotations

import hashlib
import hmac
import os
import secrets
import threading
import time
from datetime import datetime, timedelta, timezone

SESSION_COOKIE = "collectabase_session"
SESSION_TTL = timedelta(days=30)
_TRUE_VALUES = {"1", "true", "yes", "on"}

_ATTEMPT_LOCK = threading.Lock()
_ATTEMPTS: dict[str, list[float]] = {}
MAX_ATTEMPTS = 5
WINDOW_SECONDS = 600

SCRYPT_N = 2 ** 15
SCRYPT_R = 8
SCRYPT_P = 1
SCRYPT_MAXMEM = 64 * 1024 * 1024


def auth_enabled() -> bool:
    return str(os.getenv("COLLECTABASE_REQUIRE_LOGIN", "")).strip().lower() in _TRUE_VALUES


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def hash_password(password: str) -> dict:
    salt = secrets.token_bytes(16)
    digest = hashlib.scrypt(
        password.encode("utf-8"),
        salt=salt,
        n=SCRYPT_N,
        r=SCRYPT_R,
        p=SCRYPT_P,
        dklen=32,
        maxmem=SCRYPT_MAXMEM,
    )
    return {
        "password_hash": digest.hex(),
        "password_salt": salt.hex(),
        "kdf_n": SCRYPT_N,
        "kdf_r": SCRYPT_R,
        "kdf_p": SCRYPT_P,
    }


def verify_password(password: str, row) -> bool:
    try:
        salt = bytes.fromhex(row["password_salt"])
        expected = bytes.fromhex(row["password_hash"])
        digest = hashlib.scrypt(
            password.encode("utf-8"),
            salt=salt,
            n=int(row["kdf_n"]),
            r=int(row["kdf_r"]),
            p=int(row["kdf_p"]),
            dklen=len(expected),
            maxmem=SCRYPT_MAXMEM,
        )
    except (ValueError, TypeError):
        return False
    return hmac.compare_digest(digest, expected)


def get_user(db):
    row = db.execute(
        "SELECT id, username, password_hash, password_salt, kdf_n, kdf_r, kdf_p "
        "FROM auth_users ORDER BY id LIMIT 1"
    ).fetchone()
    if not row:
        return None
    if hasattr(row, "_mapping"):
        return dict(row._mapping)
    return {
        "id": row[0],
        "username": row[1],
        "password_hash": row[2],
        "password_salt": row[3],
        "kdf_n": row[4],
        "kdf_r": row[5],
        "kdf_p": row[6],
    }


def create_user(db, username: str, password: str) -> None:
    if get_user(db):
        raise ValueError("user_exists")
    values = hash_password(password)
    now = _now()
    db.execute(
        "INSERT INTO auth_users (username, password_hash, password_salt, kdf_n, kdf_r, kdf_p, created_at, updated_at) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (
            username,
            values["password_hash"],
            values["password_salt"],
            values["kdf_n"],
            values["kdf_r"],
            values["kdf_p"],
            now,
            now,
        ),
    )
    db.commit()


def update_password(db, user_id: int, password: str) -> None:
    values = hash_password(password)
    db.execute(
        "UPDATE auth_users SET password_hash = ?, password_salt = ?, kdf_n = ?, kdf_r = ?, kdf_p = ?, updated_at = ? "
        "WHERE id = ?",
        (
            values["password_hash"],
            values["password_salt"],
            values["kdf_n"],
            values["kdf_r"],
            values["kdf_p"],
            _now(),
            user_id,
        ),
    )
    db.commit()


def _token_hash(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def create_session(db, user_id: int) -> str:
    token = secrets.token_urlsafe(32)
    now = datetime.now(timezone.utc)
    db.execute(
        "INSERT INTO auth_sessions (token_hash, user_id, created_at, last_seen_at, expires_at) "
        "VALUES (?, ?, ?, ?, ?)",
        (
            _token_hash(token),
            user_id,
            now.isoformat(timespec="seconds"),
            now.isoformat(timespec="seconds"),
            (now + SESSION_TTL).isoformat(timespec="seconds"),
        ),
    )
    db.commit()
    return token


def resolve_session(db, token: str | None):
    if not token:
        return None
    row = db.execute(
        "SELECT s.token_hash, s.expires_at, u.id, u.username FROM auth_sessions s "
        "JOIN auth_users u ON u.id = s.user_id WHERE s.token_hash = ?",
        (_token_hash(token),),
    ).fetchone()
    if not row:
        return None
    expires = row[1]
    if expires and datetime.fromisoformat(expires) <= datetime.now(timezone.utc):
        delete_session(db, token)
        return None
    db.execute(
        "UPDATE auth_sessions SET last_seen_at = ? WHERE token_hash = ?",
        (_now(), _token_hash(token)),
    )
    db.commit()
    if hasattr(row, "_mapping"):
        return {"id": row[2], "username": row[3]}
    return {"id": row[2], "username": row[3]}


def delete_session(db, token: str | None) -> None:
    if not token:
        return
    db.execute("DELETE FROM auth_sessions WHERE token_hash = ?", (_token_hash(token),))
    db.commit()


def revoke_user_sessions(db) -> None:
    db.execute("DELETE FROM auth_sessions")
    db.commit()


def purge_expired_sessions(db) -> None:
    db.execute("DELETE FROM auth_sessions WHERE expires_at <= ?", (_now(),))
    db.commit()


def rate_limited(key: str) -> bool:
    now = time.monotonic()
    with _ATTEMPT_LOCK:
        attempts = [stamp for stamp in _ATTEMPTS.get(key, []) if now - stamp < WINDOW_SECONDS]
        _ATTEMPTS[key] = attempts
        return len(attempts) >= MAX_ATTEMPTS


def record_failure(key: str) -> None:
    with _ATTEMPT_LOCK:
        _ATTEMPTS.setdefault(key, []).append(time.monotonic())


def clear_failures(key: str) -> None:
    with _ATTEMPT_LOCK:
        _ATTEMPTS.pop(key, None)


def reset_attempts() -> None:
    """Test helper: drop the in-memory login throttle."""
    with _ATTEMPT_LOCK:
        _ATTEMPTS.clear()


def authenticated_user(request):
    """Resolve the logged-in user for a request, or None when auth is disabled/absent."""
    if not auth_enabled():
        return None
    token = request.cookies.get(SESSION_COOKIE)
    if not token:
        return None
    from ..database import get_db

    try:
        with get_db() as db:
            return resolve_session(db, token)
    except Exception:
        return None
