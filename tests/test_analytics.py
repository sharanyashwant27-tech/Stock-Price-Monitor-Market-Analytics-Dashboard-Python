"""Correlation matrix and sector heatmap unit tests (offline)."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import numpy as np
import pytest

from services.analytics_service import MarketAnalyticsService
from utils.helpers import ValidationAppError


def _synthetic_bars(n: int = 90, seed: float = 1.0) -> list[dict]:
    start = datetime(2024, 1, 2, tzinfo=timezone.utc)
    bars = []
    price = 100.0 * seed
    rng = np.random.default_rng(int(seed * 1000))
    for i in range(n):
        price = price * (1.0 + float(rng.normal(0.0005 * seed, 0.01)))
        bars.append(
            {
                "date": start + timedelta(days=i),
                "open": price * 0.995,
                "high": price * 1.01,
                "low": price * 0.99,
                "close": price,
                "volume": 1_000_000 + i * 1000,
            }
        )
    return bars


@pytest.fixture()
def analytics_service(monkeypatch):
    service = MarketAnalyticsService(db=None)
    seeds = {"AAPL": 1.0, "MSFT": 1.05, "GOOGL": 0.95, "JPM": 1.1, "XOM": 0.9}
    sectors = {
        "AAPL": ("Technology", "Consumer Electronics"),
        "MSFT": ("Technology", "Software"),
        "GOOGL": ("Communication Services", "Internet"),
        "JPM": ("Financial Services", "Banks"),
        "XOM": ("Energy", "Oil & Gas"),
    }

    def _fake_history(ticker, period="6mo", interval="1d", include_indicators=False, indicators=None):
        symbol = ticker.upper()
        return {
            "ticker": symbol,
            "period": period,
            "interval": interval,
            "bars": _synthetic_bars(seed=seeds.get(symbol, 1.0)),
            "provider": "mock",
        }

    def _fake_quote(ticker, rich=True, use_cache=True):
        symbol = ticker.upper()
        sector, industry = sectors.get(symbol, ("Unknown", None))
        return {
            "ticker": symbol,
            "name": f"{symbol} Inc",
            "price": 100.0,
            "change_percent": 1.25,
            "sector": sector,
            "industry": industry,
            "market_cap": 1e9,
            "provider": "mock",
        }

    monkeypatch.setattr(service.stocks, "get_history", _fake_history)
    monkeypatch.setattr(service.stocks, "get_quote", _fake_quote)
    return service


def test_correlation_matrix(analytics_service):
    result = analytics_service.correlation_matrix(
        tickers=["AAPL", "MSFT", "GOOGL"],
        period="6mo",
    )
    assert result["tickers"] == ["AAPL", "MSFT", "GOOGL"]
    assert len(result["matrix"]) == 3
    assert len(result["matrix"][0]) == 3
    assert abs(result["matrix"][0][0] - 1.0) < 1e-9
    assert len(result["pairs"]) == 3
    assert result["observations"] >= 40


def test_correlation_rejects_one_ticker(analytics_service):
    with pytest.raises(ValidationAppError):
        analytics_service.correlation_matrix(tickers=["AAPL"])


def test_sector_heatmap(analytics_service):
    result = analytics_service.sector_heatmap(
        tickers=["AAPL", "MSFT", "JPM", "XOM"],
        period="1mo",
        metric="period_return",
    )
    assert len(result["cells"]) == 4
    assert any(s["sector"] == "Technology" for s in result["sectors"])
    tech = next(s for s in result["sectors"] if s["sector"] == "Technology")
    assert tech["ticker_count"] == 2
    assert all(c.get("value") is not None for c in result["cells"])


def test_sector_heatmap_day_change(analytics_service):
    result = analytics_service.sector_heatmap(
        tickers=["AAPL", "JPM"],
        metric="day_change",
        period="1mo",
    )
    assert result["metric"] == "day_change"
    assert abs((result["cells"][0]["day_change"] or 0) - 0.0125) < 1e-9
