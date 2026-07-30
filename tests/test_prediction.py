"""AI price prediction unit tests (offline, mocked history)."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

from services.prediction_service import PredictionService
from utils.helpers import ValidationAppError


def _synthetic_bars(n: int = 160) -> list[dict]:
    start = datetime(2024, 1, 2, tzinfo=timezone.utc)
    bars = []
    price = 100.0
    for i in range(n):
        price = price * (1.0 + (0.002 if i % 7 else -0.0015))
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
def prediction_service(monkeypatch):
    service = PredictionService()

    def _fake_history(ticker, period="1y", interval="1d", include_indicators=False, indicators=None):
        return {
            "ticker": ticker.upper(),
            "period": period,
            "interval": interval,
            "bars": _synthetic_bars(),
            "provider": "mock",
        }

    monkeypatch.setattr(service.stocks, "get_history", _fake_history)
    return service


def test_predict_returns_forecast(prediction_service):
    result = prediction_service.predict("AAPL", horizon_days=5, model="ridge")
    assert result["ticker"] == "AAPL"
    assert len(result["forecast"]) == 5
    assert result["predicted_close"] > 0
    assert result["outlook"] in {"bullish", "bearish", "neutral"}
    assert "metrics" in result
    assert result["confidence"] >= 0


def test_predict_rejects_short_horizon_bounds(prediction_service):
    with pytest.raises(ValidationAppError):
        prediction_service.predict("AAPL", horizon_days=0)
    with pytest.raises(ValidationAppError):
        prediction_service.predict("AAPL", horizon_days=40)

