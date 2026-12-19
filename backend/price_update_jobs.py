"""Durable, idempotent bulk price jobs backed by the application database."""

from __future__ import annotations

import json
import time
import uuid
from datetime import datetime, timezone
from typing import Any

from .database import dict_from_row, get_db
from .price_automation import insert_price_history

LEASE_SECONDS = 120.0


class JobLeaseLost(RuntimeError):
    pass


def _now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def _public(row) -> dict[str, Any]:
    data = dict_from_row(row)
    data.pop("lease_token", None)
    data.pop("items_json", None)
    return data


def create_or_get_job(request_id: str, mode: str, items: list[dict]) -> tuple[dict, bool, str | None]:
    if mode not in {"all", "missing"}:
        raise ValueError("mode must be all or missing")
    request_id = str(request_id or "").strip()
    if not request_id or len(request_id) > 128:
        raise ValueError("A valid idempotency request_id is required")
    now = time.time()
    job_id = uuid.uuid4().hex
    token = uuid.uuid4().hex if items else None
    state = "running" if items else "done"
    stamp = _now_iso()
    encoded_items = json.dumps(items, ensure_ascii=False, separators=(",", ":"))
    with get_db() as db:
        expired = db.execute(
            """
            UPDATE bulk_price_jobs
            SET state = 'error', error = 'Worker lease expired; remaining items are pending.',
                pending = MAX(total - visited, 0), finished_at = ?, lease_token = NULL
            WHERE state = 'running' AND heartbeat_at <= ?
            RETURNING *
            """,
            (stamp, now - LEASE_SECONDS),
        ).fetchall()
        for stale_row in expired:
            stale = dict_from_row(stale_row)
            _set_meta(db, "last_bulk_price_update_at", stale["finished_at"])
            _set_meta(db, "last_bulk_price_update_success", str(stale["success"]))
            _set_meta(db, "last_bulk_price_update_failed", str(stale["failed"]))
            _set_meta(db, "last_bulk_price_update_skipped", str(stale["skipped"]))
            _set_meta(db, "last_bulk_price_update_total", str(stale["total"]))
            _set_meta(db, "last_bulk_price_update_error", stale["error"] or "")

        inserted = db.execute(
            """
            INSERT OR IGNORE INTO bulk_price_jobs
                (id, request_id, mode, state, total, progress, visited, success, failed,
                 skipped, pending, started_at, heartbeat_at, finished_at, error,
                 lease_token, items_json)
            VALUES (?, ?, ?, ?, ?, 0, 0, 0, 0, 0, ?, ?, ?, ?, NULL, ?, ?)
            RETURNING id
            """,
            (job_id, request_id, mode, state, len(items), len(items), stamp, now,
             stamp if not items else None, token, encoded_items),
        ).fetchone()
        created = inserted is not None
        row = db.execute(
            "SELECT * FROM bulk_price_jobs WHERE request_id = ?", (request_id,)
        ).fetchone()
        if not row:
            active = db.execute(
                "SELECT id FROM bulk_price_jobs WHERE state = 'running' LIMIT 1"
            ).fetchone()
            if active:
                db.commit()
                raise ValueError("Another bulk price update is already running")
            raise RuntimeError("Bulk job could not be read after creation")
        db.commit()
    job = dict_from_row(row)
    if job["mode"] != mode:
        raise ValueError("request_id was already used for a different bulk update mode")
    return _public(job), created, token if created else None


def _read_and_reconcile(db, row, now: float):
    job = dict_from_row(row)
    if job.get("state") == "running" and float(job.get("heartbeat_at") or 0) <= now - LEASE_SECONDS:
        reconciled = db.execute(
            """
            UPDATE bulk_price_jobs
            SET state = 'error', error = 'Worker lease expired; remaining items are pending.',
                pending = MAX(total - visited, 0), finished_at = ?, lease_token = NULL
            WHERE id = ? AND state = 'running' AND heartbeat_at <= ?
            RETURNING *
            """,
            (_now_iso(), job["id"], now - LEASE_SECONDS),
        ).fetchone()
        snapshot = dict_from_row(reconciled) if reconciled else job
        db.commit()
        return snapshot
    return row


def get_job(job_id: str) -> dict | None:
    with get_db() as db:
        row = db.execute("SELECT * FROM bulk_price_jobs WHERE id = ?", (job_id,)).fetchone()
        if not row:
            return None
        row = _read_and_reconcile(db, row, time.time())
        return _public(row)


def get_job_by_request_id(request_id: str) -> dict | None:
    with get_db() as db:
        row = db.execute("SELECT * FROM bulk_price_jobs WHERE request_id = ?", (request_id,)).fetchone()
        if not row:
            return None
        row = _read_and_reconcile(db, row, time.time())
        return _public(row)


def get_job_items(job_id: str) -> list[dict] | None:
    with get_db() as db:
        row = db.execute("SELECT items_json FROM bulk_price_jobs WHERE id = ?", (job_id,)).fetchone()
    if not row:
        return None
    return json.loads(row["items_json"])


def renew_job_lease(job_id: str, lease_token: str) -> bool:
    now = time.time()
    with get_db() as db:
        row = db.execute(
            """
            UPDATE bulk_price_jobs SET heartbeat_at = ?
            WHERE id = ? AND state = 'running' AND lease_token = ? AND heartbeat_at > ?
            RETURNING id
            """,
            (now, job_id, lease_token, now - LEASE_SECONDS),
        ).fetchone()
        db.commit()
    return row is not None


def _set_meta(db, key: str, value: str) -> None:
    db.execute(
        """
        INSERT INTO app_meta (key, value, updated_at) VALUES (?, ?, CURRENT_TIMESTAMP)
        ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = CURRENT_TIMESTAMP
        """,
        (key, value),
    )


def commit_job_outcome(
    job_id: str,
    lease_token: str,
    game_id: int,
    *,
    outcome: str,
    result: dict | None = None,
    only_missing: bool = False,
) -> dict:
    if outcome not in {"success", "failed", "skipped"}:
        raise ValueError("unsupported outcome")
    now = time.time()
    stamp = _now_iso()
    final_outcome = outcome
    with get_db() as db:
        owned = db.execute(
            """
            UPDATE bulk_price_jobs SET heartbeat_at = ?
            WHERE id = ? AND state = 'running' AND lease_token = ? AND heartbeat_at > ?
            RETURNING id
            """,
            (now, job_id, lease_token, now - LEASE_SECONDS),
        ).fetchone()
        if not owned:
            raise JobLeaseLost("job lease is no longer valid")

        if outcome == "success":
            query = "UPDATE games SET current_value = ? WHERE id = ? AND is_wishlist = 0"
            params: list[Any] = [result["price"], game_id]
            if only_missing:
                query += " AND current_value IS NULL"
            updated = db.execute(query + " RETURNING id", tuple(params)).fetchone()
            if not updated:
                final_outcome = "skipped"
            else:
                insert_price_history(db, game_id, result)

        counters = {
            "success": int(final_outcome == "success"),
            "failed": int(final_outcome == "failed"),
            "skipped": int(final_outcome == "skipped"),
        }
        row = db.execute(
            """
            UPDATE bulk_price_jobs
            SET progress = progress + 1,
                visited = visited + 1,
                success = success + ?,
                failed = failed + ?,
                skipped = skipped + ?,
                pending = MAX(total - (visited + 1), 0),
                state = CASE WHEN visited + 1 >= total THEN 'done' ELSE 'running' END,
                finished_at = CASE WHEN visited + 1 >= total THEN ? ELSE NULL END,
                lease_token = CASE WHEN visited + 1 >= total THEN NULL ELSE lease_token END,
                heartbeat_at = ?
            WHERE id = ? AND state = 'running' AND lease_token = ? AND heartbeat_at > ?
            RETURNING *
            """,
            (counters["success"], counters["failed"], counters["skipped"], stamp, now,
             job_id, lease_token, now - LEASE_SECONDS),
        ).fetchone()
        if not row:
            raise JobLeaseLost("job lease was lost while recording the item outcome")

        job = dict_from_row(row)
        if job["state"] == "done":
            _set_meta(db, "last_bulk_price_update_at", stamp)
            _set_meta(db, "last_bulk_price_update_success", str(job["success"]))
            _set_meta(db, "last_bulk_price_update_failed", str(job["failed"]))
            _set_meta(db, "last_bulk_price_update_skipped", str(job["skipped"]))
            _set_meta(db, "last_bulk_price_update_total", str(job["total"]))
            _set_meta(db, "last_bulk_price_update_error", "")
        db.commit()
        return _public(job)


def finish_job(job_id: str, lease_token: str, *, state: str = "error", error: str = "") -> dict | None:
    if state not in {"error", "cancelled"}:
        raise ValueError("terminal state must be error or cancelled")
    now = time.time()
    with get_db() as db:
        row = db.execute(
            """
            UPDATE bulk_price_jobs
            SET state = ?, error = ?, pending = MAX(total - visited, 0),
                finished_at = ?, lease_token = NULL
            WHERE id = ? AND state = 'running' AND lease_token = ? AND heartbeat_at > ?
            RETURNING *
            """,
            (state, error[:240], _now_iso(), job_id, lease_token, now - LEASE_SECONDS),
        ).fetchone()
        if row and state == "error":
            job = dict_from_row(row)
            _set_meta(db, "last_bulk_price_update_at", job["finished_at"])
            _set_meta(db, "last_bulk_price_update_success", str(job["success"]))
            _set_meta(db, "last_bulk_price_update_failed", str(job["failed"]))
            _set_meta(db, "last_bulk_price_update_skipped", str(job["skipped"]))
            _set_meta(db, "last_bulk_price_update_total", str(job["total"]))
            _set_meta(db, "last_bulk_price_update_error", error[:240])
        db.commit()
        return _public(row) if row else None


def cancel_job(job_id: str) -> dict | None:
    with get_db() as db:
        row = db.execute(
            """
            UPDATE bulk_price_jobs
            SET state = 'cancelled', error = 'Cancelled by user.',
                pending = MAX(total - visited, 0), finished_at = ?, lease_token = NULL
            WHERE id = ? AND state = 'running'
            RETURNING *
            """,
            (_now_iso(), job_id),
        ).fetchone()
        if row:
            job = dict_from_row(row)
            _set_meta(db, "last_bulk_price_update_at", job["finished_at"])
            _set_meta(db, "last_bulk_price_update_success", str(job["success"]))
            _set_meta(db, "last_bulk_price_update_failed", str(job["failed"]))
            _set_meta(db, "last_bulk_price_update_skipped", str(job["skipped"]))
            _set_meta(db, "last_bulk_price_update_total", str(job["total"]))
            _set_meta(db, "last_bulk_price_update_error", job["error"] or "")
            db.commit()
            return _public(job)
    return get_job(job_id)


def list_active_jobs() -> list[dict]:
    with get_db() as db:
        ids = [row["id"] for row in db.execute(
            "SELECT id FROM bulk_price_jobs WHERE state = 'running' ORDER BY started_at"
        ).fetchall()]
    jobs = [get_job(job_id) for job_id in ids]
    return [job for job in jobs if job and job.get("state") == "running"]
