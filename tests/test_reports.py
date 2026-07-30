"""Tests for report generation."""

from __future__ import annotations

import os

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

os.environ.setdefault("DATABASE_URL", "sqlite://")
os.environ.setdefault("ALERT_EMAIL_ENABLED", "false")

from database.database import Base  # noqa: E402
from api.schemas_report import ReportFormat, ReportType  # noqa: E402
from api.schemas_portfolio import HoldingCreate  # noqa: E402
from services.portfolio_service import PortfolioService  # noqa: E402
from reports.report_generator import ReportService  # noqa: E402


@pytest.fixture()
def db_session(tmp_path, monkeypatch):
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    TestingSession = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    Base.metadata.create_all(bind=engine)
    session = TestingSession()

    class FakeSettings:
        app_name = "Stock Price Monitor"
        exports_dir = tmp_path

    monkeypatch.setattr("reports.report_generator.get_settings", lambda: FakeSettings())
    try:
        yield session
    finally:
        session.close()


def test_generate_csv_portfolio_report(db_session, monkeypatch):
    monkeypatch.setattr(
        "services.stock_service.StockService.get_quote",
        lambda self, ticker, **kwargs: {
            "ticker": ticker.upper(),
            "name": "T",
            "price": 50.0,
            "previous_close": 49.0,
            "open": 49.5,
            "day_high": 51.0,
            "day_low": 48.0,
            "volume": 100,
            "market_cap": 1e8,
            "change": 1.0,
            "change_percent": 2.0,
            "currency": "USD",
            "exchange": "NMS",
            "fetched_at": "2024-01-01T00:00:00Z",
        },
    )
    monkeypatch.setattr(
        "services.stock_service.StockService.resolve_name",
        lambda self, ticker, **kwargs: "T",
    )
    monkeypatch.setattr(
        "services.stock_service.StockService.get_quotes",
        lambda self, tickers, **kwargs: [
            {
                "ticker": t.upper(),
                "name": "T",
                "price": 50.0,
                "previous_close": 49.0,
                "open": 49.5,
                "day_high": 51.0,
                "day_low": 48.0,
                "volume": 100,
                "market_cap": 1e8,
                "change": 1.0,
                "change_percent": 2.0,
                "currency": "USD",
                "exchange": "NMS",
                "fetched_at": "2024-01-01T00:00:00Z",
            }
            for t in tickers
        ],
    )

    PortfolioService(db_session).add(HoldingCreate(ticker="KO", shares=5, avg_cost=40))
    result = ReportService(db_session).generate(ReportType.PORTFOLIO, ReportFormat.CSV)
    assert result["filename"].endswith(".csv")
    assert result["size_bytes"] > 0


def test_generate_pdf_watchlist_report(db_session, monkeypatch):
    monkeypatch.setattr(
        "services.watchlist_service.WatchlistService.live_quotes",
        lambda self: [
            {
                "ticker": "AAPL",
                "name": "Apple",
                "price": 190.0,
                "change_percent": 1.2,
            }
        ],
    )
    result = ReportService(db_session).generate(ReportType.WATCHLIST, ReportFormat.PDF)
    assert result["filename"].endswith(".pdf")
    assert result["size_bytes"] > 0
