from typing import Any, Dict
from pymongo.database import Database

from app.core.database import to_decimal128, utc_now
from app.core.exceptions import AuthenticationError, NotFoundError
from app.core.security import hash_password, verify_password
from app.services.auth_service import _format_user_response


class UserService:
    def __init__(self, db: Database) -> None:
        self.db = db

    def get_current_user_details(self, user_id: str) -> Dict[str, Any]:
        user_doc = self.db.users.find_one({"user_id": user_id})
        if not user_doc:
            raise NotFoundError("User account not found.")
        profile_doc = self.db.user_profiles.find_one({"user_id": user_id}) or {}
        prefs_doc = self.db.user_preferences.find_one({"user_id": user_id}) or {}
        return _format_user_response(user_doc, profile_doc, prefs_doc)

    def update_profile_and_preferences(self, user_id: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        now = utc_now()
        profile_updates: Dict[str, Any] = {"updated_at": now}
        if payload.get("full_name") is not None:
            profile_updates["full_name"] = payload["full_name"].strip()
        if payload.get("occupation") is not None:
            profile_updates["occupation"] = payload["occupation"].strip()
        if payload.get("monthly_income_target") is not None:
            profile_updates["monthly_income_target"] = to_decimal128(payload["monthly_income_target"])

        self.db.user_profiles.update_one({"user_id": user_id}, {"$set": profile_updates}, upsert=True)

        prefs = payload.get("preferences")
        if prefs:
            prefs_updates: Dict[str, Any] = {"updated_at": now}
            for key in (
                "exclude_transfers_from_expenses",
                "exclude_investments_from_expenses",
                "default_warning_threshold",
                "default_near_limit_threshold",
                "currency",
            ):
                if prefs.get(key) is not None:
                    prefs_updates[key] = prefs[key]
            self.db.user_preferences.update_one({"user_id": user_id}, {"$set": prefs_updates}, upsert=True)

        return self.get_current_user_details(user_id)

    def change_password(self, user_id: str, current_password: str, new_password: str) -> None:
        user_doc = self.db.users.find_one({"user_id": user_id})
        if not user_doc:
            raise NotFoundError("User not found.")
        if not user_doc.get("password_hash"):
            raise AuthenticationError("Google-authenticated accounts do not use a local password.")
        if not verify_password(current_password, user_doc["password_hash"]):
            raise AuthenticationError("Current password is incorrect.")
        now = utc_now()
        self.db.users.update_one(
            {"user_id": user_id},
            {
                "$set": {
                    "password_hash": hash_password(new_password),
                    "refresh_tokens": [],
                    "updated_at": now,
                }
            },
        )

    def export_user_data(self, user_id: str) -> Dict[str, Any]:
        profile = self.get_current_user_details(user_id)

        def _clean_docs(cursor: Any) -> list[Dict[str, Any]]:
            docs = []
            for d in cursor:
                d.pop("_id", None)
                d.pop("stored_path", None)
                d.pop("file_path", None)
                for k, v in list(d.items()):
                    if hasattr(v, "to_decimal"):
                        d[k] = float(v.to_decimal())
                    elif hasattr(v, "isoformat"):
                        d[k] = v.isoformat()
                docs.append(d)
            return docs

        return {
            "exported_at": utc_now().isoformat(),
            "profile": {**profile, "created_at": profile["created_at"].isoformat()},
            "statements": _clean_docs(self.db.uploaded_statements.find({"user_id": user_id})),
            "transactions": _clean_docs(self.db.transactions.find({"user_id": user_id})),
            "budgets": _clean_docs(self.db.budgets.find({"user_id": user_id})),
            "anomaly_alerts": _clean_docs(self.db.anomaly_alerts.find({"user_id": user_id})),
            "recurring_payments": _clean_docs(self.db.recurring_payments.find({"user_id": user_id})),
        }

    def delete_user_account(self, user_id: str) -> None:
        collections = (
            "transactions",
            "uploaded_statements",
            "budgets",
            "monthly_insights",
            "anomaly_alerts",
            "recurring_payments",
            "financial_reports",
            "user_profiles",
            "user_preferences",
            "users",
        )
        for coll in collections:
            self.db[coll].delete_many({"user_id": user_id})
