from __future__ import annotations

import sys
from pathlib import Path

# Project root for charts/services; this dir for sibling modules (api_client, ui).
_HERE = Path(__file__).resolve().parent
_ROOT = _HERE.parent
for _p in (str(_ROOT), str(_HERE)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

# Live monitoring dashboard with ticker tape and FX conversion.

from datetime import datetime, timezone

import streamlit as st

from api_client import api_get, api_post, cached_get_dict, clear_api_cache, show_api_error
from ui import fmt_money, fmt_pct, hero, inject_styles, section_title

inject_styles()
hero("Real-Time Monitoring", "Live ticker  |  watchlist quotes  |  FX conversion")

if st.button("Refresh now", type="primary"):
    clear_api_cache()
    st.rerun()

try:
    quotes = cached_get_dict("/watchlist/quotes")
    indices_payload = cached_get_dict("/market/indices")
    desktop = api_get("/alerts/desktop/pending")
except Exception as exc:  # noqa: BLE001
    show_api_error(exc)
    st.stop()

if desktop:
    for note in desktop:
        st.toast(f"{note.get('title')}: {note.get('body')}", icon="\U0001f514")
    try:
        api_post(
            "/alerts/desktop/ack",
            json={"alert_ids": [n["alert_id"] for n in desktop]},
        )
    except Exception:  # noqa: BLE001
        pass

tape = "    |    ".join(
    f"{q.get('ticker')} {fmt_money(q.get('price'))} ({fmt_pct(q.get('change_percent'))})"
    for q in quotes
    if q.get("price") is not None
)
if tape:
    st.markdown(
        f'<div style="overflow:hidden;white-space:nowrap;background:#0f172a;color:#e2e8f0;'
        f'padding:0.7rem 1rem;border-radius:10px;font-family:IBM Plex Mono,monospace;">'
        f'<marquee>{tape}</marquee></div>',
        unsafe_allow_html=True,
    )
else:
    st.info("Add symbols on the Watchlist page to populate the live ticker.")

st.caption(
    f"Updated (UTC): {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S')}  |  "
    "quotes & indices cached ~30-90s on API  |  click Refresh now to update"
)

indices = indices_payload.get("indices") or []
idx_cols = st.columns(min(5, len(indices) or 1) or 1)
for col, idx in zip(idx_cols, indices, strict=False):
    col.metric(
        idx.get("name", idx.get("symbol")),
        fmt_money(idx.get("price")),
        fmt_pct(idx.get("change_percent")),
    )

if quotes:
    # st.table avoids the AG Grid JS chunk that can fail to dynamic-import.
    st.table(
        [
            {
                "Ticker": q.get("ticker"),
                "Price": q.get("price"),
                "Change %": q.get("change_percent"),
                "Volume": q.get("volume"),
                "Market Cap": q.get("market_cap"),
                "P/E": q.get("pe_ratio"),
                "Div Yield %": q.get("dividend_yield"),
            }
            for q in quotes
        ]
    )

section_title("Currency conversion")
c1, c2, c3, c4 = st.columns(4)
amount = c1.number_input("Amount", min_value=0.0, value=100.0, step=10.0)
frm = c2.text_input("From", value="USD").upper().strip()
to = c3.text_input("To", value="EUR").upper().strip()
if c4.button("Convert", type="primary", use_container_width=True):
    with st.spinner("Converting..."):
        try:
            result = api_get(
                "/stocks/convert",
                params={"amount": amount, "from_currency": frm, "to_currency": to},
            )
            st.success(
                f"{result['amount']} {result['from_currency']} = "
                f"{result['converted']:.4f} {result['to_currency']} "
                f"(rate {result['rate']:.6f})"
            )
        except Exception as exc:  # noqa: BLE001
            show_api_error(exc)
