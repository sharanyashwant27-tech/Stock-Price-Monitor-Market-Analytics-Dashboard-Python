"""Risk analysis unit tests (offline, mocked history)."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import numpy as np
import pytest

from services.risk_service import RiskAnalysisService
from utils.helpers import ValidationAppError


def _synthetic_bars(n: int = 120, seed: float = 1.0, drift: float = 0.0008) -> list[dict]:
    start = datetime(2024, 1, 2, tzinfo=timezone.utc)
    bars = []
    price = 100.0 * seed
    rng = np.random.default_rng(int(seed * 1000))
    for i in range(n):
        price = price * (1.0 + float(rng.normal(drift, 0.012)))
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
def risk_service(monkeypatch):
    service = RiskAnalysisService(db=None)
    seeds = {"AAPL": 1.0, "MSFT": 1.1, "GOOGL": 0.9, "SPY": 1.05}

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


def test_risk_analyze_single_and_multi(risk_service):
    single = risk_service.analyze(tickers=["AAPL"], period="1y", confidence=0.95)
    assert single["tickers"] == ["AAPL"]
    assert single["portfolio"]["volatility"] > 0
    assert single["portfolio"]["var"] >= 0
    assert single["portfolio"]["cvar"] >= single["portfolio"]["var"] - 1e-9
    assert single["portfolio"]["max_drawdown"] <= 0
    assert len(single["drawdown_series"]) > 10
    assert len(single["return_histogram"]) > 0

    multi = risk_service.analyze(
        tickers=["AAPL", "MSFT", "GOOGL"],
        period="1y",
        confidence=0.99,
        benchmark="SPY",
    )
    assert len(multi["assets"]) == 3
    assert abs(sum(w["weight"] for w in multi["weights"]) - 1.0) < 1e-6
    assert multi["portfolio"]["beta"] is not None


def test_risk_custom_weights(risk_service):
    result = risk_service.analyze(
        tickers=["AAPL", "MSFT"],
        weights=[0.7, 0.3],
        confidence=0.95,
    )
    assert abs(result["weights"][0]["weight"] - 0.7) < 1e-9
    assert abs(result["weights"][1]["weight"] - 0.3) < 1e-9


def test_risk_rejects_bad_confidence(risk_service):
    with pytest.raises(ValidationAppError):
        risk_service.analyze(tickers=["AAPL"], confidence=0.97)


def test_risk_rejects_empty_tickers(risk_service):
    with pytest.raises(ValidationAppError):
        risk_service.analyze(tickers=[])
