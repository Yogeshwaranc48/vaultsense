from collections import defaultdict
from datetime import datetime
from decimal import Decimal, ROUND_HALF_UP
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
from pymongo.database import Database

from app.core.database import to_decimal, utc_now


def _round2(val: Decimal) -> float:
    return float(val.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


class AnalyticsService:
    def __init__(self, db: Database) -> None:
        self.db = db

    def _get_user_prefs(self, user_id: str) -> Dict[str, Any]:
        return self.db.user_preferences.find_one({"user_id": user_id}) or {
            "exclude_transfers_from_expenses": True,
            "exclude_investments_from_expenses": True,
        }

    def _is_excluded_expense(self, tx: Dict[str, Any], prefs: Dict[str, Any]) -> bool:
        cat = tx.get("category", "")
        if prefs.get("exclude_transfers_from_expenses", True) and (
            cat == "Transfers" or tx.get("is_internal_transfer")
        ):
            return True
        if prefs.get("exclude_investments_from_expenses", True) and cat == "Investments":
            return True
        return False

    def _fetch_transactions(
        self,
        user_id: str,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        month: Optional[str] = None,
        year: Optional[int] = None,
        category: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        query: Dict[str, Any] = {"user_id": user_id}
        if category and category != "All":
            query["category"] = category

        date_filter: Dict[str, Any] = {}
        if month:
            y, m = [int(p) for p in month.split("-")]
            s_dt = datetime(y, m, 1)
            e_dt = datetime(y + 1, 1, 1) if m == 12 else datetime(y, m + 1, 1)
            date_filter["$gte"] = s_dt
            date_filter["$lt"] = e_dt
        elif year:
            date_filter["$gte"] = datetime(year, 1, 1)
            date_filter["$lt"] = datetime(year + 1, 1, 1)
        else:
            if start_date:
                date_filter["$gte"] = datetime.strptime(start_date[:10], "%Y-%m-%d")
            if end_date:
                date_filter["$lte"] = datetime.strptime(end_date[:10], "%Y-%m-%d").replace(
                    hour=23, minute=59, second=59
                )

        if date_filter:
            query["transaction_date"] = date_filter

        return list(self.db.transactions.find(query).sort("transaction_date", 1))

    def get_overview(
        self,
        user_id: str,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        month: Optional[str] = None,
        year: Optional[int] = None,
        category: Optional[str] = None,
    ) -> Dict[str, Any]:
        prefs = self._get_user_prefs(user_id)
        txs = self._fetch_transactions(user_id, start_date, end_date, month, year, category)

        total_income = Decimal("0.00")
        total_expenses = Decimal("0.00")
        excluded_transfers_investments = Decimal("0.00")
        needs_verification_count = 0

        cat_totals: Dict[str, Decimal] = defaultdict(lambda: Decimal("0.00"))
        cat_counts: Dict[str, int] = defaultdict(int)
        monthly_map: Dict[str, Dict[str, Decimal]] = defaultdict(
            lambda: {"income": Decimal("0.00"), "expenses": Decimal("0.00")}
        )
        daily_map: Dict[str, Decimal] = defaultdict(lambda: Decimal("0.00"))
        merchant_map: Dict[str, Dict[str, Any]] = defaultdict(
            lambda: {"amount": Decimal("0.00"), "count": 0, "category": "Other"}
        )

        for tx in txs:
            amt = to_decimal(tx.get("amount"))
            tx_type = tx.get("transaction_type")
            cat = tx.get("category") or "Uncategorized"
            dt: datetime = tx["transaction_date"]
            m_key = dt.strftime("%Y-%m")
            d_key = dt.strftime("%Y-%m-%d")

            if tx.get("needs_verification"):
                needs_verification_count += 1

            if tx_type == "credit":
                if cat == "Transfers" and prefs.get("exclude_transfers_from_expenses", True):
                    excluded_transfers_investments += amt
                else:
                    total_income += amt
                    monthly_map[m_key]["income"] += amt
            else:
                if self._is_excluded_expense(tx, prefs):
                    excluded_transfers_investments += amt
                else:
                    total_expenses += amt
                    cat_totals[cat] += amt
                    cat_counts[cat] += 1
                    monthly_map[m_key]["expenses"] += amt
                    daily_map[d_key] += amt
                    merch = tx.get("merchant") or "Unknown"
                    merchant_map[merch]["amount"] += amt
                    merchant_map[merch]["count"] += 1
                    merchant_map[merch]["category"] = cat

        net_savings = total_income - total_expenses
        if total_income > Decimal("0.00"):
            savings_rate = (net_savings / total_income) * Decimal("100")
            expense_ratio = (total_expenses / total_income) * Decimal("100")
        else:
            savings_rate = Decimal("0.00")
            expense_ratio = Decimal("0.00")

        # Determine active month for budget usage KPI
        target_month = month or (sorted(monthly_map.keys())[-1] if monthly_map else utc_now().strftime("%Y-%m"))
        budget_usage_pct = self._compute_overall_budget_usage(user_id, target_month, prefs)

        category_breakdown = []
        for c_name, c_amt in sorted(cat_totals.items(), key=lambda kv: kv[1], reverse=True):
            share = (c_amt / total_expenses * Decimal("100")) if total_expenses > 0 else Decimal("0.00")
            category_breakdown.append(
                {
                    "category": c_name,
                    "amount": _round2(c_amt),
                    "count": cat_counts[c_name],
                    "percentage": _round2(share),
                }
            )

        monthly_trends = []
        for m_key in sorted(monthly_map.keys()):
            m_inc = monthly_map[m_key]["income"]
            m_exp = monthly_map[m_key]["expenses"]
            m_sav = m_inc - m_exp
            m_rate = (m_sav / m_inc * Decimal("100")) if m_inc > 0 else Decimal("0.00")
            monthly_trends.append(
                {
                    "month": m_key,
                    "income": _round2(m_inc),
                    "expenses": _round2(m_exp),
                    "net_savings": _round2(m_sav),
                    "savings_rate": _round2(m_rate),
                }
            )

        daily_patterns = [
            {"date": d_key, "expenses": _round2(daily_map[d_key])}
            for d_key in sorted(daily_map.keys())[-31:]
        ]

        top_merchants = [
            {
                "merchant": m_name,
                "amount": _round2(info["amount"]),
                "count": info["count"],
                "category": info["category"],
            }
            for m_name, info in sorted(
                merchant_map.items(), key=lambda kv: kv[1]["amount"], reverse=True
            )[:8]
        ]

        return {
            "summary": {
                "total_income": _round2(total_income),
                "total_expenses": _round2(total_expenses),
                "net_savings": _round2(net_savings),
                "savings_rate": _round2(savings_rate),
                "expense_ratio": _round2(expense_ratio),
                "monthly_budget_usage": budget_usage_pct,
                "budget_month": target_month,
                "transaction_count": len(txs),
                "needs_verification_count": needs_verification_count,
                "excluded_transfers_investments": _round2(excluded_transfers_investments),
            },
            "category_breakdown": category_breakdown,
            "monthly_trends": monthly_trends,
            "daily_patterns": daily_patterns,
            "top_merchants": top_merchants,
        }

    def _compute_overall_budget_usage(
        self, user_id: str, month: str, prefs: Dict[str, Any]
    ) -> Optional[float]:
        overall_budget = self.db.budgets.find_one(
            {"user_id": user_id, "month": month, "category": "Overall"}
        )
        cat_budgets = list(
            self.db.budgets.find({"user_id": user_id, "month": month, "category": {"$ne": "Overall"}})
        )
        if not overall_budget and not cat_budgets:
            return None

        txs = self._fetch_transactions(user_id, month=month)
        month_expenses = Decimal("0.00")
        cat_expenses: Dict[str, Decimal] = defaultdict(lambda: Decimal("0.00"))
        for tx in txs:
            if tx.get("transaction_type") == "debit" and not self._is_excluded_expense(tx, prefs):
                amt = to_decimal(tx.get("amount"))
                month_expenses += amt
                cat_expenses[tx.get("category") or "Other"] += amt

        if overall_budget:
            limit_amt = to_decimal(overall_budget["limit_amount"])
            return _round2((month_expenses / limit_amt) * Decimal("100")) if limit_amt > 0 else 0.0

        total_cat_limit = sum((to_decimal(b["limit_amount"]) for b in cat_budgets), Decimal("0.00"))
        covered_spent = sum((cat_expenses[b["category"]] for b in cat_budgets), Decimal("0.00"))
        return _round2((covered_spent / total_cat_limit) * Decimal("100")) if total_cat_limit > 0 else 0.0

    def get_categories_summary(self, user_id: str, month: Optional[str] = None) -> Dict[str, Any]:
        overview = self.get_overview(user_id, month=month)
        cats_meta = {c["name"]: c for c in self.db.categories.find({})}
        uncat_count = self.db.transactions.count_documents(
            {"user_id": user_id, "category": "Uncategorized"}
        )
        verify_count = self.db.transactions.count_documents(
            {"user_id": user_id, "needs_verification": True}
        )
        items = []
        for row in overview["category_breakdown"]:
            meta = cats_meta.get(row["category"], {})
            items.append(
                {
                    **row,
                    "color": meta.get("color", "#2F6BFF"),
                    "type": meta.get("type", "expense"),
                }
            )
        return {
            "categories": items,
            "uncategorized_count": uncat_count,
            "needs_verification_count": verify_count,
            "total_expenses": overview["summary"]["total_expenses"],
        }

    def compute_financial_health_score(self, user_id: str) -> Dict[str, Any]:
        overview = self.get_overview(user_id)
        summary = overview["summary"]
        trends = overview["monthly_trends"]
        cats = overview["category_breakdown"]

        if summary["transaction_count"] == 0:
            return {
                "score": 0,
                "grade": "No Data",
                "disclaimer": "Informational metric derived from uploaded transactions only; not an official credit score or bank rating.",
                "dimensions": [],
                "methodology": "Evaluates savings rate (30 pts), budget adherence (25 pts), expense stability (20 pts), category diversification (15 pts), and recurring burden control (10 pts).",
            }

        # 1. Savings rate score (0-30): >= 30% -> 30 pts, 0% -> 5 pts, <0% -> 0 pts
        sr = summary["savings_rate"]
        if sr <= 0:
            savings_pts = 0.0
        else:
            savings_pts = min(30.0, round(5.0 + (sr / 30.0) * 25.0, 1))

        # 2. Budget adherence (0-25)
        from app.services.budget_service import BudgetService

        latest_month = trends[-1]["month"] if trends else utc_now().strftime("%Y-%m")
        budgets = BudgetService(self.db).list_budgets(user_id, month=latest_month)
        if not budgets:
            budget_pts = 12.5
            budget_note = "No monthly budgets configured yet (neutral baseline applied)."
        else:
            exceeded = sum(1 for b in budgets if b["utilisation_percent"] >= 100)
            warn = sum(1 for b in budgets if 90 <= b["utilisation_percent"] < 100)
            adherence_ratio = max(0.0, 1.0 - (exceeded * 0.35 + warn * 0.15) / len(budgets))
            budget_pts = round(25.0 * adherence_ratio, 1)
            budget_note = f"{len(budgets) - exceeded}/{len(budgets)} budgets within limit for {latest_month}."

        # 3. Expense stability (0-20) based on CV of monthly expenses
        if len(trends) >= 2:
            exp_arr = np.array([m["expenses"] for m in trends], dtype=float)
            mean_e = float(np.mean(exp_arr))
            cv = float(np.std(exp_arr) / mean_e) if mean_e > 0 else 0.0
            stability_pts = round(max(0.0, min(20.0, 20.0 * (1.0 - min(cv, 0.8) / 0.8))), 1)
            stability_note = f"Monthly expense coefficient of variation: {cv:.2f}."
        else:
            stability_pts = 12.0
            stability_note = "Single month available; multi-month stability pending more history."

        # 4. Spending diversification (0-15) penalize extreme single-category concentration > 60%
        top_share = cats[0]["percentage"] if cats else 0.0
        if top_share <= 35:
            conc_pts = 15.0
        elif top_share >= 75:
            conc_pts = 3.0
        else:
            conc_pts = round(15.0 - ((top_share - 35.0) / 40.0) * 12.0, 1)

        # 5. Recurring burden control (0-10)
        rec_docs = list(self.db.recurring_payments.find({"user_id": user_id, "dismissed": {"$ne": True}}))
        rec_total = sum(float(to_decimal(r["estimated_amount"])) for r in rec_docs)
        avg_inc = (
            sum(m["income"] for m in trends) / len(trends) if trends else summary["total_income"]
        )
        if avg_inc > 0:
            rec_ratio = rec_total / avg_inc
            rec_pts = round(max(0.0, min(10.0, 10.0 * (1.0 - min(rec_ratio, 0.5) / 0.5))), 1)
            rec_note = f"Estimated recurring commitments represent {rec_ratio * 100:.1f}% of average monthly income."
        else:
            rec_pts = 5.0
            rec_note = "Recurring burden baseline applied (no income recorded)."

        total_score = int(round(savings_pts + budget_pts + stability_pts + conc_pts + rec_pts))
        total_score = max(0, min(100, total_score))

        if total_score >= 80:
            grade = "Strong"
        elif total_score >= 60:
            grade = "Healthy"
        elif total_score >= 40:
            grade = "Fair"
        else:
            grade = "Needs Attention"

        return {
            "score": total_score,
            "grade": grade,
            "disclaimer": "Informational self-tracking score derived strictly from your uploaded VaultSense data; not an official credit score or banking rating.",
            "methodology": "Weighted composite across Savings Rate (30), Budget Adherence (25), Expense Stability (20), Category Diversification (15), and Recurring Burden Control (10).",
            "dimensions": [
                {"name": "Savings Rate", "score": savings_pts, "max_score": 30, "detail": f"Current savings rate: {sr:.1f}%."},
                {"name": "Budget Adherence", "score": budget_pts, "max_score": 25, "detail": budget_note},
                {"name": "Expense Stability", "score": stability_pts, "max_score": 20, "detail": stability_note},
                {"name": "Spending Concentration", "score": conc_pts, "max_score": 15, "detail": f"Top category accounts for {top_share:.1f}% of expenses."},
                {"name": "Recurring Burden", "score": rec_pts, "max_score": 10, "detail": rec_note},
            ],
        }
