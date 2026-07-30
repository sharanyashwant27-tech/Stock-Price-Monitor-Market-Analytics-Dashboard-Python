from __future__ import annotations

import sys
from pathlib import Path

# Project root for charts/services; this dir for sibling modules (api_client, ui).
_HERE = Path(__file__).resolve().parent
_ROOT = _HERE.parent
for _p in (str(_ROOT), str(_HERE)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

# Sample end-to-end workflow: Search -> Fetch -> Display -> Watchlist -> Alert -> Email.

import streamlit as st

from charts.indicators import (
    candlestick_chart,
    history_to_dataframe,
    macd_chart,
    rsi_chart,
)
from api_client import api_get, api_post, show_api_error
from ui import fmt_money, fmt_pct, hero, inject_styles, step_card, section_title

inject_styles()
hero(
    "Sample Workflow",
    "Search -> Fetch -> Price  |  Chart  |  Indicators -> Watchlist -> Alert -> Email",
)

# Progress tracker
STEPS = [
    "1. Search",
    "2. Fetch data",
    "3. Display",
    "4. Watchlist",
    "5. Create alert",
    "6. Receive email",
]
done = {
    1: bool(st.session_state.get("wf_search_results")),
    2: bool(st.session_state.get("wf_quote")),
    3: bool(st.session_state.get("wf_history")),
    4: bool(st.session_state.get("wf_watchlist_added")),
    5: bool(st.session_state.get("wf_alert_created")),
    6: bool(st.session_state.get("wf_email_checked")),
}
progress_cols = st.columns(6)
for i, (col, label) in enumerate(zip(progress_cols, STEPS, strict=True), start=1):
    with col:
        step_card(label, done=done[i])

st.divider()

# â”€â”€ Step 1: Search â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
section_title("1  |  Search")
s1, s2 = st.columns([3, 1])
query = s1.text_input(
    "Search stocks by ticker or name",
    value=st.session_state.get("wf_query", "AAPL"),
    placeholder="e.g. AAPL, Microsoft, NVDA",
    key="wf_query_input",
)
if s2.button("Search", type="primary", use_container_width=True):
    st.session_state["wf_query"] = query.strip()
    with st.spinner(f'Searching "{query.strip()}"...'):
        try:
            results = api_get("/stocks/search", params={"q": query.strip() or "AAPL", "limit": 10})
            st.session_state["wf_search_results"] = results
            if results:
                st.session_state["wf_selected"] = results[0]["ticker"]
            st.success(f"Found {len(results)} result(s).")
        except Exception as exc:  # noqa: BLE001
            show_api_error(exc)

results = st.session_state.get("wf_search_results") or []
if results:
    st.dataframe(results, use_container_width=True, hide_index=True)
    tickers = [r["ticker"] for r in results if r.get("ticker")]
    selected = st.selectbox(
        "Select ticker",
        options=tickers,
        index=tickers.index(st.session_state["wf_selected"])
        if st.session_state.get("wf_selected") in tickers
        else 0,
    )
    st.session_state["wf_selected"] = selected
else:
    selected = st.text_input("Or enter ticker directly", value="AAPL").upper().strip()
    st.session_state["wf_selected"] = selected

st.divider()

# â”€â”€ Step 2 & 3: Fetch + Display â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
section_title("2-3  |  Fetch & display price, chart, indicators")
f1, f2 = st.columns([1, 3])
if f1.button("Fetch stock data", type="primary", use_container_width=True):
    symbol = (st.session_state.get("wf_selected") or "AAPL").upper().strip()
    with st.spinner(f"Fetching quote, chart, and indicators for {symbol}..."):
        try:
            quote = api_get(f"/stocks/{symbol}/quote")
            history = api_get(
                f"/stocks/{symbol}/history",
                params={
                    "period": "6mo",
                    "interval": "1d",
                    "indicators": "sma,ema,bollinger,rsi,macd",
                },
            )
            st.session_state["wf_quote"] = quote
            st.session_state["wf_history"] = history
            st.success(f"Loaded {symbol}.")
        except Exception as exc:  # noqa: BLE001
            show_api_error(exc)

quote = st.session_state.get("wf_quote")
history = st.session_state.get("wf_history")

if quote:
    st.markdown(f"**{quote.get('ticker')}** - {quote.get('name') or 'Quote'}")
    m1, m2, m3, m4, m5 = st.columns(5)
    m1.metric("Price", fmt_money(quote.get("price")))
    m2.metric("Change", fmt_money(quote.get("change")), fmt_pct(quote.get("change_percent")))
    m3.metric("Volume", f"{quote['volume']:,}" if quote.get("volume") else "-")
    m4.metric("Market Cap", fmt_money(quote.get("market_cap")))
    m5.metric("P/E", f"{quote['pe_ratio']:.2f}" if quote.get("pe_ratio") else "-")

if history:
    df = history_to_dataframe(history)
    if not df.empty:
        ticker = history.get("ticker") or st.session_state.get("wf_selected", "")
        st.plotly_chart(
            candlestick_chart(df, ticker, show_volume=True, show_bb=True, show_sma=True),
            use_container_width=True,
        )
        with st.expander("RSI & MACD indicators", expanded=False):
            ind1, ind2 = st.columns(2)
            with ind1:
                st.plotly_chart(rsi_chart(df, ticker), use_container_width=True)
            with ind2:
                st.plotly_chart(macd_chart(df, ticker), use_container_width=True)
    else:
        st.warning("History returned empty bars.")

st.divider()

# â”€â”€ Step 4: Watchlist â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
section_title("4  |  Add to watchlist")
symbol = (st.session_state.get("wf_selected") or (quote or {}).get("ticker") or "AAPL").upper()
w1, w2 = st.columns([1, 3])
if w1.button(f"Add {symbol} to watchlist", type="primary", use_container_width=True):
    with st.spinner(f"Adding {symbol}..."):
        try:
            api_post("/watchlist", json={"ticker": symbol})
            st.session_state["wf_watchlist_added"] = True
            st.success(f"{symbol} added to watchlist.")
        except Exception as exc:  # noqa: BLE001
            # Treat duplicate as success for the workflow
            msg = str(getattr(exc, "message", exc))
            if "already" in msg.lower() or "exists" in msg.lower() or "409" in msg:
                st.session_state["wf_watchlist_added"] = True
                st.info(f"{symbol} is already on the watchlist.")
            else:
                show_api_error(exc)

if st.session_state.get("wf_watchlist_added"):
    st.caption(f"âœ“ {symbol} is on your watchlist.")

st.divider()

# â”€â”€ Step 5: Create alert â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
section_title("5  |  Create alert")
if "wf_delivery" not in st.session_state:
    try:
        st.session_state["wf_delivery"] = api_get("/alerts/delivery-status")
    except Exception:  # noqa: BLE001
        st.session_state["wf_delivery"] = {
            "email_enabled": False,
            "smtp_configured": False,
            "default_alert_email": "alerts@example.com",
            "note": "Could not load delivery status.",
        }
delivery = st.session_state["wf_delivery"]


default_email = delivery.get("default_alert_email") or "alerts@example.com"
price = (quote or {}).get("price") or 200.0
# Default: condition "above" with target below live price so step 6 can trigger immediately
suggested_target = round(float(price) * 0.95, 2) if price else 200.0

with st.form("wf_create_alert"):
    a1, a2, a3 = st.columns(3)
    alert_ticker = a1.text_input("Ticker", value=symbol)
    condition = a2.selectbox("Condition", ["above", "below"], index=0)
    target = a3.number_input("Target price", min_value=0.0, value=float(suggested_target), step=1.0)
    st.caption(
        f"Suggested target {suggested_target} is below the live price so **above** triggers on check."
    )

    email = st.text_input("Email for notification", value=default_email)
    notify_desktop = st.checkbox("Also show desktop toast", value=True)
    submitted = st.form_submit_button("Create email alert", type="primary")
    if submitted:
        payload = {
            "ticker": alert_ticker.upper().strip(),
            "condition": condition,
            "target_price": target,
            "email": email,
            "notify_email": True,
            "notify_telegram": False,
            "notify_desktop": notify_desktop,
            "message": f"Workflow alert: {alert_ticker} {condition} {target}",
        }
        try:
            with st.spinner("Creating alert..."):
                created = api_post("/alerts", json=payload)
            st.session_state["wf_alert_created"] = True
            st.session_state["wf_alert_id"] = created.get("id")
            st.success(f"Alert #{created.get('id')} created for {alert_ticker.upper()}.")
        except Exception as exc:  # noqa: BLE001
            show_api_error(exc)

st.divider()

# â”€â”€ Step 6: Receive email â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
section_title("6  |  Receive email")
st.caption(
    "Alerts are delivered to the **local inbox** automatically. "
    "Real Gmail/SMTP is optional and not required for this workflow."
)

if delivery.get("email_enabled") and delivery.get("smtp_configured"):
    st.success(f"SMTP is ON ({delivery.get('smtp_host')}) - real emails will also be sent.")
else:
    st.success("Local inbox is ready - triggered alerts appear below (no SMTP setup needed).")

with st.expander("Optional: configure real SMTP email later", expanded=False):
    st.markdown(
        "Only needed if you want mail in a real inbox. "
        "Leave this alone to keep using the built-in local inbox."
    )
    st.code(
        "ALERT_EMAIL_ENABLED=true\n"
        "SMTP_HOST=smtp.gmail.com\n"
        "SMTP_PORT=587\n"
        "SMTP_USER=your@gmail.com\n"
        "SMTP_PASSWORD=your_app_password\n"
        "SMTP_FROM=your@gmail.com\n"
        "DEFAULT_ALERT_EMAIL=you@example.com",
        language="env",
    )

# Suggest a target that will trigger so step 6 can complete
live_price = (quote or {}).get("price")
if live_price and st.session_state.get("wf_alert_created"):
    st.caption(
        f"Tip: live price is {fmt_money(live_price)}. "
        "If nothing triggers, recreate the alert with target below the price (condition: above) "
        "or above the price (condition: below)."
    )

if st.button("Check alerts & open inbox", type="primary"):
    with st.spinner("Evaluating alerts and delivering notifications..."):
        try:
            result = api_post("/alerts/check")
            st.session_state["wf_email_checked"] = True
            st.session_state["wf_check_result"] = result
            count = result.get("triggered_count", 0)
            if count:
                st.success(f"{count} alert(s) triggered - notification delivered to local inbox.")
            else:
                st.info(
                    "No alerts triggered yet. Recreate the alert with a target the live price "
                    "already crosses, then click this button again."
                )
            # Refresh delivery / outbox after check
            try:
                st.session_state["wf_delivery"] = api_get("/alerts/delivery-status")
                delivery = st.session_state["wf_delivery"]
            except Exception:  # noqa: BLE001
                pass
        except Exception as exc:  # noqa: BLE001
            show_api_error(exc)

# Desktop toasts after an alert check
if st.session_state.get("wf_email_checked"):
    try:
        pending = api_get("/alerts/desktop/pending")
        if pending:
            for note in pending:
                st.toast(f"{note.get('title')}: {note.get('body')}", icon="\U0001f514")
            api_post(
                "/alerts/desktop/ack",
                json={"alert_ids": [n["alert_id"] for n in pending]},
            )
    except Exception:  # noqa: BLE001
        pass

# Show received email from local outbox
outbox = None
try:
    outbox_resp = api_get("/alerts/email-outbox/latest")
    if outbox_resp.get("found"):
        outbox = outbox_resp
except Exception:  # noqa: BLE001
    outbox = (delivery.get("latest_outbox") if delivery else None)

if outbox and outbox.get("body"):
    st.markdown("**Inbox - latest alert email**")
    st.text_area("Received message", value=outbox["body"], height=220, disabled=True)
    st.caption(f"Saved at: {outbox.get('path') or outbox.get('updated_at') or 'local outbox'}")
    st.session_state["wf_email_checked"] = True
elif st.session_state.get("wf_email_checked"):
    st.caption("Inbox is empty for this check - trigger an alert to receive a message here.")

if (
    st.session_state.get("wf_watchlist_added")
    and st.session_state.get("wf_alert_created")
    and st.session_state.get("wf_email_checked")
    and outbox
    and outbox.get("body")
):
    st.balloons()
    st.success("Workflow complete - search, chart, watchlist, alert, and email inbox verified.")
