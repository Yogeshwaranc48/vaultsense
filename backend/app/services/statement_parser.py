import io
import re
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from typing import Any, Dict, List, Optional, Tuple

import pandas as pd
import pymupdf

from app.core.security import mask_sensitive_numbers
from app.ml.text_cleaner import extract_merchant_name
from app.services.payee_normalisation_service import normalize_payee

TWO_PLACES = Decimal("0.01")

DATE_FORMATS = [
    "%Y-%m-%d",
    "%d/%m/%Y",
    "%d-%m-%Y",
    "%d/%m/%y",
    "%d-%m-%y",
    "%d %b %Y",
    "%d-%b-%Y",
    "%d %B %Y",
    "%d-%B-%Y",
    "%d-%b-%y",
    "%d %b %y",
    "%m/%d/%Y",
    "%Y/%m/%d",
    "%m-%d-%Y",
    "%d.%m.%Y",
    "%b %d, %Y",
    "%d %b, %Y",
    "%Y%m%d",
]

DATE_PREFIX_RE = re.compile(
    r"^(\d{1,2}[/-]\d{1,2}[/-]\d{2,4}|\d{4}[/-]\d{1,2}[/-]\d{1,2}|\d{1,2}[\s-][A-Za-z]{3,9}[\s-]\d{2,4})\b"
)
MONEY_TOKEN_RE = re.compile(
    r"(?:₹|Rs\.?|INR|I)?\s*\(?-?\d{1,3}(?:,\d{2,3})*(?:\.\d{1,2})\)?(?:\s*(?:DR|CR))?",
    re.IGNORECASE,
)
ACCOUNT_LINE_RE = re.compile(
    r"(?:account\s*(?:no|number|#)?\s*[:\-]?\s*)([X*\d]{6,18})",
    re.IGNORECASE,
)
OPENING_BAL_RE = re.compile(
    r"opening[ \t]+balance[ \t]*[:\-][ \t]*(?:₹|Rs\.?|INR|I[ \t]+)?[ \t]*([\d,]+\.\d{1,2}|\d[\d,]*)",
    re.IGNORECASE,
)
CLOSING_BAL_RE = re.compile(
    r"closing[ \t]+balance[ \t]*[:\-][ \t]*(?:₹|Rs\.?|INR|I[ \t]+)?[ \t]*([\d,]+\.\d{1,2}|\d[\d,]*)",
    re.IGNORECASE,
)

BLANK_TOKENS = {"", "-", "--", "---", "—", "–", "\u2014", "\u2013", "nan", "nat", "none", "nil", "n/a", "null"}
DEBIT_INDICATORS = {"DEBIT", "DR", "WITHDRAWAL", "WITHDRAW", "PAID", "PAYMENT", "D", "DEBITED"}
CREDIT_INDICATORS = {"CREDIT", "CR", "DEPOSIT", "RECEIVED", "SALARY", "C", "CREDITED", "REFUND", "INTEREST"}
REFUND_KEYWORDS_RE = re.compile(
    r"\b(?:refund|reversal|reversed|chargeback|cashback|credit\s*memo|rev\s*txn)\b",
    re.IGNORECASE,
)
INCOME_KEYWORDS_RE = re.compile(
    r"\b(?:salary|payroll|stipend|dividend|interest\s*credit|reimbursement)\b",
    re.IGNORECASE,
)

FOOTER_NOISE_PATTERNS = (
    "synthetic test data",
    "not issued by a bank",
    "not a real bank statement",
    "must not be used as proof",
    "as proof of funds",
    "merchant descriptions and account details",
    "vaultsense test data",
    "computer generated statement",
    "end of statement",
    "closing balance:",
    "opening balance:",
    "page ",
)


def parse_date(raw: Any) -> Optional[datetime]:
    if raw is None or (isinstance(raw, float) and pd.isna(raw)):
        return None
    if isinstance(raw, datetime):
        return raw.replace(tzinfo=timezone.utc) if raw.tzinfo is None else raw.astimezone(timezone.utc)
    if hasattr(raw, "to_pydatetime"):
        dt = raw.to_pydatetime()
        return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt.astimezone(timezone.utc)

    text = str(raw).strip()
    if not text or text.lower() in BLANK_TOKENS:
        return None
    # Reject date ranges such as "01-Nov-2026 to 30-Nov-2026"
    if " to " in text.lower():
        return None
    text_date = text.split(" ")[0] if re.match(r"^\d{2,4}[/-]\d{1,2}[/-]\d{2,4}\s+\d{2}:", text) else text
    for fmt in DATE_FORMATS:
        try:
            dt = datetime.strptime(text_date, fmt)
            return dt.replace(tzinfo=timezone.utc)
        except ValueError:
            continue
    return None


def normalize_amount(raw: Any) -> Tuple[Optional[Decimal], Optional[str], Optional[str]]:
    """
    Dedicated Decimal-safe amount normalisation.
    Handles: 450.00, 1,450.00, 45,000.00, 1,25,000.00, -450.00, (450.00),
             INR 450.00, Rs. 450.00, ₹450.00, 450.00 DR/CR, and blank/dash markers.
    Returns (amount_decimal, indicator_hint, error_reason).
    """
    if raw is None or (isinstance(raw, float) and pd.isna(raw)):
        return None, None, None

    text = str(raw).strip()
    if not text or text.lower() in BLANK_TOKENS:
        return None, None, None

    hint: Optional[str] = None
    # Detect explicit DR/CR suffix or prefix
    suffix_match = re.search(r"\b(DR|CR|DEBIT|CREDIT)\b\s*$", text, flags=re.IGNORECASE)
    if suffix_match:
        tok = suffix_match.group(1).upper()
        hint = "debit" if tok in {"DR", "DEBIT"} else "credit"
        text = text[: suffix_match.start()].strip()

    negative = False
    if text.startswith("(") and text.endswith(")"):
        negative = True
        text = text[1:-1].strip()

    # Strip currency symbols/labels (including PDF font-substituted 'I ' prefix before digits)
    text = re.sub(r"^(?:₹|Rs\.?|INR)\s*", "", text, flags=re.IGNORECASE)
    text = re.sub(r"^I\s+(?=[\-\+\(\d])", "", text)

    if text.startswith("-"):
        negative = True
        text = text[1:].strip()
    elif text.startswith("+"):
        text = text[1:].strip()

    text = re.sub(r"(?:₹|Rs\.?|INR|\s)", "", text, flags=re.IGNORECASE)
    cleaned = text.replace(",", "")

    if not cleaned or cleaned.lower() in BLANK_TOKENS:
        return None, None, None

    if not re.fullmatch(r"\d+(?:\.\d{1,4})?", cleaned):
        return None, None, f"Unparseable amount '{str(raw).strip()}'"

    try:
        val = Decimal(cleaned).quantize(TWO_PLACES, rounding=ROUND_HALF_UP)
    except (InvalidOperation, ValueError):
        return None, None, f"Invalid decimal amount '{str(raw).strip()}'"

    if negative and hint is None:
        hint = "signed_negative"

    return val, hint, None


def detect_direction_token(raw: Any) -> Optional[str]:
    if raw is None:
        return None
    txt = str(raw).strip().upper()
    if not txt or txt.lower() in BLANK_TOKENS:
        return None
    tokens = set(re.findall(r"[A-Z]+", txt))
    if tokens & DEBIT_INDICATORS and not (tokens & CREDIT_INDICATORS):
        return "debit"
    if tokens & CREDIT_INDICATORS and not (tokens & DEBIT_INDICATORS):
        return "credit"
    return None


def map_columns(headers: List[str]) -> Dict[str, int]:
    """Map semantic column roles to column indices across Formats A-E plus F-II Date/Payee/Amount CSVs."""
    mapping: Dict[str, int] = {}
    for idx, h in enumerate(headers):
        low = re.sub(r"[_]+", " ", str(h or "")).lower().strip()
        if not low:
            continue
        if "date" not in mapping and any(k in low for k in ("txn date", "transaction date", "value date", "date")):
            mapping["date"] = idx
        elif "payee" not in mapping and any(k in low for k in ("payee", "merchant", "vendor", "beneficiary", "counterparty")):
            mapping["payee"] = idx
            if "description" not in mapping:
                mapping["description"] = idx
        elif "description" not in mapping and any(
            k in low for k in ("transaction description", "description", "narration", "particular", "remark", "detail")
        ):
            mapping["description"] = idx
        elif "debit" not in mapping and any(k in low for k in ("debit", "withdrawal", "dr amt", "paid out")):
            mapping["debit"] = idx
        elif "credit" not in mapping and any(k in low for k in ("credit", "deposit", "cr amt", "paid in")):
            mapping["credit"] = idx
        elif "type" not in mapping and (
            low in {"type", "dr/cr", "drcr", "cr/dr", "txn type", "transaction type", "dr cr"}
            or "transaction type" in low
            or "dr/cr" in low
        ):
            mapping["type"] = idx
        elif "amount" not in mapping and any(k in low for k in ("amount", "amt", "value", "charge", "cost")):
            mapping["amount"] = idx
        elif "balance" not in mapping and any(k in low for k in ("closing balance", "closing bal", "balance", "bal")):
            mapping["balance"] = idx
    return mapping


def _is_noise_text(text: str) -> bool:
    low = re.sub(r"\s*\|\s*", " ", text).strip().lower()
    if not low:
        return True
    return any(pat in low for pat in FOOTER_NOISE_PATTERNS)


def parse_structured_rows(
    table_rows: List[List[str]],
    col_map: Dict[str, int],
    start_row_index: int = 1,
) -> List[Dict[str, Any]]:
    """
    Parse structured table rows (from CSV, XLSX, PDF table, or coordinate columns)
    into VALIDATED, NEEDS_REVIEW, or REJECTED candidate records.
    """
    results: List[Dict[str, Any]] = []
    idx_counter = start_row_index

    has_payee_col = "payee" in col_map
    has_explicit_dir_col = any(k in col_map for k in ("debit", "credit", "type"))
    # Detect signed-amount convention on single-Amount CSVs (e.g. negative expenses, positive credits)
    signed_neg_non_refund = 0
    if "amount" in col_map and not has_explicit_dir_col:
        for raw_cells in table_rows:
            cells_probe = [str(c or "").replace("\n", " ").strip() for c in raw_cells]
            a_cell = cells_probe[col_map["amount"]] if col_map["amount"] < len(cells_probe) else ""
            d_cell = cells_probe[col_map["description"]] if col_map.get("description") is not None and col_map["description"] < len(cells_probe) else ""
            _, p_hint, _ = normalize_amount(a_cell)
            if p_hint == "signed_negative" and not REFUND_KEYWORDS_RE.search(d_cell):
                signed_neg_non_refund += 1
    uses_signed_expense_convention = signed_neg_non_refund > 0

    for raw_cells in table_rows:
        cells = [str(c or "").replace("\n", " ").strip() for c in raw_cells]
        joined = " | ".join([c for c in cells if c])
        if not joined or _is_noise_text(joined):
            continue

        date_cell = cells[col_map["date"]] if col_map.get("date") is not None and col_map["date"] < len(cells) else ""
        desc_cell = cells[col_map["description"]] if col_map.get("description") is not None and col_map["description"] < len(cells) else ""

        # Skip repeated headers or summary rows
        if date_cell.lower() in {"date", "txn date", "transaction date"} or desc_cell.lower() in {
            "description",
            "transaction description",
            "narration",
            "opening balance",
            "closing balance",
            "total",
        }:
            continue

        parsed_date = parse_date(date_cell)
        if not parsed_date:
            # Handle wrapped continuation description if previous row exists and this row has no numeric amount
            has_any_amount = False
            for key in ("debit", "credit", "amount", "balance"):
                if key in col_map and col_map[key] < len(cells):
                    val, _, _ = normalize_amount(cells[col_map[key]])
                    if val is not None:
                        has_any_amount = True
                        break
            if results and not date_cell and desc_cell and not has_any_amount:
                prev = results[-1]
                prev["description"] = mask_sensitive_numbers(f"{prev['description']} {desc_cell}".strip())[:280]
                prev["merchant"] = extract_merchant_name(prev["description"])
                prev["raw_text"] = mask_sensitive_numbers(f"{prev['raw_text']} {desc_cell}".strip())[:320]
                continue

            # Emit REJECTED if the row looks like a real attempted transaction (has digits in date, or has an amount with a bad/missing non-summary date)
            date_has_digit = any(ch.isdigit() for ch in date_cell)
            low_d = date_cell.lower()
            is_summary_label = any(w in low_d for w in ("opening", "closing", "total", "balance", "summary", "page"))
            if (date_has_digit and (has_any_amount or len(desc_cell) > 0)) or (has_any_amount and not is_summary_label):
                results.append(
                    {
                        "row_index": idx_counter,
                        "raw_text": mask_sensitive_numbers(joined)[:320],
                        "transaction_date": date_cell or "",
                        "description": mask_sensitive_numbers(desc_cell)[:280],
                        "merchant": extract_merchant_name(desc_cell) if desc_cell else "Unknown",
                        "amount": None,
                        "amount_str": None,
                        "transaction_type": "unknown",
                        "balance": None,
                        "extraction_confidence": 0.0,
                        "review_status": "REJECTED",
                        "review_reason": f"Invalid or missing transaction date '{date_cell}'.",
                        "warnings": [f"Invalid date '{date_cell}'."],
                    }
                )
                idx_counter += 1
            continue

        if not desc_cell or desc_cell.lower() in BLANK_TOKENS:
            desc_cell = "Unspecified Transaction"

        bal_val: Optional[Decimal] = None
        bal_err: Optional[str] = None
        if "balance" in col_map and col_map["balance"] < len(cells):
            bal_val, _, bal_err = normalize_amount(cells[col_map["balance"]])

        tx_type: str = "unknown"
        amount_val: Optional[Decimal] = None
        review_status = "VALIDATED"
        review_reason: Optional[str] = None
        extraction_conf = 0.98
        warnings: List[str] = []

        has_dc_cols = "debit" in col_map and "credit" in col_map
        if has_dc_cols:
            d_raw = cells[col_map["debit"]] if col_map["debit"] < len(cells) else ""
            c_raw = cells[col_map["credit"]] if col_map["credit"] < len(cells) else ""
            d_val, _, d_err = normalize_amount(d_raw)
            c_val, _, c_err = normalize_amount(c_raw)

            if d_err or c_err:
                review_status = "REJECTED"
                review_reason = d_err or c_err
                extraction_conf = 0.1
            elif d_val is not None and d_val > 0 and (c_val is None or c_val == 0):
                amount_val = d_val
                tx_type = "debit"
            elif c_val is not None and c_val > 0 and (d_val is None or d_val == 0):
                amount_val = c_val
                tx_type = "credit"
            elif d_val is not None and c_val is not None and d_val > 0 and c_val > 0:
                review_status = "NEEDS_REVIEW"
                review_reason = "Both debit and credit columns contain values."
                amount_val = d_val
                tx_type = "unknown"
                extraction_conf = 0.45
            else:
                review_status = "REJECTED"
                review_reason = "No positive debit or credit amount found in row."
                extraction_conf = 0.0
        elif "debit" in col_map or "credit" in col_map:
            col_key = "debit" if "debit" in col_map else "credit"
            raw_v = cells[col_map[col_key]] if col_map[col_key] < len(cells) else ""
            val, _, err = normalize_amount(raw_v)
            if err or val is None or val <= 0:
                review_status = "REJECTED"
                review_reason = err or "Missing positive amount."
                extraction_conf = 0.0
            else:
                amount_val = val
                tx_type = col_key
        elif "amount" in col_map:
            raw_amt = cells[col_map["amount"]] if col_map["amount"] < len(cells) else ""
            val, hint, err = normalize_amount(raw_amt)
            type_raw = cells[col_map["type"]] if "type" in col_map and col_map["type"] < len(cells) else ""
            col_dir = detect_direction_token(type_raw)

            if err or val is None or val <= 0:
                review_status = "REJECTED"
                review_reason = err or f"Invalid or non-positive amount '{raw_amt}'."
                extraction_conf = 0.0
            else:
                amount_val = val
                is_refund_text = bool(REFUND_KEYWORDS_RE.search(desc_cell))
                if col_dir in {"debit", "credit"}:
                    tx_type = col_dir
                elif hint in {"debit", "credit"}:
                    tx_type = hint
                elif not has_explicit_dir_col and uses_signed_expense_convention:
                    if hint == "signed_negative":
                        tx_type = "debit"
                        extraction_conf = 0.96
                    else:
                        tx_type = "credit"
                        extraction_conf = 0.95
                elif not has_explicit_dir_col and hint == "signed_negative" and is_refund_text:
                    tx_type = "credit"
                    extraction_conf = 0.92
                elif not has_explicit_dir_col and has_payee_col:
                    if is_refund_text or INCOME_KEYWORDS_RE.search(desc_cell) or detect_direction_token(desc_cell) == "credit":
                        tx_type = "credit"
                    else:
                        tx_type = "debit"
                    extraction_conf = 0.90
                else:
                    # Direction cannot be reliably determined from explicit column or DR/CR suffix
                    desc_dir = detect_direction_token(desc_cell)
                    tx_type = desc_dir if desc_dir in {"debit", "credit"} else "unknown"
                    review_status = "NEEDS_REVIEW"
                    extraction_conf = 0.55
                    review_reason = (
                        "Transaction direction (Debit/Credit) is not explicitly specified; please verify."
                        if hint != "signed_negative"
                        else "Signed negative amount without an explicit Type or DR/CR column; please confirm direction."
                    )

        is_refund_or_reversal = bool(REFUND_KEYWORDS_RE.search(desc_cell))
        if review_status == "NEEDS_REVIEW" and review_reason:
            warnings.append(review_reason)
        if bal_err:
            warnings.append(f"Balance note: {bal_err}")

        masked_desc = mask_sensitive_numbers(desc_cell)[:280]
        raw_payee_cell = (
            cells[col_map["payee"]]
            if col_map.get("payee") is not None and col_map["payee"] < len(cells)
            else masked_desc
        )
        norm_info = normalize_payee(mask_sensitive_numbers(raw_payee_cell)[:280])
        merchant_label = norm_info["canonical_merchant"] if norm_info["canonical_merchant"] != "Unknown" else extract_merchant_name(masked_desc)
        results.append(
            {
                "row_index": idx_counter,
                "raw_text": mask_sensitive_numbers(joined)[:320],
                "transaction_date": parsed_date.strftime("%Y-%m-%d"),
                "description": masked_desc,
                "merchant": merchant_label,
                "normalized_merchant": merchant_label,
                "is_refund_or_reversal": is_refund_or_reversal,
                "amount": float(amount_val) if amount_val is not None else None,
                "amount_str": f"{amount_val:.2f}" if amount_val is not None else None,
                "transaction_type": tx_type,
                "balance": float(bal_val) if bal_val is not None else None,
                "balance_str": f"{bal_val:.2f}" if bal_val is not None else None,
                "extraction_confidence": extraction_conf,
                "review_status": review_status,
                "review_reason": review_reason,
                "warnings": warnings,
            }
        )
        idx_counter += 1

    return results


def _find_header_row_index(rows: List[List[str]]) -> Optional[int]:
    for idx, row in enumerate(rows[:25]):
        low_cells = [re.sub(r"[_]+", " ", str(c or "")).lower().strip() for c in row]
        has_date = any("date" in c for c in low_cells)
        has_desc = any(
            k in c
            for c in low_cells
            for k in ("description", "narration", "particular", "remark", "detail", "payee", "merchant", "vendor")
        )
        has_money = any(
            k in c for c in low_cells for k in ("debit", "credit", "withdrawal", "deposit", "amount", "amt", "charge")
        )
        if has_date and (has_desc or has_money):
            return idx
    return None


def _extract_summary_from_rows(rows: List[List[str]]) -> Tuple[Optional[Decimal], Optional[Decimal]]:
    opening_bal: Optional[Decimal] = None
    closing_bal: Optional[Decimal] = None
    for idx, row in enumerate(rows):
        cells = [str(c or "").replace("\n", " ").strip() for c in row]
        # Pattern 1: Header row ["Opening Balance", ..., "Closing Balance"] followed by value row
        low_cells = [c.lower() for c in cells]
        if any("opening balance" in c for c in low_cells) and idx + 1 < len(rows):
            next_cells = [str(c or "").replace("\n", " ").strip() for c in rows[idx + 1]]
            for c_idx, lc in enumerate(low_cells):
                if "opening balance" in lc and c_idx < len(next_cells):
                    val, _, _ = normalize_amount(next_cells[c_idx])
                    if val is not None:
                        opening_bal = val
                if "closing balance" in lc and c_idx < len(next_cells):
                    val, _, _ = normalize_amount(next_cells[c_idx])
                    if val is not None:
                        closing_bal = val
        # Pattern 2: Key-value pairs in same row
        for c_idx, c in enumerate(cells):
            lc = c.lower()
            if "opening balance" in lc and c_idx + 1 < len(cells) and opening_bal is None:
                val, _, _ = normalize_amount(cells[c_idx + 1])
                if val is not None:
                    opening_bal = val
            if "closing balance" in lc and c_idx + 1 < len(cells) and closing_bal is None:
                val, _, _ = normalize_amount(cells[c_idx + 1])
                if val is not None:
                    closing_bal = val
    return opening_bal, closing_bal


def inspect_tabular_headers(content: bytes, file_type: str) -> Dict[str, Any]:
    """Return raw tabular header columns and auto-detected role mapping for Column Mapping UI."""
    try:
        if file_type == "csv":
            raw_df = pd.read_csv(io.BytesIO(content), header=None, dtype=str, keep_default_na=False)
        else:
            raw_df = pd.read_excel(io.BytesIO(content), header=None, dtype=str, keep_default_na=False)
    except Exception as exc:
        raise ValueError(f"Failed to parse {file_type.upper()} file: {exc}")
    if raw_df.empty:
        raise ValueError("Statement contains no rows.")
    all_rows = [[str(v).strip() for v in raw_df.iloc[i].tolist()] for i in range(len(raw_df))]
    header_idx = _find_header_row_index(all_rows)
    if header_idx is None:
        header_idx = 0
    headers = all_rows[header_idx]
    return {
        "headers": headers,
        "header_row_index": header_idx,
        "detected_mapping": map_columns(headers),
        "sample_rows": all_rows[header_idx + 1 : header_idx + 4],
    }


def extract_tabular_statement(
    content: bytes,
    file_type: str,
    column_mapping: Optional[Dict[str, int]] = None,
) -> Tuple[List[Dict[str, Any]], List[str], Optional[Decimal], Optional[Decimal]]:
    warnings: List[str] = []
    try:
        if file_type == "csv":
            raw_df = pd.read_csv(io.BytesIO(content), header=None, dtype=str, keep_default_na=False)
        else:
            raw_df = pd.read_excel(io.BytesIO(content), header=None, dtype=str, keep_default_na=False)
    except Exception as exc:
        raise ValueError(f"Failed to parse {file_type.upper()} file: {exc}")

    if raw_df.empty:
        raise ValueError("Statement contains no rows.")

    all_rows = [[str(v).strip() for v in raw_df.iloc[i].tolist()] for i in range(len(raw_df))]
    header_idx = _find_header_row_index(all_rows)
    if header_idx is None:
        header_idx = 0

    headers = all_rows[header_idx]
    if column_mapping:
        col_map = {k: int(v) for k, v in column_mapping.items() if v is not None and int(v) >= 0}
        if "payee" in col_map and "description" not in col_map:
            col_map["description"] = col_map["payee"]
    else:
        col_map = map_columns(headers)
    if "date" not in col_map or "description" not in col_map:
        raise ValueError("Could not identify required Date and Payee/Description columns.")
    if not any(k in col_map for k in ("debit", "credit", "amount")):
        raise ValueError("Could not identify Debit/Credit or Amount columns.")

    rows = parse_structured_rows(all_rows[header_idx + 1 :], col_map)
    opening_bal, closing_bal = _extract_summary_from_rows(all_rows)
    if opening_bal is None:
        opening_bal = _infer_opening_balance(rows)
    if closing_bal is None:
        closing_bal = _infer_closing_balance(rows)
    return rows, warnings, opening_bal, closing_bal


def _infer_opening_balance(rows: List[Dict[str, Any]]) -> Optional[Decimal]:
    for r in rows:
        if r["review_status"] != "REJECTED" and r.get("balance_str") and r.get("amount_str"):
            bal = Decimal(r["balance_str"])
            amt = Decimal(r["amount_str"])
            if r["transaction_type"] == "credit":
                return (bal - amt).quantize(TWO_PLACES)
            if r["transaction_type"] == "debit":
                return (bal + amt).quantize(TWO_PLACES)
    return None


def _infer_closing_balance(rows: List[Dict[str, Any]]) -> Optional[Decimal]:
    for r in reversed(rows):
        if r["review_status"] != "REJECTED" and r.get("balance_str"):
            return Decimal(r["balance_str"])
    return None


def extract_pdf_statement(
    doc: pymupdf.Document,
    ocr_fallback_fn: Any,
) -> Tuple[List[Dict[str, Any]], List[str], Optional[str], Optional[Decimal], Optional[Decimal]]:
    """
    Multi-strategy PDF extractor:
    1. Per-table PyMuPDF `find_tables()` (keeps metadata, transaction, and summary tables separate across pages).
    2. Coordinate-aware word-box extraction (`page.get_text("words")`) preserving X/Y column coordinates.
    3. OCR fallback for scanned PDFs + line-grouped parser.
    """
    warnings: List[str] = []
    text_pages: List[str] = []
    per_page_tables: List[Tuple[int, List[List[str]]]] = []

    for page_idx, page in enumerate(doc):
        text_pages.append(page.get_text("text") or "")
        try:
            tables = page.find_tables()
            for tbl in tables.tables:
                extracted = tbl.extract()
                if extracted:
                    cleaned_tbl = [[str(c or "").replace("\n", " ").strip() for c in r] for r in extracted]
                    per_page_tables.append((page_idx, cleaned_tbl))
        except Exception:
            pass

    full_text = "\n".join(text_pages)
    used_ocr = False
    if len(full_text.strip()) < max(40, len(doc) * 25):
        ocr_text = ocr_fallback_fn(doc, warnings)
        if ocr_text.strip():
            full_text = ocr_text
            used_ocr = True

    masked_account: Optional[str] = None
    acc_match = ACCOUNT_LINE_RE.search(full_text)
    if acc_match:
        raw_acc = acc_match.group(1)
        masked_account = f"XXXX{raw_acc[-4:]}" if len(raw_acc) >= 4 else raw_acc

    opening_bal: Optional[Decimal] = None
    closing_bal: Optional[Decimal] = None
    ob_match = OPENING_BAL_RE.search(full_text)
    if ob_match:
        opening_bal, _, _ = normalize_amount(ob_match.group(1))
    cb_match = CLOSING_BAL_RE.search(full_text)
    if cb_match:
        closing_bal, _, _ = normalize_amount(cb_match.group(1))

    # Strategy 1: Inspect each PDF table independently (and support multi-page continuation tables)
    tx_rows: List[Dict[str, Any]] = []
    active_col_map: Optional[Dict[str, int]] = None
    active_col_count: Optional[int] = None
    pages_with_table_tx: set[int] = set()

    for page_idx, tbl in per_page_tables:
        t_open, t_close = _extract_summary_from_rows(tbl)
        if opening_bal is None and t_open is not None:
            opening_bal = t_open
        if closing_bal is None and t_close is not None:
            closing_bal = t_close

        h_idx = _find_header_row_index(tbl)
        if h_idx is not None:
            col_map = map_columns(tbl[h_idx])
            if "date" in col_map and any(k in col_map for k in ("debit", "credit", "amount")):
                active_col_map = col_map
                active_col_count = len(tbl[h_idx])
                parsed = parse_structured_rows(tbl[h_idx + 1 :], col_map, start_row_index=len(tx_rows) + 1)
                if parsed:
                    pages_with_table_tx.add(page_idx)
                    tx_rows.extend(parsed)
                continue

        # Multi-page continuation table without repeated header
        if active_col_map is not None and tbl and active_col_count == len(tbl[0]):
            first_date = parse_date(tbl[0][active_col_map["date"]]) if active_col_map["date"] < len(tbl[0]) else None
            if first_date is not None:
                parsed = parse_structured_rows(tbl, active_col_map, start_row_index=len(tx_rows) + 1)
                if parsed:
                    pages_with_table_tx.add(page_idx)
                    tx_rows.extend(parsed)

    if tx_rows:
        # Also check any remaining pages that had no table rows (e.g., 1-row continuation page)
        if not used_ocr and len(pages_with_table_tx) < len(doc):
            coord_extra = _extract_pdf_by_word_coordinates(
                doc, skip_pages=pages_with_table_tx, start_row_index=len(tx_rows) + 1
            )
            if coord_extra:
                tx_rows.extend(coord_extra)

        if opening_bal is None:
            opening_bal = _infer_opening_balance(tx_rows)
        if closing_bal is None:
            closing_bal = _infer_closing_balance(tx_rows)
        return tx_rows, warnings, masked_account, opening_bal, closing_bal

    # Strategy 2: Coordinate-aware word-box extraction (handles borderless multi-column PDFs & wrapped text)
    if not used_ocr:
        coord_rows = _extract_pdf_by_word_coordinates(doc)
        if coord_rows:
            if opening_bal is None:
                opening_bal = _infer_opening_balance(coord_rows)
            if closing_bal is None:
                closing_bal = _infer_closing_balance(coord_rows)
            return coord_rows, warnings, masked_account, opening_bal, closing_bal

    # Strategy 3: Line-by-line / OCR fallback
    line_rows = _extract_pdf_by_lines(full_text)
    if opening_bal is None:
        opening_bal = _infer_opening_balance(line_rows)
    if closing_bal is None:
        closing_bal = _infer_closing_balance(line_rows)
    return line_rows, warnings, masked_account, opening_bal, closing_bal


def _extract_pdf_by_word_coordinates(
    doc: pymupdf.Document,
    skip_pages: Optional[set[int]] = None,
    start_row_index: int = 1,
) -> List[Dict[str, Any]]:
    """
    Reconstruct visual rows & columns using PyMuPDF word coordinates (x0, y0, x1, y1, word).
    Preserves column boundaries across pages and merges wrapped description lines.
    """
    all_parsed: List[Dict[str, Any]] = []
    shared_col_bounds: Optional[List[Tuple[str, float, float]]] = None

    for page_idx, page in enumerate(doc):
        words = page.get_text("words") or []
        if not words:
            continue

        words.sort(key=lambda w: (round(w[1], 1), w[0]))

        visual_lines: List[List[Tuple[float, float, float, float, str]]] = []
        current_line: List[Tuple[float, float, float, float, str]] = []
        current_y: Optional[float] = None

        for w in words:
            x0, y0, x1, y1, text = float(w[0]), float(w[1]), float(w[2]), float(w[3]), str(w[4])
            if current_y is None or abs(y0 - current_y) <= 3.5:
                current_line.append((x0, y0, x1, y1, text))
                if current_y is None:
                    current_y = y0
            else:
                current_line.sort(key=lambda item: item[0])
                visual_lines.append(current_line)
                current_line = [(x0, y0, x1, y1, text)]
                current_y = y0
        if current_line:
            current_line.sort(key=lambda item: item[0])
            visual_lines.append(current_line)

        header_line_idx: Optional[int] = None
        col_bounds: Optional[List[Tuple[str, float, float]]] = None

        for idx, vline in enumerate(visual_lines):
            line_str = " ".join(w[4] for w in vline).lower()
            if "date" in line_str and any(k in line_str for k in ("debit", "credit", "withdrawal", "deposit", "amount")):
                cols: List[Tuple[str, float, float]] = []
                cur_words: List[str] = [vline[0][4]]
                cur_x0, cur_x1 = vline[0][0], vline[0][2]
                for w in vline[1:]:
                    if w[0] - cur_x1 <= 14.0:
                        cur_words.append(w[4])
                        cur_x1 = max(cur_x1, w[2])
                    else:
                        cols.append((" ".join(cur_words), cur_x0, cur_x1))
                        cur_words = [w[4]]
                        cur_x0, cur_x1 = w[0], w[2]
                cols.append((" ".join(cur_words), cur_x0, cur_x1))

                headers = [c[0] for c in cols]
                cmap = map_columns(headers)
                if "date" in cmap and any(k in cmap for k in ("debit", "credit", "amount")):
                    header_line_idx = idx
                    bounds: List[Tuple[str, float, float]] = []
                    for c_i, (h_txt, cx0, cx1) in enumerate(cols):
                        left = 0.0 if c_i == 0 else (cols[c_i - 1][2] + cx0) / 2.0
                        right = 9999.0 if c_i == len(cols) - 1 else (cx1 + cols[c_i + 1][1]) / 2.0
                        bounds.append((h_txt, left, right))
                    col_bounds = bounds
                    shared_col_bounds = bounds
                    break

        if skip_pages and page_idx in skip_pages:
            continue

        if col_bounds is None:
            col_bounds = shared_col_bounds
            start_idx = 0
        else:
            start_idx = (header_line_idx or 0) + 1

        if col_bounds is None:
            continue

        headers = [b[0] for b in col_bounds]
        cmap = map_columns(headers)
        reconstructed_rows: List[List[str]] = []

        for vline in visual_lines[start_idx:]:
            line_text = " ".join(w[4] for w in vline)
            if _is_noise_text(line_text):
                continue
            row_cells = [""] * len(col_bounds)
            for x0, _, x1, _, word in vline:
                cx = (x0 + x1) / 2.0
                assigned_col = len(col_bounds) - 1
                for c_i, (_, left, right) in enumerate(col_bounds):
                    if left <= cx <= right:
                        assigned_col = c_i
                        break
                row_cells[assigned_col] = f"{row_cells[assigned_col]} {word}".strip()
            reconstructed_rows.append(row_cells)

        parsed = parse_structured_rows(
            reconstructed_rows, cmap, start_row_index=start_row_index + len(all_parsed)
        )
        all_parsed.extend(parsed)

    return all_parsed


def _extract_pdf_by_lines(text: str) -> List[Dict[str, Any]]:
    """Fallback parser for OCR or single-stream text without preserved X-coordinates."""
    rows: List[Dict[str, Any]] = []
    raw_lines = [ln.strip() for ln in text.splitlines() if ln.strip() and not _is_noise_text(ln)]

    # Group continuation lines onto their preceding date-prefixed line
    grouped_lines: List[str] = []
    for ln in raw_lines:
        if DATE_PREFIX_RE.match(ln):
            grouped_lines.append(ln)
        elif grouped_lines and not any(k in ln.lower() for k in ("opening balance", "closing balance", "total credits", "total debits")):
            grouped_lines[-1] = f"{grouped_lines[-1]} {ln}"

    for idx, line in enumerate(grouped_lines, start=1):
        m = DATE_PREFIX_RE.match(line)
        if not m:
            continue
        parsed_date = parse_date(m.group(1))
        if not parsed_date:
            continue

        rest = line[m.end() :].strip()
        money_matches = list(MONEY_TOKEN_RE.finditer(rest))
        valid_money: List[Tuple[re.Match[str], Decimal, Optional[str]]] = []
        for mm in money_matches:
            tok = mm.group(0).strip()
            if "." not in tok and "," not in tok and not any(k in tok.upper() for k in ("DR", "CR", "₹", "INR", "RS")):
                continue
            amt, hint, err = normalize_amount(tok)
            if not err and amt is not None and amt > 0:
                valid_money.append((mm, amt, hint))

        if not valid_money:
            rows.append(
                {
                    "row_index": idx,
                    "raw_text": mask_sensitive_numbers(line)[:320],
                    "transaction_date": parsed_date.strftime("%Y-%m-%d"),
                    "description": mask_sensitive_numbers(rest)[:280],
                    "merchant": extract_merchant_name(rest),
                    "amount": None,
                    "amount_str": None,
                    "transaction_type": "unknown",
                    "balance": None,
                    "extraction_confidence": 0.0,
                    "review_status": "REJECTED",
                    "review_reason": "No valid transaction amount detected.",
                    "warnings": ["No valid transaction amount detected."],
                }
            )
            continue

        first_pos = valid_money[0][0].start()
        desc_raw = rest[:first_pos].strip(" -|:\t") or "Unspecified Transaction"
        tx_amount = valid_money[0][1]
        tx_hint = valid_money[0][2]
        bal_val = valid_money[-1][1] if len(valid_money) >= 2 else None

        tx_dir = tx_hint if tx_hint in {"debit", "credit"} else detect_direction_token(line)
        if tx_dir in {"debit", "credit"}:
            review_status = "VALIDATED"
            review_reason = None
            conf = 0.90
        else:
            tx_dir = "unknown"
            review_status = "NEEDS_REVIEW"
            review_reason = "Missing explicit Debit/Credit indicator; please select Debit or Credit."
            conf = 0.50

        masked_desc = mask_sensitive_numbers(desc_raw)[:280]
        rows.append(
            {
                "row_index": idx,
                "raw_text": mask_sensitive_numbers(line)[:320],
                "transaction_date": parsed_date.strftime("%Y-%m-%d"),
                "description": masked_desc,
                "merchant": extract_merchant_name(masked_desc),
                "amount": float(tx_amount),
                "amount_str": f"{tx_amount:.2f}",
                "transaction_type": tx_dir,
                "balance": float(bal_val) if bal_val is not None else None,
                "balance_str": f"{bal_val:.2f}" if bal_val is not None else None,
                "extraction_confidence": conf,
                "review_status": review_status,
                "review_reason": review_reason,
                "warnings": [review_reason] if review_reason else [],
            }
        )

    return rows
