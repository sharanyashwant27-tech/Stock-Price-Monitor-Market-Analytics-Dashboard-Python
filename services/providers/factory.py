"""Factory for selecting the active market-data provider."""

from __future__ import annotations

from functools import lru_cache

from loguru import logger

from config.settings import Settings, get_settings
from services.providers.base import MarketDataProvider
from services.providers.optional_providers import (
    AlphaVantageProvider,
    FinnhubProvider,
    IEXCloudProvider,
    PolygonProvider,
    TwelveDataProvider,
)
from services.providers.yfinance_provider import YFinanceProvider
from utils.helpers import ValidationAppError


SUPPORTED_PROVIDERS = (
    "yfinance",
    "alpha_vantage",
    "finnhub",
    "twelve_data",
    "polygon",
    "iex",
)


def _build_provider(settings: Settings) -> MarketDataProvider:
    choice = (settings.market_data_provider or "yfinance").strip().lower()
    if choice not in SUPPORTED_PROVIDERS:
        raise ValidationAppError(
            f"Unknown MARKET_DATA_PROVIDER '{choice}'. "
            f"Supported: {', '.join(SUPPORTED_PROVIDERS)}"
        )

    if choice == "yfinance":
        return YFinanceProvider()

    key_map = {
        "alpha_vantage": settings.alpha_vantage_api_key,
        "finnhub": settings.finnhub_api_key,
        "twelve_data": settings.twelve_data_api_key,
        "polygon": settings.polygon_api_key,
        "iex": settings.iex_cloud_api_key,
    }
    api_key = (key_map.get(choice) or "").strip()
    if not api_key:
        logger.warning(
            "Provider '{}' selected but API key missing — falling back to yfinance",
            choice,
        )
        return YFinanceProvider()

    if choice == "alpha_vantage":
        return AlphaVantageProvider(api_key)
    if choice == "finnhub":
        return FinnhubProvider(api_key)
    if choice == "twelve_data":
        return TwelveDataProvider(api_key)
    if choice == "polygon":
        return PolygonProvider(api_key)
    if choice == "iex":
        return IEXCloudProvider(api_key, base_url=settings.iex_cloud_base_url)
    return YFinanceProvider()


@lru_cache
def get_provider() -> MarketDataProvider:
    """Return the configured provider (cached)."""
    provider = _build_provider(get_settings())
    logger.info("Market data provider active: {}", provider.name)
    return provider


def get_fallback_provider() -> MarketDataProvider:
    """Always-available Yahoo Finance provider for history/FX fallbacks."""
    return YFinanceProvider()


def provider_status(settings: Settings | None = None) -> dict:
    """Describe configured providers and key availability (keys masked)."""
    cfg = settings or get_settings()
    active = get_provider()
    return {
        "active": active.name,
        "default": "yfinance",
        "requires_api_key": active.requires_api_key,
        "supported": list(SUPPORTED_PROVIDERS),
        "keys_configured": {
            "alpha_vantage": bool(cfg.alpha_vantage_api_key.strip()),
            "finnhub": bool(cfg.finnhub_api_key.strip()),
            "twelve_data": bool(cfg.twelve_data_api_key.strip()),
            "polygon": bool(cfg.polygon_api_key.strip()),
            "iex": bool(cfg.iex_cloud_api_key.strip()),
        },
        "note": "yfinance is used by default and needs no API key.",
    }


def reset_provider_cache() -> None:
    get_provider.cache_clear()
