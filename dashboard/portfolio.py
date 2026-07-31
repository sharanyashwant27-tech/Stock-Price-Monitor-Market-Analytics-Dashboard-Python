from __future__ import annotations

import sys
from pathlib import Path

# Project root for charts/services; this dir for sibling modules (api_client, ui).
_HERE = Path(__file__).resolve().parent
_ROOT = _HERE.parent
for _p in (str(_ROOT), str(_HERE)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

# Portfolio tracking dashboard.

import streamlit as st

from api_client import api_delete, api_get, api_patch, api_post, show_api_error
from charts.indicators import portfolio_allocation_chart, portfolio_performance_bar
from ui import fmt_money, fmt_pct, hero, inject_styles, section_title

inject_styles()
hero("Portfolio", "Track holdings, cost basis, and performance")
st.caption("Tip: use **Portfolio Optimization** in the sidebar for Markowitz weight suggestions.")

with st.expander("Add holding", expanded=False):
    with st.form("add_holding"):
        t_col, s_col, c_col = st.columns(3)
        ticker = t_col.text_input("Ticker").upper().strip()
        shares = s_col.number_input("Shares", min_value=0.0001, value=10.0, step=1.0)
        avg_cost = c_col.number_input("Avg cost", min_value=0.01, value=100.0, step=1.0)
        if st.form_submit_button("Add holding", type="primary"):
            if not ticker:
                st.warning("Ticker required.")
            else:
                try:
                    with st.spinner("Adding holding..."):
                        api_post(
                            "/portfolio/holdings",
                            json={
                                "ticker": ticker,
                                "shares": shares,
                                "avg_cost": avg_cost,
                            },
                        )
                    st.success(f"Added {ticker}.")
                    st.rerun()
                except Exception as exc:  # noqa: BLE001
                    show_api_error(exc)

with st.spinner("Loading portfolio summary..."):
    try:
        summary = api_get("/portfolio/summary")
    except Exception as exc:  # noqa: BLE001
        show_api_error(exc)
        st.stop()

m1, m2, m3, m4 = st.columns(4)
m1.metric("Market Value", fmt_money(summary.get("total_market_value")))
m2.metric("Cost Basis", fmt_money(summary.get("total_cost")))
m3.metric("Gain/Loss", fmt_money(summary.get("total_gain_loss")), fmt_pct(summary.get("total_gain_loss_percent")))
m4.metric("Holdings", summary.get("holdings_count", 0))

holdings = summary.get("holdings") or []
if holdings:
    chart_l, chart_r = st.columns(2)
    with chart_l:
        st.plotly_chart(portfolio_allocation_chart(holdings), use_container_width=True)
    with chart_r:
        st.plotly_chart(portfolio_performance_bar(holdings), use_container_width=True)

    section_title("Holdings detail")
    st.dataframe(
        [
            {
                "ID": h["id"],
                "Ticker": h["ticker"],
                "Name": h.get("name"),
                "Shares": h["shares"],
                "Avg Cost": h["avg_cost"],
                "Price": h.get("current_price"),
                "Market Value": h.get("market_value"),
                "Gain/Loss": h.get("gain_loss"),
                "Gain/Loss %": round(h["gain_loss_percent"], 2) if h.get("gain_loss_percent") is not None else None,
                "Weight %": round(h["weight_percent"], 2) if h.get("weight_percent") is not None else None,
            }
            for h in holdings
        ],
        use_container_width=True,
        hide_index=True,
    )

    section_title("Update / remove")
    labels = {f"{h['ticker']} (#{h['id']})": h for h in holdings}
    choice = st.selectbox("Select holding", options=list(labels.keys()))
    holding = labels[choice]
    u1, u2 = st.columns(2)
    new_shares = u1.number_input("Shares", min_value=0.0001, value=float(holding["shares"]))
    new_cost = u2.number_input("Avg cost", min_value=0.01, value=float(holding["avg_cost"]))
    b1, b2 = st.columns(2)
    if b1.button("Update holding", type="primary", use_container_width=True):
        try:
            api_patch(
                f"/portfolio/holdings/{holding['id']}",
                json={"shares": new_shares, "avg_cost": new_cost},
            )
            st.success("Updated.")
            st.rerun()
        except Exception as exc:  # noqa: BLE001
            show_api_error(exc)
    if b2.button("Delete holding", use_container_width=True):
        try:
            api_delete(f"/portfolio/holdings/{holding['id']}")
            st.success("Deleted.")
            st.rerun()
        except Exception as exc:  # noqa: BLE001
            show_api_error(exc)
else:
    st.info("No holdings yet. Add one above to start tracking performance.")
