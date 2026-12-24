"""Desktop-only endpoints: instance info and a local shutdown request."""

from __future__ import annotations

import os

from fastapi import APIRouter, HTTPException, Request

from ...services import desktop_control
from ...version import APP_VERSION

router = APIRouter()

SHUTDOWN_HEADER = "X-Collectabase-Desktop"


def desktop_mode() -> bool:
    return os.getenv("COLLECTABASE_DESKTOP", "").strip().lower() in {"1", "true", "yes", "on"}


def _loopback_host(request: Request) -> bool:
    host = (request.headers.get("host") or "").split(":")[0].strip().lower()
    return host in {"127.0.0.1", "localhost", "::1", "[::1]"}


@router.get("/api/system/info")
async def system_info():
    return {"desktop": desktop_mode(), "version": APP_VERSION}


@router.post("/api/system/shutdown")
async def system_shutdown(request: Request):
    if not desktop_mode():
        raise HTTPException(
            status_code=404,
            detail={"code": "not_found", "message": "Shutdown is available in the desktop build only."},
        )
    if not _loopback_host(request):
        raise HTTPException(status_code=403, detail={"code": "forbidden", "message": "Loopback only."})
    if request.headers.get(SHUTDOWN_HEADER) != "shutdown":
        # Same-origin pages send this header; a cross-site form cannot.
        raise HTTPException(
            status_code=403,
            detail={"code": "forbidden", "message": "Missing desktop shutdown header."},
        )
    desktop_control.request_shutdown()
    return {"ok": True, "message": "Collectabase is stopping."}
