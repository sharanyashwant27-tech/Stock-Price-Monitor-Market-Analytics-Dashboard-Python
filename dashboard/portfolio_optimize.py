from __future__ import annotations

import sys
from pathlib import Path

# Project root for charts/services; this dir for sibling modules (api_client, ui).
_HERE = Path(__file__).resolve().parent
_ROOT = _HERE.parent
for _p in (str(_ROOT), str(_HERE)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

# Portfolio optimization (Markowitz mean-variance).

import streamlit as st

from api_client import api_post, show_api_error
from charts.indicators import efficient_frontier_chart, optimized_weights_chart
from ui import fmt_pct, hero, inject_styles, section_title

inject_styles()
hero(
    "Portfolio Optimization",
    "Markowitz mean-variance  |  max Sharpe  |  min volatility  |  efficient frontier",
)

st.caption(
    "Long-only optimization from historical daily returns. "
    "Not investment advice — past performance does not predict future results."
)

with st.form("optimize_form"):
    c1, c2 = st.columns(2)
    tickers_raw = c1.text_input(
        "Tickers (comma-separated)",
        value="AAPL,MSFT,GOOGL,AMZN,NVDA",
        help="Leave blank and enable 'Use portfolio holdings' to optimize your saved holdings.",
    )
    use_holdings = c1.checkbox("Use portfolio holdings (ignore tickers if checked and holdings exist)", value=False)
    period = c2.selectbox("History period", ["3mo", "6mo", "1y", "2y", "5y"], index=2)
    objective = c2.selectbox(
        "Objective",
        ["max_sharpe", "min_volatility", "target_return"],
        format_func=lambda x: {
            "max_sharpe": "Maximize Sharpe ratio",
            "min_volatility": "Minimize volatility",
            "target_return": "Target return (min vol)",
        }[x],
    )
    r1, r2, r3 = st.columns(3)
    risk_free = r1.number_input("Risk-free rate (ann.)", min_value=0.0, max_value=0.25, value=0.04, step=0.005)
    target_ret = r2.number_input(
        "Target return (ann.)",
        min_value=0.0,
        max_value=1.0,
        value=0.12,
        step=0.01,
        help="Used only when objective is target_return",
    )
    frontier_points = r3.slider("Frontier points", min_value=10, max_value=40, value=25)
    submitted = st.form_submit_button("Run optimization", type="primary")

if submitted:
    tickers = [t.strip().upper() for t in tickers_raw.split(",") if t.strip()]
    if use_holdings:
        payload_tickers = None
        payload_use_holdings = True
    else:
        payload_tickers = tickers or None
        payload_use_holdings = False
    payload = {
        "tickers": payload_tickers,
        "use_holdings": payload_use_holdings,
        "period": period,
        "risk_free_rate": float(risk_free),
        "objective": objective,
        "target_return": float(target_ret) if objective == "target_return" else None,
        "frontier_points": int(frontier_points),
    }
    with st.spinner("Optimizing portfolio (fetching history + solving)..."):
        try:
            result = api_post("/portfolio/optimize", json=payload)
            st.session_state["opt_result"] = result
        except Exception as exc:  # noqa: BLE001
            show_api_error(exc)
            st.stop()

result = st.session_state.get("opt_result")
if not result:
    st.info("Configure tickers and click **Run optimization**.")
    st.stop()

section_title("Optimized portfolio metrics")
m1, m2, m3, m4 = st.columns(4)
m1.metric("Expected return", fmt_pct((result.get("expected_return") or 0) * 100))
m2.metric("Volatility", fmt_pct((result.get("volatility") or 0) * 100))
m3.metric("Sharpe ratio", f"{(result.get('sharpe_ratio') or 0):.2f}")
m4.metric("Assets / bars", f"{len(result.get('tickers') or [])} / {result.get('observations', '-')}")

st.caption(
    f"Objective: `{result.get('objective')}`  |  period: `{result.get('period')}`  |  "
    f"rf: {result.get('risk_free_rate', 0):.2%}  |  "
    f"generated: {result.get('generated_at', '-')}"
)

current = result.get("current_portfolio")
if current:
    section_title("Current vs optimized")
    c1, c2, c3 = st.columns(3)
    c1.metric(
        "Current expected return",
        fmt_pct((current.get("expected_return") or 0) * 100),
        fmt_pct(((result.get("expected_return") or 0) - (current.get("expected_return") or 0)) * 100),
    )
    c2.metric(
        "Current volatility",
        fmt_pct((current.get("volatility") or 0) * 100),
        fmt_pct(((result.get("volatility") or 0) - (current.get("volatility") or 0)) * 100),
    )
    c3.metric(
        "Current Sharpe",
        f"{(current.get('sharpe_ratio') or 0):.2f}",
        f"{(result.get('sharpe_ratio') or 0) - (current.get('sharpe_ratio') or 0):+.2f}",
    )

left, right = st.columns(2)
with left:
    st.plotly_chart(
        optimized_weights_chart(result.get("weights") or []),
        use_container_width=True,
    )
with right:
    st.plotly_chart(
        efficient_frontier_chart(
            result.get("efficient_frontier") or [],
            optimal={
                "expected_return": result.get("expected_return"),
                "volatility": result.get("volatility"),
            },
            current=(
                {
                    "expected_return": current.get("expected_return"),
                    "volatility": current.get("volatility"),
                }
                if current
                else None
            ),
        ),
        use_container_width=True,
    )

section_title("Optimized weights")
st.dataframe(
    [
        {
            "Ticker": w.get("ticker"),
            "Weight %": round(w.get("weight_percent") or 0, 2),
            "Asset E[r] %": round((w.get("expected_return") or 0) * 100, 2),
            "Asset vol %": round((w.get("volatility") or 0) * 100, 2),
        }
        for w in (result.get("weights") or [])
    ],
    use_container_width=True,
    hide_index=True,
)

corr = result.get("correlation") or []
if corr:
    section_title("Pairwise correlations")
    st.dataframe(
        [
            {
                "Ticker A": c.get("ticker_a"),
                "Ticker B": c.get("ticker_b"),
                "Correlation": round(c.get("correlation") or 0, 3),
            }
            for c in corr
        ],
        use_container_width=True,
        hide_index=True,
    )

if result.get("disclaimer"):
    st.caption(result["disclaimer"])
