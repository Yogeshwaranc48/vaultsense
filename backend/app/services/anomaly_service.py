import secrets
from typing import Any, Dict, List

from pymongo.database import Database

from app.core.database import utc_now
from app.core.exceptions import NotFoundError
from app.ml.anomaly_model import detect_transaction_anomalies


class AnomalyService:
    def __init__(self, db: Database) -> None:
        self.db = db

    def scan_user_transactions(self, user_id: str) -> List[Dict[str, Any]]:
        txs = list(self.db.transactions.find({"user_id": user_id}).sort("transaction_date", -1))
        formatted = []
        for t in txs:
            amt = t["amount"]
            formatted.append(
                {
                    "transaction_id": t["transaction_id"],
                    "transaction_date": t["transaction_date"],
                    "merchant": t.get("merchant", "Unknown"),
                    "description": t.get("description", ""),
                    "category": t.get("category", "Other"),
                    "transaction_type": t["transaction_type"],
                    "is_internal_transfer": t.get("is_internal_transfer", False),
                    "amount": float(amt.to_decimal()) if hasattr(amt, "to_decimal") else float(amt),
                }
            )

        detected = detect_transaction_anomalies(formatted)
        now = utc_now()

        for alert in detected:
            existing = self.db.anomaly_alerts.find_one(
                {"user_id": user_id, "transaction_id": alert["transaction_id"]}
            )
            if existing:
                # Preserve user's dismissed/expected decision
                self.db.anomaly_alerts.update_one(
                    {"alert_id": existing["alert_id"]},
                    {
                        "$set": {
                            "anomaly_score": alert["anomaly_score"],
                            "severity": alert["severity"],
                            "reasons": alert["reasons"],
                            "updated_at": now,
                        }
                    },
                )
            else:
                self.db.anomaly_alerts.insert_one(
                    {
                        "alert_id": secrets.token_hex(12),
                        "user_id": user_id,
                        "transaction_id": alert["transaction_id"],
                        "anomaly_score": alert["anomaly_score"],
                        "severity": alert["severity"],
                        "reasons": alert["reasons"],
                        "status": "active",
                        "created_at": now,
                        "updated_at": now,
                    }
                )

        return self.list_anomalies(user_id)

    def list_anomalies(self, user_id: str) -> List[Dict[str, Any]]:
        alerts = list(self.db.anomaly_alerts.find({"user_id": user_id}).sort("created_at", -1))
        tx_ids = [a["transaction_id"] for a in alerts]
        tx_map: Dict[str, Dict[str, Any]] = {}
        if tx_ids:
            for t in self.db.transactions.find({"user_id": user_id, "transaction_id": {"$in": tx_ids}}):
                tx_map[t["transaction_id"]] = t

        results: List[Dict[str, Any]] = []
        for a in alerts:
            t = tx_map.get(a["transaction_id"])
            if not t:
                continue
            amt = t["amount"]
            results.append(
                {
                    "alert_id": a["alert_id"],
                    "transaction_id": a["transaction_id"],
                    "anomaly_score": a["anomaly_score"],
                    "severity": a["severity"],
                    "reasons": a["reasons"],
                    "status": a["status"],
                    "transaction": {
                        "transaction_date": t["transaction_date"].strftime("%Y-%m-%d"),
                        "description": t["description"],
                        "merchant": t.get("merchant", ""),
                        "category": t["category"],
                        "amount": float(amt.to_decimal()) if hasattr(amt, "to_decimal") else float(amt),
                    },
                    "created_at": a["created_at"],
                }
            )
        return results

    def update_status(self, user_id: str, alert_id: str, status_val: str) -> Dict[str, Any]:
        res = self.db.anomaly_alerts.update_one(
            {"alert_id": alert_id, "user_id": user_id},
            {"$set": {"status": status_val, "updated_at": utc_now()}},
        )
        if res.matched_count == 0:
            raise NotFoundError("Anomaly alert not found.")
        all_alerts = self.list_anomalies(user_id)
        for a in all_alerts:
            if a["alert_id"] == alert_id:
                return a
        raise NotFoundError("Anomaly alert not found.")
