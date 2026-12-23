import secrets
from collections import Counter, defaultdict
from datetime import datetime
from decimal import Decimal
from typing import Any, Dict, List, Optional

import numpy as np
from pymongo.database import Database
from sklearn.cluster import KMeans
from sklearn.metrics import silhouette_score
from sklearn.preprocessing import StandardScaler

from app.core.database import to_decimal, to_decimal128, utc_now
from app.core.exceptions import NotFoundError
from app.services.analytics_service import AnalyticsService, _round2
from app.services.budget_service import BudgetService


class InsightService:
    def __init__(self, db: Database) -> None:
        self.db = db

    def get_monthly_insights(self, user_id: str, month: Optional[str] = None) -> Dict[str, Any]:
        analytics = AnalyticsService(self.db)
        overview = analytics.get_overview(user_id)
        trends = overview["monthly_trends"]

        if not trends:
            return {
                "month": month or utc_now().strftime("%Y-%m"),
                "previous_month": None,
                "summary": {},
                "positive_insights": [],
                "negative_insights": [],
                "warnings": [],
                "savings_opportunities": [],
                "smart_alerts": [],
                "category_changes": [],
                "largest_transactions": [],
            }

        months = [t["month"] for t in trends]
        target_month = month if month in months else months[-1]
        idx = months.index(target_month)
        prev_month = months[idx - 1] if idx > 0 else None

        curr_ov = analytics.get_overview(user_id, month=target_month)
        curr_sum = curr_ov["summary"]
        curr_cats = {c["category"]: c["amount"] for c in curr_ov["category_breakdown"]}

        prev_sum: Optional[Dict[str, Any]] = None
        prev_cats: Dict[str, float] = {}
        if prev_month:
            prev_ov = analytics.get_overview(user_id, month=prev_month)
            prev_sum = prev_ov["summary"]
            prev_cats = {c["category"]: c["amount"] for c in prev_ov["category_breakdown"]}

        positive_insights: List[Dict[str, Any]] = []
        negative_insights: List[Dict[str, Any]] = []
        warnings: List[Dict[str, Any]] = []
        savings_opportunities: List[Dict[str, Any]] = []
        smart_alerts: List[Dict[str, Any]] = []
        category_changes: List[Dict[str, Any]] = []

        # Category MoM deltas
        all_cats = sorted(set(curr_cats.keys()) | set(prev_cats.keys()))
        for cat in all_cats:
            c_val = curr_cats.get(cat, 0.0)
            p_val = prev_cats.get(cat, 0.0)
            delta = round(c_val - p_val, 2)
            pct = round(((c_val - p_val) / p_val) * 100.0, 1) if p_val > 0 else (100.0 if c_val > 0 else 0.0)
            category_changes.append(
                {
                    "category": cat,
                    "current_amount": c_val,
                    "previous_amount": p_val,
                    "delta": delta,
                    "percent_change": pct,
                }
            )
            if prev_month and p_val > 0:
                if pct >= 15.0 and delta >= 300.0:
                    negative_insights.append(
                        {
                            "title": f"{cat} spending rose",
                            "message": f"You spent {pct:.1f}% more on {cat} (₹{c_val:,.0f}) in {target_month} compared with {prev_month} (₹{p_val:,.0f}).",
                            "metric": f"+{pct:.1f}%",
                        }
                    )
                    if pct >= 25.0 and delta >= 1000.0:
                        smart_alerts.append(
                            {
                                "type": "spending_spike",
                                "severity": "warning",
                                "message": f"Unusual increase in {cat}: up ₹{delta:,.0f} ({pct:.1f}%) over {prev_month}.",
                            }
                        )
                elif pct <= -10.0 and abs(delta) >= 250.0:
                    positive_insights.append(
                        {
                            "title": f"{cat} spending reduced",
                            "message": f"Your {cat} spending decreased by {abs(pct):.1f}% (₹{abs(delta):,.0f} less) compared with {prev_month}.",
                            "metric": f"{pct:.1f}%",
                        }
                    )

        # Top category share
        if curr_ov["category_breakdown"]:
            top_c = curr_ov["category_breakdown"][0]
            warnings.append(
                {
                    "title": f"Top Expense Driver: {top_c['category']}",
                    "message": f"{top_c['category']} represents {top_c['percentage']:.1f}% (₹{top_c['amount']:,.0f}) of your {target_month} expenses.",
                    "metric": f"{top_c['percentage']:.1f}%",
                }
            )

        # Savings rate & MoM expense comparison
        if curr_sum["net_savings"] > 0:
            positive_insights.append(
                {
                    "title": "Positive Monthly Savings",
                    "message": f"You saved ₹{curr_sum['net_savings']:,.0f} in {target_month} ({curr_sum['savings_rate']:.1f}% of income).",
                    "metric": f"{curr_sum['savings_rate']:.1f}%",
                }
            )
        elif curr_sum["total_expenses"] > 0:
            warnings.append(
                {
                    "title": "Expenses Exceeded Income",
                    "message": f"In {target_month}, expenses (₹{curr_sum['total_expenses']:,.0f}) exceeded recorded income (₹{curr_sum['total_income']:,.0f}).",
                    "metric": f"-₹{abs(curr_sum['net_savings']):,.0f}",
                }
            )
            smart_alerts.append(
                {
                    "type": "low_savings",
                    "severity": "high",
                    "message": f"Net savings in {target_month} is negative (-₹{abs(curr_sum['net_savings']):,.0f}).",
                }
            )

        if prev_sum:
            if curr_sum["savings_rate"] > prev_sum["savings_rate"] + 1.0:
                positive_insights.append(
                    {
                        "title": "Savings Rate Improved",
                        "message": f"Your savings rate improved from {prev_sum['savings_rate']:.1f}% in {prev_month} to {curr_sum['savings_rate']:.1f}% in {target_month}.",
                        "metric": f"+{curr_sum['savings_rate'] - prev_sum['savings_rate']:.1f} pts",
                    }
                )
            if len(trends) >= 2:
                hist_avg_exp = sum(t["expenses"] for t in trends[:-1]) / max(1, len(trends) - 1)
                if curr_sum["total_expenses"] > hist_avg_exp * 1.12 and hist_avg_exp > 0:
                    smart_alerts.append(
                        {
                            "type": "above_historical_average",
                            "severity": "warning",
                            "message": f"Spending in {target_month} (₹{curr_sum['total_expenses']:,.0f}) is above your historical monthly average (₹{hist_avg_exp:,.0f}).",
                        }
                    )

        # Budget alerts
        budgets = BudgetService(self.db).list_budgets(user_id, month=target_month)
        for b in budgets:
            if b["alert_level"] == "exceeded":
                smart_alerts.append(
                    {
                        "type": "budget_exceeded",
                        "severity": "high",
                        "message": f"{b['category']} budget exceeded ({b['utilisation_percent']:.1f}% used: ₹{b['spent_amount']:,.0f} / ₹{b['limit_amount']:,.0f}).",
                    }
                )
            elif b["alert_level"] in {"near_limit", "warning"}:
                warnings.append(
                    {
                        "title": f"{b['category']} Budget Alert",
                        "message": f"You have used {b['utilisation_percent']:.1f}% of your {b['category']} budget for {target_month}.",
                        "metric": f"{b['utilisation_percent']:.1f}%",
                    }
                )

        # Savings opportunities (explicitly labelled as estimated opportunities)
        discretionary = {"Food & Dining", "Shopping", "Entertainment", "Subscriptions", "Travel"}
        for item in curr_ov["category_breakdown"]:
            if item["category"] in discretionary and item["amount"] >= 1000:
                est_cut = round(item["amount"] * 0.15, -1)
                if est_cut >= 100:
                    savings_opportunities.append(
                        {
                            "category": item["category"],
                            "current_spend": item["amount"],
                            "estimated_potential_saving": est_cut,
                            "message": f"Estimated opportunity (not guaranteed): Reducing discretionary {item['category']} spend (₹{item['amount']:,.0f}) by ~15% could free up ~₹{est_cut:,.0f} per month.",
                        }
                    )

        # Largest transactions in target month
        month_txs = analytics._fetch_transactions(user_id, month=target_month)
        debits = [t for t in month_txs if t["transaction_type"] == "debit"]
        debits.sort(key=lambda t: float(to_decimal(t["amount"])), reverse=True)
        largest_transactions = [
            {
                "transaction_id": t["transaction_id"],
                "transaction_date": t["transaction_date"].strftime("%Y-%m-%d"),
                "merchant": t.get("merchant", ""),
                "description": t["description"],
                "category": t["category"],
                "amount": _round2(to_decimal(t["amount"])),
            }
            for t in debits[:5]
        ]

        insight_doc = {
            "insight_id": secrets.token_hex(12),
            "user_id": user_id,
            "month": target_month,
            "summary": curr_sum,
            "insights": positive_insights + negative_insights + warnings,
            "generated_at": utc_now(),
        }
        self.db.monthly_insights.update_one(
            {"user_id": user_id, "month": target_month},
            {"$set": insight_doc},
            upsert=True,
        )

        return {
            "month": target_month,
            "previous_month": prev_month,
            "summary": curr_sum,
            "positive_insights": positive_insights,
            "negative_insights": negative_insights,
            "warnings": warnings,
            "savings_opportunities": savings_opportunities[:4],
            "smart_alerts": smart_alerts,
            "category_changes": sorted(category_changes, key=lambda c: abs(c["delta"]), reverse=True),
            "largest_transactions": largest_transactions,
        }

    def detect_recurring_payments(self, user_id: str) -> List[Dict[str, Any]]:
        txs = list(self.db.transactions.find({"user_id": user_id, "transaction_type": "debit"}).sort("transaction_date", 1))
        by_merchant: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
        for t in txs:
            if t.get("is_internal_transfer"):
                continue
            m = (t.get("merchant") or "Unknown").strip()
            if m and m != "Unknown":
                by_merchant[m].append(t)

        now = utc_now()
        for merchant, items in by_merchant.items():
            if len(items) < 2:
                continue
            amounts = [float(to_decimal(i["amount"])) for i in items]
            dates = [i["transaction_date"] for i in items]
            gaps = [(dates[k] - dates[k - 1]).days for k in range(1, len(dates)) if (dates[k] - dates[k - 1]).days > 0]
            if not gaps:
                continue

            avg_amt = sum(amounts) / len(amounts)
            amt_spread = (max(amounts) - min(amounts)) / max(avg_amt, 1.0)
            avg_gap = sum(gaps) / len(gaps)

            # Determine cadence only when amounts are reasonably consistent or category is Subscriptions
            is_sub_cat = any(i.get("category") == "Subscriptions" for i in items)
            if amt_spread > 0.35 and not is_sub_cat:
                continue

            if 5 <= avg_gap <= 9:
                freq = "weekly"
            elif 24 <= avg_gap <= 37:
                freq = "monthly"
            elif 80 <= avg_gap <= 105:
                freq = "quarterly"
            else:
                freq = "irregular"

            if freq == "irregular" and not is_sub_cat:
                continue

            existing = self.db.recurring_payments.find_one({"user_id": user_id, "merchant": merchant})
            confirmed = existing.get("confirmed_by_user", False) if existing else (is_sub_cat and amt_spread < 0.15)
            dismissed = existing.get("dismissed", False) if existing else False

            self.db.recurring_payments.update_one(
                {"user_id": user_id, "merchant": merchant},
                {
                    "$set": {
                        "estimated_amount": to_decimal128(avg_amt),
                        "frequency": freq,
                        "occurrence_count": len(items),
                        "last_detected_date": dates[-1],
                        "confirmed_by_user": confirmed,
                        "dismissed": dismissed,
                        "updated_at": now,
                    },
                    "$setOnInsert": {
                        "recurring_id": secrets.token_hex(12),
                        "user_id": user_id,
                        "merchant": merchant,
                    },
                },
                upsert=True,
            )

        return self.list_recurring_payments(user_id)

    def list_recurring_payments(self, user_id: str) -> List[Dict[str, Any]]:
        docs = list(self.db.recurring_payments.find({"user_id": user_id, "dismissed": {"$ne": True}}))
        out = []
        for d in docs:
            amt = float(to_decimal(d["estimated_amount"]))
            out.append(
                {
                    "recurring_id": d["recurring_id"],
                    "merchant": d["merchant"],
                    "estimated_amount": round(amt, 2),
                    "frequency": d["frequency"],
                    "occurrence_count": d["occurrence_count"],
                    "last_detected_date": d["last_detected_date"].strftime("%Y-%m-%d"),
                    "confirmed_by_user": d.get("confirmed_by_user", False),
                    "requires_confirmation": not d.get("confirmed_by_user", False),
                }
            )
        out.sort(key=lambda x: x["estimated_amount"], reverse=True)
        return out

    def confirm_recurring_payment(
        self, user_id: str, recurring_id: str, confirmed_by_user: bool, dismissed: bool
    ) -> Dict[str, Any]:
        res = self.db.recurring_payments.update_one(
            {"recurring_id": recurring_id, "user_id": user_id},
            {
                "$set": {
                    "confirmed_by_user": confirmed_by_user,
                    "dismissed": dismissed,
                    "updated_at": utc_now(),
                }
            },
        )
        if res.matched_count == 0:
            raise NotFoundError("Recurring payment record not found.")
        return {"recurring_id": recurring_id, "confirmed_by_user": confirmed_by_user, "dismissed": dismissed}

    def get_spending_behaviour(self, user_id: str) -> Dict[str, Any]:
        analytics = AnalyticsService(self.db)
        prefs = analytics._get_user_prefs(user_id)
        txs = analytics._fetch_transactions(user_id)
        debits = [t for t in txs if t["transaction_type"] == "debit" and not analytics._is_excluded_expense(t, prefs)]

        if not debits:
            return {
                "total_debit_count": 0,
                "weekend_vs_weekday": {"weekend": 0.0, "weekday": 0.0, "weekend_count": 0, "weekday_count": 0},
                "frequent_categories": [],
                "repeated_merchants": [],
                "spending_concentration": {"top3_share_percent": 0.0, "top_categories": []},
                "monthly_expense_growth": [],
                "clusters": [],
                "clustering_note": "Upload transactions to analyse spending behaviour.",
                "recurring_subscriptions": [],
                "estimated_monthly_subscription_total": 0.0,
            }

        weekend_total = Decimal("0.00")
        weekday_total = Decimal("0.00")
        weekend_count = 0
        weekday_count = 0
        cat_counts: Counter = Counter()
        cat_totals: Dict[str, Decimal] = defaultdict(lambda: Decimal("0.00"))
        merch_counts: Counter = Counter()
        merch_totals: Dict[str, Decimal] = defaultdict(lambda: Decimal("0.00"))

        for t in debits:
            amt = to_decimal(t["amount"])
            dt: datetime = t["transaction_date"]
            cat = t.get("category") or "Other"
            merch = t.get("merchant") or "Unknown"
            if dt.weekday() >= 5:
                weekend_total += amt
                weekend_count += 1
            else:
                weekday_total += amt
                weekday_count += 1
            cat_counts[cat] += 1
            cat_totals[cat] += amt
            merch_counts[merch] += 1
            merch_totals[merch] += amt

        total_exp = sum(cat_totals.values(), Decimal("0.00"))
        frequent_categories = [
            {
                "category": c,
                "count": cnt,
                "total_amount": _round2(cat_totals[c]),
                "avg_ticket": _round2(cat_totals[c] / cnt),
            }
            for c, cnt in cat_counts.most_common(6)
        ]

        repeated_merchants = [
            {
                "merchant": m,
                "count": cnt,
                "total_amount": _round2(merch_totals[m]),
            }
            for m, cnt in merch_counts.most_common(10)
            if cnt >= 2
        ]

        sorted_cats = sorted(cat_totals.items(), key=lambda kv: kv[1], reverse=True)
        top3_amt = sum((v for _, v in sorted_cats[:3]), Decimal("0.00"))
        top3_share = _round2((top3_amt / total_exp) * Decimal("100")) if total_exp > 0 else 0.0

        trends = analytics.get_overview(user_id)["monthly_trends"]
        growth = []
        for i, m in enumerate(trends):
            prev_e = trends[i - 1]["expenses"] if i > 0 else None
            g_pct = round(((m["expenses"] - prev_e) / prev_e) * 100.0, 1) if prev_e and prev_e > 0 else None
            growth.append({"month": m["month"], "expenses": m["expenses"], "growth_percent": g_pct})

        # Meaningful K-Means clustering only when data supports it (>= 15 debits and silhouette > 0.20)
        clusters: List[Dict[str, Any]] = []
        clustering_note = ""
        if len(debits) >= 15:
            X_raw = np.array(
                [
                    [
                        np.log1p(float(to_decimal(t["amount"]))),
                        float(t["transaction_date"].weekday()),
                        1.0 if t["transaction_date"].weekday() >= 5 else 0.0,
                    ]
                    for t in debits
                ],
                dtype=float,
            )
            X_scaled = StandardScaler().fit_transform(X_raw)
            best_k = 3
            best_score = -1.0
            best_labels = None
            for k in (2, 3, 4):
                if len(debits) <= k + 2:
                    continue
                km = KMeans(n_clusters=k, random_state=42, n_init=10)
                labels = km.fit_predict(X_scaled)
                if len(set(labels)) < 2:
                    continue
                score = float(silhouette_score(X_scaled, labels))
                if score > best_score:
                    best_score = score
                    best_k = k
                    best_labels = labels

            if best_labels is not None and best_score >= 0.20:
                clustering_note = f"K-Means identified {best_k} distinct spending patterns (silhouette score: {best_score:.2f})."
                cluster_groups: Dict[int, List[Dict[str, Any]]] = defaultdict(list)
                for tx, lbl in zip(debits, best_labels):
                    cluster_groups[int(lbl)].append(tx)
                for cid, items in sorted(cluster_groups.items()):
                    amts = [float(to_decimal(i["amount"])) for i in items]
                    avg_a = sum(amts) / len(amts)
                    wknd_ratio = sum(1 for i in items if i["transaction_date"].weekday() >= 5) / len(items)
                    top_c = Counter(i.get("category") or "Other" for i in items).most_common(1)[0][0]
                    if avg_a < 500:
                        label = "Everyday Micro-Spends"
                    elif wknd_ratio >= 0.55:
                        label = "Weekend Lifestyle Spends"
                    elif avg_a >= 5000:
                        label = "High-Ticket Commitments"
                    else:
                        label = "Routine Mid-Size Purchases"
                    clusters.append(
                        {
                            "cluster_id": cid + 1,
                            "label": label,
                            "transaction_count": len(items),
                            "average_amount": round(avg_a, 2),
                            "total_amount": round(sum(amts), 2),
                            "dominant_category": top_c,
                            "weekend_share_percent": round(wknd_ratio * 100.0, 1),
                        }
                    )

        if not clusters:
            clustering_note = (
                "Using deterministic spend-tier segmentation because transaction volume/variance does not yet form strong K-Means clusters."
            )
            tiers = {"Small (<= ₹500)": [], "Medium (₹501–₹3,000)": [], "Large (> ₹3,000)": []}
            for t in debits:
                a = float(to_decimal(t["amount"]))
                if a <= 500:
                    tiers["Small (<= ₹500)"].append(a)
                elif a <= 3000:
                    tiers["Medium (₹501–₹3,000)"].append(a)
                else:
                    tiers["Large (> ₹3,000)"].append(a)
            for idx_t, (lbl, vals) in enumerate(tiers.items(), start=1):
                if vals:
                    clusters.append(
                        {
                            "cluster_id": idx_t,
                            "label": lbl,
                            "transaction_count": len(vals),
                            "average_amount": round(sum(vals) / len(vals), 2),
                            "total_amount": round(sum(vals), 2),
                            "dominant_category": "Mixed",
                            "weekend_share_percent": 0.0,
                        }
                    )

        recurring = self.detect_recurring_payments(user_id)
        monthly_sub_total = 0.0
        for r in recurring:
            if r["frequency"] == "monthly":
                monthly_sub_total += r["estimated_amount"]
            elif r["frequency"] == "weekly":
                monthly_sub_total += r["estimated_amount"] * 4.33
            elif r["frequency"] == "quarterly":
                monthly_sub_total += r["estimated_amount"] / 3.0

        return {
            "total_debit_count": len(debits),
            "weekend_vs_weekday": {
                "weekend": _round2(weekend_total),
                "weekday": _round2(weekday_total),
                "weekend_count": weekend_count,
                "weekday_count": weekday_count,
            },
            "frequent_categories": frequent_categories,
            "repeated_merchants": repeated_merchants,
            "spending_concentration": {
                "top3_share_percent": top3_share,
                "top_categories": [
                    {"category": c, "amount": _round2(v)} for c, v in sorted_cats[:3]
                ],
            },
            "monthly_expense_growth": growth,
            "clusters": clusters,
            "clustering_note": clustering_note,
            "recurring_subscriptions": recurring,
            "estimated_monthly_subscription_total": round(monthly_sub_total, 2),
        }
