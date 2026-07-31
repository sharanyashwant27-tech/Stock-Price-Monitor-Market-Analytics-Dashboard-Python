"""Portfolio optimization unit tests (offline, mocked history)."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import numpy as np
import pytest

from services.portfolio_optimization_service import PortfolioOptimizationService
from utils.helpers import ValidationAppError


def _synthetic_bars(n: int = 120, seed: float = 1.0) -> list[dict]:
    start = datetime(2024, 1, 2, tzinfo=timezone.utc)
    bars = []
    price = 100.0 * seed
    rng = np.random.default_rng(int(seed * 1000))
    for i in range(n):
        price = price * (1.0 + float(rng.normal(0.0008 * seed, 0.012)))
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
def opt_service(monkeypatch):
    service = PortfolioOptimizationService(db=None)
    seeds = {"AAPL": 1.0, "MSFT": 1.1, "GOOGL": 0.9, "AMZN": 1.2}

    def _fake_history(ticker, period="1y", interval="1d", include_indicators=False, indicators=None):
        symbol = ticker.upper()
        return {
            "ticker": symbol,
            "period": period,
            "interval": interval,
            "bars": _synthetic_bars(seed=seeds.get(symbol, 1.0)),
            "provider": "mock",
        }

    monkeypatch.setattr(service.stocks, "get_history", _fake_history)
    return service


def test_max_sharpe_optimization(opt_service):
    result = opt_service.optimize(
        tickers=["AAPL", "MSFT", "GOOGL"],
        period="1y",
        objective="max_sharpe",
        frontier_points=12,
    )
    assert set(result["tickers"]) == {"AAPL", "MSFT", "GOOGL"}
    assert abs(sum(w["weight"] for w in result["weights"]) - 1.0) < 1e-6
    assert all(w["weight"] >= -1e-9 for w in result["weights"])
    assert result["volatility"] > 0
    assert len(result["efficient_frontier"]) >= 3
    assert result["sharpe_ratio"] is not None


def test_min_volatility_optimization(opt_service):
    result = opt_service.optimize(
        tickers=["AAPL", "MSFT", "AMZN"],
        objective="min_volatility",
        frontier_points=10,
    )
    assert result["objective"] == "min_volatility"
    assert result["expected_return"] is not None


def test_target_return_optimization(opt_service):
    base = opt_service.optimize(
        tickers=["AAPL", "MSFT", "GOOGL"],
        objective="max_sharpe",
        frontier_points=8,
    )
    # Pick a mid frontier return as a feasible target
    mid = base["efficient_frontier"][len(base["efficient_frontier"]) // 2]["expected_return"]
    result = opt_service.optimize(
        tickers=["AAPL", "MSFT", "GOOGL"],
        objective="target_return",
        target_return=mid,
        frontier_points=8,
    )
    assert abs(result["expected_return"] - mid) < 0.05


def test_optimize_rejects_single_ticker(opt_service):
    with pytest.raises(ValidationAppError):
        opt_service.optimize(tickers=["AAPL"])


def test_optimize_rejects_bad_objective(opt_service):
    with pytest.raises(ValidationAppError):
        opt_service.optimize(tickers=["AAPL", "MSFT"], objective="magic")
