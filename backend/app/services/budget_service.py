import secrets
from decimal import Decimal
from typing import Any, Dict, List, Optional

from pymongo.database import Database

from app.core.database import VALID_CATEGORY_NAMES, to_decimal, to_decimal128, utc_now
from app.core.exceptions import ConflictError, NotFoundError, ValidationError
from app.services.analytics_service import AnalyticsService, _round2


def _compute_alert_level(utilisation: float, warning_th: int, near_th: int) -> str:
    if utilisation >= 100.0:
        return "exceeded"
    if utilisation >= float(near_th):
        return "near_limit"
    if utilisation >= float(warning_th):
        return "warning"
    return "normal"


class BudgetService:
    def __init__(self, db: Database) -> None:
        self.db = db

    def list_budgets(self, user_id: str, month: Optional[str] = None) -> List[Dict[str, Any]]:
        query: Dict[str, Any] = {"user_id": user_id}
        if month:
            query["month"] = month
        docs = list(self.db.budgets.find(query).sort([("month", -1), ("category", 1)]))
        if not docs:
            return []

        analytics = AnalyticsService(self.db)
        prefs = analytics._get_user_prefs(user_id)

        # Cache monthly category spend
        month_spend_cache: Dict[str, Dict[str, Decimal]] = {}
        results: List[Dict[str, Any]] = []
        for doc in docs:
            m = doc["month"]
            if m not in month_spend_cache:
                txs = analytics._fetch_transactions(user_id, month=m)
                spend_map: Dict[str, Decimal] = {"Overall": Decimal("0.00")}
                for tx in txs:
                    if tx.get("transaction_type") == "debit" and not analytics._is_excluded_expense(tx, prefs):
                        amt = to_decimal(tx.get("amount"))
                        cat = tx.get("category") or "Other"
                        spend_map["Overall"] += amt
                        spend_map[cat] = spend_map.get(cat, Decimal("0.00")) + amt
                month_spend_cache[m] = spend_map

            spent_dec = month_spend_cache[m].get(doc["category"], Decimal("0.00"))
            limit_dec = to_decimal(doc["limit_amount"])
            remaining_dec = limit_dec - spent_dec
            utilisation = _round2((spent_dec / limit_dec) * Decimal("100")) if limit_dec > 0 else 0.0
            warn_th = int(doc.get("warning_threshold", 70))
            near_th = int(doc.get("near_limit_threshold", 90))

            results.append(
                {
                    "budget_id": doc["budget_id"],
                    "category": doc["category"],
                    "month": m,
                    "limit_amount": _round2(limit_dec),
                    "spent_amount": _round2(spent_dec),
                    "remaining_amount": _round2(remaining_dec),
                    "utilisation_percent": utilisation,
                    "warning_threshold": warn_th,
                    "near_limit_threshold": near_th,
                    "alert_level": _compute_alert_level(utilisation, warn_th, near_th),
                    "created_at": doc["created_at"],
                    "updated_at": doc["updated_at"],
                }
            )
        return results

    def create_budget(self, user_id: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        cat = payload["category"]
        if cat != "Overall" and cat not in VALID_CATEGORY_NAMES:
            raise ValidationError(f"Unsupported budget category: {cat}")
        if payload["warning_threshold"] >= payload["near_limit_threshold"]:
            raise ValidationError("Warning threshold must be lower than near-limit threshold.")

        month = payload["month"]
        existing = self.db.budgets.find_one({"user_id": user_id, "month": month, "category": cat})
        if existing:
            raise ConflictError(f"A budget for {cat} in {month} already exists.")

        now = utc_now()
        budget_id = secrets.token_hex(12)
        doc = {
            "budget_id": budget_id,
            "user_id": user_id,
            "category": cat,
            "month": month,
            "limit_amount": to_decimal128(payload["limit_amount"]),
            "warning_threshold": int(payload["warning_threshold"]),
            "near_limit_threshold": int(payload["near_limit_threshold"]),
            "created_at": now,
            "updated_at": now,
        }
        self.db.budgets.insert_one(doc)
        return next(b for b in self.list_budgets(user_id, month=month) if b["budget_id"] == budget_id)

    def update_budget(self, user_id: str, budget_id: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        doc = self.db.budgets.find_one({"budget_id": budget_id, "user_id": user_id})
        if not doc:
            raise NotFoundError("Budget not found.")

        warn = payload.get("warning_threshold", doc.get("warning_threshold", 70))
        near = payload.get("near_limit_threshold", doc.get("near_limit_threshold", 90))
        if warn >= near:
            raise ValidationError("Warning threshold must be lower than near-limit threshold.")

        updates: Dict[str, Any] = {"updated_at": utc_now()}
        if payload.get("limit_amount") is not None:
            updates["limit_amount"] = to_decimal128(payload["limit_amount"])
        if payload.get("warning_threshold") is not None:
            updates["warning_threshold"] = int(payload["warning_threshold"])
        if payload.get("near_limit_threshold") is not None:
            updates["near_limit_threshold"] = int(payload["near_limit_threshold"])

        self.db.budgets.update_one({"budget_id": budget_id, "user_id": user_id}, {"$set": updates})
        return next(b for b in self.list_budgets(user_id, month=doc["month"]) if b["budget_id"] == budget_id)

    def delete_budget(self, user_id: str, budget_id: str) -> None:
        res = self.db.budgets.delete_one({"budget_id": budget_id, "user_id": user_id})
        if res.deleted_count == 0:
            raise NotFoundError("Budget not found.")
