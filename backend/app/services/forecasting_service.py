from datetime import datetime
from typing import Any, Dict, List

from pymongo.database import Database

from app.core.database import utc_now
from app.ml.forecast_model import forecast_monthly_series
from app.services.analytics_service import AnalyticsService
from app.services.budget_service import BudgetService


class ForecastingService:
    def __init__(self, db: Database) -> None:
        self.db = db

    def predict_savings(self, user_id: str) -> Dict[str, Any]:
        analytics = AnalyticsService(self.db)
        overview = analytics.get_overview(user_id)
        trends = overview["monthly_trends"]

        forecast = forecast_monthly_series(trends)

        if trends:
            last_y, last_m = [int(p) for p in trends[-1]["month"].split("-")]
        else:
            now = utc_now()
            last_y, last_m = now.year, now.month
        next_y, next_m = (last_y + 1, 1) if last_m == 12 else (last_y, last_m + 1)
        prediction_period = f"{next_y:04d}-{next_m:02d}"

        # Category-level baseline projections (weighted average of available months)
        cat_projections: List[Dict[str, Any]] = []
        if trends:
            month_keys = [t["month"] for t in trends[-3:]]
            cat_history: Dict[str, List[float]] = {}
            for m_key in month_keys:
                m_ov = analytics.get_overview(user_id, month=m_key)
                for row in m_ov["category_breakdown"]:
                    cat_history.setdefault(row["category"], []).append(row["amount"])

            for cat, vals in cat_history.items():
                avg_val = sum(vals) / len(month_keys)
                cat_projections.append(
                    {
                        "category": cat,
                        "expected_amount": round(avg_val, 2),
                        "months_observed": len(vals),
                    }
                )
            cat_projections.sort(key=lambda c: c["expected_amount"], reverse=True)

        # Budget risk comparison against latest configured budgets
        budgets = BudgetService(self.db).list_budgets(user_id, month=trends[-1]["month"] if trends else prediction_period)
        budget_risks: List[Dict[str, Any]] = []
        proj_map = {c["category"]: c["expected_amount"] for c in cat_projections}
        for b in budgets:
            expected = (
                forecast["predicted_expenses"]
                if b["category"] == "Overall"
                else proj_map.get(b["category"], 0.0)
            )
            limit_amt = b["limit_amount"]
            risk_ratio = round((expected / limit_amt) * 100.0, 1) if limit_amt > 0 else 0.0
            risk_level = "high" if risk_ratio >= 100 else ("medium" if risk_ratio >= 85 else "low")
            budget_risks.append(
                {
                    "category": b["category"],
                    "budget_limit": limit_amt,
                    "projected_spend": round(expected, 2),
                    "projected_utilisation_percent": risk_ratio,
                    "risk_level": risk_level,
                }
            )

        return {
            "prediction_period": prediction_period,
            **forecast,
            "historical_months": trends,
            "expected_category_expenditure": cat_projections[:8],
            "budget_risks": budget_risks,
        }
