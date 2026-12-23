import csv
import io
from datetime import date
from typing import Any, Dict, List

from pymongo.database import Database

from app.services.statement_parser import extract_tabular_statement
from app.services.statement_service import StatementService
from app.services.subscription_analytics_service import SubscriptionAnalyticsService

DEMO_FILENAME = "vaultsense_f2_judge_demo_200txns.csv"


def generate_demo_csv_text() -> str:
    """
    Generate a deterministic ~200-transaction synthetic bank statement CSV (Date,Payee,Amount)
    spanning Jun–Nov 2026 for Sprintathon F-II ("Where Did My Salary Go?") evaluation.
    Includes:
    - Multiple monthly recurring subscriptions with noisy payee variants
    - Multiple price increases (Netflix: 199 -> 199 -> 249 -> 249 -> 299 -> 299; Spotify: 119 -> 149; Cult.fit: 1499 -> 1799)
    - Price decrease (Adobe Creative Cloud promo reduction)
    - Long-running unreviewed digital services (Potentially Forgotten Subscription)
    - Monthly salary credits (+92000.00)
    - Same-month repeated Swiggy/Zomato clusters (not misclassified as subscriptions)
    - Irregular Uber/Blinkit/BigBasket purchases, one-time purchases, refunds, and duplicates
    """
    rows: List[List[str]] = [["Date", "Payee", "Amount"]]

    # 1. Monthly Salary Credits (Jun - Nov 2026)
    for m in range(6, 12):
        rows.append([f"2026-{m:02d}-01", "NEFT SALARY ACME TECHNOLOGIES", "92000.00"])

    # 2. Netflix - noisy payee variants + TWO price increases (199 -> 249 -> 299)
    netflix_rows = [
        ("2026-06-05", "NETFLIX.COM", "-199.00"),
        ("2026-07-05", "NETFLIX SUBSCRIPTION", "-199.00"),
        ("2026-08-05", "NETFLIX PAYMENT", "-249.00"),
        ("2026-09-05", "NETFLIX INDIA", "-249.00"),
        ("2026-10-05", "NETFLIX.COM AUTOPAY", "-299.00"),
        ("2026-11-05", "NETFLIX SUBSCRIPTION", "-299.00"),
    ]
    rows.extend([[d, p, a] for d, p, a in netflix_rows])

    # 3. Spotify - 1 price increase (119 -> 149)
    spotify_rows = [
        ("2026-06-09", "SPOTIFY INDIA", "-119.00"),
        ("2026-07-09", "SPOTIFY.COM", "-119.00"),
        ("2026-08-09", "SPOTIFY AUTOPAY", "-119.00"),
        ("2026-09-09", "SPOTIFY INDIA", "-149.00"),
        ("2026-10-09", "SPOTIFY SUBSCRIPTION", "-149.00"),
        ("2026-11-09", "SPOTIFY.COM", "-149.00"),
    ]
    rows.extend([[d, p, a] for d, p, a in spotify_rows])

    # 4. Cult.fit - 1 price increase (1499 -> 1799)
    cult_rows = [
        ("2026-06-12", "CULT.FIT MEMBERSHIP", "-1499.00"),
        ("2026-07-12", "CULTFIT AUTOPAY", "-1499.00"),
        ("2026-08-12", "CURE.FIT INDIA", "-1499.00"),
        ("2026-09-12", "CULT.FIT MEMBERSHIP", "-1799.00"),
        ("2026-10-12", "CULTFIT PAYMENT", "-1799.00"),
        ("2026-11-12", "CULT.FIT AUTOPAY", "-1799.00"),
    ]
    rows.extend([[d, p, a] for d, p, a in cult_rows])

    # 5. Amazon Prime (month-end calendar progression 30/31 -> stable)
    prime_rows = [
        ("2026-06-30", "AMAZON PRIME VIDEO", "-299.00"),
        ("2026-07-31", "AMAZON PRIME INDIA", "-299.00"),
        ("2026-08-31", "PRIME VIDEO SUBSCRIPTION", "-299.00"),
        ("2026-09-30", "AMAZON PRIME", "-299.00"),
        ("2026-10-31", "AMAZON PRIME AUTOPAY", "-299.00"),
        ("2026-11-30", "AMAZON PRIME INDIA", "-299.00"),
    ]
    rows.extend([[d, p, a] for d, p, a in prime_rows])

    # 6. YouTube Premium (long-running digital service - triggers Potentially Forgotten)
    yt_rows = [
        ("2026-06-14", "YOUTUBE PREMIUM", "-149.00"),
        ("2026-07-14", "GOOGLE *YOUTUBE INDIA", "-149.00"),
        ("2026-08-14", "YOUTUBE PREMIUM AUTOPAY", "-149.00"),
        ("2026-09-14", "YOUTUBE MUSIC", "-149.00"),
        ("2026-10-14", "YOUTUBE PREMIUM", "-149.00"),
        ("2026-11-14", "YOUTUBE INDIA", "-149.00"),
    ]
    rows.extend([[d, p, a] for d, p, a in yt_rows])

    # 7. JioFiber Broadband (stable utility subscription)
    for m in range(6, 12):
        rows.append([f"2026-{m:02d}-18", "JIOFIBER BILLPAY" if m % 2 == 0 else "JIO FIBER AUTOPAY", "-999.00"])

    # 8. Adobe Creative Cloud (price decrease example: 1675 -> 1399)
    adobe_rows = [
        ("2026-06-21", "ADOBE.COM", "-1675.00"),
        ("2026-07-21", "ADOBE SYSTEMS", "-1675.00"),
        ("2026-08-21", "ADOBE CREATIVE CLOUD", "-1399.00"),
        ("2026-09-21", "ADOBE.COM", "-1399.00"),
        ("2026-10-21", "ADOBE SYSTEMS", "-1399.00"),
        ("2026-11-21", "ADOBE INDIA", "-1399.00"),
    ]
    rows.extend([[d, p, a] for d, p, a in adobe_rows])

    # 9. Google One & Apple Services (additional recurring subscriptions)
    for m in range(6, 12):
        rows.append([f"2026-{m:02d}-24", "GOOGLE ONE STORAGE", "-130.00"])
        rows.append([f"2026-{m:02d}-27", "APPLE SERVICES BILLING", "-199.00"])

    # 10. Irregular / Same-month repeated daily expenses (must NOT be misclassified as subscriptions)
    daily_payees = [
        ("SWIGGY ORDER", -420),
        ("ZOMATO ONLINE", -385),
        ("UBER TRIP", -260),
        ("BLINKIT GROCERIES", -640),
        ("BIGBASKET DAILY", -1150),
        ("STARBUCKS COFFEE", -390),
        ("BLUE TOKAI ROASTERS", -310),
        ("SHELL PETROL PUMP", -1800),
        ("APOLLO PHARMACY", -540),
    ]
    for m in range(6, 12):
        for offset, (payee, base_amt) in enumerate(daily_payees):
            d1 = date(2026, m, 2 + (offset * 2) % 24)
            d2 = date(2026, m, 4 + (offset * 3) % 22)
            rows.append([d1.isoformat(), f"{payee} #{m}{offset}1", f"{base_amt - (m * 7):.2f}"])
            rows.append([d2.isoformat(), f"{payee} #{m}{offset}2", f"{base_amt - (offset * 15):.2f}"])

    # 11. Extra same-month Swiggy cluster + One-time purchases + Refunds + Duplicate row -> ~200 total txns
    extra_rows = [
        ["2026-07-03", "SWIGGY ORDER CLUSTER A", "-310.00"],
        ["2026-07-06", "SWIGGY ORDER CLUSTER B", "-445.00"],
        ["2026-07-10", "SWIGGY ORDER CLUSTER C", "-520.00"],
        ["2026-08-19", "MAKEMYTRIP FLIGHT BOOKING", "-8450.00"],
        ["2026-09-15", "CROMA ELECTRONICS ONE TIME", "-14999.00"],
        ["2026-10-02", "DECATHLON SPORTS GEAR", "-2499.00"],
        ["2026-10-16", "IKEA FURNITURE PURCHASE", "-6790.00"],
        ["2026-11-04", "FLIPKART BIG BILLION ORDER", "-5299.00"],
        ["2026-11-16", "REFUND AMAZON SHOPPING", "1499.00"],
        ["2026-11-19", "REVERSAL ZOMATO FAILED ORDER", "385.00"],
        # Intentional exact duplicate row (dedup engine should skip on confirm)
        ["2026-11-05", "NETFLIX SUBSCRIPTION", "-299.00"],
        ["2026-11-09", "SPOTIFY.COM", "-149.00"],
    ]
    rows.extend(extra_rows)

    # Pad up cleanly to ~200 rows with varied realistic single-occurrence merchants
    pad_idx = 1
    while len(rows) - 1 < 200:
        m = 6 + (pad_idx % 6)
        day = 1 + (pad_idx * 3) % 27
        amt = 180 + (pad_idx * 47) % 1400
        rows.append([f"2026-{m:02d}-{day:02d}", f"LOCAL MERCHANT MART {pad_idx:03d}", f"-{amt:.2f}"])
        pad_idx += 1

    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerows(rows)
    return buf.getvalue()


class DemoDataService:
    def __init__(self, db: Database) -> None:
        self.db = db

    def preview_demo_csv(self) -> Dict[str, Any]:
        csv_text = generate_demo_csv_text()
        content = csv_text.encode("utf-8")
        preview_rows, warnings, _, _ = extract_tabular_statement(content, "csv")
        return {
            "filename": DEMO_FILENAME,
            "is_synthetic": True,
            "total_rows": len(preview_rows),
            "warnings": warnings,
            "csv_sample_lines": csv_text.splitlines()[:16],
            "preview_rows": preview_rows,
        }

    def run_demo_pipeline(self, user_id: str) -> Dict[str, Any]:
        # Reset only isolated demo data before running pipeline (never touches real user records)
        self.reset_demo(user_id)

        csv_text = generate_demo_csv_text()
        content = csv_text.encode("utf-8")

        stmt_service = StatementService(self.db, demo=True)
        extracted_stmt = stmt_service.upload_and_extract(
            user_id=user_id,
            filename=DEMO_FILENAME,
            content=content,
        )
        importable = [
            r for r in extracted_stmt.get("preview_rows", []) if r.get("review_status") != "REJECTED"
        ]
        confirmed_stmt = stmt_service.confirm_statement(
            user_id=user_id,
            statement_id=extracted_stmt["statement_id"],
            candidate_rows=importable,
        )
        intelligence = SubscriptionAnalyticsService(self.db, demo=True).sync_and_get_intelligence(user_id)
        return {
            "statement": confirmed_stmt,
            "intelligence": intelligence,
        }

    def reset_demo(self, user_id: str) -> Dict[str, Any]:
        s_res = self.db.demo_statements.delete_many({"user_id": user_id})
        t_res = self.db.demo_transactions.delete_many({"user_id": user_id})
        r_res = self.db.demo_recurring_payments.delete_many({"user_id": user_id})
        self.db.merchant_aliases.delete_many({"user_id": user_id, "demo": True})
        return {
            "reset": True,
            "deleted_statements": s_res.deleted_count,
            "deleted_transactions": t_res.deleted_count,
            "deleted_recurring": r_res.deleted_count,
        }
