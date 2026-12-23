import csv
import io
import secrets
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from pymongo import ASCENDING, DESCENDING
from pymongo.database import Database

from app.core.database import VALID_CATEGORY_NAMES, to_decimal, to_decimal128, utc_now
from app.core.exceptions import ConflictError, NotFoundError, ValidationError
from app.core.security import mask_sensitive_numbers
from app.ml.text_cleaner import extract_merchant_name
from app.services.categorisation_service import CategorisationService
from app.services.statement_service import _parse_date, compute_dedup_hash


def format_transaction(doc: Dict[str, Any]) -> Dict[str, Any]:
    amt = doc["amount"]
    bal = doc.get("balance")
    dt = doc["transaction_date"]
    return {
        "transaction_id": doc["transaction_id"],
        "statement_id": doc.get("statement_id"),
        "transaction_date": dt.strftime("%Y-%m-%d") if isinstance(dt, datetime) else str(dt)[:10],
        "description": doc["description"],
        "merchant": doc.get("merchant", ""),
        "amount": float(amt.to_decimal()) if hasattr(amt, "to_decimal") else float(amt),
        "transaction_type": doc["transaction_type"],
        "category": doc["category"],
        "predicted_category": doc.get("predicted_category"),
        "confidence_score": doc.get("confidence_score"),
        "confidence_tier": doc.get("confidence_tier", "ml"),
        "categorisation_source": doc.get("categorisation_source", "ml"),
        "model_version": doc.get("model_version"),
        "needs_verification": doc.get("needs_verification", False),
        "user_confirmed_category": doc.get("user_confirmed_category", False),
        "balance": float(bal.to_decimal()) if bal is not None and hasattr(bal, "to_decimal") else bal,
        "currency": doc.get("currency", "INR"),
        "is_internal_transfer": doc.get("is_internal_transfer", False),
        "created_at": doc["created_at"],
        "updated_at": doc["updated_at"],
    }


class TransactionService:
    def __init__(self, db: Database) -> None:
        self.db = db

    def list_transactions(
        self,
        user_id: str,
        search: Optional[str] = None,
        category: Optional[str] = None,
        transaction_type: Optional[str] = None,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        needs_verification: Optional[bool] = None,
        sort_by: str = "transaction_date",
        sort_order: str = "desc",
        page: int = 1,
        limit: int = 25,
    ) -> Dict[str, Any]:
        query: Dict[str, Any] = {"user_id": user_id}
        if category and category != "All":
            query["category"] = category
        if transaction_type in {"debit", "credit"}:
            query["transaction_type"] = transaction_type
        if needs_verification is not None:
            query["needs_verification"] = needs_verification

        date_filter: Dict[str, Any] = {}
        if start_date:
            s_dt = _parse_date(start_date)
            if s_dt:
                date_filter["$gte"] = s_dt.replace(hour=0, minute=0, second=0, microsecond=0)
        if end_date:
            e_dt = _parse_date(end_date)
            if e_dt:
                date_filter["$lte"] = e_dt.replace(hour=23, minute=59, second=59, microsecond=999999)
        if date_filter:
            query["transaction_date"] = date_filter

        if search and search.strip():
            escaped = search.strip()
            query["$or"] = [
                {"description": {"$regex": escaped, "$options": "i"}},
                {"merchant": {"$regex": escaped, "$options": "i"}},
            ]

        sort_field = "amount" if sort_by == "amount" else "transaction_date"
        direction = ASCENDING if sort_order == "asc" else DESCENDING

        total = self.db.transactions.count_documents(query)
        skip = max(0, (page - 1) * limit)
        try:
            cursor = (
                self.db.transactions.find(query)
                .sort([(sort_field, direction), ("created_at", DESCENDING)])
                .skip(skip)
                .limit(limit)
            )
            items = [format_transaction(doc) for doc in cursor]
        except NotImplementedError:
            all_docs = [format_transaction(doc) for doc in self.db.transactions.find(query)]
            all_docs.sort(
                key=lambda d: (d["amount"] if sort_field == "amount" else d["transaction_date"]),
                reverse=(sort_order != "asc"),
            )
            items = all_docs[skip : skip + limit]

        return {
            "items": items,
            "total": total,
            "page": page,
            "limit": limit,
            "pages": max(1, (total + limit - 1) // limit),
        }

    def get_transaction(self, user_id: str, transaction_id: str) -> Dict[str, Any]:
        doc = self.db.transactions.find_one({"transaction_id": transaction_id, "user_id": user_id})
        if not doc:
            raise NotFoundError("Transaction not found.")
        return format_transaction(doc)

    def create_manual_transaction(self, user_id: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        parsed_date = _parse_date(payload["transaction_date"])
        if not parsed_date:
            raise ValidationError("Invalid transaction date format. Use YYYY-MM-DD.")

        amt_dec = to_decimal(payload["amount"])
        if amt_dec <= 0:
            raise ValidationError("Transaction amount must be positive.")

        desc = mask_sensitive_numbers(payload["description"].strip())
        merchant = (payload.get("merchant") or extract_merchant_name(desc)).strip()
        tx_type = payload["transaction_type"]
        dedup_hash = compute_dedup_hash(user_id, parsed_date.strftime("%Y-%m-%d"), amt_dec, tx_type, desc)

        if self.db.transactions.find_one({"user_id": user_id, "dedup_hash": dedup_hash}):
            raise ConflictError("An identical transaction already exists for this date and amount.")

        manual_cat = payload.get("category")
        if manual_cat and manual_cat not in VALID_CATEGORY_NAMES and manual_cat != "Uncategorized":
            raise ValidationError(f"Unsupported category: {manual_cat}")

        cat_service = CategorisationService(self.db)
        assigned, predicted, conf, tier, source, needs_ver, version = cat_service.classify_transaction(
            description=desc,
            merchant=merchant,
            amount=float(amt_dec),
            transaction_type=tx_type,
            manual_category=manual_cat,
        )

        now = utc_now()
        doc = {
            "transaction_id": secrets.token_hex(12),
            "user_id": user_id,
            "statement_id": None,
            "dedup_hash": dedup_hash,
            "transaction_date": parsed_date,
            "description": desc,
            "merchant": merchant,
            "amount": to_decimal128(amt_dec),
            "transaction_type": tx_type,
            "category": assigned,
            "predicted_category": predicted,
            "confidence_score": conf,
            "confidence_tier": tier,
            "categorisation_source": source,
            "model_version": version,
            "needs_verification": needs_ver,
            "user_confirmed_category": source == "manual",
            "balance": to_decimal128(payload["balance"]) if payload.get("balance") is not None else None,
            "currency": "INR",
            "is_internal_transfer": assigned == "Transfers",
            "created_at": now,
            "updated_at": now,
        }
        self.db.transactions.insert_one(doc)
        return format_transaction(doc)

    def update_transaction(self, user_id: str, transaction_id: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        doc = self.db.transactions.find_one({"transaction_id": transaction_id, "user_id": user_id})
        if not doc:
            raise NotFoundError("Transaction not found.")

        updates: Dict[str, Any] = {"updated_at": utc_now()}
        if payload.get("transaction_date") is not None:
            dt = _parse_date(payload["transaction_date"])
            if not dt:
                raise ValidationError("Invalid date format.")
            updates["transaction_date"] = dt
        if payload.get("description") is not None:
            updates["description"] = mask_sensitive_numbers(payload["description"].strip())
        if payload.get("merchant") is not None:
            updates["merchant"] = payload["merchant"].strip()
        if payload.get("amount") is not None:
            amt = to_decimal(payload["amount"])
            if amt <= 0:
                raise ValidationError("Amount must be greater than zero.")
            updates["amount"] = to_decimal128(amt)
        if payload.get("transaction_type") is not None:
            updates["transaction_type"] = payload["transaction_type"]
        if payload.get("category") is not None:
            cat = payload["category"]
            if cat not in VALID_CATEGORY_NAMES and cat != "Uncategorized":
                raise ValidationError(f"Unsupported category: {cat}")
            updates["category"] = cat
            updates["categorisation_source"] = "manual"
            updates["needs_verification"] = False
            updates["user_confirmed_category"] = True
            updates["is_internal_transfer"] = cat == "Transfers"

        self.db.transactions.update_one(
            {"transaction_id": transaction_id, "user_id": user_id},
            {"$set": updates},
        )
        updated = self.db.transactions.find_one({"transaction_id": transaction_id, "user_id": user_id})
        return format_transaction(updated)

    def delete_transaction(self, user_id: str, transaction_id: str) -> None:
        res = self.db.transactions.delete_one({"transaction_id": transaction_id, "user_id": user_id})
        if res.deleted_count == 0:
            raise NotFoundError("Transaction not found.")
        # Clean up any linked anomaly alert while keeping the original bank statement intact
        self.db.anomaly_alerts.delete_many({"user_id": user_id, "transaction_id": transaction_id})

    def export_csv(
        self,
        user_id: str,
        search: Optional[str] = None,
        category: Optional[str] = None,
        transaction_type: Optional[str] = None,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
    ) -> str:
        res = self.list_transactions(
            user_id=user_id,
            search=search,
            category=category,
            transaction_type=transaction_type,
            start_date=start_date,
            end_date=end_date,
            page=1,
            limit=10000,
        )
        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow(["Date", "Description", "Merchant", "Type", "Category", "Amount (INR)", "Confidence", "Source"])
        for item in res["items"]:
            writer.writerow(
                [
                    item["transaction_date"],
                    item["description"],
                    item["merchant"],
                    item["transaction_type"],
                    item["category"],
                    f"{item['amount']:.2f}",
                    item.get("confidence_score") or "",
                    item.get("categorisation_source") or "",
                ]
            )
        return buf.getvalue()
