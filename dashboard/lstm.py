from __future__ import annotations

import sys
from pathlib import Path

# Project root for charts/services; this dir for sibling modules (api_client, ui).
_HERE = Path(__file__).resolve().parent
_ROOT = _HERE.parent
for _p in (str(_ROOT), str(_HERE)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

# LSTM forecasting dashboard page.

import streamlit as st

from charts.indicators import lstm_forecast_chart, lstm_training_loss_chart
from api_client import api_get, show_api_error
from ui import fmt_money, fmt_pct, hero, inject_styles, section_title

inject_styles()
hero(
    "LSTM Forecasting",
    "Sequence model on historical closes  |  recursive multi-day forecast with confidence band",
)

c1, c2, c3, c4 = st.columns(4)
ticker = c1.text_input("Ticker", value="AAPL").upper().strip()
horizon = c2.selectbox("Horizon (days)", [3, 5, 7, 10, 14, 21, 30], index=2)
history_period = c3.selectbox("Training history", ["6mo", "1y", "2y", "5y"], index=1)
epochs = c4.selectbox("Epochs", [20, 40, 60, 80], index=1)

c5, c6 = st.columns(2)
lookback = c5.slider("Lookback window", min_value=10, max_value=40, value=20, step=1)
hidden_size = c6.selectbox("Hidden units", [8, 16, 24, 32], index=1)

if st.button("Run LSTM forecast", type="primary"):
    with st.spinner(f"Training LSTM and forecasting {ticker}..."):
        try:
            result = api_get(
                f"/lstm/{ticker}",
                params={
                    "horizon_days": horizon,
                    "history_period": history_period,
                    "lookback": lookback,
                    "hidden_size": hidden_size,
                    "epochs": epochs,
                },
            )
            st.session_state["lstm_result"] = result
        except Exception as exc:  # noqa: BLE001
            show_api_error(exc)

result = st.session_state.get("lstm_result")
if not result:
    st.info("Choose a ticker and click **Run LSTM forecast**.")
    st.stop()

section_title(f"{result['ticker']}  |  {result['outlook'].title()} outlook")
m1, m2, m3, m4, m5 = st.columns(5)
m1.metric("Last close", fmt_money(result.get("last_close")))
m2.metric("Predicted", fmt_money(result.get("predicted_close")))
m3.metric("Expected change", fmt_pct(result.get("expected_change_percent")))
m4.metric("Confidence", f"{result.get('confidence', 0):.1f}/100")
m5.metric(
    "Final loss",
    f"{result['final_train_loss']:.5f}" if result.get("final_train_loss") is not None else "—",
)

st.plotly_chart(
    lstm_forecast_chart(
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
    st.caption(
        f"lookback={result.get('lookback')}  |  hidden={result.get('hidden_size')}  |  "
        f"epochs={result.get('epochs')}  |  history={result.get('history_period')}"
    )
    st.caption(result.get("disclaimer") or "")

with right:
    section_title("Training curve")
    st.plotly_chart(
        lstm_training_loss_chart(result.get("training_loss") or []),
        use_container_width=True,
    )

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
