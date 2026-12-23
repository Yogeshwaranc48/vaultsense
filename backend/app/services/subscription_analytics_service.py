from datetime import date, datetime, timedelta
import re
import secrets
from collections import defaultdict
from decimal import Decimal, ROUND_HALF_UP
from typing import Any, Dict, List, Optional

from pymongo.database import Database

from app.core.database import to_decimal, to_decimal128, utc_now
from app.core.exceptions import NotFoundError
from app.services.payee_normalisation_service import find_uncertain_merchant_groups, get_service_category
from app.services.price_change_detection_service import TWO_PLACES, analyze_price_changes
from app.services.recurring_detection_service import (
    add_calendar_month,
    add_calendar_year,
    detect_recurring_for_transactions,
)

DIGITAL_SERVICE_HINTS = {
    "netflix",
    "spotify",
    "amazon prime",
    "jiohotstar",
    "youtube premium",
    "apple services",
    "google one",
    "adobe creative cloud",
    "microsoft 365",
    "openai",
    "cult.fit",
    "notion",
    "canva",
    "dropbox",
    "playstation plus",
    "times prime",
    "sonyliv",
    "zee5",
    "linkedin premium",
}


def _q2(val: Decimal) -> Decimal:
    return val.quantize(TWO_PLACES, rounding=ROUND_HALF_UP)


class SubscriptionAnalyticsService:
    """F-II Subscription Intelligence, Price Hike Monitoring, Forgotten Detection & Savings Engine."""

    def __init__(self, db: Database, demo: bool = False) -> None:
        self.db = db
        self.demo = demo
        self.tx_col = db.demo_transactions if demo else db.transactions
        self.stmt_col = db.demo_statements if demo else db.uploaded_statements
        self.rec_col = db.demo_recurring_payments if demo else db.recurring_payments

    def _get_user_aliases(self, user_id: str) -> Dict[str, str]:
        docs = self.db.merchant_aliases.find({"user_id": user_id, "demo": self.demo})
        return {d["raw_key"]: d["canonical_merchant"] for d in docs}

    def sync_and_get_intelligence(self, user_id: str) -> Dict[str, Any]:
        txs = list(self.tx_col.find({"user_id": user_id}).sort("transaction_date", 1))
        user_aliases = self._get_user_aliases(user_id)
        detected = detect_recurring_for_transactions(txs, user_aliases=user_aliases)

        now = utc_now()
        recurring_records: List[Dict[str, Any]] = []
        possible_records: List[Dict[str, Any]] = []
        irregular_records: List[Dict[str, Any]] = []
        merchant_counts: Dict[str, int] = defaultdict(int)

        for entry in detected:
            merchant = entry["merchant"]
            merchant_counts[merchant] += entry["occurrence_count"]
            classification = entry["classification"]
            price_info = analyze_price_changes(merchant, entry["items"])
            latest_dec = Decimal(str(price_info["current_price"]))

            # Decimal-safe monthly and annual cost equivalents
            freq = entry["frequency"]
            if freq == "monthly":
                monthly_dec = _q2(latest_dec)
                annual_dec = _q2(latest_dec * Decimal("12"))
            elif freq == "yearly":
                monthly_dec = _q2(latest_dec / Decimal("12"))
                annual_dec = _q2(latest_dec)
            elif freq == "quarterly":
                monthly_dec = _q2(latest_dec / Decimal("3"))
                annual_dec = _q2(latest_dec * Decimal("4"))
            elif freq == "weekly":
                monthly_dec = _q2((latest_dec * Decimal("52")) / Decimal("12"))
                annual_dec = _q2(latest_dec * Decimal("52"))
            else:
                monthly_dec = _q2(latest_dec)
                annual_dec = Decimal("0.00")

            prev_annual_dec: Optional[Decimal] = None
            annual_increase_diff = 0.0
            if price_info["has_price_increase"] and price_info["previous_price"] is not None:
                prev_dec = Decimal(str(price_info["previous_price"]))
                if freq == "monthly":
                    prev_annual_dec = _q2(prev_dec * Decimal("12"))
                    annual_increase_diff = float(_q2(annual_dec - prev_annual_dec))

            existing = self.rec_col.find_one({"user_id": user_id, "merchant": merchant})
            user_status = existing.get("user_status", "unreviewed") if existing else "unreviewed"
            notes = existing.get("notes", "") if existing else ""
            confirmed_by_user = existing.get("confirmed_by_user", False) if existing else False
            dismissed = existing.get("dismissed", False) if existing else False

            # Forgotten subscription heuristic (explicitly non-accusatory: "Potentially Forgotten Subscription")
            forgotten_reasons: List[str] = []
            if classification == "confirmed_recurring":
                if user_status == "unreviewed":
                    forgotten_reasons.append("Unreviewed recurring payment")
                if entry["occurrence_count"] >= 4:
                    forgotten_reasons.append(f"Long-running charge ({entry['occurrence_count']} consecutive months)")
                if price_info["has_price_increase"]:
                    forgotten_reasons.append("Experienced one or more price increases")
                if merchant.lower() in DIGITAL_SERVICE_HINTS or "Subscriptions" in entry["categories"]:
                    forgotten_reasons.append("Recurring digital service subscription")

            is_forgotten = (
                classification == "confirmed_recurring"
                and not dismissed
                and user_status not in {"useful", "reviewed"}
                and len(forgotten_reasons) >= 2
            )

            cost_explanation = (
                f"Estimated monthly cost: ₹{float(monthly_dec):,.2f}. "
                f"Estimated annual cost: ₹{float(annual_dec):,.2f} (latest monthly charge × 12)."
                if freq == "monthly"
                else entry["reason"]
            )

            raw_descs = [it.get("description", "") for it in entry["items"]]
            service_category = get_service_category(merchant, raw_descs)
            review_flag = (
                "Review Needed"
                if is_forgotten
                else ("Useful" if user_status == "useful" else ("Reviewed" if user_status == "reviewed" else "Active"))
            )

            record_payload = {
                "merchant": merchant,
                "service_category": service_category,
                "classification": classification,
                "frequency": freq,
                "occurrence_count": entry["occurrence_count"],
                "distinct_months_count": entry["distinct_months_count"],
                "intervals_days": entry["intervals_days"],
                "avg_interval_days": entry["avg_interval_days"],
                "confidence": entry["confidence"],
                "latest_amount": float(latest_dec),
                "monthly_cost": float(monthly_dec),
                "annual_cost": float(annual_dec),
                "previous_annual_cost": float(prev_annual_dec) if prev_annual_dec is not None else None,
                "annual_cost_increase": annual_increase_diff,
                "historical_total": price_info["historical_total"],
                "first_payment_date": entry["first_payment_date"],
                "last_payment_date": entry["last_payment_date"],
                "active_duration_days": entry["active_duration_days"],
                "active_duration_label": entry["active_duration_label"],
                "next_expected_date": entry["next_expected_date"],
                "price_trend": price_info["price_trend"],
                "has_price_increase": price_info["has_price_increase"],
                "increase_count": price_info["increase_count"],
                "previous_price": price_info["previous_price"],
                "current_price": price_info["current_price"],
                "first_price": price_info["first_price"],
                "absolute_increase": price_info["absolute_increase"],
                "percentage_increase": price_info["percentage_increase"],
                "price_change_events": price_info["price_change_events"],
                "historical_progression": price_info["historical_progression"],
                "price_alerts": price_info["price_alerts"],
                "requires_price_review": price_info["requires_price_review"],
                "is_potentially_forgotten": is_forgotten,
                "review_flag": review_flag,
                "forgotten_label": "Potentially Forgotten Subscription" if is_forgotten else None,
                "forgotten_reasons": forgotten_reasons,
                "explanation": f"{entry['reason']} {cost_explanation}".strip(),
                "matched_transactions": price_info["historical_progression"],
                "categories": entry["categories"],
                "user_status": user_status,
                "notes": notes,
                "confirmed_by_user": confirmed_by_user or classification == "confirmed_recurring",
                "dismissed": dismissed,
            }

            if classification in {"confirmed_recurring", "possible_recurring"}:
                update_res = self.rec_col.find_one_and_update(
                    {"user_id": user_id, "merchant": merchant},
                    {
                        "$set": {
                            "estimated_amount": to_decimal128(monthly_dec),
                            "annual_cost": to_decimal128(annual_dec),
                            "frequency": freq,
                            "classification": classification,
                            "occurrence_count": entry["occurrence_count"],
                            "last_detected_date": datetime(
                                entry["items"][-1]["date"].year,
                                entry["items"][-1]["date"].month,
                                entry["items"][-1]["date"].day,
                            ),
                            "has_price_increase": price_info["has_price_increase"],
                            "price_trend": price_info["price_trend"],
                            "updated_at": now,
                        },
                        "$setOnInsert": {
                            "recurring_id": secrets.token_hex(12),
                            "user_id": user_id,
                            "merchant": merchant,
                            "user_status": "unreviewed",
                            "notes": "",
                            "confirmed_by_user": classification == "confirmed_recurring",
                            "dismissed": False,
                        },
                    },
                    upsert=True,
                    return_document=True,
                )
                record_payload["recurring_id"] = update_res["recurring_id"]
                if not dismissed:
                    if classification == "confirmed_recurring":
                        recurring_records.append(record_payload)
                    else:
                        possible_records.append(record_payload)
            elif classification == "irregular_repeated":
                record_payload["recurring_id"] = f"irr_{re.sub(r'[^a-z0-9]', '', merchant.lower())}"
                irregular_records.append(record_payload)

        # Remove stale recurring records that no longer exist in transactions (e.g. after deletion)
        active_merchants = {r["merchant"] for r in recurring_records + possible_records}
        if active_merchants:
            self.rec_col.delete_many(
                {"user_id": user_id, "merchant": {"$nin": list(active_merchants)}, "dismissed": {"$ne": True}}
            )
        else:
            self.rec_col.delete_many({"user_id": user_id})

        recurring_records.sort(key=lambda r: (-int(r["has_price_increase"]), -r["monthly_cost"]))
        possible_records.sort(key=lambda r: -r["monthly_cost"])

        # Summary KPIs (strictly computed from actual records)
        total_monthly = sum((Decimal(str(r["monthly_cost"])) for r in recurring_records), Decimal("0.00"))
        total_annual = sum((Decimal(str(r["annual_cost"])) for r in recurring_records), Decimal("0.00"))
        lifetime_spending = sum((Decimal(str(r["historical_total"])) for r in recurring_records), Decimal("0.00"))
        price_increase_items = [r for r in recurring_records if r["has_price_increase"]]
        total_price_hike_events = sum(r["increase_count"] for r in price_increase_items)
        forgotten_items = [r for r in recurring_records if r["is_potentially_forgotten"]]

        # Feature 2: Duplicate Subscription Detection (Service Category Grouping -> Possible Overlap)
        by_service_cat: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
        for r in recurring_records:
            by_service_cat[r["service_category"]].append(r)

        duplicate_overlaps: List[Dict[str, Any]] = []
        service_category_groups: List[Dict[str, Any]] = []
        for s_cat, grp in sorted(by_service_cat.items(), key=lambda kv: (-len(kv[1]), kv[0])):
            combined_monthly = sum((Decimal(str(x["monthly_cost"])) for x in grp), Decimal("0.00"))
            has_overlap = len(grp) >= 2
            group_payload = {
                "service_category": s_cat,
                "flag": "Possible Overlap" if has_overlap else "Active",
                "has_overlap": has_overlap,
                "message": (
                    "You may be paying for similar services. Review whether you need all of them."
                    if has_overlap
                    else f"1 active service in {s_cat}."
                ),
                "service_count": len(grp),
                "combined_monthly_cost": float(_q2(combined_monthly)),
                "services": [
                    {
                        "recurring_id": x["recurring_id"],
                        "merchant": x["merchant"],
                        "monthly_cost": x["monthly_cost"],
                        "latest_amount": x["latest_amount"],
                        "frequency": x["frequency"],
                        "last_payment_date": x["last_payment_date"],
                    }
                    for x in grp
                ],
            }
            service_category_groups.append(group_payload)
            if has_overlap:
                duplicate_overlaps.append(group_payload)

        # Feature 3: Future Expense Prediction (shared recurring engine: weekly / monthly / yearly)
        today_dt = utc_now().date()
        max_tx_dt: Optional[date] = None
        if txs:
            last_raw = txs[-1]["transaction_date"]
            max_tx_dt = last_raw.date() if isinstance(last_raw, datetime) else date.fromisoformat(str(last_raw)[:10])

        if max_tx_dt is not None and max_tx_dt < (today_dt - timedelta(days=35)):
            anchor_dt = max_tx_dt
            anchor_mode = "latest_statement"
        else:
            anchor_dt = today_dt
            anchor_mode = "today"

        window_end_dt = anchor_dt + timedelta(days=30)
        future_predictions: List[Dict[str, Any]] = []
        predicted_next_30_days = Decimal("0.00")

        for r in recurring_records:
            freq = r["frequency"]
            if freq not in {"weekly", "monthly", "yearly"}:
                continue
            first_d = date.fromisoformat(r["first_payment_date"])
            last_d = date.fromisoformat(r["last_payment_date"])
            anchor_day = first_d.day

            def _step(cur: date) -> date:
                if freq == "weekly":
                    return cur + timedelta(days=7)
                if freq == "yearly":
                    return add_calendar_year(cur, anchor_day=anchor_day)
                return add_calendar_month(cur, anchor_day=anchor_day)

            next_dt = _step(last_d)
            guard = 0
            while next_dt < anchor_dt and guard < 60:
                next_dt = _step(next_dt)
                guard += 1

            days_until = (next_dt - anchor_dt).days
            est_amt_dec = Decimal(str(r["latest_amount"]))
            future_predictions.append(
                {
                    "recurring_id": r["recurring_id"],
                    "payee": r["merchant"],
                    "service_category": r["service_category"],
                    "expected_date": next_dt.isoformat(),
                    "estimated_amount": r["latest_amount"],
                    "frequency": freq,
                    "last_charged_date": r["last_payment_date"],
                    "days_until_due": days_until,
                    "due_within_7_days": 0 <= days_until <= 7,
                }
            )

            # Sum every renewal occurring within the next 30 days (supports weekly multi-occurrence cleanly)
            occ_dt = next_dt
            occ_guard = 0
            while occ_dt <= window_end_dt and occ_guard < 10:
                if occ_dt >= anchor_dt:
                    predicted_next_30_days += est_amt_dec
                occ_dt = _step(occ_dt)
                occ_guard += 1

        future_predictions.sort(key=lambda p: (p["days_until_due"], -p["estimated_amount"]))
        due_7_count = sum(1 for p in future_predictions if p["due_within_7_days"])
        has_sufficient_prediction = len(future_predictions) > 0
        prediction_message = (
            f"{len(future_predictions)} recurring renewal(s) projected from {anchor_dt.isoformat()}."
            if has_sufficient_prediction
            else "Not enough data to predict"
        )

        highest_sub = max(recurring_records, key=lambda r: r["monthly_cost"]) if recurring_records else None
        unnecessary_items = [
            r for r in recurring_records if r["user_status"] == "potentially_unnecessary"
        ]
        default_savings_pool = unnecessary_items if unnecessary_items else forgotten_items
        pot_monthly_savings = sum((Decimal(str(r["monthly_cost"])) for r in default_savings_pool), Decimal("0.00"))
        pot_annual_savings = _q2(pot_monthly_savings * Decimal("12"))

        # Monthly Subscription Expenditure Timeline across all months present
        monthly_timeline_map: Dict[str, Decimal] = defaultdict(lambda: Decimal("0.00"))
        for r in recurring_records:
            for item in r["matched_transactions"]:
                monthly_timeline_map[item["month"]] += Decimal(str(item["amount"]))
        monthly_timeline = [
            {"month": m, "subscription_spend": float(_q2(v))}
            for m, v in sorted(monthly_timeline_map.items())
        ]

        # Uncertain payee similarity clusters
        uncertain_groups = find_uncertain_merchant_groups(merchant_counts)

        # Total Salary / Income comparison if credits exist
        total_income = sum(
            (to_decimal(t["amount"]) for t in txs if t.get("transaction_type") == "credit" and not t.get("is_refund_or_reversal")),
            Decimal("0.00"),
        )
        income_months = max(1, len({t["transaction_date"].strftime("%Y-%m") for t in txs if t.get("transaction_type") == "credit"}))
        avg_monthly_income = _q2(total_income / Decimal(str(income_months))) if total_income > 0 else Decimal("0.00")
        salary_share_pct = (
            float(_q2((total_monthly / avg_monthly_income) * Decimal("100")))
            if avg_monthly_income > 0
            else None
        )

        # Deterministic Smart Financial Insights
        insights: List[Dict[str, Any]] = []
        if recurring_records:
            insights.append(
                {
                    "type": "commitment",
                    "title": "Monthly & Annual Recurring Commitments",
                    "message": (
                        f"You have {len(recurring_records)} confirmed recurring payment(s) totalling "
                        f"₹{float(_q2(total_monthly)):,.2f}/month (estimated ₹{float(_q2(total_annual)):,.2f}/year)."
                    ),
                }
            )
        if salary_share_pct is not None and total_monthly > 0:
            insights.append(
                {
                    "type": "salary_share",
                    "title": "Share of Monthly Inflow",
                    "message": f"Recurring commitments consume ~{salary_share_pct:.1f}% of your average monthly inflow (₹{float(avg_monthly_income):,.0f}).",
                }
            )
        for p in price_increase_items:
            for ev in [e for e in p["price_change_events"] if e["event_type"] == "price_increase"]:
                insights.append(
                    {
                        "type": "price_increase",
                        "title": f"Price Increase · {p['merchant']}",
                        "message": ev["message"],
                    }
                )
        stable_count = sum(1 for r in recurring_records if r["price_trend"] == "stable")
        if stable_count > 0:
            insights.append(
                {
                    "type": "stable",
                    "title": "Stable Recurring Payments",
                    "message": f"{stable_count} recurring payment(s) maintained a stable charge with zero price hikes.",
                }
            )
        if highest_sub:
            insights.append(
                {
                    "type": "highest",
                    "title": "Highest Recurring Expense",
                    "message": (
                        f"{highest_sub['merchant']} is your largest recurring expense at "
                        f"₹{highest_sub['monthly_cost']:,.2f}/month (₹{highest_sub['annual_cost']:,.2f}/year)."
                    ),
                }
            )
        if pot_monthly_savings > 0:
            insights.append(
                {
                    "type": "savings",
                    "title": "Estimated Savings Opportunity",
                    "message": (
                        f"Reviewing {len(default_savings_pool)} flagged/unnecessary subscription(s) could save an estimated "
                        f"₹{float(_q2(pot_monthly_savings)):,.2f}/month (₹{float(pot_annual_savings):,.2f}/year)."
                    ),
                }
            )

        return {
            "demo_mode": self.demo,
            "summary": {
                "total_monthly_commitments": float(_q2(total_monthly)),
                "estimated_annual_cost": float(_q2(total_annual)),
                "lifetime_spending": float(_q2(lifetime_spending)),
                "recurring_count": len(recurring_records),
                "possible_count": len(possible_records),
                "irregular_repeated_count": len(irregular_records),
                "price_increase_subscriptions": len(price_increase_items),
                "price_increase_events_count": total_price_hike_events,
                "potentially_forgotten_count": len(forgotten_items),
                "overlap_group_count": len(duplicate_overlaps),
                "predicted_next_30_days_total": float(_q2(predicted_next_30_days)),
                "due_within_7_days_count": due_7_count,
                "has_sufficient_prediction_data": has_sufficient_prediction,
                "prediction_message": prediction_message,
                "prediction_anchor_date": anchor_dt.isoformat(),
                "prediction_anchor_mode": anchor_mode,
                "highest_recurring_payment": {
                    "merchant": highest_sub["merchant"],
                    "monthly_cost": highest_sub["monthly_cost"],
                    "annual_cost": highest_sub["annual_cost"],
                }
                if highest_sub
                else None,
                "potential_monthly_savings": float(_q2(pot_monthly_savings)),
                "potential_annual_savings": float(pot_annual_savings),
                "salary_share_percent": salary_share_pct,
                "transaction_count": len(txs),
            },
            "recurring_payments": recurring_records,
            "possible_recurring": possible_records,
            "irregular_repeated_spending": irregular_records[:12],
            "price_increase_alerts": [
                {
                    "recurring_id": p["recurring_id"],
                    "merchant": p["merchant"],
                    "first_price": p["first_price"],
                    "previous_price": p["previous_price"],
                    "current_price": p["current_price"],
                    "absolute_increase": p["absolute_increase"],
                    "percentage_increase": p["percentage_increase"],
                    "increase_count": p["increase_count"],
                    "previous_annual_cost": p["previous_annual_cost"],
                    "annual_cost": p["annual_cost"],
                    "annual_cost_increase": p["annual_cost_increase"],
                    "events": [e for e in p["price_change_events"] if e["event_type"] == "price_increase"],
                }
                for p in price_increase_items
            ],
            "duplicate_overlaps": duplicate_overlaps,
            "service_category_groups": service_category_groups,
            "future_predictions": future_predictions,
            "monthly_timeline": monthly_timeline,
            "uncertain_merchant_groups": uncertain_groups,
            "insights": insights,
        }

    def update_review_status(
        self,
        user_id: str,
        recurring_id: str,
        user_status: str,
        notes: Optional[str] = None,
    ) -> Dict[str, Any]:
        update_fields: Dict[str, Any] = {
            "user_status": user_status,
            "updated_at": utc_now(),
        }
        if notes is not None:
            update_fields["notes"] = notes.strip()[:500]
        if user_status in {"reviewed", "useful"}:
            update_fields["confirmed_by_user"] = True

        res = self.rec_col.update_one(
            {"recurring_id": recurring_id, "user_id": user_id},
            {"$set": update_fields},
        )
        if res.matched_count == 0:
            raise NotFoundError("Recurring payment record not found.")
        return {"recurring_id": recurring_id, "user_status": user_status, "notes": update_fields.get("notes")}

    def merge_merchant_alias(
        self,
        user_id: str,
        source_merchant: str,
        target_merchant: str,
    ) -> Dict[str, Any]:
        raw_key = re.sub(r"[^a-z0-9]+", "", source_merchant.lower())
        if not raw_key:
            raise NotFoundError("Invalid source merchant name.")
        self.db.merchant_aliases.update_one(
            {"user_id": user_id, "demo": self.demo, "raw_key": raw_key},
            {
                "$set": {
                    "canonical_merchant": target_merchant.strip()[:60],
                    "source_merchant": source_merchant.strip()[:60],
                    "updated_at": utc_now(),
                }
            },
            upsert=True,
        )
        return self.sync_and_get_intelligence(user_id)

    def calculate_savings_estimate(
        self,
        user_id: str,
        recurring_ids: List[str],
    ) -> Dict[str, Any]:
        intel = self.sync_and_get_intelligence(user_id)
        selected_set = set(recurring_ids)
        selected_items = [r for r in intel["recurring_payments"] if r["recurring_id"] in selected_set]
        monthly = sum((Decimal(str(r["monthly_cost"])) for r in selected_items), Decimal("0.00"))
        annual = _q2(monthly * Decimal("12"))
        return {
            "is_estimate": True,
            "selected_count": len(selected_items),
            "selected_merchants": [
                {
                    "recurring_id": r["recurring_id"],
                    "merchant": r["merchant"],
                    "monthly_cost": r["monthly_cost"],
                    "annual_cost": r["annual_cost"],
                }
                for r in selected_items
            ],
            "potential_monthly_savings": float(_q2(monthly)),
            "potential_annual_savings": float(annual),
            "disclaimer": "Estimates only, based on latest recurring charge × 12; not confirmed cancellations.",
        }
