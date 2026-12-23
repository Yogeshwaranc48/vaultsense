from typing import Any, Dict, List
import numpy as np
from sklearn.linear_model import Ridge


def forecast_monthly_series(
    monthly_totals: List[Dict[str, Any]],
) -> Dict[str, Any]:
    """
    Forecast next month's expected income, expenses, and savings using
    a weighted baseline + Ridge regression trend when >= 3 months exist.
    """
    n = len(monthly_totals)
    if n == 0:
        return {
            "has_sufficient_data": False,
            "months_analyzed": 0,
            "predicted_income": 0.0,
            "predicted_expenses": 0.0,
            "predicted_savings": 0.0,
            "expense_lower_bound": 0.0,
            "expense_upper_bound": 0.0,
            "savings_lower_bound": 0.0,
            "savings_upper_bound": 0.0,
            "method": "Insufficient History",
            "limitations": [
                "Upload at least 1 month of transactions to generate a baseline forecast, and 3+ months for trend forecasting."
            ],
        }

    incomes = np.array([float(m["income"]) for m in monthly_totals], dtype=float)
    expenses = np.array([float(m["expenses"]) for m in monthly_totals], dtype=float)

    if n == 1:
        pred_inc = float(incomes[0])
        pred_exp = float(expenses[0])
        margin = max(pred_exp * 0.15, 500.0)
        method = "Single-Month Baseline (±15% uncertainty band)"
        limitations = [
            "Only 1 month of transaction history is available; trend and seasonality cannot be measured yet.",
            "Forecast assumes next month resembles your observed baseline and is not a guarantee.",
        ]
    elif n == 2:
        weights = np.array([0.4, 0.6])
        pred_inc = float(np.average(incomes, weights=weights))
        pred_exp = float(np.average(expenses, weights=weights))
        std_exp = float(np.std(expenses))
        margin = max(std_exp * 1.28, pred_exp * 0.12, 500.0)
        method = "Weighted Moving Average (2 months)"
        limitations = [
            "Only 2 months of history are available; linear trend estimation requires 3+ months.",
            "Irregular annual bills or bonuses are not yet captured.",
        ]
    else:
        x = np.arange(n, dtype=float).reshape(-1, 1)
        next_x = np.array([[float(n)]])

        exp_model = Ridge(alpha=1.5).fit(x, expenses)
        inc_model = Ridge(alpha=1.5).fit(x, incomes)

        trend_exp = float(exp_model.predict(next_x)[0])
        trend_inc = float(inc_model.predict(next_x)[0])

        # Blend 50% recent weighted average + 50% regularized trend to avoid runaway extrapolation
        weights = np.linspace(1.0, 2.0, n)
        wma_exp = float(np.average(expenses, weights=weights))
        wma_inc = float(np.average(incomes, weights=weights))

        pred_exp = max(0.0, 0.5 * wma_exp + 0.5 * trend_exp)
        pred_inc = max(0.0, 0.6 * wma_inc + 0.4 * trend_inc)

        residuals = expenses - exp_model.predict(x)
        std_err = float(np.std(residuals)) if len(residuals) > 1 else pred_exp * 0.1
        margin = max(std_err * 1.28, pred_exp * 0.08, 500.0)
        method = "Weighted Average + Ridge Trend Blend"
        limitations = [
            f"Based on {n} months of historical data; unexpected one-time expenses may exceed the uncertainty range.",
            "Projected savings are statistical estimates, not guaranteed outcomes.",
        ]

    pred_sav = pred_inc - pred_exp
    return {
        "has_sufficient_data": True,
        "months_analyzed": n,
        "predicted_income": round(pred_inc, 2),
        "predicted_expenses": round(pred_exp, 2),
        "predicted_savings": round(pred_sav, 2),
        "expense_lower_bound": round(max(0.0, pred_exp - margin), 2),
        "expense_upper_bound": round(pred_exp + margin, 2),
        "savings_lower_bound": round(pred_sav - margin, 2),
        "savings_upper_bound": round(pred_sav + margin, 2),
        "method": method,
        "limitations": limitations,
    }
