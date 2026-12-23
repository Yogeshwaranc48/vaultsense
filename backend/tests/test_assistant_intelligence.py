from tests.conftest import register_and_login


def test_assistant_greetings_concepts_and_clarification_without_unrelated_dumps(client):
    reg = register_and_login(client, "chat_empty@vaultsense.in", "ChatPass123", "Karthik")
    csrf = reg["csrf_token"]

    # Greeting when vault has 0 transactions should greet warmly, not say no_data
    r_hi = client.post("/api/assistant/chat", json={"message": "Hi"}, headers={"X-CSRF-Token": csrf})
    assert r_hi.status_code == 200
    assert r_hi.json()["intent"] == "greeting"
    assert "VaultSense" in r_hi.json()["answer"]

    r_vanakkam = client.post("/api/assistant/chat", json={"message": "Vanakkam epdi irukinga?"}, headers={"X-CSRF-Token": csrf})
    assert r_vanakkam.status_code == 200
    assert r_vanakkam.json()["intent"] == "greeting"
    assert "Vanakkam" in r_vanakkam.json()["answer"]

    r_concept = client.post("/api/assistant/chat", json={"message": "What is savings rate?"}, headers={"X-CSRF-Token": csrf})
    assert r_concept.status_code == 200
    assert r_concept.json()["intent"] == "concept_explanation"
    assert "Total Income" in r_concept.json()["answer"]


def test_assistant_finance_tamil_tanglish_context_and_followups(client):
    reg = register_and_login(client, "chat_full@vaultsense.in", "ChatPass123", "Priya")
    csrf = reg["csrf_token"]

    csv_data = """Date,Payee,Amount
2026-09-01,NEFT SALARY ACME,80000.00
2026-09-05,NETFLIX.COM,-199.00
2026-09-08,SWIGGY ORDER,-500.00
2026-10-01,NEFT SALARY ACME,80000.00
2026-10-05,NETFLIX SUBSCRIPTION,-249.00
2026-10-10,SWIGGY DINNER,-600.00
2026-10-15,ZOMATO LUNCH,-400.00
2026-11-01,NEFT SALARY ACME,85000.00
2026-11-05,NETFLIX INDIA,-299.00
2026-11-12,SWIGGY ORDER,-900.00
2026-11-18,CROMA ELECTRONICS,-18000.00
"""
    up = client.post(
        "/api/statements/upload",
        files={"file": ("three_mo.csv", csv_data.encode("utf-8"), "text/csv")},
        headers={"X-CSRF-Token": csrf},
    )
    assert up.status_code == 201, up.text
    stmt = up.json()["statement"]
    rows = stmt["preview_rows"]
    for r in rows:
        if "SALARY" in r["description"]:
            r["category"] = "Income"
        elif "NETFLIX" in r["description"]:
            r["category"] = "Subscriptions"
        elif "CROMA" in r["description"]:
            r["category"] = "Shopping"
        else:
            r["category"] = "Food & Dining"

    conf = client.post(
        f"/api/statements/{stmt['statement_id']}/confirm",
        json={"transactions": rows},
        headers={"X-CSRF-Token": csrf},
    )
    assert conf.status_code == 200

    # Budget in Nov
    b = client.post(
        "/api/budgets",
        json={"category": "Food & Dining", "month": "2026-11", "limit_amount": 800.0},
        headers={"X-CSRF-Token": csrf},
    )
    assert b.status_code == 201

    # 1. Greeting with populated data MUST NOT dump expenses
    hi = client.post("/api/assistant/chat", json={"message": "Hello"}, headers={"X-CSRF-Token": csrf}).json()
    assert hi["intent"] == "greeting"
    assert "₹" not in hi["answer"]

    # 2. Highest category (includes "income" word — must NOT confuse with income_summary)
    high_cat = client.post(
        "/api/assistant/chat",
        json={"message": "Which category consumes most of my income?"},
        headers={"X-CSRF-Token": csrf},
    ).json()
    assert high_cat["intent"] == "highest_category"
    assert "Shopping" in high_cat["answer"]

    # 3. Tanglish spending + relative month ("intha masam selavu evlo")
    ta_spend = client.post(
        "/api/assistant/chat",
        json={"message": "Intha masam selavu evlo?"},
        headers={"X-CSRF-Token": csrf},
    ).json()
    assert ta_spend["intent"] == "spending_summary"
    assert "2026-11" in ta_spend["answer"]
    assert "19,199.00" in ta_spend["answer"]

    # 4. Tamil script salary query
    ta_sal = client.post(
        "/api/assistant/chat",
        json={"message": "என் சம்பளம் எவ்வளவு November?"},
        headers={"X-CSRF-Token": csrf},
    ).json()
    assert ta_sal["intent"] == "income_summary"
    assert "85,000.00" in ta_sal["answer"]

    # 5. Category + Follow-up conversation context
    hist = []
    q1 = "How much did I spend on Food & Dining in October?"
    r1 = client.post("/api/assistant/chat", json={"message": q1, "history": hist}, headers={"X-CSRF-Token": csrf}).json()
    assert r1["intent"] == "category_spend"
    assert "2026-10" in r1["answer"]
    assert "1,000.00" in r1["answer"]
    hist.extend([{"role": "user", "text": q1}, {"role": "assistant", "text": r1["answer"], "intent": r1["intent"]}])

    # Follow-up month swap keeping category "Food & Dining"
    q2 = "What about November?"
    r2 = client.post("/api/assistant/chat", json={"message": q2, "history": hist}, headers={"X-CSRF-Token": csrf}).json()
    assert r2["intent"] == "category_spend"
    assert "2026-11" in r2["answer"]
    assert "900.00" in r2["answer"]
    hist.extend([{"role": "user", "text": q2}, {"role": "assistant", "text": r2["answer"], "intent": r2["intent"]}])

    # Follow-up month comparison inheriting October from context
    q3 = "Compare October vs November"
    r3 = client.post("/api/assistant/chat", json={"message": q3, "history": hist}, headers={"X-CSRF-Token": csrf}).json()
    assert r3["intent"] == "compare_months"
    assert "2026-10" in r3["answer"] and "2026-11" in r3["answer"]

    # 6. Merchant query
    sw = client.post(
        "/api/assistant/chat",
        json={"message": "How much did I spend at Swiggy?"},
        headers={"X-CSRF-Token": csrf},
    ).json()
    assert sw["intent"] == "merchant_spend"
    assert "2,000.00" in sw["answer"]

    # 7. Recurring subscriptions & price hikes
    sub = client.post(
        "/api/assistant/chat",
        json={"message": "Did any subscription price increase?"},
        headers={"X-CSRF-Token": csrf},
    ).json()
    assert sub["intent"] == "subscription_intelligence"
    assert "Netflix" in sub["answer"]

    # 8. Tanglish budget check
    bdg = client.post(
        "/api/assistant/chat",
        json={"message": "Saapadu budget exceed aacha?"},
        headers={"X-CSRF-Token": csrf},
    ).json()
    assert bdg["intent"] == "budget_status"
    assert "Food & Dining" in bdg["answer"]
    assert "exceeded" in bdg["answer"]

    # 9. Savings prediction, Health score & Top N transactions
    pred = client.post("/api/assistant/chat", json={"message": "Adutha masam savings predict pannu"}, headers={"X-CSRF-Token": csrf}).json()
    assert pred["intent"] == "savings_prediction"
    assert "2026-12" in pred["answer"]

    hs = client.post("/api/assistant/chat", json={"message": "What is my financial health score?"}, headers={"X-CSRF-Token": csrf}).json()
    assert hs["intent"] == "health_score"
    assert "/100" in hs["answer"]

    top3 = client.post("/api/assistant/chat", json={"message": "Show my top 3 transactions"}, headers={"X-CSRF-Token": csrf}).json()
    assert top3["intent"] == "top_transactions"
    assert len(top3["supporting_facts"]["top_transactions"]) == 3

    # 10. Unclear / unrelated query triggers clarification_needed instead of random expense dump
    unclear = client.post("/api/assistant/chat", json={"message": "Tell me about the weather today"}, headers={"X-CSRF-Token": csrf}).json()
    assert unclear["intent"] == "clarification_needed"
    assert "clarify" in unclear["answer"].lower()
