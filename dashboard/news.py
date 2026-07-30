from __future__ import annotations

import sys
from pathlib import Path

# Project root for charts/services; this dir for sibling modules (api_client, ui).
_HERE = Path(__file__).resolve().parent
_ROOT = _HERE.parent
for _p in (str(_ROOT), str(_HERE)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

# News integration with sentiment and AI summary.

import streamlit as st

from api_client import api_get, show_api_error
from ui import hero, inject_styles, section_title

inject_styles()
hero("News Integration", "Latest headlines, sentiment scores, and AI summary")

ticker = st.text_input("Company ticker (leave blank for broad market)", value="AAPL").strip().upper()
if st.button("Load news", type="primary"):
    with st.spinner("Fetching headlines..."):
        try:
            params = {"limit": 15}
            if ticker:
                params["ticker"] = ticker
            st.session_state["news_feed"] = api_get("/news", params=params)
        except Exception as exc:  # noqa: BLE001
            show_api_error(exc)

feed = st.session_state.get("news_feed")
if not feed:
    st.info("Click **Load news** to fetch headlines.")
    st.stop()

section_title("AI Summary")
st.write(feed.get("ai_summary"))
st.metric("Average sentiment", f"{feed.get('average_sentiment', 0):+.3f}")

section_title("Headlines")
for article in feed.get("articles") or []:
    with st.container():
        st.markdown(f"**{article.get('title')}**")
        meta = (
            f"{article.get('publisher') or 'Unknown'}  |  "
            f"Sentiment: {article.get('sentiment_label')} ({article.get('sentiment_score'):+.2f})"
        )
        st.caption(meta)
        if article.get("link"):
            st.markdown(f"[Open article]({article['link']})")
        st.divider()
