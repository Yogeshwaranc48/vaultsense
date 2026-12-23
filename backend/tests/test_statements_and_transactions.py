import io
from decimal import Decimal
from pathlib import Path

from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

from app.services.statement_parser import normalize_amount
from tests.conftest import register_and_login


SAMPLE_CSV = """Date,Narration,Debit,Credit,Balance
2026-10-01,NEFT/ACME TECH/MONTHLY SALARY,,75000.00,95000.00
2026-10-03,UPI/412345678901/SWIGGY/swiggy@icici/Lunch,450.00,,94550.00
2026-10-05,NEFT/RAMESH KUMAR/HOUSE RENT OCT,18000.00,,76550.00
2026-10-07,UPI/998877665544/BLINKIT/Groceries,620.00,,75930.00
2026-10-10,UPI/112233445566/UBER INDIA/Ride,280.00,,75650.00
"""


def _build_borderless_multipage_pdf() -> bytes:
    """Create a multi-page borderless PDF (no grid lines) with wrapped descriptions to verify coordinate extraction."""
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)

    # Page 1
    c.drawString(50, 790, "VAULTSENSE BORDERLESS BANK STATEMENT Account No: 50100234567891")
    c.drawString(50, 770, "Opening Balance: 20,000.00")
    c.drawString(50, 740, "Date")
    c.drawString(130, 740, "Description")
    c.drawString(340, 740, "Withdrawal")
    c.drawString(420, 740, "Deposit")
    c.drawString(500, 740, "Balance")

    c.drawString(50, 715, "01/11/2026")
    c.drawString(130, 715, "NEFT ACME TECH SALARY")
    c.drawString(340, 715, "—")
    c.drawString(420, 715, "75,000.00")
    c.drawString(500, 715, "95,000.00")

    c.drawString(50, 695, "03/11/2026")
    c.drawString(130, 695, "UPI SWIGGY FOOD ORDER")
    c.drawString(340, 695, "520.00")
    c.drawString(420, 695, "—")
    c.drawString(500, 695, "94,480.00")
    # Wrapped continuation line
    c.drawString(130, 682, "BANGALORE RESTAURANT")

    c.showPage()

    # Page 2 (continuation without repeating header)
    c.drawString(50, 760, "06/11/2026")
    c.drawString(130, 760, "POS AMAZON INDIA")
    c.drawString(340, 760, "2,400.00")
    c.drawString(420, 760, "—")
    c.drawString(500, 760, "92,080.00")
    c.drawString(50, 720, "Closing Balance: 92,080.00")
    c.save()
    return buf.getvalue()


def test_amount_normalisation_decimal_formats():
    assert normalize_amount("450.00")[:2] == (Decimal("450.00"), None)
    assert normalize_amount("1,450.00")[:2] == (Decimal("1450.00"), None)
    assert normalize_amount("45,000.00")[:2] == (Decimal("45000.00"), None)
    assert normalize_amount("1,25,000.00")[:2] == (Decimal("125000.00"), None)
    assert normalize_amount("-450.00")[:2] == (Decimal("450.00"), "signed_negative")
    assert normalize_amount("(450.00)")[:2] == (Decimal("450.00"), "signed_negative")
    assert normalize_amount("INR 450.00")[:2] == (Decimal("450.00"), None)
    assert normalize_amount("Rs. 450.00")[:2] == (Decimal("450.00"), None)
    assert normalize_amount("450.00 DR")[:2] == (Decimal("450.00"), "debit")
    assert normalize_amount("45,000.00 CR")[:2] == (Decimal("45000.00"), "credit")
    assert normalize_amount("—") == (None, None, None)
    val, _, err = normalize_amount("ABC123")
    assert val is None and err is not None


def test_csv_upload_preview_confirm_and_duplicate_block(client):
    reg = register_and_login(client, "stmt@vaultsense.in", "StmtPass123")
    csrf = reg["csrf_token"]

    up = client.post(
        "/api/statements/upload",
        files={"file": ("oct_statement.csv", SAMPLE_CSV.encode("utf-8"), "text/csv")},
        headers={"X-CSRF-Token": csrf},
    )
    assert up.status_code == 201, up.text
    stmt = up.json()["statement"]
    assert stmt["status"] == "pending_preview"
    assert stmt["extracted_count"] == 5
    assert stmt["extraction_report"]["valid_count"] == 5
    assert len(stmt["preview_rows"]) == 5

    conf = client.post(
        f"/api/statements/{stmt['statement_id']}/confirm",
        json={"transactions": stmt["preview_rows"]},
        headers={"X-CSRF-Token": csrf},
    )
    assert conf.status_code == 200, conf.text
    confirmed = conf.json()["statement"]
    assert confirmed["status"] == "confirmed"
    assert confirmed["imported_count"] == 5

    dup_up = client.post(
        "/api/statements/upload",
        files={"file": ("oct_statement_copy.csv", SAMPLE_CSV.encode("utf-8"), "text/csv")},
        headers={"X-CSRF-Token": csrf},
    )
    assert dup_up.status_code == 409

    txs = client.get("/api/transactions").json()["items"]
    assert len(txs) == 5
    target_tx_id = txs[0]["transaction_id"]
    upd = client.patch(
        f"/api/transactions/{target_tx_id}",
        json={"category": "Food & Dining"},
        headers={"X-CSRF-Token": csrf},
    )
    assert upd.status_code == 200
    assert upd.json()["transaction"]["user_confirmed_category"] is True
    assert client.get(f"/api/statements/{stmt['statement_id']}").status_code == 200


def test_multipage_borderless_pdf_and_invalid_file_signature(client):
    reg = register_and_login(client, "pdf@vaultsense.in", "PdfPass123")
    csrf = reg["csrf_token"]

    fake_pdf = client.post(
        "/api/statements/upload",
        files={"file": ("malicious.pdf", b"not actually a pdf file", "application/pdf")},
        headers={"X-CSRF-Token": csrf},
    )
    assert fake_pdf.status_code == 422

    pdf_bytes = _build_borderless_multipage_pdf()
    good_pdf = client.post(
        "/api/statements/upload",
        files={"file": ("nov_borderless.pdf", pdf_bytes, "application/pdf")},
        headers={"X-CSRF-Token": csrf},
    )
    assert good_pdf.status_code == 201, good_pdf.text
    stmt = good_pdf.json()["statement"]
    assert stmt["extracted_count"] == 3
    assert stmt["masked_account_number"] == "XXXX7891"
    assert stmt["opening_balance"] == 20000.0
    assert stmt["closing_balance"] == 92080.0
    assert "BANGALORE RESTAURANT" in stmt["preview_rows"][1]["description"]
    assert stmt["extraction_report"]["running_balance_verified"] is True


def test_missing_direction_needs_review_and_invalid_amount_rejected(client):
    reg = register_and_login(client, "review@vaultsense.in", "ReviewPass123")
    csrf = reg["csrf_token"]

    csv_mixed = """Date,Description,Amount,DR/CR,Balance
2026-11-01,NEFT EMPLOYER PAYOUT,45000.00,CR,57500.00
2026-11-02,MERCHANT ABC TRANSFER,500.00,,57000.00
2026-11-03,CORRUPTED ROW,NOT_A_NUM,DR,56000.00
2026-11-04,POS STORE PAYMENT,300.00 DR,,56700.00
"""
    up = client.post(
        "/api/statements/upload",
        files={"file": ("mixed.csv", csv_mixed.encode("utf-8"), "text/csv")},
        headers={"X-CSRF-Token": csrf},
    )
    assert up.status_code == 201, up.text
    stmt = up.json()["statement"]
    rep = stmt["extraction_report"]
    assert rep["total_rows_detected"] == 4
    assert rep["valid_count"] == 2
    assert rep["needs_review_count"] == 1
    assert rep["rejected_count"] == 1

    review_row = next(r for r in stmt["preview_rows"] if r["review_status"] == "NEEDS_REVIEW")
    assert review_row["transaction_type"] == "unknown"

    # Resolve the review row to debit and import valid + reviewed rows
    importable = [r for r in stmt["preview_rows"] if r["review_status"] != "REJECTED"]
    for r in importable:
        if r["transaction_type"] == "unknown":
            r["transaction_type"] = "debit"

    conf = client.post(
        f"/api/statements/{stmt['statement_id']}/confirm",
        json={"transactions": importable},
        headers={"X-CSRF-Token": csrf},
    )
    assert conf.status_code == 200
    assert conf.json()["statement"]["imported_count"] == 3


def test_vaultsense_nov_2026_sample_pdf_and_csv(client):
    sample_pdf = Path(r"C:\Users\yogeshwaran\Downloads\VaultSense_Synthetic_Bank_Statement_Nov_2026.pdf")
    sample_csv = Path(r"C:\Users\yogeshwaran\Downloads\VaultSense_Parser_Friendly_Transactions_Nov_2026.csv")
    if not sample_pdf.exists() or not sample_csv.exists():
        return

    # 1. Verify exact PDF extraction & dashboard totals
    reg_pdf = register_and_login(client, "novpdf@vaultsense.in", "NovPass123")
    csrf_pdf = reg_pdf["csrf_token"]

    up_pdf = client.post(
        "/api/statements/upload",
        files={"file": (sample_pdf.name, sample_pdf.read_bytes(), "application/pdf")},
        headers={"X-CSRF-Token": csrf_pdf},
    )
    assert up_pdf.status_code == 201, up_pdf.text
    stmt = up_pdf.json()["statement"]
    rep = stmt["extraction_report"]

    assert stmt["extracted_count"] == 30
    assert rep["total_rows_detected"] == 30
    assert rep["valid_count"] == 30
    assert rep["needs_review_count"] == 0
    assert rep["rejected_count"] == 0
    assert rep["total_credit"] == 45085.0
    assert rep["total_debit"] == 31885.0
    assert rep["opening_balance"] == 12500.0
    assert rep["closing_balance"] == 25700.0
    assert rep["running_balance_verified"] is True

    debits = [r for r in stmt["preview_rows"] if r["transaction_type"] == "debit"]
    credits = [r for r in stmt["preview_rows"] if r["transaction_type"] == "credit"]
    assert len(debits) == 28
    assert len(credits) == 2

    conf = client.post(
        f"/api/statements/{stmt['statement_id']}/confirm",
        json={"transactions": stmt["preview_rows"]},
        headers={"X-CSRF-Token": csrf_pdf},
    )
    assert conf.status_code == 200
    assert conf.json()["statement"]["imported_count"] == 30

    ov = client.get("/api/analytics/overview").json()["summary"]
    assert ov["total_income"] == 45085.0
    assert ov["total_expenses"] == 31885.0
    assert ov["net_savings"] == 13200.0
    assert ov["transaction_count"] == 30

    client.post("/api/auth/logout", headers={"X-CSRF-Token": csrf_pdf})

    # 2. Verify parser-friendly CSV matches identically
    reg_csv = register_and_login(client, "novcsv@vaultsense.in", "NovPass123")
    csrf_csv = reg_csv["csrf_token"]
    up_csv = client.post(
        "/api/statements/upload",
        files={"file": (sample_csv.name, sample_csv.read_bytes(), "text/csv")},
        headers={"X-CSRF-Token": csrf_csv},
    )
    assert up_csv.status_code == 201, up_csv.text
    csv_rep = up_csv.json()["statement"]["extraction_report"]
    assert csv_rep["valid_count"] == 30
    assert csv_rep["rejected_count"] == 0
    assert csv_rep["total_credit"] == 45085.0
    assert csv_rep["total_debit"] == 31885.0
    assert csv_rep["opening_balance"] == 12500.0
    assert csv_rep["closing_balance"] == 25700.0
    assert csv_rep["running_balance_verified"] is True
