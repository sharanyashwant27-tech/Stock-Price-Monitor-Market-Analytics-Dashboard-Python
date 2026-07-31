"""Insider transactions and institutional ownership via yfinance."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

import pandas as pd
import yfinance as yf
from loguru import logger

from services.cache import HISTORY_TTL, market_cache
from utils.helpers import ExternalServiceError, ValidationAppError


class InsiderService:
    """Fetch and normalize insider / institutional ownership data."""

    def get_insider_data(self, ticker: str, *, limit: int = 50) -> dict[str, Any]:
        symbol = (ticker or "").strip().upper()
        if not symbol:
            raise ValidationAppError("Ticker is required")
        if limit < 1 or limit > 200:
            raise ValidationAppError("limit must be between 1 and 200")

        cache_key = f"insider:{symbol}:{limit}"
        cached = market_cache.get(cache_key)
        if cached is not None:
            return cached

        try:
            stock = yf.Ticker(symbol)
            transactions = self._parse_transactions(stock, limit=limit)
            purchases_summary = self._parse_purchases_summary(stock)
            institutional = self._parse_institutional(stock, limit=min(limit, 25))
            major = self._parse_major_holders(stock)
            roster = self._parse_roster(stock, limit=min(limit, 25))
        except ValidationAppError:
            raise
        except Exception as exc:  # noqa: BLE001
            logger.exception("Insider data failed for {}: {}", symbol, exc)
            raise ExternalServiceError(
                f"Failed to fetch insider data for {symbol}: {exc}"
            ) from exc

        major_has_data = any(v is not None for v in major.values())
        if (
            not transactions
            and not institutional
            and not roster
            and not purchases_summary
            and not major_has_data
        ):
            raise ValidationAppError(
                f"No insider or institutional ownership data found for '{symbol}'"
            )

        buy_count = sum(
            1
            for t in transactions
            if self._is_buy(t.get("transaction") or "", t.get("text") or "")
        )
        sell_count = sum(
            1
            for t in transactions
            if self._is_sell(t.get("transaction") or "", t.get("text") or "")
        )
        net_shares = 0.0
        for t in transactions:
            shares = t.get("shares") or 0.0
            if self._is_buy(t.get("transaction") or "", t.get("text") or ""):
                net_shares += float(shares)
            elif self._is_sell(t.get("transaction") or "", t.get("text") or ""):
                net_shares -= float(shares)

        result = {
            "ticker": symbol,
            "transactions": transactions,
            "purchases_summary": purchases_summary,
            "institutional_holders": institutional,
            "major_holders": major,
            "insider_roster": roster,
            "summary": {
                "transaction_count": len(transactions),
                "buy_count": buy_count,
                "sell_count": sell_count,
                "net_shares": net_shares,
                "institutional_holder_count": len(institutional),
                "insiders_percent_held": major.get("insiders_percent_held"),
                "institutions_percent_held": major.get("institutions_percent_held"),
                "institutions_count": major.get("institutions_count"),
            },
            "disclaimer": (
                "Insider and institutional data comes from Yahoo Finance via yfinance "
                "and may be delayed or incomplete. Not investment advice."
            ),
            "generated_at": datetime.now(timezone.utc),
            "provider": "yfinance",
        }
        market_cache.set(cache_key, result, min(HISTORY_TTL, 300.0))
        return result

    def _parse_transactions(self, stock: yf.Ticker, *, limit: int) -> list[dict[str, Any]]:
        frame = getattr(stock, "insider_transactions", None)
        if frame is None or not isinstance(frame, pd.DataFrame) or frame.empty:
            return []
        rows: list[dict[str, Any]] = []
        for _, row in frame.head(limit).iterrows():
            text = self._clean_str(row.get("Text"))
            transaction = self._clean_str(row.get("Transaction")) or self._infer_side(text)
            start = self._to_dt(row.get("Start Date"))
            rows.append(
                {
                    "date": start,
                    "insider": self._clean_str(row.get("Insider")),
                    "position": self._clean_str(row.get("Position")),
                    "transaction": transaction,
                    "shares": self._to_float(row.get("Shares")),
                    "value": self._to_float(row.get("Value")),
                    "text": text,
                    "ownership": self._clean_str(row.get("Ownership")),
                    "url": self._clean_str(row.get("URL")) or None,
                    "side": (
                        "buy"
                        if self._is_buy(transaction, text)
                        else "sell"
                        if self._is_sell(transaction, text)
                        else "other"
                    ),
                }
            )
        return rows

    def _parse_purchases_summary(self, stock: yf.Ticker) -> list[dict[str, Any]]:
        frame = getattr(stock, "insider_purchases", None)
        if frame is None or not isinstance(frame, pd.DataFrame) or frame.empty:
            return []
        label_col = frame.columns[0]
        rows = []
        for _, row in frame.iterrows():
            rows.append(
                {
                    "label": self._clean_str(row.get(label_col)),
                    "shares": self._to_float(row.get("Shares")),
                    "transactions": self._to_float(row.get("Trans")),
                }
            )
        return rows

    def _parse_institutional(self, stock: yf.Ticker, *, limit: int) -> list[dict[str, Any]]:
        frame = getattr(stock, "institutional_holders", None)
        if frame is None or not isinstance(frame, pd.DataFrame) or frame.empty:
            return []
        rows = []
        for _, row in frame.head(limit).iterrows():
            rows.append(
                {
                    "date_reported": self._to_dt(row.get("Date Reported")),
                    "holder": self._clean_str(row.get("Holder")),
                    "pct_held": self._to_float(row.get("pctHeld")),
                    "shares": self._to_float(row.get("Shares")),
                    "value": self._to_float(row.get("Value")),
                    "pct_change": self._to_float(row.get("pctChange")),
                }
            )
        return rows

    def _parse_major_holders(self, stock: yf.Ticker) -> dict[str, float | None]:
        frame = getattr(stock, "major_holders", None)
        out: dict[str, float | None] = {
            "insiders_percent_held": None,
            "institutions_percent_held": None,
            "institutions_float_percent_held": None,
            "institutions_count": None,
        }
        if frame is None or not isinstance(frame, pd.DataFrame) or frame.empty:
            return out
        # Newer yfinance: index labels + Value column
        try:
            if "Value" in frame.columns:
                mapping = {
                    "insidersPercentHeld": "insiders_percent_held",
                    "institutionsPercentHeld": "institutions_percent_held",
                    "institutionsFloatPercentHeld": "institutions_float_percent_held",
                    "institutionsCount": "institutions_count",
                }
                for idx, row in frame.iterrows():
                    key = mapping.get(str(idx))
                    if key:
                        out[key] = self._to_float(row.get("Value"))
                return out
        except Exception:  # noqa: BLE001
            logger.debug("major_holders parse fallback")

        # Older shape: two columns [pct, label]
        try:
            if frame.shape[1] >= 2:
                for _, row in frame.iterrows():
                    label = str(row.iloc[1]).lower()
                    val = self._to_float(row.iloc[0])
                    if "insider" in label:
                        out["insiders_percent_held"] = val
                    elif "institution" in label and "float" in label:
                        out["institutions_float_percent_held"] = val
                    elif "institution" in label and "count" in label:
                        out["institutions_count"] = val
                    elif "institution" in label:
                        out["institutions_percent_held"] = val
        except Exception:  # noqa: BLE001
            pass
        return out

    def _parse_roster(self, stock: yf.Ticker, *, limit: int) -> list[dict[str, Any]]:
        frame = getattr(stock, "insider_roster_holders", None)
        if frame is None or not isinstance(frame, pd.DataFrame) or frame.empty:
            return []
        rows = []
        for _, row in frame.head(limit).iterrows():
            rows.append(
                {
                    "name": self._clean_str(row.get("Name")),
                    "position": self._clean_str(row.get("Position")),
                    "most_recent_transaction": self._clean_str(row.get("Most Recent Transaction")),
                    "latest_transaction_date": self._to_dt(row.get("Latest Transaction Date")),
                    "shares_owned_directly": self._to_float(row.get("Shares Owned Directly")),
                    "position_direct_date": self._to_dt(row.get("Position Direct Date")),
                    "url": self._clean_str(row.get("URL")) or None,
                }
            )
        return rows

    @staticmethod
    def _is_buy(transaction: str, text: str) -> bool:
        blob = f"{transaction} {text}".lower()
        return any(k in blob for k in ("purchase", "buy", "bought", "acquisition"))

    @staticmethod
    def _is_sell(transaction: str, text: str) -> bool:
        blob = f"{transaction} {text}".lower()
        return any(k in blob for k in ("sale", "sell", "sold", "disposal"))

    @staticmethod
    def _infer_side(text: str) -> str:
        lower = (text or "").lower()
        if "sale" in lower or "sell" in lower:
            return "Sale"
        if "purchase" in lower or "buy" in lower:
            return "Purchase"
        return ""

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
