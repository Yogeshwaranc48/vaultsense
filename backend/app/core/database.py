from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from typing import Any, Dict, List, Optional

from bson.decimal128 import Decimal128
from pymongo import ASCENDING, DESCENDING, MongoClient
from pymongo.database import Database

from app.core.config import get_settings

TWO_PLACES = Decimal("0.01")

CANONICAL_CATEGORIES: List[Dict[str, Any]] = [
    {"category_id": "food_dining", "name": "Food & Dining", "type": "expense", "exclude_from_expenses": False, "color": "#F97316", "icon": "utensils"},
    {"category_id": "shopping", "name": "Shopping", "type": "expense", "exclude_from_expenses": False, "color": "#EC4899", "icon": "shopping-bag"},
    {"category_id": "transportation", "name": "Transportation", "type": "expense", "exclude_from_expenses": False, "color": "#06B6D4", "icon": "car"},
    {"category_id": "housing_rent", "name": "Housing & Rent", "type": "expense", "exclude_from_expenses": False, "color": "#8B5CF6", "icon": "home"},
    {"category_id": "utilities", "name": "Utilities", "type": "expense", "exclude_from_expenses": False, "color": "#EAB308", "icon": "zap"},
    {"category_id": "healthcare", "name": "Healthcare", "type": "expense", "exclude_from_expenses": False, "color": "#EF4444", "icon": "heart-pulse"},
    {"category_id": "education", "name": "Education", "type": "expense", "exclude_from_expenses": False, "color": "#3B82F6", "icon": "graduation-cap"},
    {"category_id": "entertainment", "name": "Entertainment", "type": "expense", "exclude_from_expenses": False, "color": "#A855F7", "icon": "film"},
    {"category_id": "travel", "name": "Travel", "type": "expense", "exclude_from_expenses": False, "color": "#14B8A6", "icon": "plane"},
    {"category_id": "groceries", "name": "Groceries", "type": "expense", "exclude_from_expenses": False, "color": "#22C55E", "icon": "shopping-cart"},
    {"category_id": "subscriptions", "name": "Subscriptions", "type": "expense", "exclude_from_expenses": False, "color": "#6366F1", "icon": "repeat"},
    {"category_id": "insurance", "name": "Insurance", "type": "expense", "exclude_from_expenses": False, "color": "#64748B", "icon": "shield"},
    {"category_id": "investments", "name": "Investments", "type": "transfer", "exclude_from_expenses": True, "color": "#D8F34A", "icon": "trending-up"},
    {"category_id": "atm_withdrawals", "name": "ATM Withdrawals", "type": "expense", "exclude_from_expenses": False, "color": "#F59E0B", "icon": "banknote"},
    {"category_id": "transfers", "name": "Transfers", "type": "transfer", "exclude_from_expenses": True, "color": "#94A3B8", "icon": "arrow-left-right"},
    {"category_id": "income", "name": "Income", "type": "income", "exclude_from_expenses": True, "color": "#10B981", "icon": "wallet"},
    {"category_id": "other", "name": "Other", "type": "expense", "exclude_from_expenses": False, "color": "#71717A", "icon": "layers"},
]

VALID_CATEGORY_NAMES = [c["name"] for c in CANONICAL_CATEGORIES]
ALL_CATEGORY_NAMES_WITH_UNCATEGORIZED = VALID_CATEGORY_NAMES + ["Uncategorized"]


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def to_decimal(value: Any, default: str = "0.00") -> Decimal:
    if value is None:
        return Decimal(default)
    if isinstance(value, Decimal128):
        return value.to_decimal().quantize(TWO_PLACES, rounding=ROUND_HALF_UP)
    if isinstance(value, Decimal):
        return value.quantize(TWO_PLACES, rounding=ROUND_HALF_UP)
    try:
        cleaned = str(value).replace(",", "").replace("₹", "").strip()
        return Decimal(cleaned).quantize(TWO_PLACES, rounding=ROUND_HALF_UP)
    except (InvalidOperation, ValueError):
        return Decimal(default)


def to_decimal128(value: Any) -> Decimal128:
    return Decimal128(to_decimal(value))


def decimal_to_str(value: Any) -> str:
    return f"{to_decimal(value):.2f}"


def decimal_to_float(value: Any) -> float:
    return float(to_decimal(value))


class DatabaseManager:
    def __init__(self) -> None:
        self.client: Optional[MongoClient] = None
        self.db: Optional[Database] = None

    def connect(self, client_override: Optional[MongoClient] = None, db_name_override: Optional[str] = None) -> Database:
        settings = get_settings()
        if client_override is not None:
            self.client = client_override
        elif settings.MONGODB_URI.startswith("mongomock://"):
            import mongomock
            self.client = mongomock.MongoClient()
        else:
            self.client = MongoClient(settings.MONGODB_URI, serverSelectionTimeoutMS=5000)

        db_name = db_name_override or settings.MONGODB_DB_NAME
        self.db = self.client[db_name]
        self.ensure_indexes()
        self.seed_categories()
        return self.db

    def close(self) -> None:
        if self.client is not None:
            self.client.close()
            self.client = None
            self.db = None

    def get_db(self) -> Database:
        if self.db is None:
            return self.connect()
        return self.db

    def ensure_indexes(self) -> None:
        if self.db is None:
            return

        # 1. users
        self.db.users.create_index([("user_id", ASCENDING)], unique=True)
        self.db.users.create_index([("email", ASCENDING)], unique=True)
        self.db.users.create_index([("supabase_user_id", ASCENDING)])

        # 2. user_profiles
        self.db.user_profiles.create_index([("user_id", ASCENDING)], unique=True)

        # 3. uploaded_statements
        self.db.uploaded_statements.create_index([("statement_id", ASCENDING)], unique=True)
        self.db.uploaded_statements.create_index([("user_id", ASCENDING), ("file_hash", ASCENDING)])
        self.db.uploaded_statements.create_index([("user_id", ASCENDING), ("created_at", DESCENDING)])

        # 4. transactions
        self.db.transactions.create_index([("transaction_id", ASCENDING)], unique=True)
        self.db.transactions.create_index([("user_id", ASCENDING), ("transaction_date", DESCENDING)])
        self.db.transactions.create_index([("user_id", ASCENDING), ("category", ASCENDING)])
        self.db.transactions.create_index([("user_id", ASCENDING), ("dedup_hash", ASCENDING)], unique=True)

        # 5. budgets
        self.db.budgets.create_index([("budget_id", ASCENDING)], unique=True)
        self.db.budgets.create_index(
            [("user_id", ASCENDING), ("month", ASCENDING), ("category", ASCENDING)],
            unique=True,
        )

        # 6. categories
        self.db.categories.create_index([("category_id", ASCENDING)], unique=True)
        self.db.categories.create_index([("name", ASCENDING)], unique=True)

        # 7. monthly_insights
        self.db.monthly_insights.create_index([("insight_id", ASCENDING)], unique=True)
        self.db.monthly_insights.create_index([("user_id", ASCENDING), ("month", ASCENDING)], unique=True)

        # 8. anomaly_alerts
        self.db.anomaly_alerts.create_index([("alert_id", ASCENDING)], unique=True)
        self.db.anomaly_alerts.create_index([("user_id", ASCENDING), ("transaction_id", ASCENDING)], unique=True)
        self.db.anomaly_alerts.create_index([("user_id", ASCENDING), ("status", ASCENDING)])

        # 9. recurring_payments
        self.db.recurring_payments.create_index([("recurring_id", ASCENDING)], unique=True)
        self.db.recurring_payments.create_index([("user_id", ASCENDING), ("merchant", ASCENDING)], unique=True)

        # 10. financial_reports
        self.db.financial_reports.create_index([("report_id", ASCENDING)], unique=True)
        self.db.financial_reports.create_index([("user_id", ASCENDING), ("created_at", DESCENDING)])

        # 11. model_metadata
        self.db.model_metadata.create_index([("model_name", ASCENDING), ("version", ASCENDING)], unique=True)

        # 12. user_preferences
        self.db.user_preferences.create_index([("user_id", ASCENDING)], unique=True)

    def seed_categories(self) -> None:
        if self.db is None:
            return
        for cat in CANONICAL_CATEGORIES:
            self.db.categories.update_one(
                {"category_id": cat["category_id"]},
                {"$set": cat},
                upsert=True,
            )


db_manager = DatabaseManager()


def get_database() -> Database:
    return db_manager.get_db()
