from __future__ import annotations

import sys
from pathlib import Path

# Project root for charts/services; this dir for sibling modules (api_client, ui).
_HERE = Path(__file__).resolve().parent
_ROOT = _HERE.parent
for _p in (str(_ROOT), str(_HERE)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

# Price alerts page - expanded conditions and notification channels.

import streamlit as st

from api_client import api_delete, api_get, api_post, show_api_error
from ui import hero, inject_styles

inject_styles()
hero(
    "Alerts",
    "Price  |  % change  |  RSI  |  volume spike - Email / Telegram / Desktop notifications",
)

CONDITIONS = [
    "above",
    "below",
    "percent_change",
    "rsi_overbought",
    "rsi_oversold",
    "volume_spike",
]

with st.expander("Create alert", expanded=True):
    with st.form("create_alert"):
        c1, c2, c3 = st.columns(3)
        ticker = c1.text_input("Ticker", value="AAPL").upper().strip()
        condition = c2.selectbox("Condition", CONDITIONS)
        target = c3.number_input("Target price (above/below)", min_value=0.0, value=200.0, step=1.0)
        threshold = st.number_input(
            "Threshold (% / RSI / volume multiplier)",
            min_value=0.0,
            value=5.0,
            step=0.5,
            help="percent_change: %, RSI: level, volume_spike: multiplier vs avg",
        )
        n1, n2, n3 = st.columns(3)
        notify_email = n1.checkbox("Email", value=False)
        notify_telegram = n2.checkbox("Telegram", value=False)
        notify_desktop = n3.checkbox("Desktop notification", value=True)
        email = st.text_input("Notification email", value="alerts@example.com")
        telegram_chat_id = st.text_input("Telegram chat ID", value="")
        message = st.text_input("Message (optional)", value="")
        if st.form_submit_button("Create alert", type="primary"):
            payload = {
                "ticker": ticker,
                "condition": condition,
                "target_price": target if condition in {"above", "below"} else None,
                "threshold": threshold
                if condition
                in {"percent_change", "rsi_overbought", "rsi_oversold", "volume_spike"}
                else None,
                "email": email if notify_email else None,
                "telegram_chat_id": telegram_chat_id or None,
                "notify_email": notify_email,
                "notify_telegram": notify_telegram,
                "notify_desktop": notify_desktop,
                "message": message or None,
            }
            try:
                with st.spinner("Creating alert..."):
                    api_post("/alerts", json=payload)
                st.success("Alert created.")
                st.rerun()
            except Exception as exc:  # noqa: BLE001
                show_api_error(exc)

c_check, c_refresh = st.columns(2)
if c_check.button("Run alert check now", type="secondary"):
    with st.spinner("Checking alerts..."):
        try:
            result = api_post("/alerts/check")
            st.success(f"Checked. Triggered: {result.get('triggered_count', 0)}")
            if result.get("triggered"):
                st.json(result["triggered"])
        except Exception as exc:  # noqa: BLE001
            show_api_error(exc)

if c_refresh.button("Refresh list"):
    st.rerun()

# Desktop notifications poll
try:
    pending = api_get("/alerts/desktop/pending")
    if pending:
        for note in pending:
            st.toast(f"{note.get('title')}: {note.get('body')}", icon="\U0001f514")
        api_post("/alerts/desktop/ack", json={"alert_ids": [n["alert_id"] for n in pending]})
except Exception:  # noqa: BLE001
    pass

with st.spinner("Loading alerts..."):
    try:
        data = api_get("/alerts", params={"page": 1, "page_size": 100})
    except Exception as exc:  # noqa: BLE001
        show_api_error(exc)
        st.stop()

items = data.get("items") or []
st.caption(f"{data.get('total', 0)} alert(s)")
if not items:
    st.info("No alerts configured.")
else:
    st.dataframe(
        [
            {
                "ID": a["id"],
                "Ticker": a["ticker"],
                "Condition": a["condition"],
                "Target": a.get("target_price"),
                "Threshold": a.get("threshold"),
                "Last Price": a.get("last_price"),
                "Last Value": a.get("last_value"),
                "Status": a["status"],
                "Email": a.get("notify_email"),
                "Telegram": a.get("notify_telegram"),
                "Desktop": a.get("notify_desktop"),
                "Message": a.get("message"),
            }
            for a in items
        ],
        use_container_width=True,
        hide_index=True,
    )
    labels = {
        f"{a['ticker']} {a['condition']} (#{a['id']})": a["id"] for a in items
    }
    selected = st.selectbox("Delete alert", options=list(labels.keys()))
    if st.button("Delete selected alert"):
        try:
            api_delete(f"/alerts/{labels[selected]}")
            st.success("Deleted.")
            st.rerun()
        except Exception as exc:  # noqa: BLE001
            show_api_error(exc)
