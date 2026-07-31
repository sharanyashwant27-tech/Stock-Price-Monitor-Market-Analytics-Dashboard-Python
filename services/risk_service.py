"""Historical risk analytics: VaR, CVaR, drawdown, beta, Sharpe/Sortino."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

import numpy as np
import pandas as pd
from loguru import logger
from sqlalchemy.orm import Session

from database.portfolio_repository import PortfolioRepository
from services.cache import HISTORY_TTL, market_cache
from services.stock_service import StockService
from utils.helpers import ValidationAppError

TRADING_DAYS = 252
MIN_BARS = 40
MAX_TICKERS = 12
VALID_PERIODS = {"3mo", "6mo", "1y", "2y", "5y"}
VALID_CONFIDENCE = {0.90, 0.95, 0.99}


class RiskAnalysisService:
    """Compute asset and optional equal/value-weighted portfolio risk metrics."""

    def __init__(self, db: Session | None = None) -> None:
        self.db = db
        self.stocks = StockService()
        self.repo = PortfolioRepository(db) if db is not None else None

    def analyze(
        self,
        *,
        tickers: list[str] | None = None,
        use_holdings: bool = False,
        period: str = "1y",
        confidence: float = 0.95,
        risk_free_rate: float = 0.04,
        benchmark: str = "SPY",
        weights: list[float] | None = None,
    ) -> dict[str, Any]:
        period = (period or "1y").strip().lower()
        if period not in VALID_PERIODS:
            raise ValidationAppError(f"period must be one of: {sorted(VALID_PERIODS)}")

        confidence = float(confidence)
        # allow 0.95-style floats with tiny noise
        matched = min(VALID_CONFIDENCE, key=lambda c: abs(c - confidence))
        if abs(matched - confidence) > 1e-6:
            raise ValidationAppError("confidence must be one of: 0.90, 0.95, 0.99")
        confidence = matched

        if not (0.0 <= risk_free_rate <= 0.25):
            raise ValidationAppError("risk_free_rate must be between 0 and 0.25")

        benchmark = (benchmark or "SPY").strip().upper()
        symbols = self._resolve_tickers(tickers, use_holdings=use_holdings)

        cache_key = (
            f"risk:{','.join(symbols)}:{period}:{confidence}:{risk_free_rate:.4f}:"
            f"{benchmark}:{use_holdings}:{weights}"
        )
        cached = market_cache.get(cache_key)
        if cached is not None:
            return cached

        all_symbols = list(dict.fromkeys([*symbols, benchmark]))
        prices = self._load_price_matrix(all_symbols, period)
        if benchmark not in prices.columns:
            raise ValidationAppError(f"Could not load benchmark history for {benchmark}")

        asset_prices = prices[symbols]
        bench_prices = prices[benchmark]
        asset_returns = asset_prices.pct_change().dropna(how="any")
        bench_returns = bench_prices.pct_change().reindex(asset_returns.index).dropna()
        # align
        common_idx = asset_returns.index.intersection(bench_returns.index)
        asset_returns = asset_returns.loc[common_idx]
        bench_returns = bench_returns.loc[common_idx]
        if len(asset_returns) < MIN_BARS:
            raise ValidationAppError(
                f"Need at least {MIN_BARS} aligned daily returns; got {len(asset_returns)}"
            )

        w = self._resolve_weights(symbols, weights, use_holdings=use_holdings)
        port_returns = (asset_returns * w).sum(axis=1)

        assets = [
            self._asset_metrics(
                symbol,
                asset_prices[symbol],
                asset_returns[symbol],
                bench_returns,
                confidence=confidence,
                risk_free_rate=risk_free_rate,
            )
            for symbol in symbols
        ]

        portfolio = self._series_metrics(
            label="PORTFOLIO",
            prices=(asset_prices * w).sum(axis=1),
            returns=port_returns,
            bench_returns=bench_returns,
            confidence=confidence,
            risk_free_rate=risk_free_rate,
        )
        portfolio["weights"] = [
            {"ticker": symbols[i], "weight": float(w[i]), "weight_percent": float(w[i] * 100)}
            for i in range(len(symbols))
        ]

        # Chart series from portfolio equity
        equity = (1.0 + port_returns).cumprod()
        rolling_peak = equity.cummax()
        drawdown = equity / rolling_peak - 1.0
        rolling_vol = port_returns.rolling(21).std() * np.sqrt(TRADING_DAYS)

        result = {
            "tickers": symbols,
            "benchmark": benchmark,
            "period": period,
            "confidence": confidence,
            "risk_free_rate": risk_free_rate,
            "observations": int(len(asset_returns)),
            "weights": portfolio["weights"],
            "portfolio": portfolio,
            "assets": assets,
            "drawdown_series": [
                {"date": d.to_pydatetime(), "drawdown": float(v)}
                for d, v in drawdown.items()
            ],
            "rolling_volatility_series": [
                {"date": d.to_pydatetime(), "volatility": float(v)}
                for d, v in rolling_vol.dropna().items()
            ],
            "return_histogram": self._histogram(port_returns),
            "var_threshold": float(portfolio["var"]),
            "disclaimer": (
                "Risk metrics are based on historical returns only and are not "
                "investment advice. Past risk does not guarantee future results."
            ),
            "generated_at": datetime.now(timezone.utc),
            "provider": getattr(getattr(self.stocks, "provider", None), "name", None),
        }
        market_cache.set(cache_key, result, min(HISTORY_TTL, 180.0))
        return result

    def _resolve_tickers(
        self, tickers: list[str] | None, *, use_holdings: bool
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

        if len(symbols) < 1:
            raise ValidationAppError(
                "Provide at least 1 ticker (or enable use_holdings with portfolio holdings)."
            )
        if len(symbols) > MAX_TICKERS:
            raise ValidationAppError(f"Analyze at most {MAX_TICKERS} tickers")
        return symbols

    def _resolve_weights(
        self,
        symbols: list[str],
        weights: list[float] | None,
        *,
        use_holdings: bool,
    ) -> np.ndarray:
        n = len(symbols)
        if weights is not None:
            if len(weights) != n:
                raise ValidationAppError("weights length must match tickers length")
            arr = np.array(weights, dtype=float)
            if np.any(arr < 0):
                raise ValidationAppError("weights must be non-negative")
            total = float(arr.sum())
            if total <= 0:
                raise ValidationAppError("weights must sum to a positive value")
            return arr / total

        if use_holdings and self.repo is not None:
            holdings = {h.symbol.upper(): h for h in self.repo.get_all()}
            values = []
            for symbol in symbols:
                h = holdings.get(symbol)
                if not h:
                    values.append(0.0)
                    continue
                quote = self.stocks.get_quote(symbol, rich=False, use_cache=True)
                price = quote.get("price") or h.buy_price
                values.append(float(h.quantity) * float(price))
            arr = np.array(values, dtype=float)
            if float(arr.sum()) > 0:
                return arr / arr.sum()

        return np.full(n, 1.0 / n)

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
            if len(bars) < MIN_BARS:
                raise ValidationAppError(
                    f"{symbol} needs at least {MIN_BARS} daily bars; got {len(bars)}"
                )
            frame = pd.DataFrame(bars)
            frame["date"] = pd.to_datetime(frame["date"]).dt.tz_localize(None)
            frame = frame.sort_values("date").drop_duplicates("date")
            series[symbol] = frame.set_index("date")["close"].astype(float)

        prices = pd.DataFrame(series).dropna(how="any")
        if prices.empty:
            raise ValidationAppError("Could not align price history for the selected tickers")
        return prices

    def _asset_metrics(
        self,
        symbol: str,
        prices: pd.Series,
        returns: pd.Series,
        bench_returns: pd.Series,
        *,
        confidence: float,
        risk_free_rate: float,
    ) -> dict[str, Any]:
        metrics = self._series_metrics(
            label=symbol,
            prices=prices,
            returns=returns,
            bench_returns=bench_returns,
            confidence=confidence,
            risk_free_rate=risk_free_rate,
        )
        metrics["ticker"] = symbol
        return metrics

    def _series_metrics(
        self,
        *,
        label: str,
        prices: pd.Series,
        returns: pd.Series,
        bench_returns: pd.Series,
        confidence: float,
        risk_free_rate: float,
    ) -> dict[str, Any]:
        rets = returns.dropna()
        if len(rets) < 5:
            raise ValidationAppError(f"Insufficient returns for {label}")

        mean_daily = float(rets.mean())
        vol_daily = float(rets.std(ddof=1))
        ann_return = mean_daily * TRADING_DAYS
        ann_vol = vol_daily * np.sqrt(TRADING_DAYS)
        sharpe = (ann_return - risk_free_rate) / ann_vol if ann_vol > 1e-12 else 0.0

        downside = rets[rets < 0]
        downside_std = float(downside.std(ddof=1)) if len(downside) > 1 else 0.0
        ann_downside = downside_std * np.sqrt(TRADING_DAYS)
        sortino = (ann_return - risk_free_rate) / ann_downside if ann_downside > 1e-12 else 0.0

        # Historical VaR / CVaR as positive loss fractions
        alpha = 1.0 - confidence
        var = float(-np.quantile(rets, alpha))
        tail = rets[rets <= -var]
        cvar = float(-tail.mean()) if len(tail) else var

        equity = (1.0 + rets).cumprod()
        peak = equity.cummax()
        dd = equity / peak - 1.0
        max_dd = float(dd.min()) if len(dd) else 0.0
        max_dd_date = dd.idxmin().to_pydatetime() if len(dd) else None

        beta = self._beta(rets, bench_returns)
        total_return = float(prices.iloc[-1] / prices.iloc[0] - 1.0) if len(prices) > 1 else 0.0

        return {
            "label": label,
            "total_return": total_return,
            "expected_return": ann_return,
            "volatility": float(ann_vol),
            "sharpe_ratio": float(sharpe),
            "sortino_ratio": float(sortino),
            "var": var,
            "cvar": cvar,
            "max_drawdown": max_dd,
            "max_drawdown_date": max_dd_date,
            "beta": beta,
            "skewness": float(rets.skew()) if len(rets) > 2 else 0.0,
            "kurtosis": float(rets.kurtosis()) if len(rets) > 3 else 0.0,
            "best_day": float(rets.max()),
            "worst_day": float(rets.min()),
            "positive_days_pct": float((rets > 0).mean() * 100.0),
        }

    def _beta(self, returns: pd.Series, bench_returns: pd.Series) -> float:
        aligned = pd.concat([returns, bench_returns], axis=1, join="inner").dropna()
        if aligned.shape[0] < 10:
            return 0.0
        cov = np.cov(aligned.iloc[:, 0], aligned.iloc[:, 1])[0, 1]
        var_b = float(np.var(aligned.iloc[:, 1], ddof=1))
        if var_b < 1e-16:
            return 0.0
        return float(cov / var_b)

    def _histogram(self, returns: pd.Series, bins: int = 30) -> list[dict[str, float]]:
        values = returns.dropna().values
        if len(values) == 0:
            return []
        counts, edges = np.histogram(values, bins=bins)
        out = []
        for i, count in enumerate(counts):
            out.append(
                {
                    "bin_start": float(edges[i]),
                    "bin_end": float(edges[i + 1]),
                    "count": int(count),
                }
            )
        return out
