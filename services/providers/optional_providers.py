"""Optional HTTP-based market data providers (API key required)."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

import httpx
from loguru import logger

from services.providers.base import MarketDataProvider
from utils.helpers import ExternalServiceError, NotFoundError, ValidationAppError


def _empty_quote(symbol: str, **extra: Any) -> dict[str, Any]:
    base = {
        "ticker": symbol,
        "name": None,
        "price": None,
        "previous_close": None,
        "open": None,
        "day_high": None,
        "day_low": None,
        "volume": None,
        "market_cap": None,
        "pe_ratio": None,
        "dividend_yield": None,
        "change": None,
        "change_percent": None,
        "currency": "USD",
        "exchange": None,
        "fetched_at": datetime.now(timezone.utc),
    }
    base.update(extra)
    return base


class AlphaVantageProvider(MarketDataProvider):
    name = "alpha_vantage"
    requires_api_key = True

    def __init__(self, api_key: str) -> None:
        self.api_key = api_key

    def get_quote(self, ticker: str, *, rich: bool = True) -> dict[str, Any]:
        symbol = ticker.strip().upper()
        url = "https://www.alphavantage.co/query"
        params = {"function": "GLOBAL_QUOTE", "symbol": symbol, "apikey": self.api_key}
        try:
            with httpx.Client(timeout=30.0) as client:
                response = client.get(url, params=params)
            response.raise_for_status()
            data = response.json().get("Global Quote") or {}
            if not data:
                raise NotFoundError(f"Alpha Vantage: no quote for {symbol}")
            price = float(data.get("05. price"))
            prev = float(data.get("08. previous close") or price)
            change = float(data.get("09. change") or (price - prev))
            change_pct = data.get("10. change percent", "0").replace("%", "")
            return {
                **_empty_quote(symbol),
                "price": price,
                "previous_close": prev,
                "open": float(data["02. open"]) if data.get("02. open") else None,
                "day_high": float(data["03. high"]) if data.get("03. high") else None,
                "day_low": float(data["04. low"]) if data.get("04. low") else None,
                "volume": int(float(data["06. volume"])) if data.get("06. volume") else None,
                "change": change,
                "change_percent": float(change_pct) if change_pct else None,
                "provider": self.name,
            }
        except (NotFoundError, ValidationAppError):
            raise
        except Exception as exc:  # noqa: BLE001
            logger.exception("Alpha Vantage quote failed: {}", exc)
            raise ExternalServiceError(f"Alpha Vantage error: {exc}") from exc


class FinnhubProvider(MarketDataProvider):
    name = "finnhub"
    requires_api_key = True

    def __init__(self, api_key: str) -> None:
        self.api_key = api_key

    def get_quote(self, ticker: str, *, rich: bool = True) -> dict[str, Any]:
        symbol = ticker.strip().upper()
        try:
            with httpx.Client(timeout=30.0) as client:
                quote = client.get(
                    "https://finnhub.io/api/v1/quote",
                    params={"symbol": symbol, "token": self.api_key},
                )
                quote.raise_for_status()
                data = quote.json()
                profile = client.get(
                    "https://finnhub.io/api/v1/stock/profile2",
                    params={"symbol": symbol, "token": self.api_key},
                ).json()
            price = data.get("c")
            if price in (None, 0):
                raise NotFoundError(f"Finnhub: no quote for {symbol}")
            prev = data.get("pc") or price
            return {
                **_empty_quote(symbol),
                "name": profile.get("name"),
                "price": float(price),
                "previous_close": float(prev) if prev else None,
                "open": float(data["o"]) if data.get("o") else None,
                "day_high": float(data["h"]) if data.get("h") else None,
                "day_low": float(data["l"]) if data.get("l") else None,
                "change": float(data["d"]) if data.get("d") is not None else None,
                "change_percent": float(data["dp"]) if data.get("dp") is not None else None,
                "currency": profile.get("currency") or "USD",
                "exchange": profile.get("exchange"),
                "market_cap": float(profile["marketCapitalization"]) * 1_000_000
                if profile.get("marketCapitalization")
                else None,
                "provider": self.name,
            }
        except (NotFoundError, ValidationAppError):
            raise
        except Exception as exc:  # noqa: BLE001
            raise ExternalServiceError(f"Finnhub error: {exc}") from exc

    def search(self, query: str, limit: int = 10) -> list[dict[str, Any]]:
        try:
            with httpx.Client(timeout=30.0) as client:
                response = client.get(
                    "https://finnhub.io/api/v1/search",
                    params={"q": query, "token": self.api_key},
                )
                response.raise_for_status()
                results = response.json().get("result") or []
            out = []
            for item in results[:limit]:
                if item.get("symbol"):
                    out.append(
                        {
                            "ticker": item["symbol"],
                            "name": item.get("description"),
                            "exchange": None,
                            "quote_type": item.get("type"),
                        }
                    )
            return out
        except Exception as exc:  # noqa: BLE001
            logger.warning("Finnhub search failed: {}", exc)
            return super().search(query, limit=limit)


class TwelveDataProvider(MarketDataProvider):
    name = "twelve_data"
    requires_api_key = True

    def __init__(self, api_key: str) -> None:
        self.api_key = api_key

    def get_quote(self, ticker: str, *, rich: bool = True) -> dict[str, Any]:
        symbol = ticker.strip().upper()
        try:
            with httpx.Client(timeout=30.0) as client:
                response = client.get(
                    "https://api.twelvedata.com/quote",
                    params={"symbol": symbol, "apikey": self.api_key},
                )
                response.raise_for_status()
                data = response.json()
            if data.get("status") == "error" or "close" not in data:
                raise NotFoundError(data.get("message") or f"Twelve Data: no quote for {symbol}")
            price = float(data["close"])
            prev = float(data.get("previous_close") or price)
            return {
                **_empty_quote(symbol),
                "name": data.get("name"),
                "price": price,
                "previous_close": prev,
                "open": float(data["open"]) if data.get("open") else None,
                "day_high": float(data["high"]) if data.get("high") else None,
                "day_low": float(data["low"]) if data.get("low") else None,
                "volume": int(float(data["volume"])) if data.get("volume") else None,
                "change": float(data["change"]) if data.get("change") is not None else price - prev,
                "change_percent": float(data["percent_change"])
                if data.get("percent_change") is not None
                else None,
                "exchange": data.get("exchange"),
                "currency": data.get("currency") or "USD",
                "provider": self.name,
            }
        except (NotFoundError, ValidationAppError):
            raise
        except Exception as exc:  # noqa: BLE001
            raise ExternalServiceError(f"Twelve Data error: {exc}") from exc


class PolygonProvider(MarketDataProvider):
    name = "polygon"
    requires_api_key = True

    def __init__(self, api_key: str) -> None:
        self.api_key = api_key

    def get_quote(self, ticker: str, *, rich: bool = True) -> dict[str, Any]:
        symbol = ticker.strip().upper()
        try:
            with httpx.Client(timeout=30.0) as client:
                response = client.get(
                    f"https://api.polygon.io/v2/aggs/ticker/{symbol}/prev",
                    params={"adjusted": "true", "apiKey": self.api_key},
                )
                response.raise_for_status()
                payload = response.json()
            results = payload.get("results") or []
            if not results:
                raise NotFoundError(f"Polygon: no quote for {symbol}")
            bar = results[0]
            price = float(bar.get("c"))
            open_px = float(bar.get("o")) if bar.get("o") is not None else None
            return {
                **_empty_quote(symbol),
                "price": price,
                "previous_close": price,
                "open": open_px,
                "day_high": float(bar["h"]) if bar.get("h") is not None else None,
                "day_low": float(bar["l"]) if bar.get("l") is not None else None,
                "volume": int(bar["v"]) if bar.get("v") is not None else None,
                "change": (price - open_px) if open_px is not None else None,
                "change_percent": ((price - open_px) / open_px * 100) if open_px else None,
                "provider": self.name,
            }
        except (NotFoundError, ValidationAppError):
            raise
        except Exception as exc:  # noqa: BLE001
            raise ExternalServiceError(f"Polygon error: {exc}") from exc


class IEXCloudProvider(MarketDataProvider):
    """IEX Cloud compatible quote endpoint (token required)."""

    name = "iex"
    requires_api_key = True

    def __init__(self, api_key: str, base_url: str = "https://cloud.iexapis.com/stable") -> None:
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")

    def get_quote(self, ticker: str, *, rich: bool = True) -> dict[str, Any]:
        symbol = ticker.strip().upper()
        try:
            with httpx.Client(timeout=30.0) as client:
                response = client.get(
                    f"{self.base_url}/stock/{symbol}/quote",
                    params={"token": self.api_key},
                )
                response.raise_for_status()
                data = response.json()
            price = data.get("latestPrice")
            if price is None:
                raise NotFoundError(f"IEX Cloud: no quote for {symbol}")
            prev = data.get("previousClose") or price
            return {
                **_empty_quote(symbol),
                "name": data.get("companyName"),
                "price": float(price),
                "previous_close": float(prev) if prev is not None else None,
                "open": float(data["open"]) if data.get("open") is not None else None,
                "day_high": float(data["high"]) if data.get("high") is not None else None,
                "day_low": float(data["low"]) if data.get("low") is not None else None,
                "volume": int(data["latestVolume"]) if data.get("latestVolume") is not None else None,
                "market_cap": float(data["marketCap"]) if data.get("marketCap") is not None else None,
                "pe_ratio": float(data["peRatio"]) if data.get("peRatio") is not None else None,
                "change": float(data["change"]) if data.get("change") is not None else None,
                "change_percent": float(data["changePercent"]) * 100
                if data.get("changePercent") is not None
                else None,
                "currency": data.get("currency") or "USD",
                "exchange": data.get("primaryExchange"),
                "provider": self.name,
            }
        except (NotFoundError, ValidationAppError):
            raise
        except Exception as exc:  # noqa: BLE001
            raise ExternalServiceError(f"IEX Cloud error: {exc}") from exc
