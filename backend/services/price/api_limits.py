"""Persistent provider request reservations shared across application workers."""

from __future__ import annotations

from datetime import datetime, timezone
import time

from ...database import get_db

EBAY_BROWSE_DAILY_LIMIT = 4000
PRICECHARTING_REQUEST_INTERVAL_SECONDS = 1.0


def reserve_rate_limit_slot(provider: str, interval_seconds: float, *, now: float | None = None) -> float:
    """Atomically reserve a cross-process request slot; return seconds to wait."""
    current = time.time() if now is None else float(now)
    interval = max(0.0, float(interval_seconds))
    with get_db() as db:
        row = db.execute(
            """
            INSERT INTO price_provider_rate_limits (provider, next_allowed_at)
            VALUES (?, ?)
            ON CONFLICT(provider) DO UPDATE SET
                next_allowed_at = MAX(price_provider_rate_limits.next_allowed_at, ?) + ?
            RETURNING next_allowed_at
            """,
            (provider, current + interval, current, interval),
        ).fetchone()
        if not row:
            raise RuntimeError("Provider rate-limit reservation returned no slot")
        db.commit()
    reserved_at = float(row["next_allowed_at"]) - interval
    return max(0.0, reserved_at - current)


def reserve_daily_api_request(provider: str, limit: int, *, usage_day: str | None = None) -> bool:
    """Reserve one daily API request, atomically failing closed at the quota."""
    maximum = max(0, int(limit))
    if maximum == 0:
        return False
    day = usage_day or datetime.now(timezone.utc).date().isoformat()
    with get_db() as db:
        row = db.execute(
            """
            INSERT INTO price_provider_daily_usage (provider, usage_day, used)
            VALUES (?, ?, 1)
            ON CONFLICT(provider, usage_day) DO UPDATE SET used = used + 1
            WHERE price_provider_daily_usage.used < ?
            RETURNING used
            """,
            (provider, day, maximum),
        ).fetchone()
        db.commit()
        return row is not None


def get_daily_api_usage(provider: str, *, usage_day: str | None = None) -> int:
    day = usage_day or datetime.now(timezone.utc).date().isoformat()
    with get_db() as db:
        row = db.execute(
            "SELECT used FROM price_provider_daily_usage WHERE provider = ? AND usage_day = ?",
            (provider, day),
        ).fetchone()
    return int(row["used"]) if row else 0


def get_ebay_daily_quota_status() -> dict[str, int]:
    used = get_daily_api_usage("ebay_browse")
    return {
        "limit": EBAY_BROWSE_DAILY_LIMIT,
        "used": used,
        "remaining": max(0, EBAY_BROWSE_DAILY_LIMIT - used),
    }
