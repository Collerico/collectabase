"""Authentication endpoints: status, first-run setup, login, logout, password change."""

from __future__ import annotations

import ipaddress

from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel

from ...database import get_db
from ...services import auth

router = APIRouter()

COOKIE_MAX_AGE = int(auth.SESSION_TTL.total_seconds())


class Credentials(BaseModel):
    username: str = ""
    password: str = ""


class PasswordChange(BaseModel):
    current_password: str = ""
    new_password: str = ""


def _validate_password(password: str) -> None:
    if len(password) < 10:
        raise HTTPException(
            status_code=400,
            detail={"code": "bad_request", "message": "Password must be at least 10 characters."},
        )
    if len(password) > 256:
        raise HTTPException(
            status_code=400,
            detail={"code": "bad_request", "message": "Password is too long."},
        )


def _validate_username(username: str) -> str:
    username = username.strip()
    if not (3 <= len(username) <= 64):
        raise HTTPException(
            status_code=400,
            detail={"code": "bad_request", "message": "Username must be 3-64 characters."},
        )
    if any(ch.isspace() for ch in username):
        raise HTTPException(
            status_code=400,
            detail={"code": "bad_request", "message": "Username cannot contain spaces."},
        )
    return username


def _is_local_client(request: Request) -> bool:
    """Allow first-run setup only from loopback or a private network."""
    host = request.client.host if request.client else ""
    if host in {"testclient", "localhost"}:
        return True
    try:
        address = ipaddress.ip_address(host.split("%")[0])
    except ValueError:
        return False
    return address.is_loopback or address.is_private


def _same_origin(request: Request) -> bool:
    origin = request.headers.get("origin")
    if not origin:
        return True
    host = request.headers.get("host", "")
    return origin.split("://", 1)[-1].rstrip("/") == host.rstrip("/")


def _set_session_cookie(response: Response, request: Request, token: str) -> None:
    secure = request.url.scheme == "https" or (
        request.headers.get("x-forwarded-proto", "").split(",")[0].strip() == "https"
    )
    response.set_cookie(
        auth.SESSION_COOKIE,
        token,
        max_age=COOKIE_MAX_AGE,
        httponly=True,
        samesite="strict",
        secure=secure,
        path="/",
    )


def _clear_session_cookie(response: Response) -> None:
    response.delete_cookie(auth.SESSION_COOKIE, path="/")


def _client_key(request: Request) -> str:
    return request.client.host if request.client else "unknown"


@router.get("/api/auth/status")
async def auth_status(request: Request):
    if not auth.auth_enabled():
        return {"require_login": False, "initialized": True, "authenticated": True, "username": None}
    with get_db() as db:
        user = auth.get_user(db)
        session_user = auth.resolve_session(db, request.cookies.get(auth.SESSION_COOKIE))
    return {
        "require_login": True,
        "initialized": user is not None,
        "authenticated": session_user is not None,
        "username": session_user["username"] if session_user else None,
    }


@router.post("/api/auth/setup")
async def auth_setup(payload: Credentials, request: Request, response: Response):
    if not auth.auth_enabled():
        raise HTTPException(status_code=400, detail={"code": "bad_request", "message": "Login is disabled."})
    if not _is_local_client(request):
        raise HTTPException(
            status_code=403,
            detail={
                "code": "forbidden",
                "message": "Complete the first setup from a local or private network.",
            },
        )
    if not _same_origin(request):
        raise HTTPException(status_code=403, detail={"code": "forbidden", "message": "Cross-origin request refused."})
    username = _validate_username(payload.username)
    _validate_password(payload.password)
    with get_db() as db:
        if auth.get_user(db):
            raise HTTPException(
                status_code=409,
                detail={"code": "conflict", "message": "An account already exists. Use the login page."},
            )
        auth.create_user(db, username, payload.password)
        user = auth.get_user(db)
        token = auth.create_session(db, user["id"])
    _set_session_cookie(response, request, token)
    return {"ok": True, "username": username}


@router.post("/api/auth/login")
async def auth_login(payload: Credentials, request: Request, response: Response):
    if not auth.auth_enabled():
        raise HTTPException(status_code=400, detail={"code": "bad_request", "message": "Login is disabled."})
    if not _same_origin(request):
        raise HTTPException(status_code=403, detail={"code": "forbidden", "message": "Cross-origin request refused."})
    key = _client_key(request)
    if auth.rate_limited(key):
        raise HTTPException(
            status_code=429,
            detail={"code": "rate_limited", "message": "Too many attempts. Try again in a few minutes."},
        )
    with get_db() as db:
        user = auth.get_user(db)
        if not user or not auth.verify_password(payload.password, user) or payload.username.strip() != user["username"]:
            auth.record_failure(key)
            raise HTTPException(
                status_code=401,
                detail={"code": "unauthorized", "message": "Invalid username or password."},
            )
        auth.clear_failures(key)
        token = auth.create_session(db, user["id"])
    _set_session_cookie(response, request, token)
    return {"ok": True, "username": user["username"]}


@router.post("/api/auth/logout")
async def auth_logout(request: Request, response: Response):
    token = request.cookies.get(auth.SESSION_COOKIE)
    if token:
        with get_db() as db:
            auth.delete_session(db, token)
    _clear_session_cookie(response)
    return {"ok": True}


@router.post("/api/auth/password")
async def auth_change_password(payload: PasswordChange, request: Request):
    if not auth.auth_enabled():
        raise HTTPException(status_code=400, detail={"code": "bad_request", "message": "Login is disabled."})
    if not _same_origin(request):
        raise HTTPException(status_code=403, detail={"code": "forbidden", "message": "Cross-origin request refused."})
    with get_db() as db:
        session_user = auth.resolve_session(db, request.cookies.get(auth.SESSION_COOKIE))
        if not session_user:
            raise HTTPException(status_code=401, detail={"code": "unauthorized", "message": "Login required."})
        user = auth.get_user(db)
        if not user or not auth.verify_password(payload.current_password, user):
            raise HTTPException(
                status_code=400,
                detail={"code": "bad_request", "message": "Current password is incorrect."},
            )
        _validate_password(payload.new_password)
        auth.update_password(db, user["id"], payload.new_password)
        auth.revoke_user_sessions(db)
    return {"ok": True, "message": "Password updated. Sign in again."}
