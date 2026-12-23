from datetime import date, timedelta

from app.services.payee_normalisation_service import get_service_category, normalize_payee
from app.services.recurring_detection_service import detect_recurring_for_transactions
from app.services.subscription_analytics_service import SubscriptionAnalyticsService
from tests.conftest import register_and_login


def test_weekly_monthly_yearly_recurring_detection_and_forgotten_fields():
    txs = [
        # Weekly service (3 charges ~7d apart)
        {"transaction_id": "w1", "transaction_date": "2026-10-01", "merchant": "Cult", "description": "CULT FIT WEEKLY PASS", "amount": 250, "transaction_type": "debit"},
        {"transaction_id": "w2", "transaction_date": "2026-10-08", "merchant": "Cult", "description": "CULT FIT WEEKLY PASS", "amount": 250, "transaction_type": "debit"},
        {"transaction_id": "w3", "transaction_date": "2026-10-15", "merchant": "Cult", "description": "CULT FIT WEEKLY PASS", "amount": 299, "transaction_type": "debit"},
        # Monthly streaming service with price hike & payee variants
        {"transaction_id": "m1", "transaction_date": "2026-08-05", "merchant": "Netflix", "description": "NETFLIX.COM", "amount": 199, "transaction_type": "debit"},
        {"transaction_id": "m2", "transaction_date": "2026-09-05", "merchant": "Netflix", "description": "NETFLIX INDIA", "amount": 199, "transaction_type": "debit"},
        {"transaction_id": "m3", "transaction_date": "2026-10-05", "merchant": "Netflix", "description": "NETFLIX PAYMENT", "amount": 249, "transaction_type": "debit"},
        # Yearly cloud storage (2 renewals 365d apart)
        {"transaction_id": "y1", "transaction_date": "2025-10-10", "merchant": "Google One", "description": "GOOGLE ONE ANNUAL", "amount": 1300, "transaction_type": "debit"},
        {"transaction_id": "y2", "transaction_date": "2026-10-10", "merchant": "Google One", "description": "GOOGLE ONE CLOUD", "amount": 1300, "transaction_type": "debit"},
        # Duplicate charge on the same day should not create a fake subscription
        {"transaction_id": "d1", "transaction_date": "2026-10-02", "merchant": "BookMyShow", "description": "BOOKMYSHOW TICKET", "amount": 600, "transaction_type": "debit"},
        {"transaction_id": "d2", "transaction_date": "2026-10-02", "merchant": "BookMyShow", "description": "BOOKMYSHOW TICKET", "amount": 600, "transaction_type": "debit"},
    ]

    detected = detect_recurring_for_transactions(txs)
    by_m = {d["merchant"]: d for d in detected}

    assert by_m["Cult.fit"]["classification"] == "confirmed_recurring"
    assert by_m["Cult.fit"]["frequency"] == "weekly"
    assert by_m["Cult.fit"]["first_payment_date"] == "2026-10-01"
    assert by_m["Cult.fit"]["last_payment_date"] == "2026-10-15"
    assert by_m["Cult.fit"]["active_duration_days"] == 14
    assert by_m["Cult.fit"]["next_expected_date"] == "2026-10-22"

    assert by_m["Netflix"]["classification"] == "confirmed_recurring"
    assert by_m["Netflix"]["frequency"] == "monthly"
    assert by_m["Netflix"]["first_payment_date"] == "2026-08-05"
    assert by_m["Netflix"]["active_duration_days"] == 61

    assert by_m["Google One"]["classification"] == "confirmed_recurring"
    assert by_m["Google One"]["frequency"] == "yearly"
    assert by_m["Google One"]["next_expected_date"] == "2027-10-10"
    assert not any(
        d["merchant"].lower().startswith("bookmyshow") and d["classification"] == "confirmed_recurring"
        for d in detected
    )

    assert get_service_category("Netflix") == "Streaming"
    assert get_service_category("Spotify") == "Music"
    assert get_service_category("Google One") == "Cloud Storage"


def test_integrated_three_features_csv_refresh_and_empty_prediction(client):
    session = register_and_login(client, "three_features@example.com")
    headers = {"X-CSRF-Token": session["csrf_token"]}

    # 0. Empty state before any CSV upload -> must report "Not enough data to predict"
    empty_res = client.get("/api/subscriptions")
    assert empty_res.status_code == 200
    empty_data = empty_res.json()
    assert empty_data["summary"]["has_sufficient_prediction_data"] is False
    assert empty_data["summary"]["prediction_message"] == "Not enough data to predict"
    assert empty_data["duplicate_overlaps"] == []
    assert empty_data["future_predictions"] == []

    # 1. Build realistic recent CSV (anchored near today so weekly/monthly 7-day highlights work)
    today = date.today()
    last_weekly = today - timedelta(days=3)      # next weekly due in +4 days (<= 7d)
    w2 = last_weekly - timedelta(days=7)
    w1 = last_weekly - timedelta(days=14)

    # Monthly services anchored ~26 days ago so next monthly due in ~4-5 days (<= 7d)
    def add_months(d: date, delta: int) -> date:
        m = d.month - 1 + delta
        y = d.year + m // 12
        m = m % 12 + 1
        import calendar
        day = min(d.day, calendar.monthrange(y, m)[1])
        return date(y, m, day)

    m3 = today - timedelta(days=26)
    m2 = add_months(m3, -1)
    m1 = add_months(m3, -2)

    p3 = today - timedelta(days=15)
    p2 = add_months(p3, -1)
    p1 = add_months(p3, -2)

    y2 = today - timedelta(days=360)             # next yearly due in ~5 days (<= 7d)
    y1 = date(y2.year - 1, y2.month, min(y2.day, 28))

    rows = [
        "Date,Payee,Amount",
        f"{(today - timedelta(days=25)).isoformat()},ACME SALARY CREDIT,75000",
        # Streaming 1: Netflix (price hike 199 -> 249, due within 7 days)
        f"{m1.isoformat()},NETFLIX.COM,-199",
        f"{m2.isoformat()},NETFLIX SUBSCRIPTION,-199",
        f"{m3.isoformat()},NETFLIX INDIA,-249",
        # Streaming 2: Amazon Prime (creates Streaming Possible Overlap with Netflix)
        f"{p1.isoformat()},AMAZON PRIME VIDEO,-299",
        f"{p2.isoformat()},AMAZON PRIME MEMBERSHIP,-299",
        f"{p3.isoformat()},AMAZON PRIME INDIA,-299",
        # Music overlap: Spotify + Apple Music
        f"{m1.isoformat()},SPOTIFY PREMIUM,-119",
        f"{m2.isoformat()},SPOTIFY INDIA,-119",
        f"{m3.isoformat()},SPOTIFY PAYMENT,-119",
        f"{p1.isoformat()},APPLE MUSIC,-99",
        f"{p2.isoformat()},APPLE MUSIC INDIA,-99",
        f"{p3.isoformat()},APPLE MUSIC SUBSCRIPTION,-99",
        # Weekly subscription (due in 4 days -> within 7d)
        f"{w1.isoformat()},CULT FIT WEEKLY,-300",
        f"{w2.isoformat()},CULT FIT WEEKLY,-300",
        f"{last_weekly.isoformat()},CULT FIT WEEKLY,-300",
        # Yearly Cloud Storage (due in ~5 days -> within 7d)
        f"{y1.isoformat()},GOOGLE ONE CLOUD,-1300",
        f"{y2.isoformat()},GOOGLE ONE CLOUD,-1300",
    ]
    csv_bytes = ("\n".join(rows)).encode("utf-8")

    # 2. Upload & confirm through real CSV statement pipeline
    up = client.post(
        "/api/statements/upload",
        files={"file": ("sprint_three_features.csv", csv_bytes, "text/csv")},
        headers=headers,
    )
    assert up.status_code == 201, up.text
    stmt = up.json()["statement"]

    conf = client.post(
        f"/api/statements/{stmt['statement_id']}/confirm",
        json={"transactions": stmt["preview_rows"]},
        headers=headers,
    )
    assert conf.status_code == 200, conf.text
    assert conf.json().get("imported_count", len(stmt["preview_rows"])) >= 17

    # 3. Verify auto-refreshed GET /api/subscriptions contains all 3 features
    sub_res = client.get("/api/subscriptions")
    assert sub_res.status_code == 200
    data = sub_res.json()
    summary = data["summary"]
    recs = {r["merchant"]: r for r in data["recurring_payments"]}

    # Feature 1: Forgotten Subscription Detector
    assert summary["recurring_count"] == 6
    assert summary["lifetime_spending"] > 0
    assert "Netflix" in recs
    assert recs["Netflix"]["has_price_increase"] is True
    assert recs["Netflix"]["first_payment_date"] == m1.isoformat()
    assert recs["Netflix"]["last_payment_date"] == m3.isoformat()
    assert recs["Netflix"]["active_duration_days"] >= 55
    assert recs["Netflix"]["historical_total"] == 647.0
    assert recs["Netflix"]["review_flag"] == "Review Needed"
    assert recs["Google One"]["frequency"] == "yearly"
    assert recs["Cult.fit"]["frequency"] == "weekly"

    # Potential savings calculation with selected subscriptions
    sav = client.post(
        "/api/subscriptions/savings-estimate",
        json={"recurring_ids": [recs["Netflix"]["recurring_id"], recs["Amazon Prime"]["recurring_id"]]},
        headers=headers,
    )
    assert sav.status_code == 200
    assert sav.json()["potential_monthly_savings"] == 548.0
    assert sav.json()["potential_annual_savings"] == 6576.0

    # Feature 2: Duplicate Subscription Detection
    overlaps = {g["service_category"]: g for g in data["duplicate_overlaps"]}
    assert "Streaming" in overlaps
    assert overlaps["Streaming"]["flag"] == "Possible Overlap"
    assert overlaps["Streaming"]["combined_monthly_cost"] == 548.0
    assert overlaps["Streaming"]["message"] == "You may be paying for similar services. Review whether you need all of them."
    assert {s["merchant"] for s in overlaps["Streaming"]["services"]} == {"Netflix", "Amazon Prime"}

    assert "Music" in overlaps
    assert overlaps["Music"]["flag"] == "Possible Overlap"
    assert overlaps["Music"]["combined_monthly_cost"] == 218.0
    assert {s["merchant"] for s in overlaps["Music"]["services"]} == {"Spotify", "Apple Music"}

    # Feature 3: Future Expense Prediction
    assert summary["has_sufficient_prediction_data"] is True
    preds = data["future_predictions"]
    assert len(preds) == 6
    # Must be sorted by nearest date / days_until_due ascending
    days_list = [p["days_until_due"] for p in preds]
    assert days_list == sorted(days_list)
    assert summary["due_within_7_days_count"] >= 3
    assert any(p["due_within_7_days"] and p["payee"] == "Cult.fit" and p["frequency"] == "weekly" for p in preds)
    assert any(p["due_within_7_days"] and p["payee"] == "Netflix" and p["estimated_amount"] == 249.0 for p in preds)
    assert any(p["due_within_7_days"] and p["payee"] == "Google One" and p["frequency"] == "yearly" for p in preds)
    assert summary["predicted_next_30_days_total"] >= 1998.0
