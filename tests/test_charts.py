"""Plotly chart builder tests (offline)."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pandas as pd

from charts.indicators import (
    bollinger_bands_chart,
    candlestick_chart,
    history_to_dataframe,
    line_price_chart,
    moving_average_chart,
    scatter_price_chart,
    volume_chart,
)


def _sample_history(n: int = 40) -> dict:
    start = datetime(2024, 1, 2, tzinfo=timezone.utc)
    bars = []
    for i in range(n):
        close = 100 + i * 0.5
        bars.append(
            {
                "date": start + timedelta(days=i),
                "open": close - 0.3,
                "high": close + 1.0,
                "low": close - 1.0,
                "close": close,
                "volume": 1_000_000 + i * 1000,
            }
        )
    closes = [b["close"] for b in bars]
    sma20 = [None] * 19 + [sum(closes[i - 19 : i + 1]) / 20 for i in range(19, n)]
    return {
        "ticker": "TEST",
        "period": "3mo",
        "interval": "1d",
        "bars": bars,
        "indicators": {
            "sma_20": sma20,
            "sma_50": [None] * n,
            "ema_12": closes,
            "ema_26": [c - 1 for c in closes],
            "bb_upper": [c + 2 for c in closes],
            "bb_middle": closes,
            "bb_lower": [c - 2 for c in closes],
        },
    }


def test_history_to_dataframe_merges_indicators():
    df = history_to_dataframe(_sample_history())
    assert not df.empty
    assert "sma_20" in df.columns
    assert "bb_upper" in df.columns
    assert len(df) == 40


def test_all_primary_plotly_charts_build():
    df = history_to_dataframe(_sample_history())
    builders = [
        candlestick_chart(df, "TEST", show_volume=True, show_bb=True, show_sma=True),
        line_price_chart(df, "TEST"),
        scatter_price_chart(df, "TEST"),
        volume_chart(df, "TEST"),
        moving_average_chart(df, "TEST"),
        bollinger_bands_chart(df, "TEST"),
    ]
    for fig in builders:
        assert fig.data
        assert fig.layout.title.text
