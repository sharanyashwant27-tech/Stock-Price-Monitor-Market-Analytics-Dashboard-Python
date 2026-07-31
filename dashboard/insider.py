from __future__ import annotations

import sys
from pathlib import Path

# Project root for charts/services; this dir for sibling modules (api_client, ui).
_HERE = Path(__file__).resolve().parent
_ROOT = _HERE.parent
for _p in (str(_ROOT), str(_HERE)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

# Insider trading and institutional ownership dashboard page.

import pandas as pd
import streamlit as st

from charts.indicators import insider_activity_chart, institutional_holders_chart
from api_client import api_get, show_api_error
from ui import fmt_money, hero, inject_styles, section_title

inject_styles()
hero(
    "Insider Trading",
    "Form 4–style insider activity, ownership mix, and top institutional holders",
)

c1, c2 = st.columns([2, 1])
ticker = c1.text_input("Ticker", value="AAPL").upper().strip()
limit = c2.slider("Transaction limit", min_value=10, max_value=100, value=50, step=10)

if st.button("Load insider data", type="primary"):
    with st.spinner(f"Fetching insider & ownership data for {ticker}..."):
        try:
            st.session_state["insider_data"] = api_get(
                f"/insider/{ticker}",
                params={"limit": limit},
            )
        except Exception as exc:  # noqa: BLE001
            show_api_error(exc)

data = st.session_state.get("insider_data")
if not data:
    st.info("Enter a ticker and click **Load insider data**.")
    st.stop()

summary = data.get("summary") or {}
major = data.get("major_holders") or {}
section_title(f"{data.get('ticker')}  |  Ownership snapshot")
m1, m2, m3, m4, m5 = st.columns(5)
m1.metric("Insider buys", summary.get("buy_count", 0))
m2.metric("Insider sells", summary.get("sell_count", 0))
m3.metric("Net shares", f"{summary.get('net_shares', 0):,.0f}")
ins_pct = major.get("insiders_percent_held")
inst_pct = major.get("institutions_percent_held")
m4.metric(
    "Insiders held",
    f"{ins_pct * 100:.2f}%" if ins_pct is not None else "—",
)
m5.metric(
    "Institutions held",
    f"{inst_pct * 100:.2f}%" if inst_pct is not None else "—",
)

if data.get("disclaimer"):
    st.caption(data["disclaimer"])

tab_tx, tab_inst, tab_roster, tab_sum = st.tabs(
    ["Transactions", "Institutions", "Insider roster", "Purchases summary"]
)

with tab_tx:
    txs = data.get("transactions") or []
    if txs:
        st.plotly_chart(insider_activity_chart(txs), use_container_width=True)
        rows = []
        for t in txs:
            rows.append(
                {
                    "Date": (t.get("date") or "")[:10] if t.get("date") else "",
                    "Insider": t.get("insider"),
                    "Position": t.get("position"),
                    "Side": (t.get("side") or "").title(),
                    "Transaction": t.get("transaction"),
                    "Shares": t.get("shares"),
                    "Value": t.get("value"),
                    "Text": t.get("text"),
                }
            )
        st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)
    else:
        st.info("No recent insider transactions available.")

with tab_inst:
    holders = data.get("institutional_holders") or []
    if holders:
        st.plotly_chart(
            institutional_holders_chart(holders),
            use_container_width=True,
        )
        rows = []
        for h in holders:
            rows.append(
                {
                    "Holder": h.get("holder"),
                    "Reported": (h.get("date_reported") or "")[:10]
                    if h.get("date_reported")
                    else "",
                    "% Held": f"{(h.get('pct_held') or 0) * 100:.2f}%"
                    if h.get("pct_held") is not None
                    else "—",
                    "Shares": h.get("shares"),
                    "Value": fmt_money(h.get("value")),
                    "% Change": (
                        f"{float(h['pct_change']) * 100:+.2f}%"
                        if h.get("pct_change") is not None
                        else "—"
                    ),
                }
            )
        st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)
    else:
        st.info("No institutional holder breakdown available.")

    inst_count = major.get("institutions_count")
    if inst_count is not None:
        st.caption(f"Institutions reporting: {inst_count:,.0f}")

with tab_roster:
    roster = data.get("insider_roster") or []
    if roster:
        rows = []
        for r in roster:
            rows.append(
                {
                    "Name": r.get("name"),
                    "Position": r.get("position"),
                    "Last transaction": r.get("most_recent_transaction"),
                    "Txn date": (r.get("latest_transaction_date") or "")[:10]
                    if r.get("latest_transaction_date")
                    else "",
                    "Shares owned": r.get("shares_owned_directly"),
                }
            )
        st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)
    else:
        st.info("No insider roster available.")

with tab_sum:
    purchases = data.get("purchases_summary") or []
    if purchases:
        st.dataframe(
            pd.DataFrame(
                [
                    {
                        "Category": p.get("label"),
                        "Shares": p.get("shares"),
                        "Transactions": p.get("transactions"),
                    }
                    for p in purchases
                ]
            ),
            use_container_width=True,
            hide_index=True,
        )
    else:
        st.info("No purchases/sales summary table available.")
