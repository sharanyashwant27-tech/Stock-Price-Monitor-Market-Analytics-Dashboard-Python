"""Streamlit entrypoint (project root)."""

from __future__ import annotations

import runpy
import sys
import traceback
from pathlib import Path
from typing import Callable

import streamlit as st

_ROOT = Path(__file__).resolve().parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from dashboard.api_client import check_api_health
from dashboard.ui import inject_styles, render_theme_toggle


def _page(relative: str) -> Callable[[], None]:
    script = (_ROOT / relative).resolve()

    def run() -> None:
        if not script.is_file():
            st.error(f"Page script missing: {script}")
            return
        dash = str(_ROOT / "dashboard")
        for entry in (str(_ROOT), dash):
            if entry not in sys.path:
                sys.path.insert(0, entry)
        try:
            runpy.run_path(str(script), run_name="__page__")
        except Exception as exc:  # noqa: BLE001
            st.error(f"Failed to render {relative}: {exc}")
            st.code(traceback.format_exc())

    run.__name__ = script.stem
    return run


st.set_page_config(
    page_title="Stock Price Monitor",
    page_icon="\U0001f4c8",
    layout="wide",
    initial_sidebar_state="expanded",
)

inject_styles()

pages = [
    st.Page(_page("dashboard/workflow.py"), title="Quick Start", default=True),
    st.Page(_page("dashboard/overview.py"), title="Market Overview"),
    st.Page(_page("dashboard/live_quotes.py"), title="Live Quotes"),
    st.Page(_page("dashboard/live_monitoring.py"), title="Live Monitoring"),
    st.Page(_page("dashboard/watchlist.py"), title="Watchlist"),
    st.Page(_page("dashboard/analytics.py"), title="Analytics"),
    st.Page(_page("dashboard/prediction.py"), title="AI Price Prediction"),
    st.Page(_page("dashboard/lstm.py"), title="LSTM Forecasting"),
    st.Page(_page("dashboard/compare.py"), title="Compare"),
    st.Page(_page("dashboard/portfolio.py"), title="Portfolio"),
    st.Page(_page("dashboard/portfolio_optimize.py"), title="Portfolio Optimization"),
    st.Page(_page("dashboard/risk.py"), title="Risk Analysis"),
    st.Page(_page("dashboard/market_map.py"), title="Correlation & Sectors"),
    st.Page(_page("dashboard/insider.py"), title="Insider Trading"),
    st.Page(_page("dashboard/options.py"), title="Options Chain"),
    st.Page(_page("dashboard/alerts.py"), title="Alerts"),
    st.Page(_page("dashboard/news.py"), title="News"),
    st.Page(_page("dashboard/reports_page.py"), title="Reports"),
]

with st.sidebar:
    st.markdown("### Stock Price Monitor")
    st.caption("Vibrant market analytics")
    render_theme_toggle()
    st.divider()
    if check_api_health():
        st.success("API connected")
    else:
        st.error("API offline - start FastAPI on port 8907")

pg = st.navigation(pages, position="sidebar", expanded=True)
pg.run()
