from __future__ import annotations

import sys
from pathlib import Path

# Project root for charts/services; this dir for sibling modules (api_client, ui).
_HERE = Path(__file__).resolve().parent
_ROOT = _HERE.parent
for _p in (str(_ROOT), str(_HERE)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

# Options chain dashboard page.

import pandas as pd
import streamlit as st

from charts.indicators import options_iv_smile_chart, options_oi_volume_chart
from api_client import api_get, show_api_error
from ui import fmt_money, hero, inject_styles, section_title

inject_styles()
hero(
    "Options Chain",
    "Calls, puts, open interest, put/call ratios, and implied volatility smile",
)

c1, c2, c3 = st.columns([2, 2, 1])
ticker = c1.text_input("Ticker", value="AAPL").upper().strip()
strike_window = c3.slider("Strikes ±ATM", min_value=5, max_value=40, value=15, step=1)

expirations = (st.session_state.get("options_expirations") or {}).get("expirations") or []
# Prefer expirations from last chain response if available
chain_cached = st.session_state.get("options_chain") or {}
if chain_cached.get("ticker") == ticker and chain_cached.get("expirations"):
    expirations = chain_cached["expirations"]

expiration = c2.selectbox(
    "Expiration",
    options=expirations if expirations else ["Nearest (auto)"],
    index=0,
)

load_exp = st.button("Refresh expirations", type="secondary")
load_chain = st.button("Load options chain", type="primary")

if load_exp:
    with st.spinner(f"Loading expirations for {ticker}..."):
        try:
            st.session_state["options_expirations"] = api_get(
                f"/options/{ticker}/expirations"
            )
            st.rerun()
        except Exception as exc:  # noqa: BLE001
            show_api_error(exc)

if load_chain:
    with st.spinner(f"Fetching options chain for {ticker}..."):
        try:
            params: dict = {"strike_window": strike_window}
            if expirations and expiration != "Nearest (auto)":
                params["expiration"] = expiration
            st.session_state["options_chain"] = api_get(
                f"/options/{ticker}",
                params=params,
            )
            # Keep expiration list in sync
            st.session_state["options_expirations"] = {
                "ticker": ticker,
                "expirations": st.session_state["options_chain"].get("expirations") or [],
                "underlying_price": st.session_state["options_chain"].get(
                    "underlying_price"
                ),
            }
        except Exception as exc:  # noqa: BLE001
            show_api_error(exc)

chain = st.session_state.get("options_chain")
if not chain:
    st.info("Enter a ticker and click **Load options chain** (uses nearest expiration by default).")
    st.stop()

summary = chain.get("summary") or {}
spot = chain.get("underlying_price")
section_title(f"{chain.get('ticker')}  |  Exp {chain.get('expiration')}")
m1, m2, m3, m4, m5, m6 = st.columns(6)
m1.metric("Spot", fmt_money(spot))
m2.metric("ATM strike", fmt_money(summary.get("atm_strike")))
m3.metric(
    "ATM call IV",
    f"{summary['atm_call_iv'] * 100:.1f}%"
    if summary.get("atm_call_iv") is not None
    else "—",
)
m4.metric(
    "P/C vol",
    f"{summary['put_call_volume_ratio']:.2f}"
    if summary.get("put_call_volume_ratio") is not None
    else "—",
)
m5.metric(
    "P/C OI",
    f"{summary['put_call_oi_ratio']:.2f}"
    if summary.get("put_call_oi_ratio") is not None
    else "—",
)
m6.metric(
    "Call / Put OI",
    f"{summary.get('call_open_interest', 0):,.0f} / {summary.get('put_open_interest', 0):,.0f}",
)

if chain.get("disclaimer"):
    st.caption(chain["disclaimer"])

calls = chain.get("calls") or []
puts = chain.get("puts") or []
chart_l, chart_r = st.columns(2)
with chart_l:
    st.plotly_chart(
        options_oi_volume_chart(calls, puts, underlying_price=spot),
        use_container_width=True,
    )
with chart_r:
    st.plotly_chart(
        options_iv_smile_chart(chain.get("iv_smile") or [], underlying_price=spot),
        use_container_width=True,
    )


def _contracts_df(rows: list[dict]) -> pd.DataFrame:
    out = []
    for r in rows:
        iv = r.get("implied_volatility")
        out.append(
            {
                "Strike": r.get("strike"),
                "Last": r.get("last_price"),
                "Bid": r.get("bid"),
                "Ask": r.get("ask"),
                "Mid": r.get("mid"),
                "Change %": r.get("percent_change"),
                "Volume": r.get("volume"),
                "OI": r.get("open_interest"),
                "IV %": f"{iv * 100:.1f}" if iv is not None else None,
                "ITM": r.get("in_the_money"),
                "Symbol": r.get("contract_symbol"),
            }
        )
    return pd.DataFrame(out)


tab_calls, tab_puts, tab_side = st.tabs(["Calls", "Puts", "Side-by-side"])
with tab_calls:
    st.dataframe(_contracts_df(calls), use_container_width=True, hide_index=True)
with tab_puts:
    st.dataframe(_contracts_df(puts), use_container_width=True, hide_index=True)
with tab_side:
    c_rows = {r.get("strike"): r for r in calls if r.get("strike") is not None}
    p_rows = {r.get("strike"): r for r in puts if r.get("strike") is not None}
    merged = []
    for s in sorted(set(c_rows) | set(p_rows)):
        c = c_rows.get(s) or {}
        p = p_rows.get(s) or {}
        merged.append(
            {
                "Strike": s,
                "Call last": c.get("last_price"),
                "Call OI": c.get("open_interest"),
                "Call IV %": (
                    f"{c['implied_volatility'] * 100:.1f}"
                    if c.get("implied_volatility") is not None
                    else None
                ),
                "Put last": p.get("last_price"),
                "Put OI": p.get("open_interest"),
                "Put IV %": (
                    f"{p['implied_volatility'] * 100:.1f}"
                    if p.get("implied_volatility") is not None
                    else None
                ),
            }
        )
    st.dataframe(pd.DataFrame(merged), use_container_width=True, hide_index=True)
