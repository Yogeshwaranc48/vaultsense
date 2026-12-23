from collections import Counter, defaultdict
from datetime import datetime
from typing import Any, Dict, List

import numpy as np
from sklearn.ensemble import IsolationForest


def detect_transaction_anomalies(transactions: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """
    Runs Isolation Forest + statistical category/merchant baseline checks on a user's
    debit transactions to produce explainable anomaly alerts. Never labels alerts as fraud.
    """
    debits = [t for t in transactions if t.get("transaction_type") == "debit" and not t.get("is_internal_transfer")]
    if len(debits) < 6:
        return []

    amounts_by_cat: Dict[str, List[float]] = defaultdict(list)
    merchant_counts: Counter = Counter()
    day_counts: Counter = Counter()

    for t in debits:
        amt = float(t["amount"])
        cat = t.get("category") or "Other"
        amounts_by_cat[cat].append(amt)
        merchant_counts[(t.get("merchant") or "Unknown").lower()] += 1
        dt = t["transaction_date"]
        if isinstance(dt, str):
            dt = datetime.fromisoformat(dt)
        day_counts[dt.strftime("%Y-%m-%d")] += 1

    all_amounts = np.array([float(t["amount"]) for t in debits], dtype=float)
    global_median = float(np.median(all_amounts))
    global_iqr = float(np.percentile(all_amounts, 75) - np.percentile(all_amounts, 25))
    global_high_threshold = max(global_median * 3.0, global_median + 2.5 * max(global_iqr, 500.0))

    features = []
    for t in debits:
        amt = float(t["amount"])
        cat = t.get("category") or "Other"
        cat_vals = amounts_by_cat[cat]
        cat_med = float(np.median(cat_vals)) if cat_vals else global_median
        dt = t["transaction_date"]
        if isinstance(dt, str):
            dt = datetime.fromisoformat(dt)
        merch = (t.get("merchant") or "Unknown").lower()
        day_key = dt.strftime("%Y-%m-%d")

        features.append(
            [
                np.log1p(amt),
                amt / max(cat_med, 1.0),
                1.0 if dt.weekday() >= 5 else 0.0,
                float(merchant_counts[merch]),
                float(day_counts[day_key]),
            ]
        )

    X = np.array(features, dtype=float)

    iso_flags = np.ones(len(debits), dtype=int)
    iso_scores = np.zeros(len(debits), dtype=float)
    if len(debits) >= 12:
        iso = IsolationForest(contamination=0.08, random_state=42, n_estimators=100)
        iso_flags = iso.fit_predict(X)
        raw_scores = -iso.score_samples(X)  # higher = more anomalous
        iso_scores = raw_scores

    alerts: List[Dict[str, Any]] = []
    for idx, t in enumerate(debits):
        amt = float(t["amount"])
        cat = t.get("category") or "Other"
        cat_vals = amounts_by_cat[cat]
        cat_med = float(np.median(cat_vals)) if cat_vals else global_median
        merch = (t.get("merchant") or "Unknown")
        dt = t["transaction_date"]
        if isinstance(dt, str):
            dt = datetime.fromisoformat(dt)
        day_key = dt.strftime("%Y-%m-%d")

        reasons: List[str] = []
        if len(cat_vals) >= 3 and amt >= max(cat_med * 2.5, cat_med + 1000.0):
            ratio = round(amt / max(cat_med, 1.0), 1)
            reasons.append(
                f"Amount (₹{amt:,.0f}) is {ratio}x your typical {cat} median of ₹{cat_med:,.0f}."
            )
        if amt >= global_high_threshold:
            reasons.append(
                f"Significantly higher than your overall median expense of ₹{global_median:,.0f}."
            )
        if day_counts[day_key] >= 5 and amt >= global_median * 1.5:
            reasons.append(
                f"Occurred on a high-frequency spending day ({day_counts[day_key]} debit transactions on {day_key})."
            )
        if merchant_counts[merch.lower()] == 1 and amt >= max(global_median * 2.2, 2500.0):
            reasons.append(
                f"First-time or infrequent merchant '{merch}' with a high transaction amount."
            )
        if iso_flags[idx] == -1 and not reasons:
            reasons.append(
                f"Isolation Forest flagged an unusual combination of amount, timing, and category pattern for {cat}."
            )

        if not reasons:
            continue

        score = float(iso_scores[idx]) if len(debits) >= 12 else round(min(0.99, amt / max(global_high_threshold, 1.0) * 0.6), 3)
        if len(reasons) >= 2 or amt >= global_high_threshold * 1.35:
            severity = "high"
        elif amt >= global_median * 2.5:
            severity = "medium"
        else:
            severity = "low"

        alerts.append(
            {
                "transaction_id": t["transaction_id"],
                "anomaly_score": round(score, 4),
                "severity": severity,
                "reasons": reasons,
            }
        )

    return alerts
