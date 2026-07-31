"""LSTM-based stock price forecasting from historical closes."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

import numpy as np
import pandas as pd
from loguru import logger

from services.cache import HISTORY_TTL, market_cache
from services.lstm_model import LSTMConfig, MiniLSTM
from services.stock_service import StockService
from utils.helpers import ExternalServiceError, ValidationAppError


class LSTMForecastService:
    """Train a compact LSTM on scaled closes and project a multi-day path."""

    def __init__(self) -> None:
        self.stocks = StockService()

    def forecast(
        self,
        ticker: str,
        *,
        horizon_days: int = 7,
        history_period: str = "1y",
        lookback: int = 20,
        hidden_size: int = 16,
        epochs: int = 40,
    ) -> dict[str, Any]:
        symbol = (ticker or "").strip().upper()
        if not symbol:
            raise ValidationAppError("Ticker is required")
        if horizon_days < 1 or horizon_days > 30:
            raise ValidationAppError("horizon_days must be between 1 and 30")
        if lookback < 5 or lookback > 60:
            raise ValidationAppError("lookback must be between 5 and 60")
        if hidden_size < 4 or hidden_size > 64:
            raise ValidationAppError("hidden_size must be between 4 and 64")
        if epochs < 5 or epochs > 200:
            raise ValidationAppError("epochs must be between 5 and 200")

        cache_key = (
            f"lstm:{symbol}:{horizon_days}:{history_period}:"
            f"{lookback}:{hidden_size}:{epochs}"
        )
        cached = market_cache.get(cache_key)
        if cached is not None:
            return cached

        try:
            history = self.stocks.get_history(
                symbol,
                period=history_period,
                interval="1d",
                include_indicators=False,
            )
        except ValidationAppError:
            raise
        except Exception as exc:  # noqa: BLE001
            logger.exception("LSTM history fetch failed for {}: {}", symbol, exc)
            raise ExternalServiceError(
                f"Failed to fetch history for LSTM forecast: {exc}"
            ) from exc

        bars = history.get("bars") or []
        min_bars = lookback + 40
        if len(bars) < min_bars:
            raise ValidationAppError(
                f"Need at least {min_bars} daily bars for LSTM; got {len(bars)}. "
                "Try a longer history_period."
            )

        frame = pd.DataFrame(bars)
        frame["date"] = pd.to_datetime(frame["date"])
        frame = frame.sort_values("date").reset_index(drop=True)
        closes = frame["close"].astype(float).to_numpy()

        # Min-max scale closes into [0, 1]
        c_min = float(np.min(closes))
        c_max = float(np.max(closes))
        span = max(c_max - c_min, 1e-6)
        scaled = (closes - c_min) / span

        x_seq, y_seq = self._make_sequences(scaled, lookback)
        if len(y_seq) < 30:
            raise ValidationAppError("Insufficient sequences after lookback windowing")

        split = max(int(len(y_seq) * 0.8), len(y_seq) - 30)
        x_train, x_test = x_seq[:split], x_seq[split:]
        y_train, y_test = y_seq[:split], y_seq[split:]

        # Feature dim 1: scaled close only (shaped as last dim)
        x_train_f = x_train[..., np.newaxis]
        x_test_f = x_test[..., np.newaxis] if len(x_test) else x_test.reshape(0, lookback, 1)

        model = MiniLSTM(
            LSTMConfig(
                input_size=1,
                hidden_size=hidden_size,
                learning_rate=0.01,
                epochs=epochs,
                batch_size=32,
                seed=42,
            )
        )
        try:
            train_losses = model.fit(x_train_f, y_train)
        except Exception as exc:  # noqa: BLE001
            logger.exception("LSTM training failed for {}: {}", symbol, exc)
            raise ExternalServiceError(f"LSTM training failed: {exc}") from exc

        test_preds = (
            np.array([model.predict(seq) for seq in x_test_f]) if len(x_test_f) else np.array([])
        )
        metrics = self._metrics(
            self._unscale(y_test, c_min, span) if len(y_test) else np.array([]),
            self._unscale(test_preds, c_min, span) if len(test_preds) else np.array([]),
        )

        train_preds = np.array([model.predict(seq) for seq in x_train_f])
        residual_std = float(
            np.std(self._unscale(y_train, c_min, span) - self._unscale(train_preds, c_min, span))
        )

        last_close = float(closes[-1])
        last_date = pd.Timestamp(frame["date"].iloc[-1]).to_pydatetime()
        if getattr(last_date, "tzinfo", None) is None:
            last_date = last_date.replace(tzinfo=timezone.utc)

        window = scaled[-lookback:].tolist()
        forecast: list[dict[str, Any]] = []
        cursor = last_date
        for day in range(1, horizon_days + 1):
            x_in = np.asarray(window[-lookback:], dtype=float).reshape(lookback, 1)
            y_hat_s = float(np.clip(model.predict(x_in), -0.25, 1.25))
            predicted = float(y_hat_s * span + c_min)
            prev = forecast[-1]["predicted"] if forecast else last_close
            max_move = prev * 0.12
            predicted = float(np.clip(predicted, prev - max_move, prev + max_move))
            predicted = max(predicted, 0.01)
            band = residual_std * np.sqrt(day) * 1.28
            cursor = self._next_business_day(cursor)
            forecast.append(
                {
                    "date": cursor,
                    "day": day,
                    "predicted": predicted,
                    "low": max(0.0, predicted - band),
                    "high": predicted + band,
                }
            )
            window.append((predicted - c_min) / span)

        predicted_end = forecast[-1]["predicted"] if forecast else last_close
        change_pct = ((predicted_end - last_close) / last_close * 100.0) if last_close else 0.0
        if change_pct >= 2:
            outlook = "bullish"
        elif change_pct <= -2:
            outlook = "bearish"
        else:
            outlook = "neutral"

        result = {
            "ticker": symbol,
            "model": "lstm",
            "history_period": history_period,
            "horizon_days": horizon_days,
            "lookback": lookback,
            "hidden_size": hidden_size,
            "epochs": epochs,
            "last_close": last_close,
            "last_date": last_date,
            "predicted_close": predicted_end,
            "expected_change_percent": change_pct,
            "outlook": outlook,
            "confidence": self._confidence(metrics.get("r2"), residual_std, last_close),
            "metrics": metrics,
            "training_loss": [
                {"epoch": i + 1, "loss": float(loss)} for i, loss in enumerate(train_losses)
            ],
            "final_train_loss": float(train_losses[-1]) if train_losses else None,
            "history": [
                {
                    "date": pd.Timestamp(r["date"]).to_pydatetime(),
                    "close": float(r["close"]),
                }
                for r in frame.tail(120).to_dict("records")
            ],
            "forecast": forecast,
            "disclaimer": (
                "Educational LSTM forecast only — not financial advice. "
                "Sequence models can overfit recent regimes and miss regime shifts."
            ),
            "generated_at": datetime.now(timezone.utc),
            "provider": history.get("provider"),
        }
        market_cache.set(cache_key, result, min(HISTORY_TTL, 120.0))
        logger.info(
            "LSTM {} {}d outlook={} change={:.2f}% loss={:.5f}",
            symbol,
            horizon_days,
            outlook,
            change_pct,
            result["final_train_loss"] or -1,
        )
        return result

    @staticmethod
    def _make_sequences(series: np.ndarray, lookback: int) -> tuple[np.ndarray, np.ndarray]:
        xs, ys = [], []
        for i in range(lookback, len(series)):
            xs.append(series[i - lookback : i])
            ys.append(series[i])
        return np.asarray(xs, dtype=float), np.asarray(ys, dtype=float)

    @staticmethod
    def _unscale(values: np.ndarray, c_min: float, span: float) -> np.ndarray:
        return values * span + c_min

    @staticmethod
    def _metrics(y_true: np.ndarray, y_pred: np.ndarray) -> dict[str, float | None]:
        if len(y_true) == 0 or len(y_pred) == 0:
            return {"mae": None, "rmse": None, "r2": None, "mape": None}
        mae = float(np.mean(np.abs(y_true - y_pred)))
        rmse = float(np.sqrt(np.mean((y_true - y_pred) ** 2)))
        ss_res = float(np.sum((y_true - y_pred) ** 2))
        ss_tot = float(np.sum((y_true - np.mean(y_true)) ** 2))
        r2 = float(1.0 - ss_res / ss_tot) if ss_tot > 1e-12 else None
        mape = float(
            np.mean(np.abs((y_true - y_pred) / np.clip(np.abs(y_true), 1e-6, None))) * 100
        )
        return {"mae": mae, "rmse": rmse, "r2": r2, "mape": mape}

    @staticmethod
    def _confidence(r2: float | None, residual_std: float, last_close: float) -> float:
        score = 45.0
        if r2 is not None:
            score += max(-20.0, min(35.0, r2 * 40.0))
        if last_close > 0:
            rel = residual_std / last_close
            score += max(-15.0, min(15.0, (0.03 - rel) * 400))
        return float(max(5.0, min(95.0, score)))

    @staticmethod
    def _next_business_day(dt: datetime) -> datetime:
        nxt = dt + timedelta(days=1)
        while nxt.weekday() >= 5:
            nxt += timedelta(days=1)
        return nxt
