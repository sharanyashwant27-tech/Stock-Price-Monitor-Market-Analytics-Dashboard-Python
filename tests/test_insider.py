"""Insider trading service unit tests (offline, mocked DataFrames)."""

from __future__ import annotations

from datetime import datetime, timezone

import pandas as pd
import pytest

from services.insider_service import InsiderService
from utils.helpers import ValidationAppError


class _FakeTicker:
    def __init__(self, symbol: str):
        self.symbol = symbol
        self.insider_transactions = pd.DataFrame(
            [
                {
                    "Shares": 1000.0,
                    "Value": 150000.0,
                    "URL": "https://example.com/1",
                    "Text": "Purchase at price 150",
                    "Insider": "Cook Timothy",
                    "Position": "Chief Executive Officer",
                    "Transaction": "Purchase",
                    "Start Date": pd.Timestamp("2024-06-01"),
                    "Ownership": "D",
                },
                {
                    "Shares": 500.0,
                    "Value": 80000.0,
                    "URL": "https://example.com/2",
                    "Text": "Sale at price 160",
                    "Insider": "Maestri Luca",
                    "Position": "Chief Financial Officer",
                    "Transaction": "Sale",
                    "Start Date": pd.Timestamp("2024-06-15"),
                    "Ownership": "D",
                },
            ]
        )
        self.insider_purchases = pd.DataFrame(
            {
                "": ["Purchases", "Sales", "Net Shares Purchased (Sold)"],
                "Shares": [1000.0, 500.0, 500.0],
                "Trans": [1.0, 1.0, None],
            }
        )
        self.institutional_holders = pd.DataFrame(
            [
                {
                    "Date Reported": pd.Timestamp("2024-03-31"),
                    "Holder": "Vanguard Group Inc",
                    "pctHeld": 0.085,
                    "Shares": 1_000_000_000,
                    "Value": 150_000_000_000,
                    "pctChange": 0.01,
                }
            ]
        )
        self.major_holders = pd.DataFrame(
            {"Value": [0.001, 0.62, 0.63, 5500.0]},
            index=[
                "insidersPercentHeld",
                "institutionsPercentHeld",
                "institutionsFloatPercentHeld",
                "institutionsCount",
            ],
        )
        self.insider_roster_holders = pd.DataFrame(
            [
                {
                    "Name": "Cook Timothy",
                    "Position": "Chief Executive Officer",
                    "URL": "https://example.com/r1",
                    "Most Recent Transaction": "Purchase",
                    "Latest Transaction Date": pd.Timestamp("2024-06-01"),
                    "Shares Owned Directly": 3_000_000.0,
                    "Position Direct Date": pd.Timestamp("2024-06-01"),
                }
            ]
        )


@pytest.fixture()
def insider_service(monkeypatch):
    service = InsiderService()
    monkeypatch.setattr(
        "services.insider_service.yf.Ticker",
        lambda symbol: _FakeTicker(symbol),
    )
    monkeypatch.setattr(
        "services.insider_service.market_cache.get",
        lambda *_a, **_k: None,
    )
    monkeypatch.setattr(
        "services.insider_service.market_cache.set",
        lambda *_a, **_k: None,
    )
    return service


def test_insider_data_parses_all_sections(insider_service):
    result = insider_service.get_insider_data("aapl", limit=50)
    assert result["ticker"] == "AAPL"
    assert len(result["transactions"]) == 2
    assert result["transactions"][0]["side"] == "buy"
    assert result["transactions"][1]["side"] == "sell"
    assert result["summary"]["buy_count"] == 1
    assert result["summary"]["sell_count"] == 1
    assert result["summary"]["net_shares"] == 500.0
    assert result["major_holders"]["institutions_percent_held"] == pytest.approx(0.62)
    assert len(result["institutional_holders"]) == 1
    assert result["institutional_holders"][0]["holder"] == "Vanguard Group Inc"
    assert len(result["insider_roster"]) == 1
    assert len(result["purchases_summary"]) == 3
    assert result["provider"] == "yfinance"


def test_insider_rejects_empty_ticker(insider_service):
    with pytest.raises(ValidationAppError):
        insider_service.get_insider_data("  ")


def test_insider_rejects_bad_limit(insider_service):
    with pytest.raises(ValidationAppError):
        insider_service.get_insider_data("AAPL", limit=0)


def test_insider_empty_raises(monkeypatch):
    class _Empty:
        insider_transactions = pd.DataFrame()
        insider_purchases = pd.DataFrame()
        institutional_holders = pd.DataFrame()
        major_holders = pd.DataFrame()
        insider_roster_holders = pd.DataFrame()

    monkeypatch.setattr("services.insider_service.yf.Ticker", lambda _s: _Empty())
    monkeypatch.setattr("services.insider_service.market_cache.get", lambda *_a, **_k: None)
    with pytest.raises(ValidationAppError):
        InsiderService().get_insider_data("ZZZZ")
