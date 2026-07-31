"""Options chain service unit tests (offline, mocked yfinance)."""

from __future__ import annotations

from datetime import datetime, timezone
from types import SimpleNamespace

import pandas as pd
import pytest

from services.options_service import OptionsService
from utils.helpers import ValidationAppError


def _contracts_frame(side: str = "call") -> pd.DataFrame:
    # ATM around 100
    rows = []
    for i, strike in enumerate([90.0, 95.0, 100.0, 105.0, 110.0]):
        rows.append(
            {
                "contractSymbol": f"TEST{side[0].upper()}{int(strike)}",
                "lastTradeDate": pd.Timestamp("2024-06-01", tz="UTC"),
                "strike": strike,
                "lastPrice": 5.0 - abs(100 - strike) * 0.1,
                "bid": 1.0,
                "ask": 1.2,
                "change": 0.1,
                "percentChange": 2.0,
                "volume": 100 + i * 10,
                "openInterest": 1000 + i * 50,
                "impliedVolatility": 0.25 + i * 0.01,
                "inTheMoney": strike < 100 if side == "call" else strike > 100,
                "contractSize": "REGULAR",
                "currency": "USD",
            }
        )
    return pd.DataFrame(rows)


class _FakeTicker:
    def __init__(self, symbol: str):
        self.symbol = symbol
        self.options = ("2024-06-21", "2024-07-19")
        self.fast_info = SimpleNamespace(last_price=100.0)

    def option_chain(self, expiration: str):
        assert expiration in self.options
        return SimpleNamespace(calls=_contracts_frame("call"), puts=_contracts_frame("put"))

    def history(self, period="1d"):
        return pd.DataFrame({"Close": [100.0]})


@pytest.fixture()
def options_service(monkeypatch):
    service = OptionsService()
    monkeypatch.setattr(
        "services.options_service.yf.Ticker",
        lambda symbol: _FakeTicker(symbol),
    )
    monkeypatch.setattr(
        "services.options_service.market_cache.get",
        lambda *_a, **_k: None,
    )
    monkeypatch.setattr(
        "services.options_service.market_cache.set",
        lambda *_a, **_k: None,
    )
    return service


def test_get_expirations(options_service):
    result = options_service.get_expirations("aapl")
    assert result["ticker"] == "AAPL"
    assert result["expirations"] == ["2024-06-21", "2024-07-19"]
    assert result["underlying_price"] == pytest.approx(100.0)


def test_get_chain_nearest_and_summary(options_service):
    result = options_service.get_chain("AAPL", strike_window=2)
    assert result["expiration"] == "2024-06-21"
    assert result["underlying_price"] == pytest.approx(100.0)
    assert len(result["calls"]) == 5  # all 5 within ±2 of ATM index
    assert result["summary"]["call_volume"] > 0
    assert result["summary"]["put_call_volume_ratio"] is not None
    assert result["summary"]["atm_strike"] == pytest.approx(100.0)
    assert len(result["iv_smile"]) >= 1


def test_get_chain_specific_expiration(options_service):
    result = options_service.get_chain("AAPL", expiration="2024-07-19", strike_window=1)
    assert result["expiration"] == "2024-07-19"
    # ATM 100 ±1 strike → 95,100,105
    assert len(result["calls"]) == 3
    assert all(c["strike"] in {95.0, 100.0, 105.0} for c in result["calls"])


def test_rejects_bad_expiration(options_service):
    with pytest.raises(ValidationAppError):
        options_service.get_chain("AAPL", expiration="2099-01-01")


def test_rejects_empty_ticker(options_service):
    with pytest.raises(ValidationAppError):
        options_service.get_expirations("  ")


def test_no_options_raises(monkeypatch):
    class _Empty:
        options = ()
        fast_info = SimpleNamespace(last_price=10.0)

        def history(self, period="1d"):
            return pd.DataFrame({"Close": [10.0]})

    monkeypatch.setattr("services.options_service.yf.Ticker", lambda _s: _Empty())
    monkeypatch.setattr("services.options_service.market_cache.get", lambda *_a, **_k: None)
    with pytest.raises(ValidationAppError):
        OptionsService().get_expirations("ZZZZ")
