"""Market overview page."""

from __future__ import annotations

import streamlit as st

from dashboard.api_client import cached_get_dict, clear_api_cache, show_api_error
from dashboard.ui import fmt_money, fmt_pct, hero, inject_styles, section_title

inject_styles()
hero("Market Overview", "Major indices and curated large-cap movers")

if st.button("Refresh market data", type="primary"):
    clear_api_cache()
    st.rerun()

with st.spinner("Loading market overview..."):
    try:
        data = cached_get_dict("/market/overview")
    except Exception as exc:  # noqa: BLE001
        show_api_error(exc)
        st.stop()

st.caption(f"Fetched at (UTC): {data.get('fetched_at', '—')} · cached for ~30s in dashboard")
if data.get("note"):
    st.caption(data["note"])

section_title("Major Indices")
idx_cols = st.columns(len(data.get("indices") or [1]) or 1)
for col, idx in zip(idx_cols, data.get("indices") or [], strict=False):
    change_pct = idx.get("change_percent")
    with col:
        st.metric(
            label=idx.get("name", idx.get("symbol")),
            value=fmt_money(idx.get("price")),
            delta=fmt_pct(change_pct) if change_pct is not None else None,
        )

left, right = st.columns(2)
with left:
    section_title("Top Gainers")
    gainers = data.get("top_gainers") or []
    if gainers:
        st.dataframe(
            [
                {
                    "Ticker": g.get("ticker"),
                    "Name": g.get("name"),
                    "Price": g.get("price"),
                    "Change %": round(g["change_percent"], 2) if g.get("change_percent") is not None else None,
                }
                for g in gainers
            ],
            use_container_width=True,
            hide_index=True,
        )
    else:
        st.info("No gainer data available.")

with right:
    section_title("Top Losers")
    losers = data.get("top_losers") or []
    if losers:
        st.dataframe(
            [
                {
                    "Ticker": g.get("ticker"),
                    "Name": g.get("name"),
                    "Price": g.get("price"),
                    "Change %": round(g["change_percent"], 2) if g.get("change_percent") is not None else None,
                }
                for g in losers
            ],
            use_container_width=True,
            hide_index=True,
        )
    else:
        st.info("No loser data available.")
