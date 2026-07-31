"""LSTM forecasting unit tests (offline, mocked history)."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import numpy as np
import pytest

from services.lstm_model import LSTMConfig, MiniLSTM
from services.lstm_service import LSTMForecastService
from utils.helpers import ValidationAppError


def _synthetic_bars(n: int = 180) -> list[dict]:
    start = datetime(2024, 1, 2, tzinfo=timezone.utc)
    bars = []
    price = 100.0
    for i in range(n):
        price = price * (1.0 + (0.0018 if i % 6 else -0.0012))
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
def lstm_service(monkeypatch):
    service = LSTMForecastService()

    def _fake_history(ticker, period="1y", interval="1d", include_indicators=False, indicators=None):
        return {
            "ticker": ticker.upper(),
            "period": period,
            "interval": interval,
            "bars": _synthetic_bars(),
            "provider": "mock",
        }

    monkeypatch.setattr(service.stocks, "get_history", _fake_history)
    monkeypatch.setattr(
        "services.lstm_service.market_cache.get",
        lambda *_a, **_k: None,
    )
    monkeypatch.setattr(
        "services.lstm_service.market_cache.set",
        lambda *_a, **_k: None,
    )
    return service


def test_mini_lstm_learns_simple_sequence():
    # y ≈ last value of sequence
    rng = np.random.default_rng(0)
    n, t = 80, 8
    x = rng.normal(size=(n, t, 1)).astype(float)
    y = x[:, -1, 0] + 0.05
    model = MiniLSTM(
        LSTMConfig(input_size=1, hidden_size=8, epochs=25, batch_size=16, learning_rate=0.02, seed=0)
    )
    losses = model.fit(x, y)
    assert losses[-1] < losses[0]
    pred = model.predict(x[0])
    assert np.isfinite(pred)


def test_lstm_forecast_returns_path(lstm_service):
    result = lstm_service.forecast(
        "AAPL",
        horizon_days=5,
        lookback=15,
        hidden_size=8,
        epochs=15,
    )
    assert result["ticker"] == "AAPL"
    assert result["model"] == "lstm"
    assert len(result["forecast"]) == 5
    assert result["predicted_close"] > 0
    assert result["outlook"] in {"bullish", "bearish", "neutral"}
    assert result["confidence"] >= 0
    assert len(result["training_loss"]) == 15
    assert result["final_train_loss"] is not None


def test_lstm_rejects_bad_params(lstm_service):
    with pytest.raises(ValidationAppError):
        lstm_service.forecast("AAPL", horizon_days=0)
    with pytest.raises(ValidationAppError):
        lstm_service.forecast("AAPL", lookback=2)
    with pytest.raises(ValidationAppError):
        lstm_service.forecast("  ")


def test_lstm_rejects_short_history(monkeypatch):
    service = LSTMForecastService()

    def _short(*_a, **_k):
        return {"ticker": "AAPL", "bars": _synthetic_bars(30), "provider": "mock"}

    monkeypatch.setattr(service.stocks, "get_history", _short)
    monkeypatch.setattr("services.lstm_service.market_cache.get", lambda *_a, **_k: None)
    with pytest.raises(ValidationAppError):
        service.forecast("AAPL", lookback=20, epochs=10)
