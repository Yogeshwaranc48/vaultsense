from decimal import Decimal, ROUND_HALF_UP
from typing import Any, Dict, List

TWO_PLACES = Decimal("0.01")


def _q2(val: Decimal) -> Decimal:
    return val.quantize(TWO_PLACES, rounding=ROUND_HALF_UP)


def analyze_price_changes(
    merchant: str,
    items: List[Dict[str, Any]],
) -> Dict[str, Any]:
    """
    Analyse chronological payment progression for a recurring merchant.
    Supports single and multiple price increases, price decreases, stable series,
    safe zero division, and distinguishing temporary 1-off spikes (pricing_anomaly)
    from sustained price increases.
    """
    if not items:
        return {
            "price_trend": "stable",
            "has_price_increase": False,
            "increase_count": 0,
            "decrease_count": 0,
            "previous_price": None,
            "current_price": 0.0,
            "first_price": 0.0,
            "absolute_increase": 0.0,
            "percentage_increase": 0.0,
            "historical_total": 0.0,
            "price_change_events": [],
            "historical_progression": [],
            "price_alerts": [],
            "requires_price_review": False,
        }

    # Items are already chronologically sorted and free of refunds / same-day duplicates
    ordered = sorted(items, key=lambda r: (r["date"], r.get("transaction_id", "")))
    progression = [
        {
            "transaction_id": r.get("transaction_id", ""),
            "date": r["date"].isoformat(),
            "month": r["month"],
            "amount": float(_q2(r["amount_dec"])),
            "description": r.get("description", ""),
        }
        for r in ordered
    ]

    historical_total = sum((r["amount_dec"] for r in ordered), Decimal("0.00"))
    first_price = _q2(ordered[0]["amount_dec"])
    latest_price = _q2(ordered[-1]["amount_dec"])

    events: List[Dict[str, Any]] = []
    alerts: List[str] = []
    requires_review = False
    spike_anomaly = False

    n = len(ordered)
    for idx in range(1, n):
        prev_amt = _q2(ordered[idx - 1]["amount_dec"])
        curr_amt = _q2(ordered[idx]["amount_dec"])
        if prev_amt <= 0 or curr_amt <= 0:
            continue

        diff = _q2(curr_amt - prev_amt)
        if abs(diff) <= Decimal("1.00"):
            continue

        pct = _q2((diff / prev_amt) * Decimal("100"))

        # Check if an isolated middle-index spike immediately reverted to prev_amt on the very next charge
        if diff > 0 and idx + 1 < n:
            next_amt = _q2(ordered[idx + 1]["amount_dec"])
            if abs(next_amt - prev_amt) <= Decimal("1.00"):
                spike_anomaly = True
                requires_review = True
                events.append(
                    {
                        "event_type": "pricing_anomaly",
                        "date": ordered[idx]["date"].isoformat(),
                        "month": ordered[idx]["month"],
                        "previous_price": float(prev_amt),
                        "new_price": float(curr_amt),
                        "absolute_change": float(diff),
                        "percent_change": float(pct),
                        "message": (
                            f"{merchant} had a temporary ₹{float(curr_amt):,.2f} charge in {ordered[idx]['month']} "
                            f"that reverted to ₹{float(next_amt):,.2f}; flagged as a pricing anomaly for review."
                        ),
                    }
                )
                continue

        if diff > 0:
            msg = (
                f"{merchant} increased from ₹{float(prev_amt):,.2f} to ₹{float(curr_amt):,.2f} "
                f"in {ordered[idx]['month']}, a {float(pct):.2f}% increase."
            )
            alerts.append(msg)
            events.append(
                {
                    "event_type": "price_increase",
                    "date": ordered[idx]["date"].isoformat(),
                    "month": ordered[idx]["month"],
                    "previous_price": float(prev_amt),
                    "new_price": float(curr_amt),
                    "absolute_change": float(diff),
                    "percent_change": float(pct),
                    "message": msg,
                }
            )
        else:
            # Ignore a drop if it was merely reverting from a flagged temporary spike
            if idx >= 2 and events and events[-1]["event_type"] == "pricing_anomaly" and events[-1]["date"] == ordered[idx - 1]["date"].isoformat():
                continue
            msg = (
                f"{merchant} decreased from ₹{float(prev_amt):,.2f} to ₹{float(curr_amt):,.2f} "
                f"in {ordered[idx]['month']} ({float(pct):.2f}%)."
            )
            events.append(
                {
                    "event_type": "price_decrease",
                    "date": ordered[idx]["date"].isoformat(),
                    "month": ordered[idx]["month"],
                    "previous_price": float(prev_amt),
                    "new_price": float(curr_amt),
                    "absolute_change": float(diff),
                    "percent_change": float(pct),
                    "message": msg,
                }
            )

    inc_events = [e for e in events if e["event_type"] == "price_increase"]
    dec_events = [e for e in events if e["event_type"] == "price_decrease"]

    if inc_events:
        last_inc = inc_events[-1]
        prev_price_out = last_inc["previous_price"]
        abs_inc = round(last_inc["new_price"] - last_inc["previous_price"], 2)
        pct_inc = last_inc["percent_change"]
        price_trend = "price_increase"
    elif spike_anomaly:
        prev_price_out = float(first_price)
        abs_inc = 0.0
        pct_inc = 0.0
        price_trend = "pricing_anomaly"
    elif dec_events:
        last_dec = dec_events[-1]
        prev_price_out = last_dec["previous_price"]
        abs_inc = round(last_dec["new_price"] - last_dec["previous_price"], 2)
        pct_inc = last_dec["percent_change"]
        price_trend = "price_decrease"
    else:
        prev_price_out = float(first_price)
        abs_inc = 0.0
        pct_inc = 0.0
        price_trend = "stable"

    return {
        "price_trend": price_trend,
        "has_price_increase": len(inc_events) > 0,
        "increase_count": len(inc_events),
        "decrease_count": len(dec_events),
        "previous_price": prev_price_out,
        "current_price": float(latest_price),
        "first_price": float(first_price),
        "absolute_increase": abs_inc,
        "percentage_increase": pct_inc,
        "historical_total": float(_q2(historical_total)),
        "price_change_events": events,
        "historical_progression": progression,
        "price_alerts": alerts,
        "requires_price_review": requires_review,
    }
