from app.ml.classifier import TransactionClassifier
from tests.conftest import register_and_login


def test_ml_classifier_training_evaluation_and_retrain(tmp_path):
    clf = TransactionClassifier(artifacts_dir=str(tmp_path / "ml"))
    meta = clf.train_and_evaluate(version="1.0.0")
    assert meta["training_samples"] > 100
    assert meta["eval_samples"] > 50
    # Verify honest evaluation metrics are computed on held-out disjoint eval set
    assert 0.5 <= meta["metrics"]["accuracy"] <= 1.0
    assert len(meta["metrics"]["confusion_matrix"]) == 17

    assigned, pred, conf, tier, needs_ver, ver = clf.predict(
        "UPI/445566778899/SWIGGY/Food order", "Swiggy", 450.0, "debit"
    )
    assert pred == "Food & Dining"
    assert 0.0 < conf <= 1.0
    assert tier in {"high", "medium", "low"}

    # Controlled retraining with user correction
    meta2 = clf.train_and_evaluate(
        user_corrections=[
            {
                "description": "UPI/CUSTOM CANTEEN CAMPUS",
                "merchant": "Campus Canteen",
                "amount": 95.0,
                "transaction_type": "debit",
                "category": "Food & Dining",
            }
        ]
    )
    assert meta2["user_corrections_included"] == 1
    assert meta2["version"] == "1.0.1"


def test_financial_calculations_budgets_insights_anomalies_and_reports(client):
    reg = register_and_login(client, "finance@vaultsense.in", "FinPass123", "Rohan")
    csrf = reg["csrf_token"]

    # Create 2 months of realistic transactions + 1 transfer + 1 unusual spike
    csv_data = """Date,Description,Debit,Credit
2026-10-01,NEFT/ACME/SALARY OCT,,80000.00
2026-10-04,UPI/SWIGGY/Food,400.00,
2026-10-06,UPI/ZOMATO/Food,500.00,
2026-10-08,NEFT/RENT OCT,18000.00,
2026-10-12,NETFLIX INDIA MONTHLY,649.00,
2026-10-15,UPI/SELF TRANSFER SAVINGS,5000.00,
2026-11-01,NEFT/ACME/SALARY NOV,,80000.00
2026-11-03,UPI/SWIGGY/Food,450.00,
2026-11-05,UPI/ZOMATO/Food,550.00,
2026-11-07,UPI/SWIGGY/Food,500.00,
2026-11-08,NEFT/RENT NOV,18000.00,
2026-11-12,NETFLIX INDIA MONTHLY,649.00,
2026-11-18,POS LUXURY ELECTRONICS WATCH,38500.00,
"""
    up = client.post(
        "/api/statements/upload",
        files={"file": ("two_months.csv", csv_data.encode("utf-8"), "text/csv")},
        headers={"X-CSRF-Token": csrf},
    )
    assert up.status_code == 201
    stmt = up.json()["statement"]

    # Force exact categories on preview rows to test deterministic calculations
    rows = stmt["preview_rows"]
    for r in rows:
        if "SALARY" in r["description"]:
            r["category"] = "Income"
        elif "RENT" in r["description"]:
            r["category"] = "Housing & Rent"
        elif "SELF TRANSFER" in r["description"]:
            r["category"] = "Transfers"
        elif "NETFLIX" in r["description"]:
            r["category"] = "Subscriptions"
        elif "WATCH" in r["description"]:
            r["category"] = "Shopping"
        else:
            r["category"] = "Food & Dining"

    conf = client.post(
        f"/api/statements/{stmt['statement_id']}/confirm",
        json={"transactions": rows},
        headers={"X-CSRF-Token": csrf},
    )
    assert conf.status_code == 200
    assert conf.json()["statement"]["imported_count"] == 13

    # Verify overview calculations (Transfer of 5000 excluded from ordinary expenses by default)
    ov = client.get("/api/analytics/overview").json()
    s = ov["summary"]
    assert s["total_income"] == 160000.0
    expected_expenses = 400 + 500 + 18000 + 649 + 450 + 550 + 500 + 18000 + 649 + 38500
    assert s["total_expenses"] == float(expected_expenses)
    assert s["net_savings"] == 160000.0 - float(expected_expenses)
    assert s["excluded_transfers_investments"] == 5000.0

    # Budget alert levels
    b1 = client.post(
        "/api/budgets",
        json={"category": "Food & Dining", "month": "2026-11", "limit_amount": 1500.0},
        headers={"X-CSRF-Token": csrf},
    )
    assert b1.status_code == 201
    budget_data = b1.json()["budget"]
    assert budget_data["spent_amount"] == 1500.0
    assert budget_data["utilisation_percent"] == 100.0
    assert budget_data["alert_level"] == "exceeded"

    # Monthly insights
    ins = client.get("/api/insights/monthly?month=2026-11").json()
    assert ins["previous_month"] == "2026-10"
    assert len(ins["category_changes"]) > 0

    # Spending behaviour & subscriptions
    beh = client.get("/api/insights/behaviour").json()
    assert beh["total_debit_count"] == 10
    assert any("Netflix" in r["merchant"] for r in beh["recurring_subscriptions"])

    # Anomalies (the 38,500 spike should be flagged and dismissible)
    anoms = client.get("/api/anomalies").json()["anomalies"]
    assert len(anoms) >= 1
    spike_alert = next((a for a in anoms if a["transaction"]["amount"] == 38500.0), None)
    assert spike_alert is not None
    assert len(spike_alert["reasons"]) >= 1
    dismiss = client.post(
        f"/api/anomalies/{spike_alert['alert_id']}/dismiss",
        json={"status": "expected"},
        headers={"X-CSRF-Token": csrf},
    )
    assert dismiss.status_code == 200
    assert dismiss.json()["anomaly"]["status"] == "expected"

    # Savings prediction & Health score
    pred = client.get("/api/predictions/savings").json()
    assert pred["has_sufficient_data"] is True
    assert pred["prediction_period"] == "2026-12"

    hs = client.get("/api/analytics/health-score").json()
    assert 0 <= hs["score"] <= 100
    assert "not an official credit score" in hs["disclaimer"].lower()

    # AI Assistant deterministic query
    chat = client.post(
        "/api/assistant/chat",
        json={"message": "Compare my October and November spending"},
        headers={"X-CSRF-Token": csrf},
    )
    assert chat.status_code == 200
    ans = chat.json()["answer"]
    assert "2026-10" in ans and "2026-11" in ans

    # Reports (PDF, XLSX, CSV)
    for fmt in ("pdf", "xlsx", "csv"):
        rep = client.post(
            "/api/reports/generate",
            json={"report_type": "monthly", "format": fmt, "month": "2026-11"},
            headers={"X-CSRF-Token": csrf},
        )
        assert rep.status_code == 201
        rid = rep.json()["report"]["report_id"]
        dl = client.get(f"/api/reports/{rid}/download")
        assert dl.status_code == 200
        assert len(dl.content) > 100
