from __future__ import annotations

import sys
from pathlib import Path

# Project root for charts/services; this dir for sibling modules (api_client, ui).
_HERE = Path(__file__).resolve().parent
_ROOT = _HERE.parent
for _p in (str(_ROOT), str(_HERE)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

# Historical charts and technical indicators.

import streamlit as st

from charts.indicators import (
    atr_chart,
    bollinger_bands_chart,
    candlestick_chart,
    history_to_dataframe,
    line_price_chart,
    macd_chart,
    moving_average_chart,
    rsi_chart,
    scatter_price_chart,
    stochastic_chart,
    volume_chart,
)
from api_client import api_get, show_api_error
from ui import hero, inject_styles

inject_styles()
hero(
    "Plotly Charts",
    "Candlestick  |  Line  |  Scatter  |  Volume  |  Moving Average  |  Bollinger Bands",
)

CHART_TYPES = [
    "Candlestick",
    "Line",
    "Scatter",
    "Volume",
    "Moving Average",
    "Bollinger Bands",
]

c1, c2, c3, c4 = st.columns(4)
ticker = c1.text_input("Ticker", value="AAPL").upper().strip()
period = c2.selectbox("Period", ["1d", "5d", "1mo", "3mo", "6mo", "1y", "5y"], index=4)
interval = c3.selectbox("Interval", ["1m", "5m", "15m", "1h", "1d", "1wk"], index=4)
chart_type = c4.selectbox("Chart", CHART_TYPES)

# Ensure required indicator series are fetched for overlay charts
required_for_chart = {
    "Candlestick": ["sma", "bollinger"],
    "Line": ["ema"],
    "Moving Average": ["sma", "ema"],
    "Bollinger Bands": ["bollinger"],
}
base_indicators = required_for_chart.get(chart_type, [])

indicators = st.multiselect(
    "Extra indicator panels",
    ["sma", "ema", "rsi", "macd", "bollinger", "vwap", "stochastic", "atr"],
    default=["rsi", "macd"],
)
# Merge required + user-selected so overlays always have data
fetch_indicators = sorted(set(base_indicators) | set(indicators) | {"sma", "ema", "bollinger"})

ov1, ov2, ov3 = st.columns(3)
show_volume = ov1.checkbox("Volume panel (candlestick)", value=True)
show_sma = ov2.checkbox("SMA on candlestick", value=True)
show_bb = ov3.checkbox("Bollinger on candlestick", value=True)

d1, d2 = st.columns(2)
start_date = d1.date_input("Zoom start (optional)", value=None)
end_date = d2.date_input("Zoom end (optional)", value=None)

if st.button("Load chart", type="primary"):
    use_interval = interval
    if period == "1d" and interval == "1d":
        use_interval = "5m"
    with st.spinner(f"Loading history for {ticker}..."):
        try:
            history = api_get(
                f"/stocks/{ticker}/history",
                params={
                    "period": period,
                    "interval": use_interval,
                    "indicators": ",".join(fetch_indicators),
                },
            )
            st.session_state["chart_history"] = history
            st.session_state["chart_ticker"] = ticker
            st.session_state["chart_type"] = chart_type
        except Exception as exc:  # noqa: BLE001
            show_api_error(exc)

history = st.session_state.get("chart_history")
active_ticker = st.session_state.get("chart_ticker", ticker)
if not history:
    st.info("Choose a chart type and click **Load chart**.")
    st.stop()

df = history_to_dataframe(history)
if df.empty:
    st.warning("Empty historical series.")
    st.stop()

if start_date:
    df = df[df["date"] >= str(start_date)]
if end_date:
    df = df[df["date"] <= f"{end_date} 23:59:59"]

active_chart = st.session_state.get("chart_type", chart_type)

if active_chart == "Candlestick":
    st.plotly_chart(
        candlestick_chart(
            df,
            active_ticker,
            show_volume=show_volume,
            show_bb=show_bb,
            show_sma=show_sma,
        ),
        use_container_width=True,
    )
elif active_chart == "Line":
    st.plotly_chart(line_price_chart(df, active_ticker), use_container_width=True)
elif active_chart == "Scatter":
    st.plotly_chart(scatter_price_chart(df, active_ticker), use_container_width=True)
elif active_chart == "Volume":
    st.plotly_chart(volume_chart(df, active_ticker), use_container_width=True)
elif active_chart == "Moving Average":
    st.plotly_chart(moving_average_chart(df, active_ticker), use_container_width=True)
elif active_chart == "Bollinger Bands":
    st.plotly_chart(bollinger_bands_chart(df, active_ticker), use_container_width=True)

if "rsi" in indicators:
    st.plotly_chart(rsi_chart(df, active_ticker), use_container_width=True)
if "macd" in indicators:
    st.plotly_chart(macd_chart(df, active_ticker), use_container_width=True)
cols = st.columns(2)
if "stochastic" in indicators:
    cols[0].plotly_chart(stochastic_chart(df, active_ticker), use_container_width=True)
if "atr" in indicators:
    cols[1].plotly_chart(atr_chart(df, active_ticker), use_container_width=True)

with st.expander("Raw OHLCV sample"):
    st.dataframe(df.tail(30), use_container_width=True, hide_index=True)
