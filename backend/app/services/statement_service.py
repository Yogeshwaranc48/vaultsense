import hashlib
import io
import logging
import secrets
from decimal import Decimal
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import pymupdf
from pymongo.database import Database

from app.core.config import get_settings
from app.core.database import to_decimal, to_decimal128, utc_now
from app.core.exceptions import ConflictError, NotFoundError, ValidationError
from app.core.security import mask_sensitive_numbers
from app.ml.text_cleaner import clean_description_for_ml, extract_merchant_name
from app.services.categorisation_service import CategorisationService
from app.services.statement_parser import (
    TWO_PLACES,
    extract_pdf_statement,
    extract_tabular_statement,
    inspect_tabular_headers,
    normalize_amount,
    parse_date,
)

logger = logging.getLogger("vaultsense.statements")

ALLOWED_EXTENSIONS = {".pdf", ".csv", ".xlsx"}

# Re-exported for TransactionService compatibility
_parse_date = parse_date


def _parse_amount(raw: Any) -> Tuple[Optional[Decimal], Optional[str]]:
    val, hint, _ = normalize_amount(raw)
    if hint == "signed_negative":
        hint = "debit"
    return val, hint


def compute_dedup_hash(
    user_id: str,
    date_iso: str,
    amount_val: Decimal,
    tx_type: str,
    description: str,
) -> str:
    norm_desc = clean_description_for_ml(description)
    raw = f"{user_id}|{date_iso[:10]}|{amount_val:.2f}|{tx_type}|{norm_desc}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def _verify_running_balance(
    rows: List[Dict[str, Any]],
    opening_bal: Optional[Decimal],
    closing_bal: Optional[Decimal],
) -> Optional[bool]:
    """Verify running balance progression and opening + credit - debit == closing using Decimal."""
    active_rows = [r for r in rows if r.get("review_status") != "REJECTED" and r.get("amount_str")]
    if not active_rows:
        return None

    total_credit = Decimal("0.00")
    total_debit = Decimal("0.00")
    for r in active_rows:
        amt = Decimal(r["amount_str"])
        if r.get("transaction_type") == "credit":
            total_credit += amt
        elif r.get("transaction_type") == "debit":
            total_debit += amt
        else:
            return None

    if opening_bal is not None and closing_bal is not None:
        if (opening_bal + total_credit - total_debit).quantize(TWO_PLACES) != closing_bal.quantize(TWO_PLACES):
            return False

    running = opening_bal
    checked_rows = 0
    for r in active_rows:
        if running is None:
            if r.get("balance_str"):
                running = Decimal(r["balance_str"])
            continue
        amt = Decimal(r["amount_str"])
        expected = running + amt if r["transaction_type"] == "credit" else running - amt
        if r.get("balance_str"):
            actual = Decimal(r["balance_str"])
            if expected.quantize(TWO_PLACES) != actual.quantize(TWO_PLACES):
                return False
            checked_rows += 1
        running = expected

    return True if (checked_rows > 0 or (opening_bal is not None and closing_bal is not None)) else None


class StatementService:
    def __init__(self, db: Database, demo: bool = False) -> None:
        self.db = db
        self.demo = demo
        self.stmt_col = db.demo_statements if demo else db.uploaded_statements
        self.tx_col = db.demo_transactions if demo else db.transactions

    def _validate_file_content(self, filename: str, content: bytes) -> str:
        settings = get_settings()
        if not filename:
            raise ValidationError("No file name provided.")
        ext = Path(filename).suffix.lower()
        if ext not in ALLOWED_EXTENSIONS:
            raise ValidationError("Unsupported file format. Only PDF, CSV, and XLSX statements are supported.")
        if len(content) == 0:
            raise ValidationError("Uploaded file is empty.")
        if len(content) > settings.max_upload_bytes:
            raise ValidationError(f"File exceeds the maximum allowed size of {settings.MAX_UPLOAD_SIZE_MB} MB.")

        if ext == ".pdf":
            if not content.lstrip().startswith(b"%PDF-"):
                raise ValidationError("Invalid PDF file signature.")
            return "pdf"
        if ext == ".xlsx":
            if not content.startswith(b"PK\x03\x04"):
                raise ValidationError("Invalid XLSX file signature.")
            return "xlsx"
        if b"\x00" in content[:4096]:
            raise ValidationError("Invalid CSV content: binary bytes detected.")
        try:
            content[:8192].decode("utf-8")
        except UnicodeDecodeError:
            try:
                content[:8192].decode("latin-1")
            except UnicodeDecodeError:
                raise ValidationError("CSV file encoding is not supported.")
        return "csv"

    def upload_and_extract(
        self,
        user_id: str,
        filename: str,
        content: bytes,
        pdf_password: Optional[str] = None,
        column_mapping: Optional[Dict[str, int]] = None,
    ) -> Dict[str, Any]:
        file_type = self._validate_file_content(filename, content)
        file_hash = hashlib.sha256(content).hexdigest()

        existing = self.stmt_col.find_one(
            {"user_id": user_id, "file_hash": file_hash, "status": "confirmed"}
        )
        if existing:
            raise ConflictError(
                f"This bank statement appears to be a duplicate of '{existing.get('original_filename')}' already imported on {existing.get('created_at').strftime('%Y-%m-%d')}."
            )

        settings = get_settings()
        statement_id = secrets.token_hex(12)
        user_dir = Path(settings.UPLOAD_DIR) / user_id
        user_dir.mkdir(parents=True, exist_ok=True)
        stored_path = user_dir / f"{statement_id}.{file_type}"
        stored_path.write_bytes(content)

        warnings: List[str] = []
        masked_account: Optional[str] = None
        opening_bal: Optional[Decimal] = None
        closing_bal: Optional[Decimal] = None

        if file_type in {"csv", "xlsx"}:
            try:
                preview_rows, meta_warnings, opening_bal, closing_bal = extract_tabular_statement(
                    content, file_type, column_mapping=column_mapping
                )
            except ValueError as exc:
                raise ValidationError(str(exc))
            warnings.extend(meta_warnings)
        else:
            try:
                pdf_doc = pymupdf.open(stream=content, filetype="pdf")
            except Exception as exc:
                raise ValidationError(f"Could not open PDF file: {exc}")

            if pdf_doc.is_encrypted:
                if not pdf_password:
                    raise ValidationError("This PDF statement is password-protected. Please provide the PDF password.")
                if not pdf_doc.authenticate(pdf_password):
                    raise ValidationError("Incorrect PDF password provided.")

            preview_rows, meta_warnings, masked_account, opening_bal, closing_bal = extract_pdf_statement(
                pdf_doc, self._run_ocr_fallback
            )
            warnings.extend(meta_warnings)

        if not preview_rows:
            raise ValidationError(
                "No valid financial transactions could be extracted from this statement. "
                + (" ".join(warnings) if warnings else "Please verify the file layout.")
            )

        cat_service = CategorisationService(self.db)
        total_debit = Decimal("0.00")
        total_credit = Decimal("0.00")
        valid_count = 0
        needs_review_count = 0
        rejected_count = 0
        duplicate_preview_count = 0

        for row in preview_rows:
            status = row.get("review_status", "VALIDATED")
            if status == "VALIDATED":
                valid_count += 1
            elif status == "NEEDS_REVIEW":
                needs_review_count += 1
            else:
                rejected_count += 1

            amt_str = row.get("amount_str")
            tx_type = row.get("transaction_type")
            is_dup = False

            if status != "REJECTED" and amt_str and tx_type in {"debit", "credit"}:
                amt_dec = Decimal(amt_str)
                if tx_type == "debit":
                    total_debit += amt_dec
                else:
                    total_credit += amt_dec

                d_hash = compute_dedup_hash(
                    user_id, row["transaction_date"], amt_dec, tx_type, row["description"]
                )
                if self.tx_col.find_one({"user_id": user_id, "dedup_hash": d_hash}):
                    is_dup = True
                    duplicate_preview_count += 1

                assigned, _, conf, tier, _, _, _ = cat_service.classify_transaction(
                    description=row["description"],
                    merchant=row["merchant"],
                    amount=float(amt_dec),
                    transaction_type=tx_type,
                )
                row["category"] = assigned
                row["confidence_score"] = conf
                row["confidence_tier"] = tier
            else:
                row["category"] = "Uncategorized"
                row["confidence_score"] = 0.0
                row["confidence_tier"] = "low"

            row["is_duplicate"] = is_dup

        if needs_review_count > 0:
            warnings.append(
                f"{needs_review_count} row(s) marked NEEDS_REVIEW require your confirmation before import."
            )
        if rejected_count > 0:
            warnings.append(
                f"{rejected_count} invalid row(s) marked REJECTED will be excluded from import."
            )

        running_ok = _verify_running_balance(preview_rows, opening_bal, closing_bal)

        extraction_report = {
            "total_rows_detected": len(preview_rows),
            "valid_count": valid_count,
            "needs_review_count": needs_review_count,
            "rejected_count": rejected_count,
            "duplicate_count": duplicate_preview_count,
            "total_debit": float(total_debit.quantize(TWO_PLACES)),
            "total_credit": float(total_credit.quantize(TWO_PLACES)),
            "opening_balance": float(opening_bal.quantize(TWO_PLACES)) if opening_bal is not None else None,
            "closing_balance": float(closing_bal.quantize(TWO_PLACES)) if closing_bal is not None else None,
            "running_balance_verified": running_ok,
        }

        logger.info(
            "Statement extracted user=%s stmt=%s total=%d valid=%d review=%d rejected=%d",
            user_id[:8],
            statement_id,
            len(preview_rows),
            valid_count,
            needs_review_count,
            rejected_count,
        )

        now = utc_now()
        doc = {
            "statement_id": statement_id,
            "user_id": user_id,
            "original_filename": Path(filename).name[:120],
            "stored_path": str(stored_path),
            "file_hash": file_hash,
            "file_type": file_type,
            "file_size_bytes": len(content),
            "status": "pending_preview",
            "masked_account_number": masked_account,
            "opening_balance": to_decimal128(opening_bal) if opening_bal is not None else None,
            "closing_balance": to_decimal128(closing_bal) if closing_bal is not None else None,
            "extracted_count": valid_count + needs_review_count,
            "imported_count": 0,
            "duplicate_count": duplicate_preview_count,
            "extraction_report": extraction_report,
            "preview_rows": preview_rows,
            "warnings": warnings,
            "created_at": now,
            "confirmed_at": None,
        }
        self.stmt_col.insert_one(doc)
        return self._format_statement(doc, include_preview=True)

    def _run_ocr_fallback(self, doc: pymupdf.Document, warnings: List[str]) -> str:
        try:
            import pytesseract
            from PIL import Image
        except ImportError:
            warnings.append("Scanned PDF detected, but OCR libraries are not installed.")
            return ""

        ocr_chunks: List[str] = []
        try:
            for page in doc:
                pix = page.get_pixmap(dpi=200)
                img = Image.open(io.BytesIO(pix.tobytes("png")))
                ocr_chunks.append(pytesseract.image_to_string(img))
            warnings.append("Scanned PDF detected; transactions were extracted using OCR fallback. Please verify carefully.")
            return "\n".join(ocr_chunks)
        except Exception:
            warnings.append("Scanned PDF detected, but Tesseract OCR engine is not available on this host.")
            return ""

    def inspect_columns(self, filename: str, content: bytes) -> Dict[str, Any]:
        file_type = self._validate_file_content(filename, content)
        if file_type not in {"csv", "xlsx"}:
            raise ValidationError("Column inspection is only available for CSV and XLSX files.")
        try:
            return inspect_tabular_headers(content, file_type)
        except ValueError as exc:
            raise ValidationError(str(exc))

    def list_statements(self, user_id: str) -> List[Dict[str, Any]]:
        cursor = self.stmt_col.find({"user_id": user_id}).sort("created_at", -1)
        return [self._format_statement(doc, include_preview=False) for doc in cursor]

    def get_statement(self, user_id: str, statement_id: str) -> Dict[str, Any]:
        doc = self.stmt_col.find_one({"statement_id": statement_id, "user_id": user_id})
        if not doc:
            raise NotFoundError("Bank statement not found.")
        return self._format_statement(doc, include_preview=True)

    def confirm_statement(
        self,
        user_id: str,
        statement_id: str,
        candidate_rows: List[Dict[str, Any]],
    ) -> Dict[str, Any]:
        stmt = self.stmt_col.find_one({"statement_id": statement_id, "user_id": user_id})
        if not stmt:
            raise NotFoundError("Bank statement not found.")
        if stmt["status"] == "confirmed":
            raise ConflictError("This statement has already been confirmed and imported.")

        if not candidate_rows:
            raise ValidationError("No transactions submitted for import.")

        cat_service = CategorisationService(self.db)
        now = utc_now()
        imported_count = 0
        duplicate_count = 0
        validated_rows: List[Tuple[Dict[str, Any], Any, Decimal, str, str, str]] = []

        for row in candidate_rows:
            if row.get("review_status") == "REJECTED":
                continue
            parsed_date = parse_date(row["transaction_date"])
            if not parsed_date:
                raise ValidationError(f"Row {row.get('row_index')}: invalid transaction date.")
            amt_dec = to_decimal(row["amount"])
            if amt_dec <= 0:
                raise ValidationError(f"Row {row.get('row_index')}: amount must be greater than zero.")
            tx_type = row.get("transaction_type")
            if tx_type not in {"debit", "credit"}:
                raise ValidationError(f"Row {row.get('row_index')}: transaction type must be debit or credit.")

            desc = mask_sensitive_numbers(row["description"].strip())
            merchant = (row.get("merchant") or extract_merchant_name(desc)).strip()
            d_hash = compute_dedup_hash(user_id, parsed_date.strftime("%Y-%m-%d"), amt_dec, tx_type, desc)
            validated_rows.append((row, parsed_date, amt_dec, desc, merchant, d_hash))

        if not validated_rows:
            raise ValidationError("No valid transactions were found to import.")

        for row, parsed_date, amt_dec, desc, merchant, d_hash in validated_rows:
            if self.tx_col.find_one({"user_id": user_id, "dedup_hash": d_hash}):
                duplicate_count += 1
                continue

            assigned, predicted, conf, tier, source, needs_ver, version = cat_service.classify_transaction(
                description=desc,
                merchant=merchant,
                amount=float(amt_dec),
                transaction_type=row["transaction_type"],
                manual_category=row.get("category"),
            )

            tx_doc = {
                "transaction_id": secrets.token_hex(12),
                "user_id": user_id,
                "statement_id": statement_id,
                "dedup_hash": d_hash,
                "transaction_date": parsed_date,
                "description": desc,
                "merchant": merchant,
                "amount": to_decimal128(amt_dec),
                "transaction_type": row["transaction_type"],
                "category": assigned,
                "predicted_category": predicted,
                "confidence_score": conf,
                "confidence_tier": tier,
                "categorisation_source": source,
                "model_version": version,
                "needs_verification": needs_ver,
                "user_confirmed_category": source == "manual",
                "balance": to_decimal128(row["balance"]) if row.get("balance") is not None else None,
                "currency": "INR",
                "is_internal_transfer": assigned == "Transfers",
                "is_refund_or_reversal": bool(row.get("is_refund_or_reversal", False)),
                "is_demo": self.demo,
                "created_at": now,
                "updated_at": now,
            }
            self.tx_col.insert_one(tx_doc)
            imported_count += 1

        if imported_count == 0 and duplicate_count == 0:
            raise ValidationError("No transactions were persisted to the database.")

        self.stmt_col.update_one(
            {"statement_id": statement_id, "user_id": user_id},
            {
                "$set": {
                    "status": "confirmed",
                    "imported_count": imported_count,
                    "duplicate_count": duplicate_count,
                    "confirmed_at": now,
                }
            },
        )

        if not self.demo:
            from app.services.anomaly_service import AnomalyService
            from app.services.insight_service import InsightService

            AnomalyService(self.db).scan_user_transactions(user_id)
            InsightService(self.db).detect_recurring_payments(user_id)

        from app.services.subscription_analytics_service import SubscriptionAnalyticsService

        SubscriptionAnalyticsService(self.db, demo=self.demo).sync_and_get_intelligence(user_id)

        updated = self.stmt_col.find_one({"statement_id": statement_id, "user_id": user_id})
        return self._format_statement(updated, include_preview=False)

    def delete_statement(self, user_id: str, statement_id: str) -> None:
        stmt = self.stmt_col.find_one({"statement_id": statement_id, "user_id": user_id})
        if not stmt:
            raise NotFoundError("Bank statement not found.")
        stored_path = stmt.get("stored_path")
        if stored_path:
            p = Path(stored_path)
            if p.exists():
                p.unlink(missing_ok=True)
        self.stmt_col.delete_one({"statement_id": statement_id, "user_id": user_id})

    @staticmethod
    def _format_statement(doc: Dict[str, Any], include_preview: bool) -> Dict[str, Any]:
        ob = doc.get("opening_balance")
        cb = doc.get("closing_balance")
        out = {
            "statement_id": doc["statement_id"],
            "original_filename": doc["original_filename"],
            "file_type": doc["file_type"],
            "file_size_bytes": doc["file_size_bytes"],
            "status": doc["status"],
            "masked_account_number": doc.get("masked_account_number"),
            "opening_balance": float(ob.to_decimal()) if ob is not None else None,
            "closing_balance": float(cb.to_decimal()) if cb is not None else None,
            "extracted_count": doc.get("extracted_count", 0),
            "imported_count": doc.get("imported_count", 0),
            "duplicate_count": doc.get("duplicate_count", 0),
            "extraction_report": doc.get("extraction_report"),
            "warnings": doc.get("warnings", []),
            "created_at": doc["created_at"],
            "confirmed_at": doc.get("confirmed_at"),
        }
        if include_preview:
            out["preview_rows"] = doc.get("preview_rows", [])
        return out
