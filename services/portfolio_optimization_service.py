"""Mean-variance portfolio optimization (Markowitz)."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

import numpy as np
import pandas as pd
from loguru import logger
from scipy.optimize import minimize
from sqlalchemy.orm import Session

from database.portfolio_repository import PortfolioRepository
from services.cache import HISTORY_TTL, market_cache
from services.stock_service import StockService
from utils.helpers import ValidationAppError

TRADING_DAYS = 252
MIN_BARS = 60
MAX_TICKERS = 12
OBJECTIVES = {"max_sharpe", "min_volatility", "target_return"}
VALID_PERIODS = {"3mo", "6mo", "1y", "2y", "5y"}


class PortfolioOptimizationService:
    """Optimize long-only weights from historical daily closes."""

    def __init__(self, db: Session | None = None) -> None:
        self.db = db
        self.stocks = StockService()
        self.repo = PortfolioRepository(db) if db is not None else None

    def optimize(
        self,
        *,
        tickers: list[str] | None = None,
        period: str = "1y",
        risk_free_rate: float = 0.04,
        objective: str = "max_sharpe",
        target_return: float | None = None,
        frontier_points: int = 25,
        use_holdings: bool = False,
    ) -> dict[str, Any]:
        period = (period or "1y").strip().lower()
        if period not in VALID_PERIODS:
            raise ValidationAppError(f"period must be one of: {sorted(VALID_PERIODS)}")

        objective = (objective or "max_sharpe").strip().lower()
        if objective not in OBJECTIVES:
            raise ValidationAppError(
                "objective must be one of: max_sharpe, min_volatility, target_return"
            )
        if not (0.0 <= risk_free_rate <= 0.25):
            raise ValidationAppError("risk_free_rate must be between 0 and 0.25")
        if frontier_points < 5 or frontier_points > 60:
            raise ValidationAppError("frontier_points must be between 5 and 60")

        symbols = self._resolve_tickers(tickers, use_holdings=use_holdings)
        cache_key = (
            f"opt:{','.join(symbols)}:{period}:{risk_free_rate:.4f}:"
            f"{objective}:{target_return}:{frontier_points}"
        )
        cached = market_cache.get(cache_key)
        if cached is not None:
            return cached

        prices = self._load_price_matrix(symbols, period)
        returns = prices.pct_change().dropna(how="any")
        if len(returns) < MIN_BARS:
            raise ValidationAppError(
                f"Need at least {MIN_BARS} aligned daily returns; got {len(returns)}. "
                "Try a longer period or different tickers."
            )

        mu = returns.mean().values * TRADING_DAYS
        cov = returns.cov().values * TRADING_DAYS
        n = len(symbols)

        if objective == "max_sharpe":
            weights = self._maximize_sharpe(mu, cov, risk_free_rate)
        elif objective == "min_volatility":
            weights = self._minimize_volatility(mu, cov)
        else:
            if target_return is None:
                raise ValidationAppError(
                    "target_return is required when objective=target_return "
                    "(annualized decimal, e.g. 0.12 for 12%)"
                )
            if target_return < float(mu.min()) or target_return > float(mu.max()):
                raise ValidationAppError(
                    f"target_return {target_return:.4f} is outside the feasible "
                    f"asset-return range [{float(mu.min()):.4f}, {float(mu.max()):.4f}]"
                )
            weights = self._target_return(mu, cov, target_return)

        port_ret = float(weights @ mu)
        port_vol = float(np.sqrt(weights @ cov @ weights))
        sharpe = (port_ret - risk_free_rate) / port_vol if port_vol > 1e-12 else 0.0

        weight_rows = [
            {
                "ticker": symbols[i],
                "weight": float(weights[i]),
                "weight_percent": float(weights[i] * 100.0),
                "expected_return": float(mu[i]),
                "volatility": float(np.sqrt(cov[i, i])),
            }
            for i in range(n)
        ]
        weight_rows.sort(key=lambda r: r["weight"], reverse=True)

        frontier = self._efficient_frontier(mu, cov, risk_free_rate, frontier_points)
        corr = returns.corr()
        correlation = [
            {
                "ticker_a": symbols[i],
                "ticker_b": symbols[j],
                "correlation": float(corr.iloc[i, j]),
            }
            for i in range(n)
            for j in range(i + 1, n)
        ]

        current = None
        if use_holdings and self.repo is not None:
            current = self._current_portfolio_stats(symbols, mu, cov, risk_free_rate)

        result = {
            "tickers": symbols,
            "period": period,
            "objective": objective,
            "risk_free_rate": risk_free_rate,
            "target_return": target_return,
            "observations": int(len(returns)),
            "weights": weight_rows,
            "expected_return": port_ret,
            "volatility": port_vol,
            "sharpe_ratio": sharpe,
            "efficient_frontier": frontier,
            "correlation": correlation,
            "current_portfolio": current,
            "disclaimer": (
                "Mean-variance optimization uses historical returns only and is not "
                "investment advice. Past performance does not predict future results."
            ),
            "generated_at": datetime.now(timezone.utc),
            "provider": self.stocks.provider.name if hasattr(self.stocks, "provider") else None,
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

        # de-dupe preserving order
        seen: set[str] = set()
        unique: list[str] = []
        for s in symbols:
            if s not in seen:
                seen.add(s)
                unique.append(s)
        symbols = unique

        if len(symbols) < 2:
            raise ValidationAppError(
                "Provide at least 2 tickers (or add 2+ portfolio holdings)."
            )
        if len(symbols) > MAX_TICKERS:
            raise ValidationAppError(f"Optimize at most {MAX_TICKERS} tickers")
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
            if len(bars) < MIN_BARS:
                raise ValidationAppError(
                    f"{symbol} needs at least {MIN_BARS} daily bars; got {len(bars)}"
                )
            frame = pd.DataFrame(bars)
            frame["date"] = pd.to_datetime(frame["date"]).dt.tz_localize(None)
            frame = frame.sort_values("date").drop_duplicates("date")
            series[symbol] = frame.set_index("date")["close"].astype(float)

        prices = pd.DataFrame(series).dropna(how="any")
        if prices.shape[1] < 2:
            raise ValidationAppError("Could not align price history for the selected tickers")
        return prices

    def _maximize_sharpe(
        self, mu: np.ndarray, cov: np.ndarray, risk_free_rate: float
    ) -> np.ndarray:
        n = len(mu)

        def neg_sharpe(w: np.ndarray) -> float:
            ret = float(w @ mu)
            vol = float(np.sqrt(w @ cov @ w))
            if vol < 1e-12:
                return 1e6
            return -(ret - risk_free_rate) / vol

        return self._solve(n, neg_sharpe)

    def _minimize_volatility(self, mu: np.ndarray, cov: np.ndarray) -> np.ndarray:
        n = len(mu)

        def vol(w: np.ndarray) -> float:
            return float(np.sqrt(w @ cov @ w))

        return self._solve(n, vol)

    def _target_return(
        self, mu: np.ndarray, cov: np.ndarray, target_return: float
    ) -> np.ndarray:
        n = len(mu)

        def vol(w: np.ndarray) -> float:
            return float(np.sqrt(w @ cov @ w))

        constraints = (
            {"type": "eq", "fun": lambda w: np.sum(w) - 1.0},
            {"type": "eq", "fun": lambda w: float(w @ mu) - target_return},
        )
        bounds = tuple((0.0, 1.0) for _ in range(n))
        x0 = np.full(n, 1.0 / n)
        result = minimize(
            vol,
            x0,
            method="SLSQP",
            bounds=bounds,
            constraints=constraints,
            options={"maxiter": 500, "ftol": 1e-10},
        )
        if not result.success:
            raise ValidationAppError(
                f"Could not reach target_return={target_return:.4f}: {result.message}"
            )
        weights = np.maximum(result.x, 0.0)
        weights = weights / weights.sum()
        return weights

    def _solve(self, n: int, objective_fn) -> np.ndarray:
        constraints = ({"type": "eq", "fun": lambda w: np.sum(w) - 1.0},)
        bounds = tuple((0.0, 1.0) for _ in range(n))
        x0 = np.full(n, 1.0 / n)
        result = minimize(
            objective_fn,
            x0,
            method="SLSQP",
            bounds=bounds,
            constraints=constraints,
            options={"maxiter": 500, "ftol": 1e-10},
        )
        if not result.success:
            logger.warning("Optimizer warning: {}", result.message)
        weights = np.maximum(result.x, 0.0)
        total = weights.sum()
        if total <= 0:
            raise ValidationAppError("Optimization failed to produce valid weights")
        return weights / total

    def _efficient_frontier(
        self,
        mu: np.ndarray,
        cov: np.ndarray,
        risk_free_rate: float,
        points: int,
    ) -> list[dict[str, float]]:
        lo, hi = float(mu.min()), float(mu.max())
        if hi - lo < 1e-9:
            w = self._minimize_volatility(mu, cov)
            ret = float(w @ mu)
            vol = float(np.sqrt(w @ cov @ w))
            sharpe = (ret - risk_free_rate) / vol if vol > 1e-12 else 0.0
            return [{"expected_return": ret, "volatility": vol, "sharpe_ratio": sharpe}]

        targets = np.linspace(lo, hi, points)
        frontier: list[dict[str, float]] = []
        for target in targets:
            try:
                w = self._target_return(mu, cov, float(target))
            except ValidationAppError:
                continue
            ret = float(w @ mu)
            vol = float(np.sqrt(w @ cov @ w))
            sharpe = (ret - risk_free_rate) / vol if vol > 1e-12 else 0.0
            frontier.append(
                {
                    "expected_return": ret,
                    "volatility": vol,
                    "sharpe_ratio": sharpe,
                }
            )
        frontier.sort(key=lambda p: p["volatility"])
        return frontier

    def _current_portfolio_stats(
        self,
        symbols: list[str],
        mu: np.ndarray,
        cov: np.ndarray,
        risk_free_rate: float,
    ) -> dict[str, Any] | None:
        assert self.repo is not None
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
        total = float(arr.sum())
        if total <= 0:
            return None
        weights = arr / total
        ret = float(weights @ mu)
        vol = float(np.sqrt(weights @ cov @ weights))
        sharpe = (ret - risk_free_rate) / vol if vol > 1e-12 else 0.0
        return {
            "weights": [
                {
                    "ticker": symbols[i],
                    "weight": float(weights[i]),
                    "weight_percent": float(weights[i] * 100.0),
                }
                for i in range(len(symbols))
            ],
            "expected_return": ret,
            "volatility": vol,
            "sharpe_ratio": sharpe,
        }
