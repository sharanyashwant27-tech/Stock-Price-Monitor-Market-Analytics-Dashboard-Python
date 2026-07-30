"""Schemas for reports and market overview."""

from datetime import datetime
from enum import Enum

from pydantic import BaseModel, Field


class ReportFormat(str, Enum):
    CSV = "csv"
    EXCEL = "excel"
    PDF = "pdf"


class ReportType(str, Enum):
    PORTFOLIO = "portfolio"
    WATCHLIST = "watchlist"
    MARKET = "market"
    DAILY = "daily"
    WEEKLY = "weekly"
    MONTHLY = "monthly"


class ReportRequest(BaseModel):
    report_type: ReportType = ReportType.PORTFOLIO
    format: ReportFormat = ReportFormat.CSV


class ReportResponse(BaseModel):
    filename: str
    format: ReportFormat
    report_type: ReportType
    download_path: str
    generated_at: datetime
    size_bytes: int


class MarketIndex(BaseModel):
    symbol: str
    name: str
    price: float | None = None
    change: float | None = None
    change_percent: float | None = None


class MarketOverview(BaseModel):
    indices: list[MarketIndex]
    top_gainers: list[dict]
    top_losers: list[dict]
    fetched_at: datetime
    note: str | None = None


class IndicatorRequest(BaseModel):
    ticker: str = Field(..., min_length=1, max_length=16)
    period: str = Field(default="6mo")
    interval: str = Field(default="1d")
    indicators: list[str] = Field(
        default_factory=lambda: [
            "sma",
            "ema",
            "rsi",
            "macd",
            "bollinger",
            "vwap",
            "stochastic",
            "atr",
        ]
    )
