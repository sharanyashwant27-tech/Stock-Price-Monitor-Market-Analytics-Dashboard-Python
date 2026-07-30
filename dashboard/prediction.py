from __future__ import annotations

import sys
from pathlib import Path

# Project root for charts/services; this dir for sibling modules (api_client, ui).
_HERE = Path(__file__).resolve().parent
_ROOT = _HERE.parent
for _p in (str(_ROOT), str(_HERE)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

# AI Price Prediction dashboard page.

import streamlit as st

from charts.indicators import feature_importance_chart, prediction_forecast_chart
from api_client import api_get, show_api_error
from ui import fmt_money, fmt_pct, hero, inject_styles, section_title

inject_styles()
hero(
    "AI Price Prediction",
    "Machine-learning forecast from historical prices  |  ensemble Ridge + Forest + Boost",
)

c1, c2, c3, c4 = st.columns(4)
ticker = c1.text_input("Ticker", value="AAPL").upper().strip()
horizon = c2.selectbox("Horizon (days)", [3, 5, 7, 10, 14, 21, 30], index=2)
history_period = c3.selectbox("Training history", ["6mo", "1y", "2y", "5y"], index=1)
model = c4.selectbox("Model", ["ensemble", "ridge", "forest", "boost"], index=0)

if st.button("Run AI prediction", type="primary"):
    with st.spinner(f"Training models and forecasting {ticker}..."):
        try:
            result = api_get(
                f"/predict/{ticker}",
                params={
                    "horizon_days": horizon,
                    "history_period": history_period,
                    "model": model,
                },
            )
            st.session_state["prediction_result"] = result
        except Exception as exc:  # noqa: BLE001
            show_api_error(exc)

result = st.session_state.get("prediction_result")
if not result:
    st.info("Choose a ticker and click **Run AI prediction**.")
    st.stop()

section_title(f"{result['ticker']}  |  {result['outlook'].title()} outlook")
m1, m2, m3, m4, m5 = st.columns(5)
m1.metric("Last close", fmt_money(result.get("last_close")))
m2.metric("Predicted", fmt_money(result.get("predicted_close")))
m3.metric("Expected change", fmt_pct(result.get("expected_change_percent")))
m4.metric("Confidence", f"{result.get('confidence', 0):.1f}/100")
m5.metric("Model", result.get("model", "-").title())

st.plotly_chart(
    prediction_forecast_chart(
        result.get("history") or [],
        result.get("forecast") or [],
        result.get("ticker", ticker),
        outlook=result.get("outlook", "neutral"),
    ),
    use_container_width=True,
)

left, right = st.columns(2)
with left:
    section_title("Holdout metrics")
    metrics = result.get("metrics") or {}
    st.dataframe(
        {
            "MAE": [metrics.get("mae")],
            "RMSE": [metrics.get("rmse")],
            "R²": [metrics.get("r2")],
            "MAPE %": [metrics.get("mape")],
        },
        use_container_width=True,
        hide_index=True,
    )
    st.caption(result.get("disclaimer") or "")

with right:
    importance = result.get("feature_importance") or []
    if importance:
        st.plotly_chart(feature_importance_chart(importance), use_container_width=True)
    else:
        st.info("Feature importance available for forest/boost models.")

section_title("Forecast table")
st.dataframe(
    [
        {
            "Day": p.get("day"),
            "Date": p.get("date"),
            "Predicted": p.get("predicted"),
            "Low": p.get("low"),
            "High": p.get("high"),
        }
        for p in (result.get("forecast") or [])
    ],
    use_container_width=True,
    hide_index=True,
)
