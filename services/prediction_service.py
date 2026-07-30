"""AI-assisted stock price prediction from historical OHLCV features."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

import numpy as np
import pandas as pd
from loguru import logger
from sklearn.ensemble import GradientBoostingRegressor, RandomForestRegressor
from sklearn.linear_model import Ridge
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from services.cache import HISTORY_TTL, market_cache
from services.stock_service import StockService
from utils.helpers import ExternalServiceError, ValidationAppError


FEATURE_COLS = [
    "return_1",
    "return_5",
    "return_10",
    "sma_ratio_5",
    "sma_ratio_20",
    "ema_ratio_12",
    "volatility_10",
    "rsi_14",
    "volume_change",
    "high_low_range",
    "close_open_range",
    "momentum_10",
]


class PredictionService:
    """Train short-horizon regressors and project future closes."""

    def __init__(self) -> None:
        self.stocks = StockService()

    def predict(
        self,
        ticker: str,
        *,
        horizon_days: int = 7,
        history_period: str = "1y",
        model: str = "ensemble",
    ) -> dict[str, Any]:
        symbol = ticker.strip().upper()
        if not symbol:
            raise ValidationAppError("Ticker is required")
        if horizon_days < 1 or horizon_days > 30:
            raise ValidationAppError("horizon_days must be between 1 and 30")
        model = (model or "ensemble").strip().lower()
        if model not in {"ensemble", "ridge", "forest", "boost"}:
            raise ValidationAppError("model must be one of: ensemble, ridge, forest, boost")

        cache_key = f"predict:{symbol}:{horizon_days}:{history_period}:{model}"
        cached = market_cache.get(cache_key)
        if cached is not None:
            return cached

        history = self.stocks.get_history(
            symbol,
            period=history_period,
            interval="1d",
            include_indicators=False,
        )
        bars = history.get("bars") or []
        if len(bars) < 80:
            raise ValidationAppError(
                f"Need at least 80 daily bars for prediction; got {len(bars)}. "
                "Try a longer history_period (e.g. 1y)."
            )

        frame = pd.DataFrame(bars)
        frame["date"] = pd.to_datetime(frame["date"])
        frame = frame.sort_values("date").reset_index(drop=True)
        features = self._engineer_features(frame)
        usable = features.dropna().copy()
        if len(usable) < 60:
            raise ValidationAppError("Insufficient clean feature rows after engineering")

        x = usable[FEATURE_COLS].to_numpy(dtype=float)
        y = usable["target_close"].to_numpy(dtype=float)

        split = max(int(len(usable) * 0.8), len(usable) - 40)
        x_train, x_test = x[:split], x[split:]
        y_train, y_test = y[:split], y[split:]

        estimators = self._build_models(model)
        fitted: list[tuple[str, Any]] = []
        for name, est in estimators:
            est.fit(x_train, y_train)
            fitted.append((name, est))

        test_preds = self._average_predict(fitted, x_test) if len(x_test) else np.array([])
        metrics = (
            self._metrics(y_test, test_preds)
            if len(test_preds)
            else {"mae": None, "rmse": None, "r2": None, "mape": None}
        )

        last_close = float(frame["close"].iloc[-1])
        last_date = pd.Timestamp(frame["date"].iloc[-1]).to_pydatetime()
        forecast = self._forecast_path(
            fitted,
            features,
            horizon_days=horizon_days,
            last_close=last_close,
            last_date=last_date,
        )

        residual_std = (
            float(np.std(y_train - self._average_predict(fitted, x_train))) if len(x_train) else 0.0
        )
        for i, point in enumerate(forecast, start=1):
            band = residual_std * np.sqrt(i) * 1.28
            point["low"] = max(0.0, point["predicted"] - band)
            point["high"] = point["predicted"] + band

        predicted_end = forecast[-1]["predicted"] if forecast else last_close
        change_pct = ((predicted_end - last_close) / last_close * 100.0) if last_close else 0.0
        if change_pct >= 2:
            outlook = "bullish"
        elif change_pct <= -2:
            outlook = "bearish"
        else:
            outlook = "neutral"

        importance = self._feature_importance(fitted)

        result = {
            "ticker": symbol,
            "model": model,
            "history_period": history_period,
            "horizon_days": horizon_days,
            "last_close": last_close,
            "last_date": last_date,
            "predicted_close": predicted_end,
            "expected_change_percent": change_pct,
            "outlook": outlook,
            "confidence": self._confidence_score(metrics.get("r2"), residual_std, last_close),
            "metrics": metrics,
            "feature_importance": importance,
            "history": [
                {
                    "date": pd.Timestamp(r["date"]).to_pydatetime(),
                    "close": float(r["close"]),
                }
                for r in frame.tail(120).to_dict("records")
            ],
            "forecast": forecast,
            "disclaimer": (
                "Educational AI forecast only — not financial advice. "
                "Models use historical patterns and can be wrong in live markets."
            ),
            "generated_at": datetime.now(timezone.utc),
            "provider": history.get("provider"),
        }
        market_cache.set(cache_key, result, min(HISTORY_TTL, 120.0))
        logger.info(
            "Prediction {} {}d outlook={} change={:.2f}%",
            symbol,
            horizon_days,
            outlook,
            change_pct,
        )
        return result

    def _build_models(self, model: str) -> list[tuple[str, Any]]:
        ridge = Pipeline(
            [
                ("scaler", StandardScaler()),
                ("model", Ridge(alpha=1.0)),
            ]
        )
        forest = RandomForestRegressor(
            n_estimators=120,
            max_depth=8,
            min_samples_leaf=3,
            random_state=42,
            n_jobs=-1,
        )
        boost = GradientBoostingRegressor(
            n_estimators=100,
            learning_rate=0.06,
            max_depth=3,
            random_state=42,
        )
        if model == "ridge":
            return [("ridge", ridge)]
        if model == "forest":
            return [("forest", forest)]
        if model == "boost":
            return [("boost", boost)]
        return [("ridge", ridge), ("forest", forest), ("boost", boost)]

    @staticmethod
    def _average_predict(fitted: list[tuple[str, Any]], x: np.ndarray) -> np.ndarray:
        preds = [est.predict(x) for _, est in fitted]
        return np.mean(np.vstack(preds), axis=0)

    @staticmethod
    def _metrics(y_true: np.ndarray, y_pred: np.ndarray) -> dict[str, float | None]:
        if len(y_true) == 0 or len(y_pred) == 0:
            return {"mae": None, "rmse": None, "r2": None, "mape": None}
        mae = float(mean_absolute_error(y_true, y_pred))
        rmse = float(np.sqrt(mean_squared_error(y_true, y_pred)))
        r2 = float(r2_score(y_true, y_pred)) if len(y_true) > 1 else None
        mape = float(
            np.mean(np.abs((y_true - y_pred) / np.clip(np.abs(y_true), 1e-6, None))) * 100
        )
        return {"mae": mae, "rmse": rmse, "r2": r2, "mape": mape}

    @staticmethod
    def _confidence_score(r2: float | None, residual_std: float, last_close: float) -> float:
        r2_part = max(0.0, min(1.0, (r2 or 0.0)))
        rel_err = residual_std / last_close if last_close else 1.0
        err_part = max(0.0, 1.0 - min(rel_err * 8.0, 1.0))
        score = 100.0 * (0.65 * r2_part + 0.35 * err_part)
        return round(float(score), 1)

    @staticmethod
    def _feature_importance(fitted: list[tuple[str, Any]]) -> list[dict[str, Any]]:
        for name, est in fitted:
            model = est
            if hasattr(est, "named_steps"):
                model = est.named_steps.get("model", est)
            if hasattr(model, "feature_importances_"):
                values = model.feature_importances_
                pairs = sorted(
                    zip(FEATURE_COLS, values, strict=False),
                    key=lambda item: item[1],
                    reverse=True,
                )
                return [
                    {"feature": f, "importance": float(v), "source_model": name}
                    for f, v in pairs[:8]
                ]
        return []

    def _engineer_features(self, frame: pd.DataFrame) -> pd.DataFrame:
        df = frame.copy()
        close = df["close"].astype(float)
        high = df["high"].astype(float)
        low = df["low"].astype(float)
        open_ = df["open"].astype(float)
        volume = df["volume"].astype(float)

        df["return_1"] = close.pct_change(1)
        df["return_5"] = close.pct_change(5)
        df["return_10"] = close.pct_change(10)
        sma5 = close.rolling(5).mean()
        sma20 = close.rolling(20).mean()
        ema12 = close.ewm(span=12, adjust=False).mean()
        df["sma_ratio_5"] = close / sma5 - 1.0
        df["sma_ratio_20"] = close / sma20 - 1.0
        df["ema_ratio_12"] = close / ema12 - 1.0
        df["volatility_10"] = close.pct_change().rolling(10).std()
        df["rsi_14"] = self._rsi(close, 14) / 100.0
        df["volume_change"] = volume.pct_change().replace([np.inf, -np.inf], np.nan)
        df["high_low_range"] = (high - low) / close.replace(0, np.nan)
        df["close_open_range"] = (close - open_) / open_.replace(0, np.nan)
        df["momentum_10"] = close / close.shift(10) - 1.0
        df["target_close"] = close.shift(-1)
        return df

    @staticmethod
    def _rsi(series: pd.Series, window: int = 14) -> pd.Series:
        delta = series.diff()
        gain = delta.clip(lower=0).rolling(window).mean()
        loss = (-delta.clip(upper=0)).rolling(window).mean()
        rs = gain / loss.replace(0, np.nan)
        return 100 - (100 / (1 + rs))

    def _forecast_path(
        self,
        fitted: list[tuple[str, Any]],
        features: pd.DataFrame,
        *,
        horizon_days: int,
        last_close: float,
        last_date: datetime,
    ) -> list[dict[str, Any]]:
        work = features.copy()
        if pd.isna(work["target_close"].iloc[-1]):
            seed = work.iloc[:-1].copy()
        else:
            seed = work.copy()

        if seed.empty:
            raise ExternalServiceError("Unable to seed forecast path")

        forecast: list[dict[str, Any]] = []
        current_close = last_close
        current_date = last_date

        for step in range(1, horizon_days + 1):
            row = seed.iloc[-1:][FEATURE_COLS].to_numpy(dtype=float)
            if np.isnan(row).any():
                valid = seed[FEATURE_COLS].dropna()
                if valid.empty:
                    break
                row = valid.iloc[-1:].to_numpy(dtype=float)

            predicted = float(self._average_predict(fitted, row)[0])
            # Cap per-step moves so multi-day paths stay realistic
            max_move = current_close * 0.03
            predicted = float(
                np.clip(predicted, current_close - max_move, current_close + max_move)
            )

            current_date = self._next_business_day(current_date)
            forecast.append(
                {
                    "date": current_date,
                    "day": step,
                    "predicted": predicted,
                    "low": predicted,
                    "high": predicted,
                }
            )

            prev = seed.iloc[-1]
            open_px = current_close
            high_px = max(open_px, predicted) * 1.002
            low_px = min(open_px, predicted) * 0.998
            vol = float(prev.get("volume") or 0.0) if hasattr(prev, "get") else float(prev["volume"] or 0)
            new_bar = {
                "date": current_date,
                "open": open_px,
                "high": high_px,
                "low": low_px,
                "close": predicted,
                "volume": vol,
            }
            seed = pd.concat(
                [seed[["date", "open", "high", "low", "close", "volume"]], pd.DataFrame([new_bar])],
                ignore_index=True,
            )
            seed = self._engineer_features(seed)
            current_close = predicted

        return forecast

    @staticmethod
    def _next_business_day(dt: datetime) -> datetime:
        candidate = dt + timedelta(days=1)
        while candidate.weekday() >= 5:
            candidate += timedelta(days=1)
        return candidate
