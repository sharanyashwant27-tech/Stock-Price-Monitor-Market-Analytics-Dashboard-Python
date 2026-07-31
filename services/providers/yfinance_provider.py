"""Yahoo Finance provider via yfinance (no API key)."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from typing import Any

import pandas as pd
import yfinance as yf
from loguru import logger

from services.providers.base import MarketDataProvider
from utils.helpers import ExternalServiceError, NotFoundError, ValidationAppError


VALID_PERIODS = {"1d", "5d", "1mo", "3mo", "6mo", "1y", "2y", "5y", "10y", "ytd", "max"}
VALID_INTERVALS = {
    "1m", "2m", "5m", "15m", "30m", "60m", "90m", "1h", "1d", "5d", "1wk", "1mo", "3mo",
}


def safe_float(value: Any) -> float | None:
    try:
        if value is None or (isinstance(value, float) and pd.isna(value)):
            return None
        return float(value)
    except (TypeError, ValueError):
        return None


def safe_int(value: Any) -> int | None:
    try:
        if value is None or (isinstance(value, float) and pd.isna(value)):
            return None
        return int(value)
    except (TypeError, ValueError):
        return None


def _empty_quote(symbol: str) -> dict[str, Any]:
    return {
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
        "sector": None,
        "industry": None,
        "provider": "yfinance",
        "fetched_at": datetime.now(timezone.utc),
    }


def _quote_from_history(symbol: str, hist: pd.DataFrame) -> dict[str, Any]:
    quote = _empty_quote(symbol)
    if hist is None or hist.empty:
        return quote
    if isinstance(hist.columns, pd.MultiIndex):
        hist = hist.copy()
        hist.columns = [c[0] if isinstance(c, tuple) else c for c in hist.columns]

    price = float(hist["Close"].iloc[-1])
    prev = float(hist["Close"].iloc[-2]) if len(hist) > 1 else price
    change = price - prev
    quote.update(
        {
            "price": price,
            "previous_close": prev,
            "open": float(hist["Open"].iloc[-1]),
            "day_high": float(hist["High"].iloc[-1]),
            "day_low": float(hist["Low"].iloc[-1]),
            "volume": (
                int(hist["Volume"].iloc[-1]) if not pd.isna(hist["Volume"].iloc[-1]) else None
            ),
            "change": change,
            "change_percent": (change / prev * 100) if prev else None,
        }
    )
    return quote


class YFinanceProvider(MarketDataProvider):
    name = "yfinance"
    requires_api_key = False

    def get_quote(self, ticker: str, *, rich: bool = True) -> dict[str, Any]:
        """Fetch a quote. rich=False skips slow stock.info (bulk/list paths)."""
        symbol = ticker.strip().upper()
        try:
            stock = yf.Ticker(symbol)
            hist = stock.history(period="5d", auto_adjust=True)
            quote = _quote_from_history(symbol, hist)

            try:
                info = getattr(stock, "fast_info", None)
                if info is not None:
                    quote["price"] = quote["price"] or safe_float(getattr(info, "last_price", None))
                    quote["previous_close"] = quote["previous_close"] or safe_float(
                        getattr(info, "previous_close", None)
                    )
                    quote["open"] = quote["open"] or safe_float(getattr(info, "open", None))
                    quote["day_high"] = quote["day_high"] or safe_float(getattr(info, "day_high", None))
                    quote["day_low"] = quote["day_low"] or safe_float(getattr(info, "day_low", None))
                    quote["volume"] = quote["volume"] or safe_int(getattr(info, "last_volume", None))
                    quote["market_cap"] = safe_float(getattr(info, "market_cap", None))
                    if quote["price"] is not None and quote["previous_close"] is not None:
                        change = quote["price"] - quote["previous_close"]
                        quote["change"] = change
                        quote["change_percent"] = (
                            change / quote["previous_close"] * 100
                            if quote["previous_close"]
                            else None
                        )
            except Exception as exc:  # noqa: BLE001
                logger.debug("fast_info unavailable for {}: {}", symbol, exc)

            if rich:
                try:
                    meta = stock.info or {}
                    quote["name"] = meta.get("shortName") or meta.get("longName")
                    quote["exchange"] = meta.get("exchange")
                    quote["currency"] = meta.get("currency") or quote["currency"]
                    quote["sector"] = meta.get("sector") or meta.get("sectorDisp")
                    quote["industry"] = meta.get("industry") or meta.get("industryDisp")
                    if quote["market_cap"] is None:
                        quote["market_cap"] = safe_float(meta.get("marketCap"))
                    quote["pe_ratio"] = safe_float(meta.get("trailingPE") or meta.get("forwardPE"))
                    dy = safe_float(meta.get("dividendYield"))
                    if dy is not None and dy <= 0.05:
                        dy = dy * 100
                    quote["dividend_yield"] = dy
                    if quote["price"] is None:
                        quote["price"] = safe_float(
                            meta.get("regularMarketPrice") or meta.get("currentPrice")
                        )
                    if quote["previous_close"] is None:
                        quote["previous_close"] = safe_float(
                            meta.get("regularMarketPreviousClose") or meta.get("previousClose")
                        )
                    if quote["price"] is not None and quote["previous_close"] is not None:
                        change = quote["price"] - quote["previous_close"]
                        quote["change"] = change
                        quote["change_percent"] = (
                            change / quote["previous_close"] * 100
                            if quote["previous_close"]
                            else None
                        )
                except Exception as exc:  # noqa: BLE001
                    logger.debug("info unavailable for {}: {}", symbol, exc)

            if quote["price"] is None:
                dl = yf.download(symbol, period="5d", progress=False, auto_adjust=True, threads=False)
                if dl is None or dl.empty:
                    raise NotFoundError(f"No quote data found for ticker '{symbol}'")
                quote = _quote_from_history(symbol, dl)

            quote["fetched_at"] = datetime.now(timezone.utc)
            return quote
        except NotFoundError:
            raise
        except Exception as exc:  # noqa: BLE001
            logger.exception("yfinance quote failed for {}: {}", symbol, exc)
            raise ExternalServiceError(f"Failed to fetch quote for {symbol}: {exc}") from exc

    def get_quotes(self, tickers: list[str], *, rich: bool = False) -> list[dict[str, Any]]:
        """Batch-fetch quotes via one download + parallel light fallback."""
        symbols = [t.strip().upper() for t in tickers if t and t.strip()]
        if not symbols:
            return []
        if len(symbols) == 1:
            try:
                return [self.get_quote(symbols[0], rich=rich)]
            except Exception:  # noqa: BLE001
                return [_empty_quote(symbols[0])]

        by_symbol: dict[str, dict[str, Any]] = {s: _empty_quote(s) for s in symbols}
        try:
            data = yf.download(
                symbols,
                period="5d",
                progress=False,
                auto_adjust=True,
                threads=True,
                group_by="ticker",
            )
            if data is not None and not data.empty and isinstance(data.columns, pd.MultiIndex):
                for symbol in symbols:
                    try:
                        if symbol not in data.columns.get_level_values(0):
                            continue
                        hist = data[symbol].dropna(how="all")
                        if hist is not None and not hist.empty:
                            by_symbol[symbol] = _quote_from_history(symbol, hist)
                    except Exception as exc:  # noqa: BLE001
                        logger.debug("Batch parse failed for {}: {}", symbol, exc)
        except Exception as exc:  # noqa: BLE001
            logger.warning("Batch yf.download failed ({}), using parallel quotes", exc)

        missing = [s for s, q in by_symbol.items() if q.get("price") is None]
        if missing:
            workers = min(8, len(missing))
            with ThreadPoolExecutor(max_workers=workers) as pool:
                futures = {pool.submit(self.get_quote, sym, rich=False): sym for sym in missing}
                for fut in as_completed(futures):
                    sym = futures[fut]
                    try:
                        by_symbol[sym] = fut.result()
                    except Exception as exc:  # noqa: BLE001
                        logger.debug("Parallel quote failed for {}: {}", sym, exc)

        return [by_symbol[s] for s in symbols]

    def search(self, query: str, limit: int = 10) -> list[dict[str, Any]]:
        q = query.strip()
        if not q:
            raise ValidationAppError("Search query cannot be empty")
        try:
            from yfinance import Search

            search = Search(query=q, max_results=limit)
            quotes = getattr(search, "quotes", None) or []
            results = []
            for item in quotes[:limit]:
                ticker = item.get("symbol") or item.get("ticker")
                if ticker:
                    results.append(
                        {
                            "ticker": ticker,
                            "name": item.get("shortname") or item.get("longname"),
                            "exchange": item.get("exchange"),
                            "quote_type": item.get("quoteType"),
                        }
                    )
            if results:
                return results
        except Exception:  # noqa: BLE001
            pass
        return super().search(q, limit=limit)

    def get_history(
        self,
        ticker: str,
        period: str = "6mo",
        interval: str = "1d",
    ) -> dict[str, Any]:
        symbol = ticker.strip().upper()
        if period not in VALID_PERIODS:
            raise ValidationAppError(f"Invalid period. Allowed: {sorted(VALID_PERIODS)}")
        if interval not in VALID_INTERVALS:
            raise ValidationAppError(f"Invalid interval. Allowed: {sorted(VALID_INTERVALS)}")
        try:
            stock = yf.Ticker(symbol)
            hist = stock.history(period=period, interval=interval, auto_adjust=True)
            if hist.empty:
                hist = yf.download(
                    symbol,
                    period=period,
                    interval=interval,
                    progress=False,
                    auto_adjust=True,
                    threads=False,
                )
                if hist is None or hist.empty:
                    raise NotFoundError(f"No historical data for '{symbol}'")
                if isinstance(hist.columns, pd.MultiIndex):
                    hist.columns = [c[0] for c in hist.columns]

            hist = hist.reset_index()
            date_col = (
                "Date"
                if "Date" in hist.columns
                else ("Datetime" if "Datetime" in hist.columns else hist.columns[0])
            )
            bars = []
            for _, row in hist.iterrows():
                bars.append(
                    {
                        "date": pd.Timestamp(row[date_col]).to_pydatetime(),
                        "open": float(row["Open"]),
                        "high": float(row["High"]),
                        "low": float(row["Low"]),
                        "close": float(row["Close"]),
                        "volume": int(row["Volume"]) if not pd.isna(row["Volume"]) else 0,
                    }
                )
            return {
                "ticker": symbol,
                "period": period,
                "interval": interval,
                "bars": bars,
                "provider": self.name,
            }
        except (NotFoundError, ValidationAppError):
            raise
        except Exception as exc:  # noqa: BLE001
            raise ExternalServiceError(f"Failed to fetch history for {symbol}: {exc}") from exc

    def resolve_name(self, ticker: str) -> str | None:
        try:
            quote = self.get_quote(ticker, rich=True)
            return quote.get("name")
        except Exception:  # noqa: BLE001
            return None
