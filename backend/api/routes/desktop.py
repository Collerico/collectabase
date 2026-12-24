"""Desktop-only endpoints: instance info and a local shutdown request."""

from __future__ import annotations

import os
import threading

from fastapi import APIRouter, HTTPException

from ...version import APP_VERSION

router = APIRouter()


def desktop_mode() -> bool:
    return os.getenv("COLLECTABASE_DESKTOP", "").strip().lower() in {"1", "true", "yes", "on"}


@router.get("/api/system/info")
async def system_info():
    return {"desktop": desktop_mode(), "version": APP_VERSION}


@router.post("/api/system/shutdown")
async def system_shutdown():
    if not desktop_mode():
        raise HTTPException(
            status_code=404,
            detail={"code": "not_found", "message": "Shutdown is available in the desktop build only."},
        )
    # Let the response reach the browser before the process disappears.
    threading.Timer(0.4, lambda: os._exit(0)).start()
    return {"ok": True, "message": "Collectabase is stopping."}
