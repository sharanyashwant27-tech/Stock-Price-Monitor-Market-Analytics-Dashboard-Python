"""Unit tests for market-data provider factory and optional providers."""

from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest

from config.settings import Settings
from services.providers.factory import (
    _build_provider,
    provider_status,
    reset_provider_cache,
)
from services.providers.optional_providers import FinnhubProvider
from services.providers.yfinance_provider import YFinanceProvider
from utils.helpers import ValidationAppError


@pytest.fixture(autouse=True)
def _clear_provider_cache():
    reset_provider_cache()
    yield
    reset_provider_cache()


def test_default_provider_is_yfinance():
    settings = Settings(
        market_data_provider="yfinance",
        alpha_vantage_api_key="",
        finnhub_api_key="",
    )
    provider = _build_provider(settings)
    assert isinstance(provider, YFinanceProvider)
    assert provider.name == "yfinance"
    assert provider.requires_api_key is False


def test_missing_optional_key_falls_back_to_yfinance():
    settings = Settings(market_data_provider="finnhub", finnhub_api_key="")
    provider = _build_provider(settings)
    assert isinstance(provider, YFinanceProvider)


def test_finnhub_selected_when_key_present():
    settings = Settings(market_data_provider="finnhub", finnhub_api_key="test-key")
    provider = _build_provider(settings)
    assert isinstance(provider, FinnhubProvider)
    assert provider.name == "finnhub"


def test_unknown_provider_raises():
    settings = Settings(market_data_provider="not_a_real_provider")
    with pytest.raises(ValidationAppError):
        _build_provider(settings)


def test_provider_status_masks_keys():
    settings = Settings(
        market_data_provider="yfinance",
        finnhub_api_key="secret",
        alpha_vantage_api_key="",
    )
    with patch("services.providers.factory.get_provider", return_value=YFinanceProvider()):
        status = provider_status(settings)
    assert status["active"] == "yfinance"
    assert status["keys_configured"]["finnhub"] is True
    assert status["keys_configured"]["alpha_vantage"] is False
    assert "yfinance" in status["supported"]


def test_finnhub_quote_parses_response():
    provider = FinnhubProvider("test-key")
    quote_payload = {"c": 150.0, "pc": 148.0, "o": 149.0, "h": 151.0, "l": 147.5, "dp": 1.35}
    profile_payload = {"name": "Apple Inc", "exchange": "NASDAQ", "currency": "USD"}

    mock_quote = MagicMock()
    mock_quote.raise_for_status = MagicMock()
    mock_quote.json.return_value = quote_payload

    mock_profile = MagicMock()
    mock_profile.json.return_value = profile_payload

    with patch("services.providers.optional_providers.httpx.Client") as client_cls:
        client = client_cls.return_value.__enter__.return_value
        client.get.side_effect = [mock_quote, mock_profile]
        result = provider.get_quote("aapl")

    assert result["ticker"] == "AAPL"
    assert result["price"] == 150.0
    assert result["name"] == "Apple Inc"
    assert result["provider"] == "finnhub"
