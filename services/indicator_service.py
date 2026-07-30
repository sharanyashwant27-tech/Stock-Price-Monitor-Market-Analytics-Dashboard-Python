"""Technical indicator calculations via the `ta` library (Pandas/NumPy backed)."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
from ta.momentum import RSIIndicator, StochasticOscillator
from ta.trend import EMAIndicator, MACD, SMAIndicator
from ta.volatility import AverageTrueRange, BollingerBands
from ta.volume import VolumeWeightedAveragePrice


def sma(series: pd.Series, window: int = 20) -> pd.Series:
    return SMAIndicator(close=series, window=window).sma_indicator()


def ema(series: pd.Series, span: int = 20) -> pd.Series:
    return EMAIndicator(close=series, window=span).ema_indicator()


def rsi(series: pd.Series, period: int = 14) -> pd.Series:
    return RSIIndicator(close=series, window=period).rsi()


def macd(
    series: pd.Series,
    fast: int = 12,
    slow: int = 26,
    signal: int = 9,
) -> tuple[pd.Series, pd.Series, pd.Series]:
    indicator = MACD(
        close=series,
        window_slow=slow,
        window_fast=fast,
        window_sign=signal,
    )
    return indicator.macd(), indicator.macd_signal(), indicator.macd_diff()


def bollinger_bands(
    series: pd.Series, window: int = 20, num_std: float = 2.0
) -> tuple[pd.Series, pd.Series, pd.Series]:
    indicator = BollingerBands(close=series, window=window, window_dev=num_std)
    return (
        indicator.bollinger_mavg(),
        indicator.bollinger_hband(),
        indicator.bollinger_lband(),
    )


def vwap(high: pd.Series, low: pd.Series, close: pd.Series, volume: pd.Series) -> pd.Series:
    return VolumeWeightedAveragePrice(
        high=high, low=low, close=close, volume=volume, window=14
    ).volume_weighted_average_price()


def stochastic(
    high: pd.Series,
    low: pd.Series,
    close: pd.Series,
    window: int = 14,
    smooth_window: int = 3,
) -> tuple[pd.Series, pd.Series]:
    indicator = StochasticOscillator(
        high=high, low=low, close=close, window=window, smooth_window=smooth_window
    )
    return indicator.stoch(), indicator.stoch_signal()


def atr(
    high: pd.Series, low: pd.Series, close: pd.Series, window: int = 14
) -> pd.Series:
    return AverageTrueRange(high=high, low=low, close=close, window=window).average_true_range()


def _series_to_list(series: pd.Series) -> list[float | None]:
    return [None if pd.isna(v) else float(v) for v in series.tolist()]


def compute_indicators(
    df: pd.DataFrame,
    indicators: list[str] | None = None,
) -> dict[str, Any]:
    """
    Compute selected technical indicators from OHLCV DataFrame using `ta`.

    Expects columns: Open, High, Low, Close, Volume (case-insensitive OK).
    """
    if df.empty:
        return {}

    frame = df.copy()
    frame.columns = [str(c).title() for c in frame.columns]
    if "Close" not in frame.columns:
        raise ValueError("DataFrame must contain a Close column")

    close = frame["Close"].astype(float)
    high = frame["High"].astype(float) if "High" in frame.columns else close
    low = frame["Low"].astype(float) if "Low" in frame.columns else close
    volume = (
        frame["Volume"].astype(float)
        if "Volume" in frame.columns
        else pd.Series(np.zeros(len(frame)), index=frame.index)
    )

    default = ["sma", "ema", "rsi", "macd", "bollinger", "vwap", "stochastic", "atr"]
    selected = {i.lower() for i in (indicators or default)}
    result: dict[str, Any] = {}

    if "sma" in selected:
        result["sma_20"] = _series_to_list(sma(close, 20))
        result["sma_50"] = _series_to_list(sma(close, 50))

    if "ema" in selected:
        result["ema_12"] = _series_to_list(ema(close, 12))
        result["ema_26"] = _series_to_list(ema(close, 26))

    if "rsi" in selected:
        result["rsi_14"] = _series_to_list(rsi(close, 14))

    if "macd" in selected:
        macd_line, signal_line, histogram = macd(close)
        result["macd"] = _series_to_list(macd_line)
        result["macd_signal"] = _series_to_list(signal_line)
        result["macd_histogram"] = _series_to_list(histogram)

    if "bollinger" in selected or "bb" in selected:
        mid, upper, lower = bollinger_bands(close)
        result["bb_middle"] = _series_to_list(mid)
        result["bb_upper"] = _series_to_list(upper)
        result["bb_lower"] = _series_to_list(lower)

    if "vwap" in selected:
        result["vwap"] = _series_to_list(vwap(high, low, close, volume))

    if "stochastic" in selected or "stoch" in selected:
        k, d = stochastic(high, low, close)
        result["stoch_k"] = _series_to_list(k)
        result["stoch_d"] = _series_to_list(d)

    if "atr" in selected:
        result["atr_14"] = _series_to_list(atr(high, low, close, 14))

    return result
