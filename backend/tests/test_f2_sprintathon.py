from datetime import date

from app.services.demo_data_service import generate_demo_csv_text
from app.services.payee_normalisation_service import normalize_payee
from app.services.price_change_detection_service import analyze_price_changes
from app.services.recurring_detection_service import detect_recurring_for_transactions, is_approx_monthly_interval
from app.services.statement_parser import extract_tabular_statement
from tests.conftest import register_and_login


def test_payee_normalisation_and_unrelated_separation():
    variants = [
        "NETFLIX.COM",
        "NETFLIX SUBSCRIPTION",
        "NETFLIX PAYMENT",
        "NETFLIX INDIA",
        "UPI/4123456789/NETFLIX/netflix@icici/Monthly",
    ]
    for v in variants:
        assert normalize_payee(v)["canonical_merchant"] == "Netflix"

    assert normalize_payee("AMAZON INDIA SHOPPING")["canonical_merchant"] == "Amazon"
    assert normalize_payee("AMAZON PRIME VIDEO")["canonical_merchant"] == "Amazon Prime"
    assert normalize_payee("SWIGGY ORDER")["canonical_merchant"] == "Swiggy"
    assert normalize_payee("ZOMATO ONLINE")["canonical_merchant"] == "Zomato"


def test_calendar_aware_recurring_detection_and_same_month_rejection():
    # Leap year month-end & short month transitions
    assert is_approx_monthly_interval(date(2024, 1, 31), date(2024, 2, 29), anchor_day=31) is True
    assert is_approx_monthly_interval(date(2024, 2, 29), date(2024, 3, 31), anchor_day=31) is True
    assert is_approx_monthly_interval(date(2026, 1, 31), date(2026, 2, 28), anchor_day=31) is True
    assert is_approx_monthly_interval(date(2026, 2, 28), date(2026, 3, 31), anchor_day=31) is True
    # Same-month burst must be rejected
    assert is_approx_monthly_interval(date(2026, 1, 5), date(2026, 1, 8)) is False

    txs = [
        # Exactly 3 monthly charges across month-end + leap feb (2024)
        {"transaction_id": "t1", "transaction_date": "2024-01-31", "merchant": "Prime", "description": "AMAZON PRIME VIDEO", "amount": 299, "transaction_type": "debit"},
        {"transaction_id": "t2", "transaction_date": "2024-02-29", "merchant": "Prime", "description": "AMAZON PRIME", "amount": 299, "transaction_type": "debit"},
        {"transaction_id": "t3", "transaction_date": "2024-03-31", "merchant": "Prime", "description": "AMAZON PRIME INDIA", "amount": 299, "transaction_type": "debit"},
        # 3 charges in the same month -> MUST NOT be monthly subscription
        {"transaction_id": "s1", "transaction_date": "2026-01-05", "merchant": "Swiggy", "description": "SWIGGY ORDER 1", "amount": 320, "transaction_type": "debit"},
        {"transaction_id": "s2", "transaction_date": "2026-01-08", "merchant": "Swiggy", "description": "SWIGGY ORDER 2", "amount": 410, "transaction_type": "debit"},
        {"transaction_id": "s3", "transaction_date": "2026-01-15", "merchant": "Swiggy", "description": "SWIGGY ORDER 3", "amount": 290, "transaction_type": "debit"},
        # One-time purchase
        {"transaction_id": "o1", "transaction_date": "2026-02-10", "merchant": "Croma", "description": "CROMA LAPTOP", "amount": 45000, "transaction_type": "debit"},
        # Refund for Prime on another date must not count as recurring debit
        {"transaction_id": "r1", "transaction_date": "2024-04-02", "merchant": "Prime", "description": "REFUND AMAZON PRIME", "amount": 299, "transaction_type": "credit", "is_refund_or_reversal": True},
    ]

    detected = detect_recurring_for_transactions(txs)
    by_m = {d["merchant"]: d for d in detected}

    assert by_m["Amazon Prime"]["classification"] == "confirmed_recurring"
    assert by_m["Amazon Prime"]["occurrence_count"] == 3
    assert by_m["Swiggy"]["classification"] == "irregular_repeated"
    assert by_m["Croma"]["classification"] == "non_recurring"


def test_price_increase_multiple_decreases_anomalies_and_zero_safety():
    from decimal import Decimal

    multi_hike_items = [
        {"transaction_id": "1", "date": date(2026, 1, 5), "month": "2026-01", "amount_dec": Decimal("199.00"), "description": "NETFLIX.COM"},
        {"transaction_id": "2", "date": date(2026, 2, 5), "month": "2026-02", "amount_dec": Decimal("199.00"), "description": "NETFLIX SUBSCRIPTION"},
        {"transaction_id": "3", "date": date(2026, 3, 5), "month": "2026-03", "amount_dec": Decimal("249.00"), "description": "NETFLIX PAYMENT"},
        {"transaction_id": "4", "date": date(2026, 4, 5), "month": "2026-04", "amount_dec": Decimal("299.00"), "description": "NETFLIX INDIA"},
    ]
    res = analyze_price_changes("Netflix", multi_hike_items)
    assert res["has_price_increase"] is True
    assert res["increase_count"] == 2
    assert res["first_price"] == 199.0
    assert res["previous_price"] == 249.0
    assert res["current_price"] == 299.0
    assert res["price_change_events"][0]["percent_change"] == 25.13
    assert res["price_change_events"][1]["percent_change"] == 20.08

    # Temporary spike reverting immediately should flag pricing_anomaly, not price_increase
    spike_items = [
        {"transaction_id": "1", "date": date(2026, 1, 5), "month": "2026-01", "amount_dec": Decimal("199.00"), "description": "X"},
        {"transaction_id": "2", "date": date(2026, 2, 5), "month": "2026-02", "amount_dec": Decimal("599.00"), "description": "X"},
        {"transaction_id": "3", "date": date(2026, 3, 5), "month": "2026-03", "amount_dec": Decimal("199.00"), "description": "X"},
    ]
    spike_res = analyze_price_changes("TestService", spike_items)
    assert spike_res["has_price_increase"] is False
    assert spike_res["price_trend"] == "pricing_anomaly"
    assert spike_res["requires_price_review"] is True

    # Zero safety & price decrease
    dec_items = [
        {"transaction_id": "1", "date": date(2026, 1, 1), "month": "2026-01", "amount_dec": Decimal("0.00"), "description": "A"},
        {"transaction_id": "2", "date": date(2026, 2, 1), "month": "2026-02", "amount_dec": Decimal("500.00"), "description": "A"},
        {"transaction_id": "3", "date": date(2026, 3, 1), "month": "2026-03", "amount_dec": Decimal("350.00"), "description": "A"},
    ]
    dec_res = analyze_price_changes("DecService", dec_items)
    assert dec_res["price_trend"] == "price_decrease"
    assert dec_res["has_price_increase"] is False


def test_csv_date_payee_amount_column_mapping_and_invalid_rows(client):
    csv_mixed = """Date,Payee,Amount
2026-01-05,NETFLIX.COM,-199.00
05/02/2026,NETFLIX SUBSCRIPTION,-199.00
05-Mar-2026,NETFLIX INDIA,-249.00
BAD-DATE,CORRUPT ROW,-100.00
2026-03-10,BAD AMOUNT ROW,NOT_NUMERIC
2026-03-15,REFUND NETFLIX,199.00
"""
    rows, _, _, _ = extract_tabular_statement(csv_mixed.encode("utf-8"), "csv")
    valid = [r for r in rows if r["review_status"] == "VALIDATED"]
    rejected = [r for r in rows if r["review_status"] == "REJECTED"]
    assert len(valid) == 4
    assert len(rejected) == 2
    assert all(r["merchant"] == "Netflix" for r in valid[:3])
    assert valid[3]["is_refund_or_reversal"] is True
    assert valid[3]["transaction_type"] == "credit"

    # Test custom non-standard headers with explicit column mapping
    reg = register_and_login(client, "f2csv@vaultsense.in", "F2Pass123")
    csrf = reg["csrf_token"]
    custom_csv = """Posted On,Vendor Name,Charge INR
2026-08-05,SPOTIFY.COM,-119.00
2026-09-05,SPOTIFY INDIA,-119.00
2026-10-05,SPOTIFY AUTOPAY,-149.00
"""
    insp = client.post(
        "/api/statements/inspect-columns",
        files={"file": ("custom.csv", custom_csv.encode("utf-8"), "text/csv")},
        headers={"X-CSRF-Token": csrf},
    )
    assert insp.status_code == 200
    assert insp.json()["headers"] == ["Posted On", "Vendor Name", "Charge INR"]

    up = client.post(
        "/api/statements/upload",
        files={"file": ("custom.csv", custom_csv.encode("utf-8"), "text/csv")},
        data={"column_mapping": '{"date": 0, "description": 1, "amount": 2}'},
        headers={"X-CSRF-Token": csrf},
    )
    assert up.status_code == 201, up.text
    stmt = up.json()["statement"]
    assert stmt["extracted_count"] == 3

    conf = client.post(
        f"/api/statements/{stmt['statement_id']}/confirm",
        json={"transactions": stmt["preview_rows"]},
        headers={"X-CSRF-Token": csrf},
    )
    assert conf.status_code == 200

    intel = client.get("/api/subscriptions").json()
    assert intel["summary"]["recurring_count"] == 1
    spot = intel["recurring_payments"][0]
    assert spot["merchant"] == "Spotify"
    assert spot["monthly_cost"] == 149.0
    assert spot["annual_cost"] == 1788.0
    assert spot["has_price_increase"] is True


def test_f2_demo_mode_isolation_savings_and_reset(client):
    reg = register_and_login(client, "f2demo@vaultsense.in", "F2Demo123")
    csrf = reg["csrf_token"]

    # Confirm 200 synthetic transactions in demo CSV
    demo_lines = generate_demo_csv_text().splitlines()
    assert len(demo_lines) - 1 == 200

    # Seed one real transaction to ensure demo mode NEVER overwrites or leaks into real user vault
    real_tx = client.post(
        "/api/transactions",
        json={
            "transaction_date": "2026-11-01",
            "description": "REAL RENT PAYMENT",
            "merchant": "Real Landlord",
            "amount": 25000.0,
            "transaction_type": "debit",
            "category": "Housing & Rent",
        },
        headers={"X-CSRF-Token": csrf},
    )
    assert real_tx.status_code == 201

    prev = client.post("/api/subscriptions/demo/preview", headers={"X-CSRF-Token": csrf})
    assert prev.status_code == 200
    assert prev.json()["total_rows"] == 200

    run = client.post("/api/subscriptions/demo/run", headers={"X-CSRF-Token": csrf})
    assert run.status_code == 200, run.text
    intel = run.json()["intelligence"]
    assert intel["demo_mode"] is True
    assert intel["summary"]["recurring_count"] >= 7
    assert intel["summary"]["price_increase_events_count"] >= 4

    by_m = {r["merchant"]: r for r in intel["recurring_payments"]}
    assert by_m["Netflix"]["increase_count"] == 2
    assert by_m["Netflix"]["monthly_cost"] == 299.0
    assert by_m["Netflix"]["annual_cost"] == 3588.0
    assert by_m["YouTube Premium"]["is_potentially_forgotten"] is True

    # Irregular same-month Swiggy cluster must NOT appear in confirmed recurring_payments
    assert "Swiggy" not in by_m
    irr_names = {r["merchant"] for r in intel["irregular_repeated_spending"]}
    assert "Swiggy" in irr_names

    # Interactive savings estimate on 3 subscriptions (299 + 149 + 199 = 647/mo -> 7764/yr)
    ids = [by_m["Netflix"]["recurring_id"], by_m["Spotify"]["recurring_id"], by_m["YouTube Premium"]["recurring_id"]]
    sav = client.post(
        "/api/subscriptions/savings-estimate?demo=true",
        json={"recurring_ids": ids},
        headers={"X-CSRF-Token": csrf},
    )
    assert sav.status_code == 200
    assert sav.json()["potential_monthly_savings"] == 597.0  # 299 + 149 + 149
    assert sav.json()["potential_annual_savings"] == 7164.0

    # Review & notes
    rev = client.post(
        f"/api/subscriptions/{by_m['YouTube Premium']['recurring_id']}/review?demo=true",
        json={"user_status": "potentially_unnecessary", "notes": "Cancel after family trip"},
        headers={"X-CSRF-Token": csrf},
    )
    assert rev.status_code == 200

    # Verify real vault overview is untouched (still only the 1 real transaction of 25,000)
    ov = client.get("/api/analytics/overview").json()["summary"]
    assert ov["transaction_count"] == 1
    assert ov["total_expenses"] == 25000.0

    # Reset demo mode & verify real tx stays untouched
    rst = client.post("/api/subscriptions/demo/reset", headers={"X-CSRF-Token": csrf})
    assert rst.status_code == 200
    assert rst.json()["reset"] is True
    assert client.get("/api/subscriptions?demo=true").json()["summary"]["transaction_count"] == 0
    assert client.get("/api/analytics/overview").json()["summary"]["transaction_count"] == 1
