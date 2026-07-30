"""Unit tests for technical indicators."""

import numpy as np
import pandas as pd

from services.indicator_service import bollinger_bands, compute_indicators, ema, macd, rsi, sma


def _sample_closes(n: int = 100) -> pd.Series:
    rng = np.random.default_rng(42)
    returns = rng.normal(0.001, 0.02, n)
    prices = 100 * np.cumprod(1 + returns)
    return pd.Series(prices)


def test_sma_length_and_nan_prefix():
    series = _sample_closes()
    result = sma(series, window=20)
    assert len(result) == len(series)
    assert result.iloc[:19].isna().all()
    assert result.iloc[19:].notna().all()


def test_ema_produces_values():
    series = _sample_closes()
    result = ema(series, span=12)
    assert len(result) == len(series)
    assert result.notna().sum() > 0


def test_rsi_bounds():
    series = _sample_closes()
    result = rsi(series, period=14)
    valid = result.dropna()
    assert ((valid >= 0) & (valid <= 100)).all()


def test_macd_shapes():
    series = _sample_closes()
    line, signal, hist = macd(series)
    assert len(line) == len(signal) == len(hist) == len(series)


def test_bollinger_upper_above_lower():
    series = _sample_closes()
    mid, upper, lower = bollinger_bands(series)
    valid = mid.notna()
    assert (upper[valid] >= mid[valid]).all()
    assert (mid[valid] >= lower[valid]).all()


def test_compute_indicators_keys():
    df = pd.DataFrame(
        {
            "Open": _sample_closes(),
            "High": _sample_closes() * 1.01,
            "Low": _sample_closes() * 0.99,
            "Close": _sample_closes(),
            "Volume": np.arange(100) * 1000,
        }
    )
    result = compute_indicators(
        df, ["sma", "ema", "rsi", "macd", "bollinger", "vwap", "stochastic", "atr"]
    )
    for key in ("sma_20", "ema_12", "rsi_14", "macd", "bb_upper", "vwap", "stoch_k", "atr_14"):
        assert key in result
        assert len(result[key]) == len(df)
