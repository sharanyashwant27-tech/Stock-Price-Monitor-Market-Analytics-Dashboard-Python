"""Market data provider interface."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any


class MarketDataProvider(ABC):
    """Abstract market-data backend (Yahoo / Alpha Vantage / Finnhub / etc.)."""

    name: str = "base"
    requires_api_key: bool = False

    @abstractmethod
    def get_quote(self, ticker: str, *, rich: bool = True) -> dict[str, Any]:
        raise NotImplementedError

    def get_quotes(self, tickers: list[str], *, rich: bool = False) -> list[dict[str, Any]]:
        results: list[dict[str, Any]] = []
        for ticker in tickers:
            try:
                results.append(self.get_quote(ticker, rich=rich))
            except Exception:  # noqa: BLE001
                results.append({"ticker": ticker.upper(), "price": None})
        return results

    def search(self, query: str, limit: int = 10) -> list[dict[str, Any]]:
        """Optional symbol search. Default: treat query as a ticker probe."""
        try:
            quote = self.get_quote(query)
            return [
                {
                    "ticker": quote["ticker"],
                    "name": quote.get("name"),
                    "exchange": quote.get("exchange"),
                    "quote_type": "EQUITY",
                }
            ]
        except Exception:  # noqa: BLE001
            return []

    def get_history(
        self,
        ticker: str,
        period: str = "6mo",
        interval: str = "1d",
    ) -> dict[str, Any]:
        """Optional OHLCV history. Raise NotImplementedError if unsupported."""
        raise NotImplementedError(f"{self.name} does not implement history")

    def resolve_name(self, ticker: str) -> str | None:
        try:
            return self.get_quote(ticker).get("name")
        except Exception:  # noqa: BLE001
            return None
