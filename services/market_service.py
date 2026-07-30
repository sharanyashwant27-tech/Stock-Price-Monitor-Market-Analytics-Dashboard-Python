"""Market overview service."""

from __future__ import annotations

from datetime import datetime, timezone

from loguru import logger

from services.cache import OVERVIEW_TTL, market_cache
from services.stock_service import StockService


MAJOR_INDICES = [
    {"symbol": "^GSPC", "name": "S&P 500"},
    {"symbol": "^DJI", "name": "Dow Jones"},
    {"symbol": "^IXIC", "name": "NASDAQ"},
    {"symbol": "^RUT", "name": "Russell 2000"},
    {"symbol": "^VIX", "name": "VIX"},
]

# Keep universe modest — scanned via a single batch quote call
SCAN_UNIVERSE = [
    "AAPL",
    "MSFT",
    "GOOGL",
    "AMZN",
    "NVDA",
    "META",
    "TSLA",
    "JPM",
    "V",
    "JNJ",
    "WMT",
    "XOM",
]


class MarketService:
    def __init__(self) -> None:
        self.stocks = StockService()

    def indices(self, *, refresh: bool = False) -> dict:
        """Lightweight indices-only payload for live monitoring."""
        cache_key = "market:indices"
        if refresh:
            market_cache.delete(cache_key)
        else:
            cached = market_cache.get(cache_key)
            if cached is not None:
                return cached

        symbols = [idx["symbol"] for idx in MAJOR_INDICES]
        quotes = {
            q["ticker"]: q
            for q in self.stocks.get_quotes(symbols, rich=False, use_cache=not refresh)
        }
        name_map = {idx["symbol"]: idx["name"] for idx in MAJOR_INDICES}
        indices = []
        for symbol in symbols:
            quote = quotes.get(symbol, {})
            indices.append(
                {
                    "symbol": symbol,
                    "name": name_map.get(symbol, symbol),
                    "price": quote.get("price"),
                    "change": quote.get("change"),
                    "change_percent": quote.get("change_percent"),
                }
            )
        payload = {
            "indices": indices,
            "fetched_at": datetime.now(timezone.utc),
        }
        market_cache.set(cache_key, payload, OVERVIEW_TTL)
        return payload

    def overview(self, *, refresh: bool = False) -> dict:
        cache_key = "market:overview"
        if refresh:
            market_cache.delete(cache_key)
            market_cache.delete("market:indices")
        else:
            cached = market_cache.get(cache_key)
            if cached is not None:
                return cached

        index_symbols = [idx["symbol"] for idx in MAJOR_INDICES]
        all_symbols = index_symbols + SCAN_UNIVERSE
        try:
            quotes = {
                q["ticker"]: q
                for q in self.stocks.get_quotes(
                    all_symbols, rich=False, use_cache=not refresh
                )
            }
        except Exception as exc:  # noqa: BLE001
            logger.exception("Market overview batch failed: {}", exc)
            quotes = {}

        name_map = {idx["symbol"]: idx["name"] for idx in MAJOR_INDICES}
        indices = []
        for symbol in index_symbols:
            quote = quotes.get(symbol, {})
            indices.append(
                {
                    "symbol": symbol,
                    "name": name_map.get(symbol, symbol),
                    "price": quote.get("price"),
                    "change": quote.get("change"),
                    "change_percent": quote.get("change_percent"),
                }
            )

        movers = []
        for ticker in SCAN_UNIVERSE:
            q = quotes.get(ticker) or {}
            if q.get("change_percent") is not None:
                movers.append(
                    {
                        "ticker": q.get("ticker") or ticker,
                        "name": q.get("name"),
                        "price": q.get("price"),
                        "change": q.get("change"),
                        "change_percent": q.get("change_percent"),
                    }
                )

        sorted_movers = sorted(
            movers, key=lambda x: x.get("change_percent") or 0, reverse=True
        )
        gainers = sorted_movers[:5]
        losers = (
            list(reversed(sorted_movers[-5:]))
            if len(sorted_movers) >= 5
            else sorted_movers[::-1]
        )

        payload = {
            "indices": indices,
            "top_gainers": gainers,
            "top_losers": losers,
            "fetched_at": datetime.now(timezone.utc),
            "note": "Gainers/losers scanned from a curated large-cap universe (cached ~90s).",
        }
        market_cache.set(cache_key, payload, OVERVIEW_TTL)
        # Keep indices cache in sync
        market_cache.set(
            "market:indices",
            {"indices": indices, "fetched_at": payload["fetched_at"]},
            OVERVIEW_TTL,
        )
        return payload
