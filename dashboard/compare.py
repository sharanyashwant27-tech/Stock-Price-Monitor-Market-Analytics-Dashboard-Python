from __future__ import annotations

import sys
from pathlib import Path

# Project root for charts/services; this dir for sibling modules (api_client, ui).
_HERE = Path(__file__).resolve().parent
_ROOT = _HERE.parent
for _p in (str(_ROOT), str(_HERE)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

# Multi-stock comparison page.

import streamlit as st

from api_client import api_get, show_api_error
from charts.indicators import comparison_chart
from ui import hero, inject_styles

inject_styles()
hero("Multi-Stock Comparison", "Normalized performance comparison across tickers")

tickers = st.text_input("Tickers (comma-separated)", value="AAPL,MSFT,NVDA")
c1, c2, c3 = st.columns(3)
period = c1.selectbox("Period", ["1d", "5d", "1mo", "3mo", "6mo", "1y", "5y"], index=4)
interval = c2.selectbox("Interval", ["1d", "1h", "1wk"], index=0)
normalized = c3.checkbox("Normalize to 100", value=True)

if st.button("Compare", type="primary"):
    with st.spinner("Loading comparison..."):
        try:
            data = api_get(
                "/stocks/compare",
                params={
                    "tickers": tickers,
                    "period": period,
                    "interval": interval,
                    "normalized": normalized,
                },
            )
            st.session_state["compare_data"] = data
        except Exception as exc:  # noqa: BLE001
            show_api_error(exc)

data = st.session_state.get("compare_data")
if data:
    title = "Indexed performance (base=100)" if data.get("normalized") else "Absolute close prices"
    st.plotly_chart(comparison_chart(data.get("series") or [], title=title), use_container_width=True)
else:
    st.info("Enter tickers and click Compare.")
