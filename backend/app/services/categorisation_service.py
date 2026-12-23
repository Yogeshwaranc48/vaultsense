from typing import Any, Dict, List, Optional, Tuple
from pymongo.database import Database

from app.core.database import VALID_CATEGORY_NAMES, utc_now
from app.ml.classifier import TransactionClassifier

_classifier_singleton: Optional[TransactionClassifier] = None


def get_classifier() -> TransactionClassifier:
    global _classifier_singleton
    if _classifier_singleton is None:
        _classifier_singleton = TransactionClassifier()
        _classifier_singleton.ensure_loaded()
    return _classifier_singleton


class CategorisationService:
    def __init__(self, db: Database) -> None:
        self.db = db
        self.classifier = get_classifier()

    def classify_transaction(
        self,
        description: str,
        merchant: str,
        amount: float,
        transaction_type: str,
        manual_category: Optional[str] = None,
    ) -> Tuple[str, str, float, str, str, bool, str]:
        """
        Returns (category, predicted_category, confidence_score, confidence_tier,
                 categorisation_source, needs_verification, model_version)
        """
        assigned, predicted, conf, tier, needs_ver, version = self.classifier.predict(
            description=description,
            merchant=merchant,
            amount=amount,
            transaction_type=transaction_type,
        )
        if manual_category and (manual_category in VALID_CATEGORY_NAMES or manual_category == "Uncategorized"):
            return (
                manual_category,
                predicted,
                conf,
                "manual",
                "manual",
                False,
                version,
            )
        return (
            assigned,
            predicted,
            conf,
            tier,
            "ml",
            needs_ver,
            version,
        )

    def record_metadata(self, meta: Dict[str, Any]) -> None:
        self.db.model_metadata.update_one(
            {"model_name": meta["model_name"], "version": meta["version"]},
            {"$set": meta},
            upsert=True,
        )

    def get_latest_metrics(self) -> Dict[str, Any]:
        meta = self.classifier.get_metadata()
        self.record_metadata(meta)
        return meta

    def retrain_with_user_corrections(self, user_id: str) -> Dict[str, Any]:
        corrections_cursor = self.db.transactions.find(
            {"user_id": user_id, "user_confirmed_category": True}
        )
        corrections: List[Dict[str, Any]] = []
        for doc in corrections_cursor:
            amt = doc.get("amount")
            amt_float = float(amt.to_decimal()) if hasattr(amt, "to_decimal") else float(amt or 0)
            corrections.append(
                {
                    "description": doc.get("description", ""),
                    "merchant": doc.get("merchant", ""),
                    "amount": amt_float,
                    "transaction_type": doc.get("transaction_type", "debit"),
                    "category": doc.get("category"),
                }
            )
        meta = self.classifier.train_and_evaluate(user_corrections=corrections)
        self.record_metadata(meta)
        return meta
