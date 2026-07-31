"""Market analytics: correlation matrix and sector heatmap."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

import numpy as np
import pandas as pd
from loguru import logger
from sqlalchemy.orm import Session

from services.cache import HISTORY_TTL, QUOTE_TTL, market_cache
from services.stock_service import StockService
from utils.helpers import ValidationAppError

MIN_BARS = 40
MAX_TICKERS = 20
VALID_PERIODS = {"1mo", "3mo", "6mo", "1y", "2y", "5y"}


class MarketAnalyticsService:
    def __init__(self, db: Session | None = None) -> None:
        self.db = db
        self.stocks = StockService()
        self.repo = None
        if db is not None:
            # Lazy import avoids api <-> services circular import via portfolio schemas.
            from database.portfolio_repository import PortfolioRepository

            self.repo = PortfolioRepository(db)

    def correlation_matrix(
        self,
        *,
        tickers: list[str] | None = None,
        use_holdings: bool = False,
        period: str = "6mo",
    ) -> dict[str, Any]:
        period = (period or "6mo").strip().lower()
        if period not in VALID_PERIODS:
            raise ValidationAppError(f"period must be one of: {sorted(VALID_PERIODS)}")

        symbols = self._resolve_tickers(tickers, use_holdings=use_holdings, min_count=2)
        cache_key = f"corr:{','.join(symbols)}:{period}"
        cached = market_cache.get(cache_key)
        if cached is not None:
            return cached

        prices = self._load_price_matrix(symbols, period)
        returns = prices.pct_change().dropna(how="any")
        if len(returns) < MIN_BARS:
            raise ValidationAppError(
                f"Need at least {MIN_BARS} aligned daily returns; got {len(returns)}"
            )

        corr = returns.corr()
        matrix = corr.values.tolist()
        pairs = [
            {
                "ticker_a": symbols[i],
                "ticker_b": symbols[j],
                "correlation": float(corr.iloc[i, j]),
            }
            for i in range(len(symbols))
            for j in range(i + 1, len(symbols))
        ]
        pairs.sort(key=lambda p: abs(p["correlation"]), reverse=True)

        result = {
            "tickers": symbols,
            "period": period,
            "observations": int(len(returns)),
            "matrix": [[float(v) for v in row] for row in matrix],
            "pairs": pairs,
            "avg_correlation": float(np.mean([p["correlation"] for p in pairs])) if pairs else 0.0,
            "disclaimer": (
                "Correlations are computed from historical daily returns and can change quickly."
            ),
            "generated_at": datetime.now(timezone.utc),
            "provider": getattr(getattr(self.stocks, "provider", None), "name", None),
        }
        market_cache.set(cache_key, result, min(HISTORY_TTL, 180.0))
        return result

    def sector_heatmap(
        self,
        *,
        tickers: list[str] | None = None,
        use_holdings: bool = False,
        period: str = "1mo",
        metric: str = "period_return",
    ) -> dict[str, Any]:
        period = (period or "1mo").strip().lower()
        if period not in VALID_PERIODS:
            raise ValidationAppError(f"period must be one of: {sorted(VALID_PERIODS)}")
        metric = (metric or "period_return").strip().lower()
        if metric not in {"period_return", "day_change"}:
            raise ValidationAppError("metric must be period_return or day_change")

        symbols = self._resolve_tickers(tickers, use_holdings=use_holdings, min_count=1)
        cache_key = f"sector_hm:{','.join(symbols)}:{period}:{metric}"
        cached = market_cache.get(cache_key)
        if cached is not None:
            return cached

        prices = self._load_price_matrix(symbols, period)
        cells: list[dict[str, Any]] = []
        for symbol in symbols:
            quote = self.stocks.get_quote(symbol, rich=True, use_cache=True)
            sector = quote.get("sector") or "Unknown"
            industry = quote.get("industry")
            series = prices[symbol].dropna()
            if len(series) < 2:
                period_return = None
            else:
                period_return = float(series.iloc[-1] / series.iloc[0] - 1.0)
            day_change = quote.get("change_percent")
            if day_change is not None:
                day_change = float(day_change) / 100.0
            value = period_return if metric == "period_return" else day_change
            cells.append(
                {
                    "ticker": symbol,
                    "name": quote.get("name"),
                    "sector": sector,
                    "industry": industry,
                    "period_return": period_return,
                    "day_change": day_change,
                    "value": value,
                    "price": quote.get("price"),
                    "market_cap": quote.get("market_cap"),
                }
            )

        # Sector aggregates
        by_sector: dict[str, list[dict[str, Any]]] = {}
        for cell in cells:
            by_sector.setdefault(cell["sector"], []).append(cell)

        sectors = []
        for sector, members in sorted(by_sector.items(), key=lambda kv: kv[0]):
            vals = [m["value"] for m in members if m.get("value") is not None]
            sectors.append(
                {
                    "sector": sector,
                    "ticker_count": len(members),
                    "avg_value": float(np.mean(vals)) if vals else None,
                    "best_ticker": max(
                        members,
                        key=lambda m: m["value"] if m.get("value") is not None else -1e9,
                    )["ticker"],
                    "worst_ticker": min(
                        members,
                        key=lambda m: m["value"] if m.get("value") is not None else 1e9,
                    )["ticker"],
                    "members": members,
                }
            )
        sectors.sort(
            key=lambda s: s["avg_value"] if s["avg_value"] is not None else -1e9,
            reverse=True,
        )

        result = {
            "tickers": symbols,
            "period": period,
            "metric": metric,
            "cells": cells,
            "sectors": sectors,
            "disclaimer": (
                "Sector labels come from the market-data provider when available; "
                "missing sectors are grouped as Unknown."
            ),
            "generated_at": datetime.now(timezone.utc),
            "provider": getattr(getattr(self.stocks, "provider", None), "name", None),
        }
        market_cache.set(cache_key, result, min(QUOTE_TTL, 120.0))
        return result

    def _resolve_tickers(
        self,
        tickers: list[str] | None,
        *,
        use_holdings: bool,
        min_count: int,
    ) -> list[str]:
        symbols: list[str] = []
        if use_holdings:
            if self.repo is None:
                raise ValidationAppError("Database session required to use holdings")
            holdings = self.repo.get_all()
            symbols = [h.symbol.upper() for h in holdings if h.symbol]
        if tickers:
            symbols = [t.strip().upper() for t in tickers if t and str(t).strip()]

        seen: set[str] = set()
        unique: list[str] = []
        for s in symbols:
            if s not in seen:
                seen.add(s)
                unique.append(s)
        symbols = unique

        if len(symbols) < min_count:
            raise ValidationAppError(
                f"Provide at least {min_count} ticker(s) "
                "(or enable use_holdings with enough portfolio holdings)."
            )
        if len(symbols) > MAX_TICKERS:
            raise ValidationAppError(f"Analyze at most {MAX_TICKERS} tickers")
        return symbols

    def _load_price_matrix(self, symbols: list[str], period: str) -> pd.DataFrame:
        series: dict[str, pd.Series] = {}
        for symbol in symbols:
            try:
                history = self.stocks.get_history(
                    symbol,
                    period=period,
                    interval="1d",
                    include_indicators=False,
                )
            except Exception as exc:  # noqa: BLE001
                logger.warning("History failed for {}: {}", symbol, exc)
                raise ValidationAppError(
                    f"Could not load history for {symbol}: {exc}"
                ) from exc
            bars = history.get("bars") or []
            if len(bars) < 5:
                raise ValidationAppError(
                    f"{symbol} needs more daily bars; got {len(bars)}"
                )
            frame = pd.DataFrame(bars)
            frame["date"] = pd.to_datetime(frame["date"]).dt.tz_localize(None)
            frame = frame.sort_values("date").drop_duplicates("date")
            series[symbol] = frame.set_index("date")["close"].astype(float)

        prices = pd.DataFrame(series).dropna(how="any")
        if prices.empty or prices.shape[1] < 1:
            raise ValidationAppError("Could not align price history for the selected tickers")
        return prices
