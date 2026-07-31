"""Options chain data via yfinance."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

import pandas as pd
import yfinance as yf
from loguru import logger

from services.cache import HISTORY_TTL, market_cache
from utils.helpers import ExternalServiceError, ValidationAppError


class OptionsService:
    """Fetch and normalize options chains for a ticker."""

    def get_expirations(self, ticker: str) -> dict[str, Any]:
        symbol = self._normalize_ticker(ticker)
        cache_key = f"options:exp:{symbol}"
        cached = market_cache.get(cache_key)
        if cached is not None:
            return cached

        try:
            stock = yf.Ticker(symbol)
            expirations = [str(e) for e in (stock.options or [])]
        except Exception as exc:  # noqa: BLE001
            logger.exception("Options expirations failed for {}: {}", symbol, exc)
            raise ExternalServiceError(
                f"Failed to fetch options expirations for {symbol}: {exc}"
            ) from exc

        if not expirations:
            raise ValidationAppError(f"No options expirations found for '{symbol}'")

        result = {
            "ticker": symbol,
            "expirations": expirations,
            "underlying_price": self._underlying_price(stock),
            "generated_at": datetime.now(timezone.utc),
            "provider": "yfinance",
        }
        market_cache.set(cache_key, result, min(HISTORY_TTL, 120.0))
        return result

    def get_chain(
        self,
        ticker: str,
        *,
        expiration: str | None = None,
        strike_window: int = 15,
    ) -> dict[str, Any]:
        symbol = self._normalize_ticker(ticker)
        if strike_window < 1 or strike_window > 100:
            raise ValidationAppError("strike_window must be between 1 and 100")

        exp_key = (expiration or "nearest").strip()
        cache_key = f"options:chain:{symbol}:{exp_key}:{strike_window}"
        cached = market_cache.get(cache_key)
        if cached is not None:
            return cached

        try:
            stock = yf.Ticker(symbol)
            expirations = [str(e) for e in (stock.options or [])]
            if not expirations:
                raise ValidationAppError(f"No options chain available for '{symbol}'")

            selected = self._resolve_expiration(expirations, expiration)
            chain = stock.option_chain(selected)
            underlying = self._underlying_price(stock)
            calls_raw = self._parse_contracts(chain.calls, side="call")
            puts_raw = self._parse_contracts(chain.puts, side="put")
            calls, puts = self._filter_near_atm(
                calls_raw, puts_raw, underlying, strike_window
            )
        except ValidationAppError:
            raise
        except Exception as exc:  # noqa: BLE001
            logger.exception("Options chain failed for {}: {}", symbol, exc)
            raise ExternalServiceError(
                f"Failed to fetch options chain for {symbol}: {exc}"
            ) from exc

        summary = self._build_summary(calls_raw, puts_raw, underlying)
        iv_smile = self._iv_smile(calls, puts, underlying)

        result = {
            "ticker": symbol,
            "expiration": selected,
            "expirations": expirations,
            "underlying_price": underlying,
            "calls": calls,
            "puts": puts,
            "summary": summary,
            "iv_smile": iv_smile,
            "disclaimer": (
                "Options data comes from Yahoo Finance via yfinance and may be "
                "delayed or incomplete. Not investment advice."
            ),
            "generated_at": datetime.now(timezone.utc),
            "provider": "yfinance",
        }
        market_cache.set(cache_key, result, min(HISTORY_TTL, 90.0))
        return result

    @staticmethod
    def _normalize_ticker(ticker: str) -> str:
        symbol = (ticker or "").strip().upper()
        if not symbol:
            raise ValidationAppError("Ticker is required")
        return symbol

    @staticmethod
    def _resolve_expiration(expirations: list[str], expiration: str | None) -> str:
        if not expiration or not str(expiration).strip():
            return expirations[0]
        selected = str(expiration).strip()
        if selected not in expirations:
            raise ValidationAppError(
                f"Expiration '{selected}' is not available. "
                f"Nearest: {expirations[0]}"
            )
        return selected

    def _underlying_price(self, stock: yf.Ticker) -> float | None:
        try:
            info = getattr(stock, "fast_info", None)
            if info is not None:
                price = getattr(info, "last_price", None)
                if price is not None and not pd.isna(price):
                    return float(price)
        except Exception:  # noqa: BLE001
            pass
        try:
            hist = stock.history(period="1d")
            if hist is not None and not hist.empty:
                return float(hist["Close"].iloc[-1])
        except Exception:  # noqa: BLE001
            pass
        return None

    def _parse_contracts(self, frame: pd.DataFrame | None, *, side: str) -> list[dict[str, Any]]:
        if frame is None or not isinstance(frame, pd.DataFrame) or frame.empty:
            return []
        rows: list[dict[str, Any]] = []
        for _, row in frame.iterrows():
            bid = self._to_float(row.get("bid"))
            ask = self._to_float(row.get("ask"))
            mid = None
            if bid is not None and ask is not None and bid >= 0 and ask >= 0:
                mid = (bid + ask) / 2.0
            rows.append(
                {
                    "contract_symbol": self._clean_str(row.get("contractSymbol")) or None,
                    "side": side,
                    "strike": self._to_float(row.get("strike")),
                    "last_price": self._to_float(row.get("lastPrice")),
                    "bid": bid,
                    "ask": ask,
                    "mid": mid,
                    "change": self._to_float(row.get("change")),
                    "percent_change": self._to_float(row.get("percentChange")),
                    "volume": self._to_float(row.get("volume")),
                    "open_interest": self._to_float(row.get("openInterest")),
                    "implied_volatility": self._to_float(row.get("impliedVolatility")),
                    "in_the_money": bool(row.get("inTheMoney"))
                    if row.get("inTheMoney") is not None
                    and not (isinstance(row.get("inTheMoney"), float) and pd.isna(row.get("inTheMoney")))
                    else None,
                    "last_trade_date": self._to_dt(row.get("lastTradeDate")),
                    "currency": self._clean_str(row.get("currency")) or None,
                }
            )
        rows.sort(key=lambda r: (r.get("strike") is None, r.get("strike") or 0))
        return rows

    @staticmethod
    def _filter_near_atm(
        calls: list[dict[str, Any]],
        puts: list[dict[str, Any]],
        underlying: float | None,
        strike_window: int,
    ) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
        if underlying is None or strike_window <= 0:
            return calls, puts
        strikes = sorted(
            {
                float(c["strike"])
                for c in calls
                if c.get("strike") is not None
            }
            | {
                float(p["strike"])
                for p in puts
                if p.get("strike") is not None
            }
        )
        if not strikes:
            return calls, puts
        atm = min(strikes, key=lambda s: abs(s - underlying))
        atm_idx = strikes.index(atm)
        lo = max(0, atm_idx - strike_window)
        hi = min(len(strikes), atm_idx + strike_window + 1)
        keep = set(strikes[lo:hi])
        return (
            [c for c in calls if c.get("strike") in keep],
            [p for p in puts if p.get("strike") in keep],
        )

    def _build_summary(
        self,
        calls: list[dict[str, Any]],
        puts: list[dict[str, Any]],
        underlying: float | None,
    ) -> dict[str, Any]:
        call_vol = sum(float(c.get("volume") or 0) for c in calls)
        put_vol = sum(float(p.get("volume") or 0) for p in puts)
        call_oi = sum(float(c.get("open_interest") or 0) for c in calls)
        put_oi = sum(float(p.get("open_interest") or 0) for p in puts)
        pcr_volume = (put_vol / call_vol) if call_vol > 0 else None
        pcr_oi = (put_oi / call_oi) if call_oi > 0 else None

        atm_strike = None
        atm_call_iv = None
        atm_put_iv = None
        if underlying is not None and calls:
            atm_call = min(
                (c for c in calls if c.get("strike") is not None),
                key=lambda c: abs(float(c["strike"]) - underlying),
                default=None,
            )
            if atm_call:
                atm_strike = atm_call.get("strike")
                atm_call_iv = atm_call.get("implied_volatility")
        if underlying is not None and puts:
            atm_put = min(
                (p for p in puts if p.get("strike") is not None),
                key=lambda p: abs(float(p["strike"]) - underlying),
                default=None,
            )
            if atm_put:
                atm_strike = atm_strike or atm_put.get("strike")
                atm_put_iv = atm_put.get("implied_volatility")

        return {
            "call_count": len(calls),
            "put_count": len(puts),
            "call_volume": call_vol,
            "put_volume": put_vol,
            "call_open_interest": call_oi,
            "put_open_interest": put_oi,
            "put_call_volume_ratio": pcr_volume,
            "put_call_oi_ratio": pcr_oi,
            "atm_strike": atm_strike,
            "atm_call_iv": atm_call_iv,
            "atm_put_iv": atm_put_iv,
            "underlying_price": underlying,
        }

    @staticmethod
    def _iv_smile(
        calls: list[dict[str, Any]],
        puts: list[dict[str, Any]],
        underlying: float | None,
    ) -> list[dict[str, Any]]:
        by_strike: dict[float, dict[str, Any]] = {}
        for c in calls:
            strike = c.get("strike")
            iv = c.get("implied_volatility")
            if strike is None or iv is None:
                continue
            by_strike.setdefault(float(strike), {"strike": float(strike)})["call_iv"] = float(iv)
        for p in puts:
            strike = p.get("strike")
            iv = p.get("implied_volatility")
            if strike is None or iv is None:
                continue
            by_strike.setdefault(float(strike), {"strike": float(strike)})["put_iv"] = float(iv)

        rows = []
        for strike in sorted(by_strike):
            item = by_strike[strike]
            call_iv = item.get("call_iv")
            put_iv = item.get("put_iv")
            # Prefer OTM IV for smile: calls above spot, puts below
            if underlying is not None:
                if strike >= underlying and call_iv is not None:
                    mid_iv = call_iv
                elif strike < underlying and put_iv is not None:
                    mid_iv = put_iv
                else:
                    vals = [v for v in (call_iv, put_iv) if v is not None]
                    mid_iv = sum(vals) / len(vals) if vals else None
            else:
                vals = [v for v in (call_iv, put_iv) if v is not None]
                mid_iv = sum(vals) / len(vals) if vals else None
            rows.append(
                {
                    "strike": strike,
                    "call_iv": call_iv,
                    "put_iv": put_iv,
                    "mid_iv": mid_iv,
                }
            )
        return rows

    @staticmethod
    def _clean_str(value: Any) -> str:
        if value is None or (isinstance(value, float) and pd.isna(value)):
            return ""
        return str(value).strip()

    @staticmethod
    def _to_float(value: Any) -> float | None:
        try:
            if value is None or (isinstance(value, float) and pd.isna(value)):
                return None
            if pd.isna(value):
                return None
            return float(value)
        except (TypeError, ValueError):
            return None

    @staticmethod
    def _to_dt(value: Any) -> datetime | None:
        if value is None or (isinstance(value, float) and pd.isna(value)):
            return None
        try:
            ts = pd.to_datetime(value)
            if pd.isna(ts):
                return None
            if getattr(ts, "tzinfo", None) is None:
                return ts.to_pydatetime().replace(tzinfo=timezone.utc)
            return ts.to_pydatetime()
        except Exception:  # noqa: BLE001
            return None
