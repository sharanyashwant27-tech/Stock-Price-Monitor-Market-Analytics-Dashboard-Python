"""Stock data service — delegates to the configured market-data provider."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from typing import Any

import yfinance as yf
from loguru import logger

from services.cache import HISTORY_TTL, QUOTE_TTL, SEARCH_TTL, market_cache
from services.indicator_service import compute_indicators
from services.providers import get_fallback_provider, get_provider
from services.providers.yfinance_provider import VALID_INTERVALS, VALID_PERIODS
from utils.helpers import ExternalServiceError, NotFoundError, ValidationAppError


def _blank_quote(ticker: str, provider: str) -> dict[str, Any]:
    return {
        "ticker": ticker.upper(),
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
        "sector": None,
        "industry": None,
        "provider": provider,
        "fetched_at": datetime.now(timezone.utc),
    }


class StockService:
    """Fetch quotes, search, and historical OHLCV data via pluggable providers."""

    def __init__(self) -> None:
        self.provider = get_provider()
        self.fallback = get_fallback_provider()

    def get_quote(self, ticker: str, *, rich: bool = True, use_cache: bool = True) -> dict[str, Any]:
        symbol = ticker.strip().upper()
        cache_key = f"quote:{self.provider.name}:{int(rich)}:{symbol}"
        if use_cache:
            cached = market_cache.get(cache_key)
            if cached is not None:
                return cached

        try:
            quote = self.provider.get_quote(symbol, rich=rich)
        except TypeError:
            # Optional providers may not accept rich=
            quote = self.provider.get_quote(symbol)
        except Exception as exc:  # noqa: BLE001
            if self.provider.name != "yfinance":
                logger.warning(
                    "{} quote failed for {} ({}), falling back to yfinance",
                    self.provider.name,
                    symbol,
                    exc,
                )
                quote = self.fallback.get_quote(symbol, rich=rich)
            else:
                raise

        if use_cache:
            market_cache.set(cache_key, quote, QUOTE_TTL)
        return quote

    def get_quotes(
        self, tickers: list[str], *, rich: bool = False, use_cache: bool = True
    ) -> list[dict[str, Any]]:
        symbols = [t.strip().upper() for t in tickers if t and str(t).strip()]
        if not symbols:
            return []

        results_map: dict[str, dict[str, Any]] = {}
        missing: list[str] = []
        for symbol in symbols:
            cache_key = f"quote:{self.provider.name}:{int(rich)}:{symbol}"
            if use_cache:
                cached = market_cache.get(cache_key)
                if cached is not None:
                    results_map[symbol] = cached
                    continue
            missing.append(symbol)

        if missing:
            try:
                fetched = self.provider.get_quotes(missing, rich=rich)
            except TypeError:
                fetched = self.provider.get_quotes(missing)
            except Exception as exc:  # noqa: BLE001
                logger.warning(
                    "{} batch quotes failed ({}), falling back to yfinance batch",
                    self.provider.name,
                    exc,
                )
                fetched = self.fallback.get_quotes(missing, rich=rich)

            for quote in fetched:
                symbol = quote.get("ticker") or ""
                if not symbol:
                    continue
                results_map[symbol] = quote
                market_cache.set(
                    f"quote:{self.provider.name}:{int(rich)}:{symbol}",
                    quote,
                    QUOTE_TTL,
                )

        return [results_map.get(s) or _blank_quote(s, self.provider.name) for s in symbols]

    def search(self, query: str, limit: int = 10) -> list[dict[str, Any]]:
        q = query.strip()
        if not q:
            raise ValidationAppError("Search query cannot be empty")
        cache_key = f"search:{self.provider.name}:{q.lower()}:{limit}"
        cached = market_cache.get(cache_key)
        if cached is not None:
            return cached
        try:
            results = self.provider.search(q, limit=limit)
            if results:
                market_cache.set(cache_key, results, SEARCH_TTL)
                return results
        except Exception as exc:  # noqa: BLE001
            logger.warning("{} search failed: {}", self.provider.name, exc)
        if self.provider.name != "yfinance":
            results = self.fallback.search(q, limit=limit)
            market_cache.set(cache_key, results, SEARCH_TTL)
            return results
        return []

    def get_history(
        self,
        ticker: str,
        period: str = "6mo",
        interval: str = "1d",
        indicators: list[str] | None = None,
        include_indicators: bool = True,
    ) -> dict[str, Any]:
        symbol = ticker.strip().upper()
        if period not in VALID_PERIODS:
            raise ValidationAppError(f"Invalid period. Allowed: {sorted(VALID_PERIODS)}")
        if interval not in VALID_INTERVALS:
            raise ValidationAppError(f"Invalid interval. Allowed: {sorted(VALID_INTERVALS)}")

        ind_key = ",".join(sorted(indicators or [])) if include_indicators else ""
        cache_key = f"hist:{self.provider.name}:{symbol}:{period}:{interval}:{ind_key}"
        cached = market_cache.get(cache_key)
        if cached is not None:
            return cached

        history: dict[str, Any] | None = None
        try:
            history = self.provider.get_history(symbol, period=period, interval=interval)
        except NotImplementedError:
            history = None
        except Exception as exc:  # noqa: BLE001
            logger.warning("{} history failed for {}: {}", self.provider.name, symbol, exc)
            history = None

        if history is None and self.provider.name != "yfinance":
            history = self.fallback.get_history(symbol, period=period, interval=interval)
        if history is None:
            raise ExternalServiceError(f"Failed to fetch history for {symbol}")

        indicator_data = None
        if include_indicators and history.get("bars"):
            import pandas as pd

            frame = pd.DataFrame(history["bars"]).set_index("date")
            frame = frame.rename(
                columns={
                    "open": "Open",
                    "high": "High",
                    "low": "Low",
                    "close": "Close",
                    "volume": "Volume",
                }
            )
            indicator_data = compute_indicators(frame, indicators)

        result = {
            "ticker": history["ticker"],
            "period": history["period"],
            "interval": history["interval"],
            "bars": history["bars"],
            "indicators": indicator_data,
            "provider": history.get("provider", self.provider.name),
        }
        market_cache.set(cache_key, result, HISTORY_TTL)
        return result

    def resolve_name(self, ticker: str) -> str | None:
        try:
            quote = self.get_quote(ticker, rich=True)
            if quote.get("name"):
                return quote["name"]
        except Exception:  # noqa: BLE001
            pass
        name = self.provider.resolve_name(ticker)
        if name:
            return name
        if self.provider.name != "yfinance":
            return self.fallback.resolve_name(ticker)
        return None

    def convert_currency(
        self,
        amount: float,
        from_currency: str,
        to_currency: str,
    ) -> dict[str, Any]:
        src = from_currency.strip().upper()
        dst = to_currency.strip().upper()
        if amount < 0:
            raise ValidationAppError("Amount must be non-negative")
        if src == dst:
            return {
                "amount": amount,
                "from_currency": src,
                "to_currency": dst,
                "rate": 1.0,
                "converted": amount,
                "pair": f"{src}{dst}",
                "fetched_at": datetime.now(timezone.utc),
            }
        cache_key = f"fx:{src}:{dst}"
        cached_rate = market_cache.get(cache_key)
        if cached_rate is not None:
            rate = float(cached_rate)
            return {
                "amount": amount,
                "from_currency": src,
                "to_currency": dst,
                "rate": rate,
                "converted": amount * rate,
                "pair": f"{src}{dst}=X",
                "fetched_at": datetime.now(timezone.utc),
            }

        pair = f"{src}{dst}=X"
        try:
            hist = yf.Ticker(pair).history(period="5d")
            if hist.empty:
                inv = f"{dst}{src}=X"
                hist = yf.Ticker(inv).history(period="5d")
                if hist.empty:
                    raise NotFoundError(f"No FX rate for {src}/{dst}")
                rate = 1.0 / float(hist["Close"].iloc[-1])
            else:
                rate = float(hist["Close"].iloc[-1])
            market_cache.set(cache_key, rate, QUOTE_TTL)
            return {
                "amount": amount,
                "from_currency": src,
                "to_currency": dst,
                "rate": rate,
                "converted": amount * rate,
                "pair": pair,
                "fetched_at": datetime.now(timezone.utc),
            }
        except (NotFoundError, ValidationAppError):
            raise
        except Exception as exc:  # noqa: BLE001
            raise ExternalServiceError(f"Currency conversion failed: {exc}") from exc

    def compare_stocks(
        self,
        tickers: list[str],
        period: str = "6mo",
        interval: str = "1d",
        normalized: bool = True,
    ) -> dict[str, Any]:
        cleaned = [t.strip().upper() for t in tickers if t.strip()]
        if len(cleaned) < 2:
            raise ValidationAppError("Provide at least two tickers to compare")
        if len(cleaned) > 8:
            raise ValidationAppError("Compare at most 8 tickers")

        series = []
        workers = min(4, len(cleaned))

        def _one(ticker: str) -> dict[str, Any] | None:
            history = self.get_history(
                ticker, period=period, interval=interval, include_indicators=False
            )
            bars = history["bars"]
            if not bars:
                return None
            base = bars[0]["close"] or 1.0
            points = [
                {
                    "date": bar["date"],
                    "value": float((bar["close"] / base * 100.0) if normalized else bar["close"]),
                }
                for bar in bars
            ]
            return {"ticker": ticker, "points": points}

        with ThreadPoolExecutor(max_workers=workers) as pool:
            futures = {pool.submit(_one, t): t for t in cleaned}
            for fut in as_completed(futures):
                item = fut.result()
                if item:
                    series.append(item)

        # Preserve request order
        order = {t: i for i, t in enumerate(cleaned)}
        series.sort(key=lambda s: order.get(s["ticker"], 99))
        return {
            "period": period,
            "interval": interval,
            "series": series,
            "normalized": normalized,
        }
