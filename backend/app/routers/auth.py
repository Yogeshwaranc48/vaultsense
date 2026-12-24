from fastapi import APIRouter, Cookie, Depends, Header, Request, Response, status
from pymongo.database import Database

from app.core.config import get_settings
from app.core.database import get_database
from app.core.dependencies import get_client_ip
from app.core.exceptions import AuthenticationError
from app.core.security import verify_csrf
from app.models.schemas import (
    ForgotPasswordRequest,
    LoginRequest,
    RegisterRequest,
    ResetPasswordRequest,
)
from app.services.auth_service import AuthService

router = APIRouter(prefix="/api/auth", tags=["Authentication"])


def _set_auth_cookies(response: Response, access_token: str, refresh_token: str, csrf_token: str) -> None:
    settings = get_settings()
    samesite = settings.effective_cookie_samesite
    secure = settings.effective_cookie_secure
    response.set_cookie(
        key="vs_access_token",
        value=access_token,
        httponly=True,
        secure=secure,
        samesite=samesite,
        max_age=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        path="/",
    )
    response.set_cookie(
        key="vs_refresh_token",
        value=refresh_token,
        httponly=True,
        secure=secure,
        samesite=samesite,
        max_age=settings.REFRESH_TOKEN_EXPIRE_DAYS * 86400,
        path="/api/auth",
    )
    response.set_cookie(
        key="vs_csrf_token",
        value=csrf_token,
        httponly=False,
        secure=secure,
        samesite=samesite,
        max_age=settings.REFRESH_TOKEN_EXPIRE_DAYS * 86400,
        path="/",
    )


def _clear_auth_cookies(response: Response) -> None:
    settings = get_settings()
    samesite = settings.effective_cookie_samesite
    secure = settings.effective_cookie_secure
    response.delete_cookie("vs_access_token", path="/", secure=secure, samesite=samesite)
    response.delete_cookie("vs_refresh_token", path="/api/auth", secure=secure, samesite=samesite)
    response.delete_cookie("vs_csrf_token", path="/", secure=secure, samesite=samesite)


@router.post("/register", status_code=status.HTTP_201_CREATED)
def register(
    payload: RegisterRequest,
    request: Request,
    response: Response,
    db: Database = Depends(get_database),
):
    service = AuthService(db)
    user, access_token, refresh_token, csrf_token = service.register(
        email=payload.email,
        password=payload.password,
        full_name=payload.full_name,
        occupation=payload.occupation,
        client_ip=get_client_ip(request),
    )
    _set_auth_cookies(response, access_token, refresh_token, csrf_token)
    return {"user": user, "csrf_token": csrf_token}


@router.post("/login")
def login(
    payload: LoginRequest,
    request: Request,
    response: Response,
    db: Database = Depends(get_database),
):
    service = AuthService(db)
    user, access_token, refresh_token, csrf_token = service.login(
        email=payload.email,
        password=payload.password,
        client_ip=get_client_ip(request),
    )
    _set_auth_cookies(response, access_token, refresh_token, csrf_token)
    return {"user": user, "csrf_token": csrf_token}


@router.post("/oauth/supabase")
def login_with_supabase(
    request: Request,
    response: Response,
    authorization: str | None = Header(default=None),
    db: Database = Depends(get_database),
):
    if not authorization or not authorization.lower().startswith("bearer "):
        raise AuthenticationError("Missing Supabase Bearer access token.")
    supabase_token = authorization.split(" ", 1)[1].strip()
    service = AuthService(db)
    user, access_token, refresh_token, csrf_token = service.login_with_supabase_token(
        supabase_token=supabase_token,
        client_ip=get_client_ip(request),
    )
    _set_auth_cookies(response, access_token, refresh_token, csrf_token)
    return {"user": user, "csrf_token": csrf_token}


@router.post("/refresh")
def refresh(
    request: Request,
    response: Response,
    vs_refresh_token: str | None = Cookie(default=None),
    vs_csrf_token: str | None = Cookie(default=None),
    db: Database = Depends(get_database),
):
    if not vs_refresh_token:
        raise AuthenticationError("Refresh token cookie is missing.")
    x_csrf = request.headers.get("X-CSRF-Token")
    if vs_csrf_token or x_csrf:
        verify_csrf(vs_csrf_token, x_csrf)

    service = AuthService(db)
    user, new_access, new_refresh, new_csrf = service.refresh(vs_refresh_token)
    _set_auth_cookies(response, new_access, new_refresh, new_csrf)
    return {"user": user, "csrf_token": new_csrf}


@router.post("/logout")
def logout(
    response: Response,
    vs_refresh_token: str | None = Cookie(default=None),
    db: Database = Depends(get_database),
):
    service = AuthService(db)
    service.logout(vs_refresh_token)
    _clear_auth_cookies(response)
    return {"message": "Logged out successfully."}


@router.post("/forgot-password")
def forgot_password(
    payload: ForgotPasswordRequest,
    request: Request,
    db: Database = Depends(get_database),
):
    service = AuthService(db)
    service.request_password_reset(payload.email, get_client_ip(request))
    return {
        "message": "If an account exists for that email, password reset instructions have been generated."
    }


@router.post("/reset-password")
def reset_password(
    payload: ResetPasswordRequest,
    db: Database = Depends(get_database),
):
    service = AuthService(db)
    service.reset_password(payload.token, payload.new_password)
    return {"message": "Password has been reset successfully. You may now log in."}
