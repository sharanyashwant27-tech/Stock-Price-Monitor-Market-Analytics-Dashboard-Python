from __future__ import annotations

import sys
from pathlib import Path

# Project root for charts/services; this dir for sibling modules (api_client, ui).
_HERE = Path(__file__).resolve().parent
_ROOT = _HERE.parent
for _p in (str(_ROOT), str(_HERE)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

# Correlation matrix and sector heatmap.

import streamlit as st

from api_client import api_post, show_api_error
from charts.indicators import (
    correlation_heatmap_chart,
    sector_heatmap_chart,
    sector_treemap_chart,
)
from ui import hero, inject_styles, section_title

inject_styles()
hero(
    "Correlation & Sectors",
    "Return correlation matrix  |  sector heatmap  |  sector treemap",
)

st.caption(
    "Historical correlations and sector performance snapshots. "
    "Not investment advice — relationships and sectors can change."
)

DEFAULT_TICKERS = "AAPL,MSFT,GOOGL,AMZN,NVDA,META,JPM,XOM,JNJ,TSLA"

tab_corr, tab_sector = st.tabs(["Correlation Matrix", "Sector Heatmap"])

with tab_corr:
    with st.form("corr_form"):
        c1, c2 = st.columns(2)
        tickers_raw = c1.text_input("Tickers (comma-separated)", value=DEFAULT_TICKERS, key="corr_tickers")
        use_holdings = c1.checkbox("Use portfolio holdings", value=False, key="corr_holdings")
        period = c2.selectbox("History period", ["1mo", "3mo", "6mo", "1y", "2y", "5y"], index=2, key="corr_period")
        submitted = st.form_submit_button("Build correlation matrix", type="primary")

    if submitted:
        tickers = [t.strip().upper() for t in tickers_raw.split(",") if t.strip()]
        payload = {
            "tickers": None if use_holdings else (tickers or None),
            "use_holdings": bool(use_holdings),
            "period": period,
        }
        with st.spinner("Computing correlations..."):
            try:
                st.session_state["corr_result"] = api_post("/analytics/correlation", json=payload)
            except Exception as exc:  # noqa: BLE001
                show_api_error(exc)

    corr = st.session_state.get("corr_result")
    if corr:
        section_title("Correlation matrix")
        m1, m2, m3 = st.columns(3)
        m1.metric("Assets", len(corr.get("tickers") or []))
        m2.metric("Observations", corr.get("observations", "-"))
        m3.metric("Avg pairwise ρ", f"{(corr.get('avg_correlation') or 0):.2f}")
        st.plotly_chart(
            correlation_heatmap_chart(corr.get("tickers") or [], corr.get("matrix") or []),
            use_container_width=True,
        )
        pairs = corr.get("pairs") or []
        if pairs:
            section_title("Strongest relationships")
            st.dataframe(
                [
                    {
                        "Ticker A": p.get("ticker_a"),
                        "Ticker B": p.get("ticker_b"),
                        "Correlation": round(p.get("correlation") or 0, 3),
                    }
                    for p in pairs[:15]
                ],
                use_container_width=True,
                hide_index=True,
            )
        if corr.get("disclaimer"):
            st.caption(corr["disclaimer"])
    else:
        st.info("Choose tickers and click **Build correlation matrix**.")

with tab_sector:
    with st.form("sector_form"):
        c1, c2 = st.columns(2)
        tickers_raw = c1.text_input("Tickers (comma-separated)", value=DEFAULT_TICKERS, key="sec_tickers")
        use_holdings = c1.checkbox("Use portfolio holdings", value=False, key="sec_holdings")
        period = c2.selectbox("History period", ["1mo", "3mo", "6mo", "1y", "2y"], index=0, key="sec_period")
        metric = c2.selectbox(
            "Color metric",
            ["period_return", "day_change"],
            format_func=lambda x: "Period return" if x == "period_return" else "Day change %",
            key="sec_metric",
        )
        submitted = st.form_submit_button("Build sector heatmap", type="primary")

    if submitted:
        tickers = [t.strip().upper() for t in tickers_raw.split(",") if t.strip()]
        payload = {
            "tickers": None if use_holdings else (tickers or None),
            "use_holdings": bool(use_holdings),
            "period": period,
            "metric": metric,
        }
        with st.spinner("Loading sectors and returns..."):
            try:
                st.session_state["sector_result"] = api_post(
                    "/analytics/sector-heatmap", json=payload
                )
            except Exception as exc:  # noqa: BLE001
                show_api_error(exc)

    sector = st.session_state.get("sector_result")
    if sector:
        metric_label = "Period return" if sector.get("metric") == "period_return" else "Day change"
        section_title("Sector heatmap")
        st.plotly_chart(
            sector_heatmap_chart(sector.get("cells") or [], metric_label=metric_label),
            use_container_width=True,
        )
        st.plotly_chart(
            sector_treemap_chart(sector.get("cells") or [], metric_label=metric_label),
            use_container_width=True,
        )

        section_title("Sector summary")
        st.dataframe(
            [
                {
                    "Sector": s.get("sector"),
                    "Tickers": s.get("ticker_count"),
                    f"Avg {metric_label} %": (
                        round((s.get("avg_value") or 0) * 100, 2)
                        if s.get("avg_value") is not None
                        else None
                    ),
                    "Best": s.get("best_ticker"),
                    "Worst": s.get("worst_ticker"),
                }
                for s in (sector.get("sectors") or [])
            ],
            use_container_width=True,
            hide_index=True,
        )

        section_title("Ticker detail")
        st.dataframe(
            [
                {
                    "Ticker": c.get("ticker"),
                    "Name": c.get("name"),
                    "Sector": c.get("sector"),
                    "Industry": c.get("industry"),
                    "Period return %": (
                        round((c.get("period_return") or 0) * 100, 2)
                        if c.get("period_return") is not None
                        else None
                    ),
                    "Day change %": (
                        round((c.get("day_change") or 0) * 100, 2)
                        if c.get("day_change") is not None
                        else None
                    ),
                    "Price": c.get("price"),
                }
                for c in (sector.get("cells") or [])
            ],
            use_container_width=True,
            hide_index=True,
        )
        if sector.get("disclaimer"):
            st.caption(sector["disclaimer"])
    else:
        st.info("Choose tickers and click **Build sector heatmap**.")
