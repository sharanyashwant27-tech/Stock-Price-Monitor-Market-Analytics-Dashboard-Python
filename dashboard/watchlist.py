from __future__ import annotations

import sys
from pathlib import Path

# Project root for charts/services; this dir for sibling modules (api_client, ui).
_HERE = Path(__file__).resolve().parent
_ROOT = _HERE.parent
for _p in (str(_ROOT), str(_HERE)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

# Watchlist management page.

import streamlit as st

from api_client import (
    api_delete,
    api_patch,
    api_post,
    cached_get_dict,
    clear_api_cache,
    show_api_error,
)
from ui import fmt_money, fmt_pct, hero, inject_styles, section_title

inject_styles()
hero("Watchlist", "Track symbols and refresh live prices")

with st.expander("Add symbol to watchlist", expanded=False):
    with st.form("add_watchlist"):
        ticker = st.text_input("Symbol", placeholder="AAPL").upper().strip()
        submitted = st.form_submit_button("Add", type="primary")
        if submitted:
            if not ticker:
                st.warning("Symbol is required.")
            else:
                with st.spinner(f"Adding {ticker}..."):
                    try:
                        api_post("/watchlist", json={"ticker": ticker})
                        clear_api_cache()
                        st.success(f"Added {ticker} to watchlist.")
                        st.rerun()
                    except Exception as exc:  # noqa: BLE001
                        show_api_error(exc)

with st.spinner("Loading watchlist..."):
    try:
        watchlist = cached_get_dict("/watchlist", {"page": 1, "page_size": 100})
        quotes = cached_get_dict("/watchlist/quotes")
    except Exception as exc:  # noqa: BLE001
        show_api_error(exc)
        st.stop()

quote_map = {q["ticker"]: q for q in quotes}
items = watchlist.get("items") or []
st.caption(f"{watchlist.get('total', 0)} symbol(s) on watchlist")

if not items:
    st.info("Watchlist is empty. Add a symbol above.")
else:
    rows = []
    for item in items:
        symbol = item.get("symbol") or item.get("ticker")
        q = quote_map.get(symbol, {})
        rows.append(
            {
                "ID": item["id"],
                "Symbol": symbol,
                "Company": item.get("company_name") or item.get("name") or q.get("name"),
                "Price": q.get("price"),
                "Change %": round(q["change_percent"], 2) if q.get("change_percent") is not None else None,
                "Volume": q.get("volume"),
            }
        )
    st.dataframe(rows, use_container_width=True, hide_index=True)

    section_title("Manage")
    ids = {f"{i.get('symbol') or i.get('ticker')} (#{i['id']})": i["id"] for i in items}
    selected_label = st.selectbox("Select item", options=list(ids.keys()))
    selected_id = ids[selected_label]
    new_name = st.text_input("Update company name")
    c1, c2 = st.columns(2)
    if c1.button("Save name", use_container_width=True):
        try:
            api_patch(f"/watchlist/{selected_id}", json={"company_name": new_name})
            st.success("Company name updated.")
            st.rerun()
        except Exception as exc:  # noqa: BLE001
            show_api_error(exc)
    if c2.button("Remove from watchlist", type="secondary", use_container_width=True):
        try:
            api_delete(f"/watchlist/{selected_id}")
            st.success("Removed.")
            st.rerun()
        except Exception as exc:  # noqa: BLE001
            show_api_error(exc)

    section_title("Live quote cards")
    cols = st.columns(min(4, len(quotes)) or 1)
    for idx, q in enumerate(quotes):
        with cols[idx % len(cols)]:
            st.metric(
                label=q.get("ticker"),
                value=fmt_money(q.get("price")),
                delta=fmt_pct(q.get("change_percent")),
            )
