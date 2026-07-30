"""Export portfolio/watchlist/market reports to CSV, Excel, and PDF."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
from loguru import logger
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from sqlalchemy.orm import Session

from config.settings import get_settings
from api.schemas_report import ReportFormat, ReportType
from services.market_service import MarketService
from services.portfolio_service import PortfolioService
from services.watchlist_service import WatchlistService
from utils.helpers import ValidationAppError


class ReportService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.settings = get_settings()
        self.portfolio = PortfolioService(db)
        self.watchlist = WatchlistService(db)
        self.market = MarketService()

    def generate(self, report_type: ReportType, fmt: ReportFormat) -> dict:
        df = self._build_dataframe(report_type)
        stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
        exports = self.settings.exports_dir

        if fmt == ReportFormat.CSV:
            filename = f"{report_type.value}_report_{stamp}.csv"
            path = exports / filename
            df.to_csv(path, index=False)
        elif fmt == ReportFormat.EXCEL:
            filename = f"{report_type.value}_report_{stamp}.xlsx"
            path = exports / filename
            df.to_excel(path, index=False, sheet_name=report_type.value.title())
        elif fmt == ReportFormat.PDF:
            filename = f"{report_type.value}_report_{stamp}.pdf"
            path = exports / filename
            self._write_pdf(path, report_type, df)
        else:
            raise ValidationAppError(f"Unsupported format: {fmt}")

        size = path.stat().st_size
        logger.info("Generated {} report: {}", fmt.value, path)
        return {
            "filename": filename,
            "format": fmt,
            "report_type": report_type,
            "download_path": str(path),
            "generated_at": datetime.now(timezone.utc),
            "size_bytes": size,
        }

    def _build_dataframe(self, report_type: ReportType) -> pd.DataFrame:
        if report_type == ReportType.PORTFOLIO:
            summary = self.portfolio.summary()
            rows = summary["holdings"]
            if not rows:
                return pd.DataFrame(
                    columns=[
                        "ticker",
                        "shares",
                        "avg_cost",
                        "current_price",
                        "market_value",
                        "gain_loss",
                        "gain_loss_percent",
                    ]
                )
            return pd.DataFrame(rows)

        if report_type == ReportType.WATCHLIST:
            quotes = self.watchlist.live_quotes()
            if not quotes:
                return pd.DataFrame(columns=["ticker", "price", "change_percent"])
            return pd.DataFrame(quotes)

        if report_type == ReportType.MARKET:
            overview = self.market.overview()
            rows = []
            for idx in overview["indices"]:
                rows.append({"category": "index", **idx})
            for g in overview["top_gainers"]:
                rows.append({"category": "gainer", "symbol": g.get("ticker"), **g})
            for g in overview["top_losers"]:
                rows.append({"category": "loser", "symbol": g.get("ticker"), **g})
            return pd.DataFrame(rows)

        if report_type in {ReportType.DAILY, ReportType.WEEKLY, ReportType.MONTHLY}:
            return self._period_report(report_type)

        raise ValidationAppError(f"Unsupported report type: {report_type}")

    def _period_report(self, report_type: ReportType) -> pd.DataFrame:
        """Compose a daily/weekly/monthly snapshot from portfolio + watchlist + market."""
        summary = self.portfolio.summary()
        quotes = self.watchlist.live_quotes()
        overview = self.market.overview()
        horizon = report_type.value
        rows: list[dict] = [
            {
                "section": "portfolio_summary",
                "horizon": horizon,
                "total_market_value": summary.get("total_market_value"),
                "total_gain_loss": summary.get("total_gain_loss"),
                "total_gain_loss_percent": summary.get("total_gain_loss_percent"),
                "holdings_count": summary.get("holdings_count"),
            }
        ]
        for h in summary.get("holdings") or []:
            rows.append(
                {
                    "section": "holding",
                    "horizon": horizon,
                    "ticker": h.get("ticker"),
                    "market_value": h.get("market_value"),
                    "gain_loss_percent": h.get("gain_loss_percent"),
                    "day_change_percent": h.get("day_change_percent"),
                }
            )
        for q in quotes:
            rows.append(
                {
                    "section": "watchlist",
                    "horizon": horizon,
                    "ticker": q.get("ticker"),
                    "price": q.get("price"),
                    "change_percent": q.get("change_percent"),
                    "volume": q.get("volume"),
                }
            )
        for idx in overview.get("indices") or []:
            rows.append(
                {
                    "section": "index",
                    "horizon": horizon,
                    "ticker": idx.get("symbol"),
                    "price": idx.get("price"),
                    "change_percent": idx.get("change_percent"),
                }
            )
        return pd.DataFrame(rows)

    def _write_pdf(self, path: Path, report_type: ReportType, df: pd.DataFrame) -> None:
        doc = SimpleDocTemplate(str(path), pagesize=letter)
        styles = getSampleStyleSheet()
        elements: list = [
            Paragraph(f"{self.settings.app_name} — {report_type.value.title()} Report", styles["Title"]),
            Spacer(1, 12),
            Paragraph(
                f"Generated (UTC): {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S')}",
                styles["Normal"],
            ),
            Spacer(1, 18),
        ]

        if df.empty:
            elements.append(Paragraph("No data available.", styles["Normal"]))
        else:
            display = df.copy()
            # Limit columns for readability
            cols = list(display.columns)[:8]
            display = display[cols]
            for col in display.columns:
                display[col] = display[col].apply(
                    lambda v: f"{v:.2f}" if isinstance(v, float) else ("" if v is None else str(v))
                )
            table_data = [cols] + display.values.tolist()
            table = Table(table_data, repeatRows=1)
            table.setStyle(
                TableStyle(
                    [
                        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1e3a5f")),
                        ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                        ("FONTSIZE", (0, 0), (-1, -1), 8),
                        ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f0f4f8")]),
                        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                    ]
                )
            )
            elements.append(table)

        doc.build(elements)
