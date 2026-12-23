import secrets
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Tuple

from pymongo.database import Database

from app.core.config import get_settings
from app.core.database import to_decimal128, utc_now
from app.core.exceptions import AuthenticationError, ConflictError, NotFoundError
from app.core.security import (
    auth_rate_limiter,
    create_access_token,
    create_refresh_token,
    decode_refresh_token,
    generate_csrf_token,
    hash_password,
    hash_token,
    verify_password,
)
from app.core.supabase_auth import verify_supabase_access_token


def _format_user_response(user_doc: Dict[str, Any], profile_doc: Dict[str, Any], prefs_doc: Dict[str, Any]) -> Dict[str, Any]:
    income_target = profile_doc.get("monthly_income_target")
    return {
        "user_id": user_doc["user_id"],
        "email": user_doc["email"],
        "full_name": profile_doc.get("full_name", ""),
        "avatar_url": profile_doc.get("avatar_url"),
        "occupation": profile_doc.get("occupation"),
        "monthly_income_target": float(income_target.to_decimal()) if income_target is not None else None,
        "currency": prefs_doc.get("currency", "INR"),
        "preferences": {
            "exclude_transfers_from_expenses": prefs_doc.get("exclude_transfers_from_expenses", True),
            "exclude_investments_from_expenses": prefs_doc.get("exclude_investments_from_expenses", True),
            "default_warning_threshold": prefs_doc.get("default_warning_threshold", 70),
            "default_near_limit_threshold": prefs_doc.get("default_near_limit_threshold", 90),
            "currency": prefs_doc.get("currency", "INR"),
        },
        "created_at": user_doc["created_at"],
    }


class AuthService:
    def __init__(self, db: Database) -> None:
        self.db = db

    def register(
        self,
        email: str,
        password: str,
        full_name: str,
        occupation: str | None,
        client_ip: str,
    ) -> Tuple[Dict[str, Any], str, str, str]:
        settings = get_settings()
        auth_rate_limiter.check(
            f"register:{client_ip}",
            settings.AUTH_RATE_LIMIT_MAX_ATTEMPTS,
            settings.AUTH_RATE_LIMIT_WINDOW_SECONDS,
        )
        normalized_email = email.strip().lower()
        existing = self.db.users.find_one({"email": normalized_email})
        if existing:
            raise ConflictError("An account with this email already exists.")

        now = utc_now()
        user_id = secrets.token_hex(16)
        refresh_token, refresh_exp = create_refresh_token(user_id)
        access_token = create_access_token(user_id, normalized_email)
        csrf_token = generate_csrf_token()

        user_doc = {
            "user_id": user_id,
            "email": normalized_email,
            "password_hash": hash_password(password),
            "is_active": True,
            "refresh_tokens": [
                {
                    "token_hash": hash_token(refresh_token),
                    "expires_at": refresh_exp,
                    "created_at": now,
                    "revoked": False,
                }
            ],
            "reset_token_hash": None,
            "reset_token_expires_at": None,
            "created_at": now,
            "updated_at": now,
        }
        profile_doc = {
            "user_id": user_id,
            "full_name": full_name.strip(),
            "occupation": (occupation or "Working Professional").strip(),
            "monthly_income_target": None,
            "currency": "INR",
            "created_at": now,
            "updated_at": now,
        }
        prefs_doc = {
            "user_id": user_id,
            "exclude_transfers_from_expenses": True,
            "exclude_investments_from_expenses": True,
            "default_warning_threshold": 70,
            "default_near_limit_threshold": 90,
            "currency": "INR",
            "updated_at": now,
        }

        self.db.users.insert_one(user_doc)
        self.db.user_profiles.insert_one(profile_doc)
        self.db.user_preferences.insert_one(prefs_doc)

        return _format_user_response(user_doc, profile_doc, prefs_doc), access_token, refresh_token, csrf_token

    def login(self, email: str, password: str, client_ip: str) -> Tuple[Dict[str, Any], str, str, str]:
        settings = get_settings()
        normalized_email = email.strip().lower()
        rate_key = f"login:{client_ip}:{normalized_email}"
        auth_rate_limiter.check(
            rate_key,
            settings.AUTH_RATE_LIMIT_MAX_ATTEMPTS,
            settings.AUTH_RATE_LIMIT_WINDOW_SECONDS,
        )

        user_doc = self.db.users.find_one({"email": normalized_email})
        if not user_doc:
            raise AuthenticationError("Invalid email or password.")
        if not user_doc.get("password_hash"):
            raise AuthenticationError("This account uses Google Sign-In. Please click Continue with Google.")
        if not verify_password(password, user_doc["password_hash"]):
            raise AuthenticationError("Invalid email or password.")
        if not user_doc.get("is_active", True):
            raise AuthenticationError("Account is inactive.")

        auth_rate_limiter.reset(rate_key)
        return self._issue_session_for_user(user_doc)

    def login_with_supabase_token(self, supabase_token: str, client_ip: str) -> Tuple[Dict[str, Any], str, str, str]:
        settings = get_settings()
        auth_rate_limiter.check(
            f"oauth:{client_ip}",
            settings.AUTH_RATE_LIMIT_MAX_ATTEMPTS * 2,
            settings.AUTH_RATE_LIMIT_WINDOW_SECONDS,
        )
        claims = verify_supabase_access_token(supabase_token)
        supabase_uid = claims["sub"]
        normalized_email = claims["email"]
        full_name = claims["full_name"]
        avatar_url = claims.get("avatar_url")
        provider = claims.get("provider", "google")
        now = utc_now()

        # Find existing account by stable Supabase Auth user ID first, then by verified email
        user_doc = self.db.users.find_one(
            {"$or": [{"supabase_user_id": supabase_uid}, {"user_id": supabase_uid}]}
        )
        if not user_doc and claims.get("email_verified"):
            user_doc = self.db.users.find_one({"email": normalized_email})

        if user_doc:
            if not user_doc.get("is_active", True):
                raise AuthenticationError("Account is inactive.")
            user_id = user_doc["user_id"]
            self.db.users.update_one(
                {"user_id": user_id},
                {
                    "$set": {
                        "supabase_user_id": supabase_uid,
                        "auth_provider": provider,
                        "updated_at": now,
                    }
                },
            )
            # Preserve existing profile preferences/custom name; only fill missing name & update avatar
            existing_profile = self.db.user_profiles.find_one({"user_id": user_id})
            if existing_profile:
                prof_updates: Dict[str, Any] = {"updated_at": now}
                if avatar_url:
                    prof_updates["avatar_url"] = avatar_url
                if not existing_profile.get("full_name") and full_name:
                    prof_updates["full_name"] = full_name
                self.db.user_profiles.update_one({"user_id": user_id}, {"$set": prof_updates})
            else:
                self.db.user_profiles.insert_one(
                    {
                        "user_id": user_id,
                        "full_name": full_name,
                        "avatar_url": avatar_url,
                        "occupation": "Working Professional",
                        "monthly_income_target": None,
                        "currency": "INR",
                        "created_at": now,
                        "updated_at": now,
                    }
                )
            if not self.db.user_preferences.find_one({"user_id": user_id}):
                self.db.user_preferences.insert_one(
                    {
                        "user_id": user_id,
                        "exclude_transfers_from_expenses": True,
                        "exclude_investments_from_expenses": True,
                        "default_warning_threshold": 70,
                        "default_near_limit_threshold": 90,
                        "currency": "INR",
                        "updated_at": now,
                    }
                )
            user_doc = self.db.users.find_one({"user_id": user_id})
            assert user_doc is not None
            return self._issue_session_for_user(user_doc)

        # New OAuth user: use Supabase Auth user ID as stable identity reference
        user_id = supabase_uid
        user_doc = {
            "user_id": user_id,
            "supabase_user_id": supabase_uid,
            "email": normalized_email,
            "password_hash": None,
            "auth_provider": provider,
            "is_active": True,
            "refresh_tokens": [],
            "reset_token_hash": None,
            "reset_token_expires_at": None,
            "created_at": now,
            "updated_at": now,
        }
        profile_doc = {
            "user_id": user_id,
            "full_name": full_name,
            "avatar_url": avatar_url,
            "occupation": "Working Professional",
            "monthly_income_target": None,
            "currency": "INR",
            "created_at": now,
            "updated_at": now,
        }
        prefs_doc = {
            "user_id": user_id,
            "exclude_transfers_from_expenses": True,
            "exclude_investments_from_expenses": True,
            "default_warning_threshold": 70,
            "default_near_limit_threshold": 90,
            "currency": "INR",
            "updated_at": now,
        }
        self.db.users.insert_one(user_doc)
        self.db.user_profiles.insert_one(profile_doc)
        self.db.user_preferences.insert_one(prefs_doc)
        return self._issue_session_for_user(user_doc)

    def _issue_session_for_user(self, user_doc: Dict[str, Any]) -> Tuple[Dict[str, Any], str, str, str]:
        now = utc_now()
        user_id = user_doc["user_id"]
        refresh_token, refresh_exp = create_refresh_token(user_id)
        access_token = create_access_token(user_id, user_doc["email"])
        csrf_token = generate_csrf_token()

        existing_tokens = [
            t
            for t in user_doc.get("refresh_tokens", [])
            if not t.get("revoked") and self._ensure_utc(t["expires_at"]) > now
        ][-9:]
        existing_tokens.append(
            {
                "token_hash": hash_token(refresh_token),
                "expires_at": refresh_exp,
                "created_at": now,
                "revoked": False,
            }
        )
        self.db.users.update_one(
            {"user_id": user_id},
            {"$set": {"refresh_tokens": existing_tokens, "updated_at": now}},
        )

        profile_doc = self.db.user_profiles.find_one({"user_id": user_id}) or {}
        prefs_doc = self.db.user_preferences.find_one({"user_id": user_id}) or {}
        return _format_user_response(user_doc, profile_doc, prefs_doc), access_token, refresh_token, csrf_token

    def refresh(self, raw_refresh_token: str) -> Tuple[Dict[str, Any], str, str, str]:
        payload = decode_refresh_token(raw_refresh_token)
        user_id = payload.get("sub")
        if not user_id:
            raise AuthenticationError("Invalid refresh token.")

        user_doc = self.db.users.find_one({"user_id": user_id})
        if not user_doc:
            raise AuthenticationError("User not found.")

        now = utc_now()
        incoming_hash = hash_token(raw_refresh_token)
        tokens = user_doc.get("refresh_tokens", [])
        matched = next((t for t in tokens if t["token_hash"] == incoming_hash), None)

        if not matched or matched.get("revoked") or self._ensure_utc(matched["expires_at"]) <= now:
            # Possible token reuse -> revoke all active sessions for safety
            self.db.users.update_one({"user_id": user_id}, {"$set": {"refresh_tokens": [], "updated_at": now}})
            raise AuthenticationError("Refresh token is invalid or expired. Please log in again.")

        new_refresh, new_refresh_exp = create_refresh_token(user_id)
        new_access = create_access_token(user_id, user_doc["email"])
        new_csrf = generate_csrf_token()

        updated_tokens = [
            t for t in tokens if t["token_hash"] != incoming_hash and not t.get("revoked") and self._ensure_utc(t["expires_at"]) > now
        ]
        updated_tokens.append(
            {
                "token_hash": hash_token(new_refresh),
                "expires_at": new_refresh_exp,
                "created_at": now,
                "revoked": False,
            }
        )

        self.db.users.update_one(
            {"user_id": user_id},
            {"$set": {"refresh_tokens": updated_tokens, "updated_at": now}},
        )

        profile_doc = self.db.user_profiles.find_one({"user_id": user_id}) or {}
        prefs_doc = self.db.user_preferences.find_one({"user_id": user_id}) or {}
        return _format_user_response(user_doc, profile_doc, prefs_doc), new_access, new_refresh, new_csrf

    def logout(self, raw_refresh_token: str | None) -> None:
        if not raw_refresh_token:
            return
        try:
            payload = decode_refresh_token(raw_refresh_token)
            user_id = payload.get("sub")
        except AuthenticationError:
            return
        if not user_id:
            return
        token_h = hash_token(raw_refresh_token)
        self.db.users.update_one(
            {"user_id": user_id},
            {"$pull": {"refresh_tokens": {"token_hash": token_h}}},
        )

    def request_password_reset(self, email: str, client_ip: str) -> str | None:
        settings = get_settings()
        auth_rate_limiter.check(
            f"forgot:{client_ip}",
            settings.AUTH_RATE_LIMIT_MAX_ATTEMPTS,
            settings.AUTH_RATE_LIMIT_WINDOW_SECONDS,
        )
        normalized_email = email.strip().lower()
        user_doc = self.db.users.find_one({"email": normalized_email})
        if not user_doc:
            return None
        raw_token = secrets.token_urlsafe(32)
        now = utc_now()
        self.db.users.update_one(
            {"user_id": user_doc["user_id"]},
            {
                "$set": {
                    "reset_token_hash": hash_token(raw_token),
                    "reset_token_expires_at": now + timedelta(minutes=20),
                    "updated_at": now,
                }
            },
        )
        return raw_token

    def reset_password(self, raw_token: str, new_password: str) -> None:
        now = utc_now()
        token_h = hash_token(raw_token)
        user_doc = self.db.users.find_one({"reset_token_hash": token_h})
        if not user_doc:
            raise AuthenticationError("Invalid or expired password reset token.")
        exp = user_doc.get("reset_token_expires_at")
        if not exp or self._ensure_utc(exp) <= now:
            raise AuthenticationError("Password reset token has expired.")

        self.db.users.update_one(
            {"user_id": user_doc["user_id"]},
            {
                "$set": {
                    "password_hash": hash_password(new_password),
                    "reset_token_hash": None,
                    "reset_token_expires_at": None,
                    "refresh_tokens": [],
                    "updated_at": now,
                }
            },
        )

    @staticmethod
    def _ensure_utc(dt: datetime) -> datetime:
        if dt.tzinfo is None:
            return dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)
