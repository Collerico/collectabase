"""Access control for administrative endpoints.

Authentication is a single-user login controlled by COLLECTABASE_REQUIRE_LOGIN.
When login is disabled the instance is open (trusted-network mode); when it is
enabled, a valid session cookie is required for administrative actions.
"""

from fastapi import HTTPException, Request

from ..services.auth import auth_enabled, authenticated_user


def admin_protection_status() -> dict:
    return {"auth_mode": "login" if auth_enabled() else "open"}


async def require_admin_access(request: Request):
    if not auth_enabled():
        return
    if authenticated_user(request) is None:
        raise HTTPException(
            status_code=401,
            detail={"code": "unauthorized", "message": "Login required."},
        )
