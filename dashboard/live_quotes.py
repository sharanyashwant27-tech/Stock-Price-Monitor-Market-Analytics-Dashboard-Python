from __future__ import annotations

import sys
from pathlib import Path

# Project root for charts/services; this dir for sibling modules (api_client, ui).
_HERE = Path(__file__).resolve().parent
_ROOT = _HERE.parent
for _p in (str(_ROOT), str(_HERE)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

# Live quotes and ticker search.

import streamlit as st

from api_client import api_get, show_api_error
from ui import fmt_money, fmt_pct, hero, inject_styles, section_title

inject_styles()
hero("Live Quotes & Search", "Look up tickers and view real-time quote details")

query = st.text_input("Search stocks by ticker or name", placeholder="e.g. AAPL, Microsoft, NVDA")
col_a, col_b = st.columns([1, 3])
with col_a:
    search_clicked = st.button("Search", type="primary", use_container_width=True)

if search_clicked and query.strip():
    with st.spinner("Searching..."):
        try:
            results = api_get("/stocks/search", params={"q": query.strip(), "limit": 10})
            st.session_state["search_results"] = results
        except Exception as exc:  # noqa: BLE001
            show_api_error(exc)

results = st.session_state.get("search_results") or []
if results:
    section_title("Search Results")
    st.dataframe(results, use_container_width=True, hide_index=True)
    tickers = [r["ticker"] for r in results if r.get("ticker")]
    selected = st.selectbox("Select a ticker for live quote", options=tickers)
else:
    selected = st.text_input("Or enter ticker directly", value="AAPL").upper().strip()

if st.button("Fetch live quote", type="secondary") and selected:
    with st.spinner(f"Fetching quote for {selected}..."):
        try:
            quote = api_get(f"/stocks/{selected}/quote")
            st.session_state["last_quote"] = quote
        except Exception as exc:  # noqa: BLE001
            show_api_error(exc)

quote = st.session_state.get("last_quote")
if quote:
    section_title(f"{quote.get('ticker')} - {quote.get('name') or 'Quote'}")
    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric("Price", fmt_money(quote.get("price")))
    c2.metric("Change", fmt_money(quote.get("change")), fmt_pct(quote.get("change_percent")))
    c3.metric("Open", fmt_money(quote.get("open")))
    c4.metric("Day High", fmt_money(quote.get("day_high")))
    c5.metric("Day Low", fmt_money(quote.get("day_low")))
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Volume", f"{quote.get('volume'):,}" if quote.get("volume") else "-")
    m2.metric("Market Cap", fmt_money(quote.get("market_cap")))
    m3.metric("P/E Ratio", f"{quote.get('pe_ratio'):.2f}" if quote.get("pe_ratio") else "-")
    m4.metric(
        "Dividend Yield",
        f"{quote.get('dividend_yield'):.2f}%" if quote.get("dividend_yield") is not None else "-",
    )
    st.json(
        {
            "previous_close": quote.get("previous_close"),
            "currency": quote.get("currency"),
            "exchange": quote.get("exchange"),
            "fetched_at": quote.get("fetched_at"),
        }
    )
