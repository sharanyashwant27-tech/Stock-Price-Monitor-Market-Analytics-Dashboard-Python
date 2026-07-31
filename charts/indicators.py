"""Plotly chart builders for the dashboard."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots


LIGHT_CHART_LAYOUT = dict(
    template="plotly_white",
    paper_bgcolor="rgba(255,255,255,0)",
    plot_bgcolor="rgba(240,253,250,0.65)",
    font=dict(family="DM Sans, Segoe UI, sans-serif", color="#0b1220"),
    margin=dict(l=40, r=20, t=50, b=40),
    hovermode="x unified",
    colorway=["#0d9488", "#ea580c", "#0891b2", "#16a34a", "#e11d48", "#f59e0b", "#155e75"],
)

DARK_CHART_LAYOUT = dict(
    template="plotly_dark",
    paper_bgcolor="rgba(15,23,42,0)",
    plot_bgcolor="rgba(30,41,59,0.72)",
    font=dict(family="DM Sans, Segoe UI, sans-serif", color="#e2e8f0"),
    margin=dict(l=40, r=20, t=50, b=40),
    hovermode="x unified",
    colorway=["#2dd4bf", "#fb923c", "#38bdf8", "#4ade80", "#fb7185", "#fbbf24", "#67e8f9"],
)


def is_dark_charts() -> bool:
    """Read dashboard dark-mode flag when Streamlit session is available."""
    try:
        import streamlit as st

        return bool(st.session_state.get("dark_mode", False))
    except Exception:  # noqa: BLE001
        return False


def get_chart_layout() -> dict[str, Any]:
    return DARK_CHART_LAYOUT if is_dark_charts() else LIGHT_CHART_LAYOUT


class _ThemeChartLayout(Mapping):
    """Unpacks to the active light/dark Plotly layout at call time."""

    def __getitem__(self, key: str) -> Any:
        return get_chart_layout()[key]

    def __iter__(self):
        return iter(get_chart_layout())

    def __len__(self) -> int:
        return len(get_chart_layout())


CHART_LAYOUT = _ThemeChartLayout()

def history_to_dataframe(history: dict[str, Any]) -> pd.DataFrame:
    bars = history.get("bars") or []
    df = pd.DataFrame(bars)
    if df.empty:
        return df
    df["date"] = pd.to_datetime(df["date"])
    indicators = history.get("indicators") or {}
    for key, values in indicators.items():
        if values and len(values) == len(df):
            df[key] = values
    return df


def candlestick_chart(
    df: pd.DataFrame,
    ticker: str,
    show_volume: bool = True,
    show_bb: bool = True,
    show_sma: bool = True,
) -> go.Figure:
    rows = 2 if show_volume else 1
    row_heights = [0.72, 0.28] if show_volume else [1.0]
    fig = make_subplots(
        rows=rows,
        cols=1,
        shared_xaxes=True,
        vertical_spacing=0.03,
        row_heights=row_heights,
    )

    fig.add_trace(
        go.Candlestick(
            x=df["date"],
            open=df["open"],
            high=df["high"],
            low=df["low"],
            close=df["close"],
            name="OHLC",
            increasing_line_color="#059669",
            decreasing_line_color="#dc2626",
        ),
        row=1,
        col=1,
    )

    if show_sma and "sma_20" in df.columns:
        fig.add_trace(
            go.Scatter(x=df["date"], y=df["sma_20"], name="SMA 20", line=dict(width=1.5, color="#2563eb")),
            row=1,
            col=1,
        )
    if show_sma and "sma_50" in df.columns:
        fig.add_trace(
            go.Scatter(x=df["date"], y=df["sma_50"], name="SMA 50", line=dict(width=1.5, color="#7c3aed")),
            row=1,
            col=1,
        )
    if show_bb and "bb_upper" in df.columns:
        fig.add_trace(
            go.Scatter(
                x=df["date"],
                y=df["bb_upper"],
                name="BB Upper",
                line=dict(width=1, color="rgba(100,116,139,0.6)", dash="dot"),
            ),
            row=1,
            col=1,
        )
        fig.add_trace(
            go.Scatter(
                x=df["date"],
                y=df["bb_lower"],
                name="BB Lower",
                line=dict(width=1, color="rgba(100,116,139,0.6)", dash="dot"),
                fill="tonexty",
                fillcolor="rgba(148,163,184,0.15)",
            ),
            row=1,
            col=1,
        )

    if show_volume:
        colors = [
            "#059669" if c >= o else "#dc2626"
            for c, o in zip(df["close"], df["open"], strict=False)
        ]
        fig.add_trace(
            go.Bar(x=df["date"], y=df["volume"], name="Volume", marker_color=colors, opacity=0.55),
            row=2,
            col=1,
        )

    fig.update_layout(
        title=f"{ticker} — Candlestick",
        xaxis_rangeslider_visible=False,
        height=560,
        legend=dict(orientation="h", yanchor="bottom", y=1.02),
        **CHART_LAYOUT,
    )
    fig.update_yaxes(title_text="Price", row=1, col=1)
    if show_volume:
        fig.update_yaxes(title_text="Volume", row=2, col=1)
    return fig


def line_price_chart(
    df: pd.DataFrame,
    ticker: str,
    *,
    show_ema: bool = True,
) -> go.Figure:
    """Close-price line chart (Plotly Scatter with mode=lines)."""
    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=df["date"],
            y=df["close"],
            name="Close",
            mode="lines",
            line=dict(color="#0ea5e9", width=2.2),
        )
    )
    if show_ema and "ema_12" in df.columns:
        fig.add_trace(
            go.Scatter(
                x=df["date"],
                y=df["ema_12"],
                name="EMA 12",
                mode="lines",
                line=dict(color="#f59e0b", width=1.5),
            )
        )
    if show_ema and "ema_26" in df.columns:
        fig.add_trace(
            go.Scatter(
                x=df["date"],
                y=df["ema_26"],
                name="EMA 26",
                mode="lines",
                line=dict(color="#8b5cf6", width=1.5),
            )
        )
    fig.update_layout(
        title=f"{ticker} — Line",
        height=420,
        legend=dict(orientation="h", yanchor="bottom", y=1.02),
        **CHART_LAYOUT,
    )
    fig.update_yaxes(title_text="Price")
    return fig


def scatter_price_chart(df: pd.DataFrame, ticker: str) -> go.Figure:
    """Close-price scatter chart with up/down day coloring."""
    colors = [
        "#059669" if c >= o else "#dc2626"
        for c, o in zip(df["close"], df["open"], strict=False)
    ]
    fig = go.Figure(
        go.Scatter(
            x=df["date"],
            y=df["close"],
            name="Close",
            mode="markers",
            marker=dict(
                size=7,
                color=colors,
                opacity=0.85,
                line=dict(width=0.5, color="#0f172a"),
            ),
            customdata=list(zip(df["open"], df["high"], df["low"], df["volume"], strict=False)),
            hovertemplate=(
                "%{x}<br>Close: %{y:.2f}<br>Open: %{customdata[0]:.2f}"
                "<br>High: %{customdata[1]:.2f}<br>Low: %{customdata[2]:.2f}"
                "<br>Volume: %{customdata[3]:,}<extra></extra>"
            ),
        )
    )
    fig.update_layout(
        title=f"{ticker} — Scatter",
        height=420,
        **CHART_LAYOUT,
    )
    fig.update_yaxes(title_text="Price")
    return fig


def moving_average_chart(df: pd.DataFrame, ticker: str) -> go.Figure:
    """Price with SMA / EMA overlays."""
    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=df["date"],
            y=df["close"],
            name="Close",
            mode="lines",
            line=dict(color="#64748b", width=1.5),
        )
    )
    ma_series = (
        ("sma_20", "SMA 20", "#2563eb"),
        ("sma_50", "SMA 50", "#7c3aed"),
        ("ema_12", "EMA 12", "#f59e0b"),
        ("ema_26", "EMA 26", "#0ea5e9"),
    )
    for col, label, color in ma_series:
        if col in df.columns:
            fig.add_trace(
                go.Scatter(
                    x=df["date"],
                    y=df[col],
                    name=label,
                    mode="lines",
                    line=dict(color=color, width=2),
                )
            )
    fig.update_layout(
        title=f"{ticker} — Moving Averages",
        height=440,
        legend=dict(orientation="h", yanchor="bottom", y=1.02),
        **CHART_LAYOUT,
    )
    fig.update_yaxes(title_text="Price")
    return fig


def bollinger_bands_chart(df: pd.DataFrame, ticker: str) -> go.Figure:
    """Close price with Bollinger Bands envelope."""
    fig = go.Figure()
    if "bb_upper" in df.columns and "bb_lower" in df.columns:
        fig.add_trace(
            go.Scatter(
                x=df["date"],
                y=df["bb_upper"],
                name="BB Upper",
                mode="lines",
                line=dict(width=1.2, color="rgba(37,99,235,0.7)", dash="dot"),
            )
        )
        fig.add_trace(
            go.Scatter(
                x=df["date"],
                y=df["bb_lower"],
                name="BB Lower",
                mode="lines",
                line=dict(width=1.2, color="rgba(37,99,235,0.7)", dash="dot"),
                fill="tonexty",
                fillcolor="rgba(37,99,235,0.12)",
            )
        )
    if "bb_middle" in df.columns:
        fig.add_trace(
            go.Scatter(
                x=df["date"],
                y=df["bb_middle"],
                name="BB Middle",
                mode="lines",
                line=dict(width=1.5, color="#2563eb"),
            )
        )
    fig.add_trace(
        go.Scatter(
            x=df["date"],
            y=df["close"],
            name="Close",
            mode="lines",
            line=dict(color="#0f172a", width=1.8),
        )
    )
    fig.update_layout(
        title=f"{ticker} — Bollinger Bands",
        height=440,
        legend=dict(orientation="h", yanchor="bottom", y=1.02),
        **CHART_LAYOUT,
    )
    fig.update_yaxes(title_text="Price")
    return fig


def rsi_chart(df: pd.DataFrame, ticker: str) -> go.Figure:
    fig = go.Figure()
    if "rsi_14" in df.columns:
        fig.add_trace(
            go.Scatter(x=df["date"], y=df["rsi_14"], name="RSI 14", line=dict(color="#0f766e", width=2))
        )
    fig.add_hline(y=70, line_dash="dash", line_color="#dc2626", annotation_text="Overbought")
    fig.add_hline(y=30, line_dash="dash", line_color="#059669", annotation_text="Oversold")
    fig.update_layout(title=f"{ticker} — RSI (14)", height=280, yaxis=dict(range=[0, 100]), **CHART_LAYOUT)
    return fig


def macd_chart(df: pd.DataFrame, ticker: str) -> go.Figure:
    fig = go.Figure()
    if "macd_histogram" in df.columns:
        colors = ["#059669" if v and v >= 0 else "#dc2626" for v in df["macd_histogram"]]
        fig.add_trace(
            go.Bar(x=df["date"], y=df["macd_histogram"], name="Histogram", marker_color=colors, opacity=0.6)
        )
    if "macd" in df.columns:
        fig.add_trace(go.Scatter(x=df["date"], y=df["macd"], name="MACD", line=dict(color="#2563eb", width=2)))
    if "macd_signal" in df.columns:
        fig.add_trace(
            go.Scatter(x=df["date"], y=df["macd_signal"], name="Signal", line=dict(color="#f97316", width=2))
        )
    fig.update_layout(title=f"{ticker} — MACD", height=300, **CHART_LAYOUT)
    return fig


def area_price_chart(df: pd.DataFrame, ticker: str) -> go.Figure:
    fig = go.Figure(
        go.Scatter(
            x=df["date"],
            y=df["close"],
            name="Close",
            fill="tozeroy",
            mode="lines",
            line=dict(color="#0284c7", width=2),
            fillcolor="rgba(2,132,199,0.18)",
        )
    )
    if "vwap" in df.columns:
        fig.add_trace(
            go.Scatter(x=df["date"], y=df["vwap"], name="VWAP", line=dict(color="#f59e0b", width=1.5))
        )
    fig.update_layout(title=f"{ticker} — Area Chart", height=400, **CHART_LAYOUT)
    return fig


def volume_chart(df: pd.DataFrame, ticker: str) -> go.Figure:
    colors = [
        "#059669" if c >= o else "#dc2626"
        for c, o in zip(df["close"], df["open"], strict=False)
    ]
    fig = go.Figure(go.Bar(x=df["date"], y=df["volume"], marker_color=colors, name="Volume"))
    fig.update_layout(title=f"{ticker} — Volume", height=280, **CHART_LAYOUT)
    return fig


def stochastic_chart(df: pd.DataFrame, ticker: str) -> go.Figure:
    fig = go.Figure()
    if "stoch_k" in df.columns:
        fig.add_trace(
            go.Scatter(x=df["date"], y=df["stoch_k"], name="%K", line=dict(color="#2563eb", width=2))
        )
    if "stoch_d" in df.columns:
        fig.add_trace(
            go.Scatter(x=df["date"], y=df["stoch_d"], name="%D", line=dict(color="#f97316", width=2))
        )
    fig.add_hline(y=80, line_dash="dash", line_color="#dc2626")
    fig.add_hline(y=20, line_dash="dash", line_color="#059669")
    fig.update_layout(title=f"{ticker} — Stochastic", height=280, **CHART_LAYOUT)
    return fig


def atr_chart(df: pd.DataFrame, ticker: str) -> go.Figure:
    fig = go.Figure()
    if "atr_14" in df.columns:
        fig.add_trace(
            go.Scatter(x=df["date"], y=df["atr_14"], name="ATR 14", line=dict(color="#7c3aed", width=2))
        )
    fig.update_layout(title=f"{ticker} — ATR", height=260, **CHART_LAYOUT)
    return fig


def comparison_chart(series: list[dict], title: str = "Multi-stock comparison") -> go.Figure:
    fig = go.Figure()
    palette = ["#0ea5e9", "#059669", "#f59e0b", "#8b5cf6", "#dc2626", "#0284c7", "#14b8a6", "#e11d48"]
    for idx, item in enumerate(series):
        points = item.get("points") or []
        fig.add_trace(
            go.Scatter(
                x=[p["date"] for p in points],
                y=[p["value"] for p in points],
                name=item.get("ticker"),
                mode="lines",
                line=dict(width=2, color=palette[idx % len(palette)]),
            )
        )
    fig.update_layout(title=title, height=460, **CHART_LAYOUT)
    return fig


def portfolio_allocation_chart(holdings: list[dict]) -> go.Figure:
    labels = [h["ticker"] for h in holdings if h.get("market_value")]
    values = [h["market_value"] for h in holdings if h.get("market_value")]
    fig = go.Figure(
        data=[
            go.Pie(
                labels=labels,
                values=values,
                hole=0.45,
                textinfo="label+percent",
                marker=dict(colors=["#0ea5e9", "#0284c7", "#0369a1", "#075985", "#0c4a6e", "#164e63"]),
            )
        ]
    )
    fig.update_layout(title="Portfolio Allocation", height=380, **CHART_LAYOUT)
    return fig


def portfolio_performance_bar(holdings: list[dict]) -> go.Figure:
    tickers = [h["ticker"] for h in holdings]
    gains = [h.get("gain_loss_percent") or 0 for h in holdings]
    colors = ["#059669" if g >= 0 else "#dc2626" for g in gains]
    fig = go.Figure(go.Bar(x=tickers, y=gains, marker_color=colors, name="Gain/Loss %"))
    fig.update_layout(title="Holdings Gain/Loss %", height=360, yaxis_title="%", **CHART_LAYOUT)
    return fig


def prediction_forecast_chart(
    history: list[dict],
    forecast: list[dict],
    ticker: str,
    outlook: str = "neutral",
) -> go.Figure:
    """Historical close + AI forecast path with confidence band."""
    fig = go.Figure()
    if history:
        fig.add_trace(
            go.Scatter(
                x=[p["date"] for p in history],
                y=[p["close"] for p in history],
                name="History",
                mode="lines",
                line=dict(color="#0f766e", width=2.2),
            )
        )
    if forecast:
        fig.add_trace(
            go.Scatter(
                x=[p["date"] for p in forecast],
                y=[p["high"] for p in forecast],
                name="Upper band",
                mode="lines",
                line=dict(width=0),
                showlegend=False,
                hoverinfo="skip",
            )
        )
        fig.add_trace(
            go.Scatter(
                x=[p["date"] for p in forecast],
                y=[p["low"] for p in forecast],
                name="Confidence band",
                mode="lines",
                line=dict(width=0),
                fill="tonexty",
                fillcolor="rgba(249, 115, 22, 0.18)",
            )
        )
        accent = {"bullish": "#16a34a", "bearish": "#e11d48"}.get(outlook, "#ea580c")
        fig.add_trace(
            go.Scatter(
                x=[p["date"] for p in forecast],
                y=[p["predicted"] for p in forecast],
                name="AI forecast",
                mode="lines+markers",
                line=dict(color=accent, width=2.6, dash="dash"),
                marker=dict(size=7),
            )
        )
    fig.update_layout(
        title=f"{ticker} — AI Price Prediction ({outlook})",
        height=480,
        legend=dict(orientation="h", yanchor="bottom", y=1.02),
        **CHART_LAYOUT,
    )
    fig.update_yaxes(title_text="Price")
    return fig


def lstm_forecast_chart(
    history: list[dict],
    forecast: list[dict],
    ticker: str,
    outlook: str = "neutral",
) -> go.Figure:
    """Historical close + LSTM forecast path with confidence band."""
    fig = prediction_forecast_chart(history, forecast, ticker, outlook=outlook)
    fig.update_layout(title=f"{ticker} — LSTM Forecast ({outlook})")
    # Rename AI forecast trace if present
    for trace in fig.data:
        if getattr(trace, "name", None) == "AI forecast":
            trace.name = "LSTM forecast"
    return fig


def lstm_training_loss_chart(points: list[dict]) -> go.Figure:
    """Training loss curve across epochs."""
    fig = go.Figure()
    if not points:
        fig.update_layout(title="LSTM Training Loss", height=320, **CHART_LAYOUT)
        return fig
    fig.add_trace(
        go.Scatter(
            x=[p.get("epoch") for p in points],
            y=[p.get("loss") for p in points],
            mode="lines",
            name="Train loss",
            line=dict(color="#0d9488", width=2.4),
        )
    )
    fig.update_layout(
        title="LSTM training loss",
        height=320,
        xaxis_title="Epoch",
        yaxis_title="MSE loss",
        **CHART_LAYOUT,
    )
    return fig


def feature_importance_chart(items: list[dict]) -> go.Figure:
    labels = [i.get("feature") for i in items][::-1]
    values = [i.get("importance") or 0 for i in items][::-1]
    fig = go.Figure(
        go.Bar(
            x=values,
            y=labels,
            orientation="h",
            marker_color="#0d9488",
            name="Importance",
        )
    )
    fig.update_layout(title="Top feature importance", height=360, **CHART_LAYOUT)
    return fig


def efficient_frontier_chart(
    frontier: list[dict],
    *,
    optimal: dict | None = None,
    current: dict | None = None,
) -> go.Figure:
    """Plot mean-variance efficient frontier with optional optimal/current points."""
    fig = go.Figure()
    if frontier:
        fig.add_trace(
            go.Scatter(
                x=[p.get("volatility") for p in frontier],
                y=[p.get("expected_return") for p in frontier],
                mode="lines+markers",
                name="Efficient frontier",
                line=dict(color="#0d9488", width=2.4),
                marker=dict(size=6, color="#0891b2"),
            )
        )
    if optimal:
        fig.add_trace(
            go.Scatter(
                x=[optimal.get("volatility")],
                y=[optimal.get("expected_return")],
                mode="markers",
                name="Optimized",
                marker=dict(size=14, color="#ea580c", symbol="star"),
            )
        )
    if current:
        fig.add_trace(
            go.Scatter(
                x=[current.get("volatility")],
                y=[current.get("expected_return")],
                mode="markers",
                name="Current portfolio",
                marker=dict(size=12, color="#6366f1", symbol="diamond"),
            )
        )
    fig.update_layout(
        title="Efficient Frontier",
        height=420,
        xaxis_title="Volatility (ann.)",
        yaxis_title="Expected return (ann.)",
        legend=dict(orientation="h", yanchor="bottom", y=1.02),
        **CHART_LAYOUT,
    )
    return fig


def optimized_weights_chart(weights: list[dict]) -> go.Figure:
    """Horizontal bar chart of optimized portfolio weights."""
    rows = [w for w in weights if (w.get("weight_percent") or 0) > 0.05]
    rows = sorted(rows, key=lambda w: w.get("weight_percent") or 0)
    fig = go.Figure(
        go.Bar(
            x=[w.get("weight_percent") or 0 for w in rows],
            y=[w.get("ticker") for w in rows],
            orientation="h",
            marker_color="#0f766e",
            text=[f"{(w.get('weight_percent') or 0):.1f}%" for w in rows],
            textposition="auto",
        )
    )
    fig.update_layout(
        title="Optimized Weights",
        height=max(320, 40 * max(len(rows), 1)),
        xaxis_title="Weight %",
        **CHART_LAYOUT,
    )
    return fig


def drawdown_chart(series: list[dict]) -> go.Figure:
    """Underwater drawdown chart (fractional drawdown, typically <= 0)."""
    fig = go.Figure(
        go.Scatter(
            x=[p.get("date") for p in series],
            y=[(p.get("drawdown") or 0) * 100 for p in series],
            mode="lines",
            fill="tozeroy",
            line=dict(color="#e11d48", width=1.8),
            fillcolor="rgba(225, 29, 72, 0.18)",
            name="Drawdown %",
        )
    )
    fig.update_layout(
        title="Portfolio Drawdown",
        height=360,
        yaxis_title="Drawdown %",
        **CHART_LAYOUT,
    )
    return fig


def rolling_volatility_chart(series: list[dict]) -> go.Figure:
    """21-day rolling annualized volatility."""
    fig = go.Figure(
        go.Scatter(
            x=[p.get("date") for p in series],
            y=[(p.get("volatility") or 0) * 100 for p in series],
            mode="lines",
            line=dict(color="#0d9488", width=2.2),
            name="Rolling vol %",
        )
    )
    fig.update_layout(
        title="Rolling Volatility (21d, ann.)",
        height=360,
        yaxis_title="Volatility %",
        **CHART_LAYOUT,
    )
    return fig


def return_histogram_chart(bins: list[dict], var_threshold: float | None = None) -> go.Figure:
    """Daily return histogram with optional historical VaR marker."""
    centers = [
        (((b.get("bin_start") or 0) + (b.get("bin_end") or 0)) / 2) * 100 for b in bins
    ]
    counts = [b.get("count") or 0 for b in bins]
    fig = go.Figure(
        go.Bar(
            x=centers,
            y=counts,
            marker_color="#0891b2",
            name="Daily returns",
        )
    )
    if var_threshold is not None:
        fig.add_vline(
            x=-abs(var_threshold) * 100,
            line_width=2,
            line_dash="dash",
            line_color="#ea580c",
            annotation_text="VaR",
            annotation_position="top",
        )
    fig.update_layout(
        title="Daily Return Distribution",
        height=360,
        xaxis_title="Daily return %",
        yaxis_title="Count",
        **CHART_LAYOUT,
    )
    return fig


def correlation_heatmap_chart(tickers: list[str], matrix: list[list[float]]) -> go.Figure:
    """NxN correlation heatmap."""
    z = matrix or []
    text = [[f"{v:.2f}" for v in row] for row in z]
    fig = go.Figure(
        data=go.Heatmap(
            z=z,
            x=tickers,
            y=tickers,
            zmin=-1,
            zmax=1,
            colorscale=[
                [0.0, "#e11d48"],
                [0.5, "#f8fafc"],
                [1.0, "#0d9488"],
            ],
            colorbar=dict(title="ρ"),
            text=text,
            texttemplate="%{text}",
            hovertemplate="%{y} vs %{x}: %{z:.3f}<extra></extra>",
        )
    )
    size = max(420, 48 * max(len(tickers), 1))
    fig.update_layout(
        title="Return Correlation Matrix",
        height=size,
        xaxis=dict(side="bottom"),
        yaxis=dict(autorange="reversed"),
        **CHART_LAYOUT,
    )
    return fig


def sector_heatmap_chart(cells: list[dict], *, metric_label: str = "Return") -> go.Figure:
    """Ticker x sector heatmap of performance values (as percent)."""
    if not cells:
        fig = go.Figure()
        fig.update_layout(title="Sector Heatmap", height=360, **CHART_LAYOUT)
        return fig

    tickers = [c.get("ticker") for c in cells]
    sectors = sorted({c.get("sector") or "Unknown" for c in cells})
    # One row per ticker, columns = sectors; value only in matching sector
    z = []
    text = []
    for cell in cells:
        row = []
        trow = []
        for sector in sectors:
            if (cell.get("sector") or "Unknown") == sector and cell.get("value") is not None:
                pct = float(cell["value"]) * 100
                row.append(pct)
                trow.append(f"{pct:.1f}%")
            else:
                row.append(None)
                trow.append("")
        z.append(row)
        text.append(trow)

    fig = go.Figure(
        data=go.Heatmap(
            z=z,
            x=sectors,
            y=tickers,
            colorscale=[
                [0.0, "#e11d48"],
                [0.5, "#f8fafc"],
                [1.0, "#16a34a"],
            ],
            zmid=0,
            colorbar=dict(title=f"{metric_label} %"),
            text=text,
            texttemplate="%{text}",
            hovertemplate="Sector %{x}<br>%{y}: %{z:.2f}%<extra></extra>",
        )
    )
    fig.update_layout(
        title=f"Sector Heatmap ({metric_label})",
        height=max(400, 36 * max(len(tickers), 1) + 120),
        yaxis=dict(autorange="reversed"),
        **CHART_LAYOUT,
    )
    return fig


def sector_treemap_chart(cells: list[dict], *, metric_label: str = "Return") -> go.Figure:
    """Hierarchical sector → ticker treemap colored by performance."""
    if not cells:
        fig = go.Figure()
        fig.update_layout(title="Sector Treemap", height=360, **CHART_LAYOUT)
        return fig

    labels = ["Market"]
    parents = [""]
    values = [0]
    colors = [0.0]
    customs = [""]

    sectors = sorted({c.get("sector") or "Unknown" for c in cells})
    for sector in sectors:
        labels.append(sector)
        parents.append("Market")
        values.append(0)
        colors.append(0.0)
        customs.append(sector)

    for cell in cells:
        sector = cell.get("sector") or "Unknown"
        ticker = cell.get("ticker") or "?"
        val = cell.get("value")
        labels.append(ticker)
        parents.append(sector)
        # equal size boxes; color encodes performance
        values.append(1)
        colors.append(float(val) * 100 if val is not None else 0.0)
        customs.append(f"{ticker}: {float(val)*100:.2f}%" if val is not None else ticker)

    # Sector box size = member count
    for i, label in enumerate(labels):
        if label in sectors:
            values[i] = max(sum(1 for c in cells if (c.get("sector") or "Unknown") == label), 1)
    values[0] = sum(values[1 : 1 + len(sectors)])

    fig = go.Figure(
        go.Treemap(
            labels=labels,
            parents=parents,
            values=values,
            marker=dict(
                colors=colors,
                colorscale=[
                    [0.0, "#e11d48"],
                    [0.5, "#f8fafc"],
                    [1.0, "#16a34a"],
                ],
                cmid=0,
                showscale=True,
                colorbar=dict(title=f"{metric_label} %"),
            ),
            text=customs,
            textinfo="label+text",
            hovertemplate="%{label}<br>%{text}<extra></extra>",
        )
    )
    fig.update_layout(title=f"Sector Treemap ({metric_label})", height=480, **CHART_LAYOUT)
    return fig


def insider_activity_chart(transactions: list[dict]) -> go.Figure:
    """Bar chart of insider buy vs sell share volume by date."""
    if not transactions:
        fig = go.Figure()
        fig.update_layout(title="Insider Activity", height=360, **CHART_LAYOUT)
        return fig

    buys: dict[str, float] = {}
    sells: dict[str, float] = {}
    for t in transactions:
        raw = t.get("date")
        if not raw:
            continue
        key = str(raw)[:10]
        shares = abs(float(t.get("shares") or 0))
        side = (t.get("side") or "").lower()
        if side == "buy":
            buys[key] = buys.get(key, 0.0) + shares
        elif side == "sell":
            sells[key] = sells.get(key, 0.0) + shares

    dates = sorted(set(buys) | set(sells))
    fig = go.Figure()
    fig.add_trace(
        go.Bar(
            name="Buys",
            x=dates,
            y=[buys.get(d, 0) for d in dates],
            marker_color="#16a34a",
        )
    )
    fig.add_trace(
        go.Bar(
            name="Sells",
            x=dates,
            y=[sells.get(d, 0) for d in dates],
            marker_color="#e11d48",
        )
    )
    fig.update_layout(
        title="Insider buy / sell volume (shares)",
        barmode="group",
        height=380,
        yaxis_title="Shares",
        **CHART_LAYOUT,
    )
    return fig


def options_oi_volume_chart(
    calls: list[dict],
    puts: list[dict],
    *,
    underlying_price: float | None = None,
) -> go.Figure:
    """Open interest by strike for calls and puts."""
    call_map = {
        float(c["strike"]): float(c.get("open_interest") or 0)
        for c in calls
        if c.get("strike") is not None
    }
    put_map = {
        float(p["strike"]): float(p.get("open_interest") or 0)
        for p in puts
        if p.get("strike") is not None
    }
    strikes = sorted(set(call_map) | set(put_map))
    fig = go.Figure()
    if not strikes:
        fig.update_layout(title="Options Open Interest", height=360, **CHART_LAYOUT)
        return fig

    fig.add_trace(
        go.Bar(
            name="Call OI",
            x=strikes,
            y=[call_map.get(s, 0) for s in strikes],
            marker_color="#16a34a",
        )
    )
    fig.add_trace(
        go.Bar(
            name="Put OI",
            x=strikes,
            y=[put_map.get(s, 0) for s in strikes],
            marker_color="#e11d48",
        )
    )
    if underlying_price is not None:
        fig.add_vline(
            x=underlying_price,
            line_dash="dash",
            line_color="#0d9488",
            annotation_text="Spot",
            annotation_position="top",
        )
    fig.update_layout(
        title="Open interest by strike",
        barmode="group",
        height=400,
        xaxis_title="Strike",
        yaxis_title="Open interest",
        **CHART_LAYOUT,
    )
    return fig


def options_iv_smile_chart(
    smile: list[dict],
    *,
    underlying_price: float | None = None,
) -> go.Figure:
    """Implied volatility smile / skew across strikes."""
    fig = go.Figure()
    if not smile:
        fig.update_layout(title="IV Smile", height=360, **CHART_LAYOUT)
        return fig

    strikes = [p.get("strike") for p in smile]
    call_iv = [
        (p.get("call_iv") * 100 if p.get("call_iv") is not None else None) for p in smile
    ]
    put_iv = [
        (p.get("put_iv") * 100 if p.get("put_iv") is not None else None) for p in smile
    ]
    mid_iv = [
        (p.get("mid_iv") * 100 if p.get("mid_iv") is not None else None) for p in smile
    ]
    fig.add_trace(
        go.Scatter(
            name="Call IV",
            x=strikes,
            y=call_iv,
            mode="lines+markers",
            line=dict(color="#16a34a"),
        )
    )
    fig.add_trace(
        go.Scatter(
            name="Put IV",
            x=strikes,
            y=put_iv,
            mode="lines+markers",
            line=dict(color="#e11d48"),
        )
    )
    fig.add_trace(
        go.Scatter(
            name="OTM IV",
            x=strikes,
            y=mid_iv,
            mode="lines",
            line=dict(color="#0d9488", width=3, dash="dot"),
        )
    )
    if underlying_price is not None:
        fig.add_vline(
            x=underlying_price,
            line_dash="dash",
            line_color="#155e75",
            annotation_text="Spot",
            annotation_position="top",
        )
    fig.update_layout(
        title="Implied volatility smile",
        height=400,
        xaxis_title="Strike",
        yaxis_title="IV %",
        **CHART_LAYOUT,
    )
    return fig


def institutional_holders_chart(holders: list[dict], *, top_n: int = 10) -> go.Figure:
    """Horizontal bar of top institutional holders by % held."""
    if not holders:
        fig = go.Figure()
        fig.update_layout(title="Institutional Holders", height=360, **CHART_LAYOUT)
        return fig

    ranked = sorted(
        holders,
        key=lambda h: float(h.get("pct_held") or 0),
        reverse=True,
    )[:top_n]
    names = [h.get("holder") or "?" for h in ranked][::-1]
    pcts = [float(h.get("pct_held") or 0) * 100 for h in ranked][::-1]
    fig = go.Figure(
        go.Bar(
            x=pcts,
            y=names,
            orientation="h",
            marker_color="#0d9488",
            text=[f"{p:.2f}%" for p in pcts],
            textposition="outside",
        )
    )
    fig.update_layout(
        title=f"Top {len(ranked)} institutional holders",
        height=max(320, 40 * len(ranked) + 80),
        xaxis_title="% Held",
        margin=dict(l=160, r=40, t=50, b=40),
        **{k: v for k, v in CHART_LAYOUT.items() if k != "margin"},
    )
    return fig
