import calendar
from collections import defaultdict
from datetime import date, datetime, timedelta
from decimal import Decimal
from typing import Any, Dict, List, Optional, Tuple

from app.core.database import to_decimal
from app.services.payee_normalisation_service import normalize_payee
from app.services.statement_parser import REFUND_KEYWORDS_RE


def _to_date(val: Any) -> date:
    if isinstance(val, datetime):
        return val.date()
    if isinstance(val, date):
        return val
    return datetime.strptime(str(val)[:10], "%Y-%m-%d").date()


def add_calendar_month(d: date, anchor_day: Optional[int] = None) -> date:
    """Advance one calendar month, clamping day to month length (handles 28/29/30/31 & leap years)."""
    day_target = anchor_day or d.day
    year = d.year + (1 if d.month == 12 else 0)
    month = 1 if d.month == 12 else d.month + 1
    max_day = calendar.monthrange(year, month)[1]
    return date(year, month, min(day_target, max_day))


def add_calendar_year(d: date, anchor_day: Optional[int] = None) -> date:
    """Advance one calendar year cleanly, clamping Feb 29 on non-leap years."""
    day_target = anchor_day or d.day
    year = d.year + 1
    max_day = calendar.monthrange(year, d.month)[1]
    return date(year, d.month, min(day_target, max_day))


def is_approx_weekly_interval(d1: date, d2: date) -> bool:
    days = (d2 - d1).days
    return 5 <= days <= 9


def is_approx_yearly_interval(d1: date, d2: date) -> bool:
    days = (d2 - d1).days
    return 350 <= days <= 380


def _format_duration_label(days: int) -> str:
    if days <= 0:
        return "Single cycle"
    if days < 28:
        weeks = max(1, round(days / 7))
        return f"{weeks} week" + ("s" if weeks != 1 else "")
    months = max(1, round(days / 30.4))
    if months < 12:
        return f"{months} month" + ("s" if months != 1 else "")
    years = months // 12
    rem_m = months % 12
    y_part = f"{years} year" + ("s" if years != 1 else "")
    return f"{y_part} {rem_m} mo" if rem_m else y_part


def is_approx_monthly_interval(
    d1: date,
    d2: date,
    anchor_day: Optional[int] = None,
    min_days: int = 25,
    max_days: int = 35,
    calendar_tolerance_days: int = 5,
) -> bool:
    """
    Calendar-aware check for ~1 month spacing between two consecutive charges.
    Correctly handles Jan 31 -> Feb 28/29 -> Mar 31, Jan 5 -> Feb 5 -> Mar 5,
    and Jan 10 -> Feb 11 -> Mar 10 while rejecting same-month bursts.
    """
    days = (d2 - d1).days
    month_diff = (d2.year - d1.year) * 12 + (d2.month - d1.month)
    if month_diff <= 0 or days < 20:
        return False
    if min_days <= days <= max_days:
        return True
    if month_diff == 1:
        expected_base = add_calendar_month(d1)
        expected_anchor = add_calendar_month(d1, anchor_day=anchor_day)
        if abs((d2 - expected_base).days) <= calendar_tolerance_days:
            return True
        if abs((d2 - expected_anchor).days) <= calendar_tolerance_days:
            return True
    return False


def _filter_qualifying_debits(
    transactions: List[Dict[str, Any]],
    user_aliases: Optional[Dict[str, str]] = None,
) -> Tuple[Dict[str, List[Dict[str, Any]]], Dict[str, int]]:
    """
    Group qualifying non-refund, non-transfer debit charges by normalised canonical merchant
    and deduplicate exact same-day/same-amount accidental double postings.
    """
    grouped_raw: Dict[str, List[Dict[str, Any]]] = defaultdict(list)

    for tx in transactions:
        if tx.get("transaction_type") != "debit":
            continue
        if tx.get("is_internal_transfer"):
            continue
        desc = str(tx.get("description") or "")
        if tx.get("is_refund_or_reversal") or REFUND_KEYWORDS_RE.search(desc):
            continue
        amt = to_decimal(tx.get("amount", 0))
        if amt <= 0:
            continue

        raw_merch = str(tx.get("merchant") or "").strip()
        norm_m = normalize_payee(raw_merch, user_aliases=user_aliases)
        norm_d = normalize_payee(desc, user_aliases=user_aliases)
        if norm_m["canonical_merchant"] == "Unknown":
            norm = norm_d
        elif norm_m["confidence"] < 0.97 and norm_d["confidence"] >= 0.97:
            norm = norm_d
        else:
            norm = norm_m
        canonical = norm["canonical_merchant"]
        if not canonical or canonical == "Unknown":
            continue

        dt = _to_date(tx["transaction_date"])
        grouped_raw[canonical].append(
            {
                "transaction_id": tx.get("transaction_id", ""),
                "date": dt,
                "month": dt.strftime("%Y-%m"),
                "amount_dec": amt,
                "amount": float(amt),
                "description": desc,
                "raw_merchant": tx.get("merchant") or canonical,
                "canonical_merchant": canonical,
                "norm_reason": norm["match_reason"],
                "category": tx.get("category") or "Other",
            }
        )

    cleaned_groups: Dict[str, List[Dict[str, Any]]] = {}
    same_day_dups: Dict[str, int] = defaultdict(int)

    for canonical, items in grouped_raw.items():
        items.sort(key=lambda r: (r["date"], r["transaction_id"]))
        deduped: List[Dict[str, Any]] = []
        seen_day_amt: set[Tuple[date, Decimal]] = set()
        for item in items:
            sig = (item["date"], item["amount_dec"])
            if sig in seen_day_amt:
                same_day_dups[canonical] += 1
                continue
            seen_day_amt.add(sig)
            deduped.append(item)
        cleaned_groups[canonical] = deduped

    return cleaned_groups, dict(same_day_dups)


def detect_recurring_for_transactions(
    transactions: List[Dict[str, Any]],
    user_aliases: Optional[Dict[str, str]] = None,
    min_days: int = 25,
    max_days: int = 35,
) -> List[Dict[str, Any]]:
    """
    Detect recurring payments per canonical merchant using calendar-aware >=3 monthly
    charge rule, cleanly separating confirmed_recurring, possible_recurring,
    irregular_repeated, and non_recurring spending.
    """
    grouped, dup_counts = _filter_qualifying_debits(transactions, user_aliases=user_aliases)
    results: List[Dict[str, Any]] = []

    for merchant, items in grouped.items():
        count = len(items)
        distinct_months = sorted({i["month"] for i in items})
        anchor_day = items[0]["date"].day
        gaps = [(items[k]["date"] - items[k - 1]["date"]).days for k in range(1, count)]
        monthly_pair_flags = [
            is_approx_monthly_interval(
                items[k - 1]["date"],
                items[k]["date"],
                anchor_day=anchor_day,
                min_days=min_days,
                max_days=max_days,
            )
            for k in range(1, count)
        ]
        monthly_pairs = sum(1 for ok in monthly_pair_flags if ok)
        same_month_pairs = sum(
            1
            for k in range(1, count)
            if (items[k]["date"].year, items[k]["date"].month) == (items[k - 1]["date"].year, items[k - 1]["date"].month)
        )

        weekly_pair_flags = [
            is_approx_weekly_interval(items[k - 1]["date"], items[k]["date"]) for k in range(1, count)
        ]
        weekly_pairs = sum(1 for ok in weekly_pair_flags if ok)
        yearly_pair_flags = [
            is_approx_yearly_interval(items[k - 1]["date"], items[k]["date"]) for k in range(1, count)
        ]
        yearly_pairs = sum(1 for ok in yearly_pair_flags if ok)

        # Evaluate longest contiguous monthly chain
        best_chain_len = 1 if count > 0 else 0
        curr_chain = 1
        for flag in monthly_pair_flags:
            if flag:
                curr_chain += 1
                best_chain_len = max(best_chain_len, curr_chain)
            else:
                curr_chain = 1

        # Evaluate longest contiguous weekly chain
        best_weekly_chain = 1 if count > 0 else 0
        curr_w = 1
        for flag in weekly_pair_flags:
            if flag:
                curr_w += 1
                best_weekly_chain = max(best_weekly_chain, curr_w)
            else:
                curr_w = 1

        is_sub_cat = any(i["category"] == "Subscriptions" for i in items)
        avg_gap = round(sum(gaps) / len(gaps), 1) if gaps else 0.0
        amt_vals = [float(i["amount_dec"]) for i in items]
        amt_avg = sum(amt_vals) / max(1, len(amt_vals))
        amt_spread = (max(amt_vals) - min(amt_vals)) / max(amt_avg, 1.0) if amt_vals else 0.0

        # Official F-II & Recurring Detection Rules (weekly / monthly / yearly):
        if (
            count >= 3
            and len(distinct_months) >= 3
            and best_chain_len >= 3
            and same_month_pairs <= max(1, count // 4)
        ):
            classification = "confirmed_recurring"
            frequency = "monthly"
            confidence = min(0.99, round(0.78 + 0.05 * min(best_chain_len, 4) - 0.04 * same_month_pairs, 2))
            reason = (
                f"{merchant} was identified as a recurring monthly payment because {best_chain_len} "
                f"qualifying charges were detected approximately one month apart ({', '.join(str(g) + 'd' for g in gaps)})."
            )
        elif count >= 3 and len(distinct_months) >= 3 and monthly_pairs >= 2 and same_month_pairs <= 1:
            classification = "confirmed_recurring"
            frequency = "monthly"
            confidence = 0.85
            reason = (
                f"{merchant} matched recurring monthly criteria across {len(distinct_months)} months "
                f"({monthly_pairs} monthly intervals detected)."
            )
        elif (
            count >= 3
            and best_weekly_chain >= 3
            and weekly_pairs >= max(2, int(len(gaps) * 0.75))
            and all(g >= 5 for g in gaps)
            and (amt_spread <= 0.45 or is_sub_cat)
        ):
            classification = "confirmed_recurring"
            frequency = "weekly"
            confidence = min(0.96, round(0.76 + 0.04 * min(best_weekly_chain, 4), 2))
            reason = (
                f"{merchant} was identified as a recurring weekly payment with {count} charges "
                f"spaced ~7 days apart ({', '.join(str(g) + 'd' for g in gaps)})."
            )
        elif count >= 2 and yearly_pairs >= 1 and yearly_pairs == len(gaps) and (amt_spread <= 0.45 or is_sub_cat):
            classification = "confirmed_recurring"
            frequency = "yearly"
            confidence = 0.88
            reason = (
                f"{merchant} was identified as a recurring yearly payment across {count} annual renewal(s) "
                f"({', '.join(str(g) + 'd' for g in gaps)})."
            )
        elif count >= 3 and len(distinct_months) >= 2 and monthly_pairs >= 1 and same_month_pairs == 0 and (
            is_sub_cat or any(55 <= g <= 66 for g in gaps)
        ):
            classification = "possible_recurring"
            frequency = "monthly"
            confidence = 0.68
            reason = (
                f"{merchant} appears across {len(distinct_months)} months with at least one monthly interval "
                f"(gaps: {', '.join(str(g) + 'd' for g in gaps)}), possibly missing a statement cycle."
            )
        elif count == 2 and monthly_pairs == 1:
            classification = "possible_recurring"
            frequency = "monthly"
            confidence = 0.62
            reason = (
                f"{merchant} has 2 monthly-spaced charges ({gaps[0]} days apart); a 3rd monthly charge is required to confirm."
            )
        elif count >= 3:
            # 3+ charges in same month (e.g. Jan 5 -> Jan 8 -> Jan 15) or irregular intervals
            classification = "irregular_repeated"
            frequency = "irregular"
            confidence = 0.35
            if len(distinct_months) < 3 and same_month_pairs >= 1:
                reason = (
                    f"{merchant} has {count} charges within {len(distinct_months)} calendar month(s) "
                    f"(intervals: {', '.join(str(g) + 'd' for g in gaps)}). Not classified as a monthly subscription."
                )
            else:
                reason = (
                    f"{merchant} shows {count} irregular repeated purchases (avg gap {avg_gap} days, "
                    f"intervals: {', '.join(str(g) + 'd' for g in gaps)}) rather than a monthly subscription cadence."
                )
        else:
            classification = "non_recurring"
            frequency = "one_time" if count == 1 else "irregular"
            confidence = 0.15
            reason = f"{merchant} has only {count} qualifying transaction(s) and does not form a recurring cadence."

        first_dt = items[0]["date"]
        last_dt = items[-1]["date"]
        duration_days = (last_dt - first_dt).days
        if frequency == "weekly":
            next_expected = last_dt + timedelta(days=7)
        elif frequency == "monthly":
            next_expected = add_calendar_month(last_dt, anchor_day=anchor_day)
        elif frequency == "yearly":
            next_expected = add_calendar_year(last_dt, anchor_day=anchor_day)
        else:
            next_expected = None

        results.append(
            {
                "merchant": merchant,
                "classification": classification,
                "frequency": frequency,
                "occurrence_count": count,
                "distinct_months_count": len(distinct_months),
                "monthly_intervals_count": monthly_pairs,
                "same_day_duplicates_ignored": dup_counts.get(merchant, 0),
                "intervals_days": gaps,
                "avg_interval_days": avg_gap,
                "confidence": confidence,
                "first_payment_date": first_dt.isoformat(),
                "last_payment_date": last_dt.isoformat(),
                "active_duration_days": duration_days,
                "active_duration_label": _format_duration_label(duration_days),
                "next_expected_date": next_expected.isoformat() if next_expected else None,
                "reason": reason,
                "items": items,
                "categories": sorted({i["category"] for i in items}),
            }
        )

    order = {"confirmed_recurring": 0, "possible_recurring": 1, "irregular_repeated": 2, "non_recurring": 3}
    results.sort(key=lambda r: (order.get(r["classification"], 9), -r["occurrence_count"], r["merchant"]))
    return results
