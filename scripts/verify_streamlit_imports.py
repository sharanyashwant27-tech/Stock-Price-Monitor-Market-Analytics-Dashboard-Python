"""Verify Streamlit page imports resolve without the dashboard package name."""

from __future__ import annotations

import ast
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

# Root entry uses package imports
from dashboard.api_client import check_api_health  # noqa: E402
from dashboard.ui import inject_styles, render_theme_toggle  # noqa: E402

assert callable(check_api_health)
assert callable(inject_styles)
assert callable(render_theme_toggle)

# Page modules use sibling imports when script dir is dashboard/
DASH = ROOT / "dashboard"
sys.path.insert(0, str(DASH))

import api_client  # noqa: E402
import ui  # noqa: E402

pages = [
    "workflow.py",
    "overview.py",
    "live_quotes.py",
    "live_monitoring.py",
    "watchlist.py",
    "analytics.py",
    "prediction.py",
    "lstm.py",
    "compare.py",
    "portfolio.py",
    "portfolio_optimize.py",
    "risk.py",
    "market_map.py",
    "insider.py",
    "options.py",
    "alerts.py",
    "news.py",
    "reports_page.py",
]
for name in pages:
    text = (DASH / name).read_text(encoding="utf-8")
    tree = ast.parse(text)
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module and node.module.startswith("dashboard"):
            raise SystemExit(f"{name} still imports {node.module}")

print("OK: streamlit_app package imports + page sibling imports verified")
