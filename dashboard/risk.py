from __future__ import annotations

import sys
from pathlib import Path

# Project root for charts/services; this dir for sibling modules (api_client, ui).
_HERE = Path(__file__).resolve().parent
_ROOT = _HERE.parent
for _p in (str(_ROOT), str(_HERE)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

# Risk analysis dashboard.

import streamlit as st

from api_client import api_post, show_api_error
from charts.indicators import (
    drawdown_chart,
    return_histogram_chart,
    rolling_volatility_chart,
)
from ui import fmt_pct, hero, inject_styles, section_title

inject_styles()
hero(
    "Risk Analysis",
    "VaR  |  CVaR  |  Max drawdown  |  Beta  |  Sharpe / Sortino  |  Rolling volatility",
)

st.caption(
    "Historical risk metrics from daily returns. Not investment advice — "
    "past risk does not guarantee future results."
)

with st.form("risk_form"):
    c1, c2 = st.columns(2)
    tickers_raw = c1.text_input("Tickers (comma-separated)", value="AAPL,MSFT,GOOGL")
    use_holdings = c1.checkbox("Use portfolio holdings", value=False)
    period = c2.selectbox("History period", ["3mo", "6mo", "1y", "2y", "5y"], index=2)
    benchmark = c2.text_input("Benchmark (for beta)", value="SPY").upper().strip()
    r1, r2, r3 = st.columns(3)
    confidence = r1.selectbox("VaR confidence", [0.90, 0.95, 0.99], index=1)
    risk_free = r2.number_input(
        "Risk-free rate (ann.)", min_value=0.0, max_value=0.25, value=0.04, step=0.005
    )
    submitted = r3.form_submit_button("Analyze risk", type="primary", use_container_width=True)

if submitted:
    tickers = [t.strip().upper() for t in tickers_raw.split(",") if t.strip()]
    payload = {
        "tickers": None if use_holdings else (tickers or None),
        "use_holdings": bool(use_holdings),
        "period": period,
        "confidence": float(confidence),
        "risk_free_rate": float(risk_free),
        "benchmark": benchmark or "SPY",
    }
    with st.spinner("Computing risk metrics..."):
        try:
            result = api_post("/risk/analyze", json=payload)
            st.session_state["risk_result"] = result
        except Exception as exc:  # noqa: BLE001
            show_api_error(exc)
            st.stop()

result = st.session_state.get("risk_result")
if not result:
    st.info("Configure tickers and click **Analyze risk**.")
    st.stop()

port = result.get("portfolio") or {}
section_title("Portfolio risk summary")
m1, m2, m3, m4, m5 = st.columns(5)
m1.metric("Ann. volatility", fmt_pct((port.get("volatility") or 0) * 100))
m2.metric(
    f"VaR {int((result.get('confidence') or 0.95) * 100)}% (1d)",
    fmt_pct((port.get("var") or 0) * 100),
)
m3.metric("CVaR (1d)", fmt_pct((port.get("cvar") or 0) * 100))
m4.metric("Max drawdown", fmt_pct((port.get("max_drawdown") or 0) * 100))
m5.metric("Beta vs " + (result.get("benchmark") or "BM"), f"{(port.get('beta') or 0):.2f}")

s1, s2, s3, s4 = st.columns(4)
s1.metric("Sharpe", f"{(port.get('sharpe_ratio') or 0):.2f}")
s2.metric("Sortino", f"{(port.get('sortino_ratio') or 0):.2f}")
s3.metric("Total return", fmt_pct((port.get("total_return") or 0) * 100))
s4.metric("Observations", result.get("observations", "-"))

st.caption(
    f"Period `{result.get('period')}`  |  rf {result.get('risk_free_rate', 0):.2%}  |  "
    f"generated {result.get('generated_at', '-')}"
)

c_left, c_right = st.columns(2)
with c_left:
    st.plotly_chart(
        drawdown_chart(result.get("drawdown_series") or []),
        use_container_width=True,
    )
with c_right:
    st.plotly_chart(
        rolling_volatility_chart(result.get("rolling_volatility_series") or []),
        use_container_width=True,
    )

st.plotly_chart(
    return_histogram_chart(
        result.get("return_histogram") or [],
        var_threshold=result.get("var_threshold"),
    ),
    use_container_width=True,
)

section_title("Per-asset risk")
st.dataframe(
    [
        {
            "Ticker": a.get("ticker") or a.get("label"),
            "Total return %": round((a.get("total_return") or 0) * 100, 2),
            "Vol %": round((a.get("volatility") or 0) * 100, 2),
            "Sharpe": round(a.get("sharpe_ratio") or 0, 2),
            "Sortino": round(a.get("sortino_ratio") or 0, 2),
            "VaR %": round((a.get("var") or 0) * 100, 2),
            "CVaR %": round((a.get("cvar") or 0) * 100, 2),
            "Max DD %": round((a.get("max_drawdown") or 0) * 100, 2),
            "Beta": round(a.get("beta") or 0, 2),
            "Worst day %": round((a.get("worst_day") or 0) * 100, 2),
        }
        for a in (result.get("assets") or [])
    ],
    use_container_width=True,
    hide_index=True,
)

weights = result.get("weights") or []
if weights:
    section_title("Portfolio weights used")
    st.dataframe(
        [
            {
                "Ticker": w.get("ticker"),
                "Weight %": round(w.get("weight_percent") or 0, 2),
            }
            for w in weights
        ],
        use_container_width=True,
        hide_index=True,
    )

if result.get("disclaimer"):
    st.caption(result["disclaimer"])
