"""Plotly chart builders for the dashboard."""

from __future__ import annotations

from typing import Any

import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots


CHART_LAYOUT = dict(
    template="plotly_white",
    paper_bgcolor="rgba(255,255,255,0)",
    plot_bgcolor="rgba(240,253,250,0.65)",
    font=dict(family="DM Sans, Segoe UI, sans-serif", color="#0b1220"),
    margin=dict(l=40, r=20, t=50, b=40),
    hovermode="x unified",
    colorway=["#0d9488", "#ea580c", "#0891b2", "#16a34a", "#e11d48", "#f59e0b", "#155e75"],
)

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
