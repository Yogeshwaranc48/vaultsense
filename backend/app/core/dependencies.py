from typing import Optional
from fastapi import Cookie, Depends, Header, Request
from pymongo.database import Database

from app.core.config import get_settings
from app.core.database import get_database
from app.core.exceptions import AuthenticationError
from app.core.security import decode_access_token, verify_csrf
from app.core.supabase_auth import verify_supabase_access_token

CSRF_EXEMPT_PATHS = {
    "/api/auth/login",
    "/api/auth/register",
    "/api/auth/oauth/supabase",
    "/api/auth/forgot-password",
    "/api/auth/reset-password",
}


def get_client_ip(request: Request) -> str:
    forwarded = request.headers.get("X-Forwarded-For")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


def get_current_user_id(
    request: Request,
    vs_access_token: Optional[str] = Cookie(default=None),
    vs_csrf_token: Optional[str] = Cookie(default=None),
    x_csrf_token: Optional[str] = Header(default=None),
    authorization: Optional[str] = Header(default=None),
    db: Database = Depends(get_database),
) -> str:
    token: Optional[str] = None
    using_cookie = False

    if authorization and authorization.lower().startswith("bearer "):
        token = authorization.split(" ", 1)[1].strip()
    elif vs_access_token:
        token = vs_access_token
        using_cookie = True

    if not token:
        raise AuthenticationError("Authentication required.")

    # Enforce double-submit CSRF protection on state-changing cookie-authenticated requests
    if using_cookie and request.method in {"POST", "PUT", "PATCH", "DELETE"}:
        if request.url.path not in CSRF_EXEMPT_PATHS:
            verify_csrf(vs_csrf_token, x_csrf_token)

    try:
        payload = decode_access_token(token)
        user_id = payload.get("sub")
        if not user_id:
            raise AuthenticationError("Invalid access token payload.")
        user = db.users.find_one({"user_id": user_id, "is_active": True}, {"user_id": 1})
    except AuthenticationError as primary_err:
        settings = get_settings()
        if authorization and (settings.SUPABASE_URL.strip() or settings.SUPABASE_JWT_SECRET.strip()):
            supa_claims = verify_supabase_access_token(token)
            supa_uid = supa_claims["sub"]
            user = db.users.find_one(
                {"$or": [{"supabase_user_id": supa_uid}, {"user_id": supa_uid}], "is_active": True},
                {"user_id": 1},
            )
            if not user:
                raise AuthenticationError("Account not registered. Complete OAuth sign-in first.")
            return user["user_id"]
        raise primary_err

    if not user:
        raise AuthenticationError("Account is inactive or does not exist.")

    return user_id
