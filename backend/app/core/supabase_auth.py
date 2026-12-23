from functools import lru_cache
from typing import Any, Dict, Optional

import httpx
import jwt
from jwt import PyJWKClient

from app.core.config import get_settings
from app.core.exceptions import AuthenticationError


@lru_cache(maxsize=4)
def _get_jwks_client(jwks_url: str) -> PyJWKClient:
    return PyJWKClient(jwks_url, cache_keys=True)


def _normalize_claims(claims: Dict[str, Any]) -> Dict[str, Any]:
    sub = claims.get("sub")
    email = (claims.get("email") or "").strip().lower()
    if not sub or not email:
        raise AuthenticationError("Supabase token is missing required user identity claims.")

    meta = claims.get("user_metadata") or {}
    app_meta = claims.get("app_metadata") or {}
    full_name = (
        meta.get("full_name")
        or meta.get("name")
        or claims.get("name")
        or email.split("@")[0]
    )
    avatar_url = meta.get("avatar_url") or meta.get("picture")
    email_verified = bool(
        meta.get("email_verified")
        or claims.get("email_confirmed_at")
        or claims.get("confirmed_at")
        or app_meta.get("provider") == "google"
    )
    return {
        "sub": str(sub),
        "email": email,
        "email_verified": email_verified,
        "full_name": str(full_name).strip()[:100],
        "avatar_url": str(avatar_url).strip() if avatar_url else None,
        "provider": str(app_meta.get("provider") or "supabase"),
    }


def verify_supabase_access_token(token: str) -> Dict[str, Any]:
    """
    Verify a Supabase access token server-side using:
    1. HS256 shared JWT secret (if SUPABASE_JWT_SECRET is configured),
    2. JWKS public key verification (ES256/RS256 via SUPABASE_URL), or
    3. Supabase Auth /auth/v1/user validation fallback.
    """
    settings = get_settings()
    if not token or len(token) < 20:
        raise AuthenticationError("Missing or malformed Supabase access token.")

    try:
        header = jwt.get_unverified_header(token)
        alg = header.get("alg", "")
    except jwt.PyJWTError:
        raise AuthenticationError("Invalid Supabase token header.")

    if alg == "HS256" and settings.SUPABASE_JWT_SECRET.strip():
        try:
            claims = jwt.decode(
                token,
                settings.SUPABASE_JWT_SECRET.strip(),
                algorithms=["HS256"],
                audience="authenticated",
            )
            return _normalize_claims(claims)
        except jwt.ExpiredSignatureError:
            raise AuthenticationError("Supabase session has expired. Please sign in again.")
        except jwt.PyJWTError:
            raise AuthenticationError("Invalid Supabase token signature.")

    supabase_url = settings.SUPABASE_URL.strip().rstrip("/")
    if alg in {"ES256", "RS256"} and supabase_url:
        try:
            jwks_client = _get_jwks_client(f"{supabase_url}/auth/v1/.well-known/jwks.json")
            signing_key = jwks_client.get_signing_key_from_jwt(token)
            claims = jwt.decode(
                token,
                signing_key.key,
                algorithms=[alg],
                audience="authenticated",
            )
            return _normalize_claims(claims)
        except jwt.ExpiredSignatureError:
            raise AuthenticationError("Supabase session has expired. Please sign in again.")
        except jwt.PyJWTError:
            pass
        except Exception:
            pass

    if supabase_url and settings.SUPABASE_ANON_KEY.strip():
        try:
            with httpx.Client(timeout=8.0) as client:
                resp = client.get(
                    f"{supabase_url}/auth/v1/user",
                    headers={
                        "apikey": settings.SUPABASE_ANON_KEY.strip(),
                        "Authorization": f"Bearer {token}",
                    },
                )
            if resp.status_code == 200:
                user_json = resp.json()
                return _normalize_claims(
                    {
                        "sub": user_json.get("id"),
                        "email": user_json.get("email"),
                        "email_confirmed_at": user_json.get("email_confirmed_at"),
                        "user_metadata": user_json.get("user_metadata"),
                        "app_metadata": user_json.get("app_metadata"),
                    }
                )
            if resp.status_code in {401, 403}:
                raise AuthenticationError("Supabase session is invalid or expired.")
        except AuthenticationError:
            raise
        except Exception:
            raise AuthenticationError("Unable to verify Supabase authentication session.")

    raise AuthenticationError("Supabase authentication is not configured on the server.")
