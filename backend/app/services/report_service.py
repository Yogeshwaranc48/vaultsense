import csv
import io
import secrets
from pathlib import Path
from typing import Any, Dict, List, Optional

import openpyxl
from openpyxl.styles import Font, PatternFill
from pymongo.database import Database
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from app.core.config import get_settings
from app.core.database import utc_now
from app.core.exceptions import NotFoundError
from app.services.analytics_service import AnalyticsService
from app.services.budget_service import BudgetService
from app.services.insight_service import InsightService


class ReportService:
    def __init__(self, db: Database) -> None:
        self.db = db

    def generate_report(
        self,
        user_id: str,
        report_type: str,
        fmt: str,
        month: Optional[str] = None,
        year: Optional[int] = None,
        category: Optional[str] = None,
    ) -> Dict[str, Any]:
        settings = get_settings()
        analytics = AnalyticsService(self.db)
        overview = analytics.get_overview(user_id, month=month, year=year, category=category)
        insights = InsightService(self.db).get_monthly_insights(user_id, month=month)
        budgets = BudgetService(self.db).list_budgets(user_id, month=month or overview["summary"].get("budget_month"))

        report_id = secrets.token_hex(12)
        user_dir = Path(settings.REPORTS_DIR) / user_id
        user_dir.mkdir(parents=True, exist_ok=True)
        file_path = user_dir / f"vaultsense_{report_type}_{report_id}.{fmt}"

        if fmt == "pdf":
            self._write_pdf(file_path, report_type, overview, insights, budgets, month, year, category)
        elif fmt == "xlsx":
            self._write_xlsx(file_path, report_type, overview, insights, budgets)
        else:
            self._write_csv(file_path, report_type, overview, budgets)

        now = utc_now()
        doc = {
            "report_id": report_id,
            "user_id": user_id,
            "report_type": report_type,
            "format": fmt,
            "month": month,
            "year": year,
            "category": category,
            "file_path": str(file_path),
            "summary_snapshot": overview["summary"],
            "created_at": now,
        }
        self.db.financial_reports.insert_one(doc)
        return self._format_report(doc)

    def _write_pdf(
        self,
        file_path: Path,
        report_type: str,
        overview: Dict[str, Any],
        insights: Dict[str, Any],
        budgets: List[Dict[str, Any]],
        month: Optional[str],
        year: Optional[int],
        category: Optional[str],
    ) -> None:
        doc = SimpleDocTemplate(str(file_path), pagesize=A4, title="VaultSense Financial Report")
        styles = getSampleStyleSheet()
        story = []

        period_label = month or (str(year) if year else "All Recorded Periods")
        if category:
            period_label += f" | Category: {category}"

        story.append(Paragraph(f"<b>VAULTSENSE</b> — {report_type.replace('_', ' ').title()} Report", styles["Title"]))
        story.append(Paragraph(f"Period: {period_label} | Generated: {utc_now().strftime('%Y-%m-%d %H:%M UTC')}", styles["Normal"]))
        story.append(Spacer(1, 14))

        s = overview["summary"]
        summary_data = [
            ["Metric", "Value"],
            ["Total Income", f"INR {s['total_income']:,.2f}"],
            ["Total Expenses", f"INR {s['total_expenses']:,.2f}"],
            ["Net Savings", f"INR {s['net_savings']:,.2f}"],
            ["Savings Rate", f"{s['savings_rate']:.1f}%"],
            ["Expense Ratio", f"{s['expense_ratio']:.1f}%"],
            ["Transactions Analysed", str(s["transaction_count"])],
        ]
        t1 = Table(summary_data, colWidths=[220, 220])
        t1.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0F172A")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("PADDING", (0, 0), (-1, -1), 6),
                ]
            )
        )
        story.append(Paragraph("<b>Financial Summary</b>", styles["Heading2"]))
        story.append(t1)
        story.append(Spacer(1, 14))

        if overview["category_breakdown"]:
            cat_rows = [["Category", "Transactions", "Amount (INR)", "Share %"]]
            for c in overview["category_breakdown"]:
                cat_rows.append([c["category"], str(c["count"]), f"{c['amount']:,.2f}", f"{c['percentage']:.1f}%"])
            t2 = Table(cat_rows, colWidths=[170, 90, 110, 70])
            t2.setStyle(
                TableStyle(
                    [
                        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#2F6BFF")),
                        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
                        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                        ("PADDING", (0, 0), (-1, -1), 5),
                    ]
                )
            )
            story.append(Paragraph("<b>Category Distribution</b>", styles["Heading2"]))
            story.append(t2)
            story.append(Spacer(1, 14))

        if budgets:
            b_rows = [["Budget Category", "Limit (INR)", "Spent (INR)", "Utilisation", "Status"]]
            for b in budgets:
                b_rows.append(
                    [
                        b["category"],
                        f"{b['limit_amount']:,.2f}",
                        f"{b['spent_amount']:,.2f}",
                        f"{b['utilisation_percent']:.1f}%",
                        b["alert_level"].replace("_", " ").title(),
                    ]
                )
            t3 = Table(b_rows, colWidths=[130, 85, 85, 70, 70])
            t3.setStyle(
                TableStyle(
                    [
                        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1E293B")),
                        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
                        ("PADDING", (0, 0), (-1, -1), 5),
                    ]
                )
            )
            story.append(Paragraph("<b>Budget Performance</b>", styles["Heading2"]))
            story.append(t3)
            story.append(Spacer(1, 14))

        all_ins = insights.get("positive_insights", []) + insights.get("negative_insights", []) + insights.get("warnings", [])
        if all_ins:
            story.append(Paragraph("<b>Key Insights & Recommendations</b>", styles["Heading2"]))
            for item in all_ins[:6]:
                story.append(Paragraph(f"• <b>{item['title']}:</b> {item['message']}", styles["Normal"]))
            for opp in insights.get("savings_opportunities", [])[:3]:
                story.append(Paragraph(f"• {opp['message']}", styles["Normal"]))

        doc.build(story)

    def _write_xlsx(
        self,
        file_path: Path,
        report_type: str,
        overview: Dict[str, Any],
        insights: Dict[str, Any],
        budgets: List[Dict[str, Any]],
    ) -> None:
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = "Financial Summary"
        header_fill = PatternFill(start_color="0F172A", end_color="0F172A", fill_type="solid")
        header_font = Font(color="FFFFFF", bold=True)

        ws.append(["VaultSense Report", report_type.replace("_", " ").title()])
        ws.append([])
        ws.append(["Metric", "Value"])
        for cell in ws[3]:
            cell.fill = header_fill
            cell.font = header_font

        s = overview["summary"]
        for k, v in [
            ("Total Income (INR)", s["total_income"]),
            ("Total Expenses (INR)", s["total_expenses"]),
            ("Net Savings (INR)", s["net_savings"]),
            ("Savings Rate (%)", s["savings_rate"]),
            ("Expense Ratio (%)", s["expense_ratio"]),
            ("Transaction Count", s["transaction_count"]),
        ]:
            ws.append([k, v])

        ws_cat = wb.create_sheet("Category Breakdown")
        ws_cat.append(["Category", "Count", "Amount (INR)", "Share (%)"])
        for cell in ws_cat[1]:
            cell.fill = header_fill
            cell.font = header_font
        for c in overview["category_breakdown"]:
            ws_cat.append([c["category"], c["count"], c["amount"], c["percentage"]])

        ws_m = wb.create_sheet("Monthly Trends")
        ws_m.append(["Month", "Income (INR)", "Expenses (INR)", "Net Savings (INR)", "Savings Rate (%)"])
        for cell in ws_m[1]:
            cell.fill = header_fill
            cell.font = header_font
        for m in overview["monthly_trends"]:
            ws_m.append([m["month"], m["income"], m["expenses"], m["net_savings"], m["savings_rate"]])

        if budgets:
            ws_b = wb.create_sheet("Budgets")
            ws_b.append(["Category", "Month", "Limit", "Spent", "Remaining", "Utilisation %", "Status"])
            for b in budgets:
                ws_b.append([b["category"], b["month"], b["limit_amount"], b["spent_amount"], b["remaining_amount"], b["utilisation_percent"], b["alert_level"]])

        wb.save(file_path)

    def _write_csv(
        self,
        file_path: Path,
        report_type: str,
        overview: Dict[str, Any],
        budgets: List[Dict[str, Any]],
    ) -> None:
        buf = io.StringIO()
        w = csv.writer(buf)
        w.writerow(["VaultSense Financial Report", report_type])
        s = overview["summary"]
        w.writerow(["Total Income", s["total_income"]])
        w.writerow(["Total Expenses", s["total_expenses"]])
        w.writerow(["Net Savings", s["net_savings"]])
        w.writerow(["Savings Rate %", s["savings_rate"]])
        w.writerow([])
        w.writerow(["Category", "Transactions", "Amount (INR)", "Share %"])
        for c in overview["category_breakdown"]:
            w.writerow([c["category"], c["count"], c["amount"], c["percentage"]])
        if budgets:
            w.writerow([])
            w.writerow(["Budget Category", "Month", "Limit", "Spent", "Utilisation %", "Status"])
            for b in budgets:
                w.writerow([b["category"], b["month"], b["limit_amount"], b["spent_amount"], b["utilisation_percent"], b["alert_level"]])
        file_path.write_text(buf.getvalue(), encoding="utf-8")

    def list_reports(self, user_id: str) -> List[Dict[str, Any]]:
        cursor = self.db.financial_reports.find({"user_id": user_id}).sort("created_at", -1)
        return [self._format_report(d) for d in cursor]

    def get_report_file(self, user_id: str, report_id: str) -> tuple[Path, str, str]:
        doc = self.db.financial_reports.find_one({"report_id": report_id, "user_id": user_id})
        if not doc:
            raise NotFoundError("Report not found.")
        p = Path(doc["file_path"])
        if not p.exists():
            raise NotFoundError("Generated report file no longer exists on disk.")
        media_types = {
            "pdf": "application/pdf",
            "csv": "text/csv",
            "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        }
        return p, media_types.get(doc["format"], "application/octet-stream"), p.name

    @staticmethod
    def _format_report(doc: Dict[str, Any]) -> Dict[str, Any]:
        return {
            "report_id": doc["report_id"],
            "report_type": doc["report_type"],
            "format": doc["format"],
            "month": doc.get("month"),
            "year": doc.get("year"),
            "category": doc.get("category"),
            "summary_snapshot": doc.get("summary_snapshot", {}),
            "created_at": doc["created_at"],
        }
