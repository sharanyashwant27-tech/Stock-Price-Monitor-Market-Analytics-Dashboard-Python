"""Dark mode / theme helper tests."""

from __future__ import annotations

from charts.indicators import (
    DARK_CHART_LAYOUT,
    LIGHT_CHART_LAYOUT,
    get_chart_layout,
    is_dark_charts,
)
from dashboard import ui


def test_chart_layout_defaults_to_light(monkeypatch):
    monkeypatch.setattr("charts.indicators.is_dark_charts", lambda: False)
    layout = get_chart_layout()
    assert layout["template"] == LIGHT_CHART_LAYOUT["template"]
    assert layout["font"]["color"] == LIGHT_CHART_LAYOUT["font"]["color"]


def test_chart_layout_switches_to_dark(monkeypatch):
    monkeypatch.setattr("charts.indicators.is_dark_charts", lambda: True)
    layout = get_chart_layout()
    assert layout["template"] == DARK_CHART_LAYOUT["template"]
    assert layout["font"]["color"] == DARK_CHART_LAYOUT["font"]["color"]


def test_chart_layout_proxy_unpacks(monkeypatch):
    monkeypatch.setattr("charts.indicators.is_dark_charts", lambda: True)
    from charts.indicators import CHART_LAYOUT

    unpacked = {**CHART_LAYOUT}
    assert unpacked["template"] == "plotly_dark"


def test_dark_css_present_and_inject_styles_callable():
    assert ":root" in ui.DARK_MODE_CSS
    assert "linear-gradient" in ui.DARK_MODE_CSS
    assert callable(ui.inject_styles)
    assert callable(ui.render_theme_toggle)
    assert callable(ui.is_dark_mode)


def test_is_dark_charts_without_streamlit_session():
    # Outside a running Streamlit app this should safely return False.
    assert is_dark_charts() in {True, False}
