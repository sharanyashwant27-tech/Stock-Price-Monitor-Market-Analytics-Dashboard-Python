"""Stock Price Monitor - Streamlit entry / navigation."""

from __future__ import annotations

from pathlib import Path

import streamlit as st

# Must be the first Streamlit command — do not call set_page_config in page modules.
st.set_page_config(
    page_title="Stock Price Monitor",
    page_icon="📈",
    layout="wide",
    initial_sidebar_state="expanded",
)

from dashboard.api_client import check_api_health  # noqa: E402
from dashboard.ui import inject_styles  # noqa: E402

inject_styles()

base = Path(__file__).resolve().parent
pages = [
    st.Page(str(base / "workflow.py"), title="Quick Start", default=True),
    st.Page(str(base / "overview.py"), title="Market Overview"),
    st.Page(str(base / "live_quotes.py"), title="Live Quotes"),
    st.Page(str(base / "live_monitoring.py"), title="Live Monitoring"),
    st.Page(str(base / "watchlist.py"), title="Watchlist"),
    st.Page(str(base / "analytics.py"), title="Analytics"),
    st.Page(str(base / "compare.py"), title="Compare"),
    st.Page(str(base / "portfolio.py"), title="Portfolio"),
    st.Page(str(base / "alerts.py"), title="Alerts"),
    st.Page(str(base / "news.py"), title="News"),
    st.Page(str(base / "reports_page.py"), title="Reports"),
]

with st.sidebar:
    st.markdown("### Stock Price Monitor")
    st.caption("Vibrant market analytics")
    st.divider()
    if check_api_health():
        st.success("API connected")
    else:
        st.error("API offline — start FastAPI on port 8907")

pg = st.navigation(pages)
pg.run()
