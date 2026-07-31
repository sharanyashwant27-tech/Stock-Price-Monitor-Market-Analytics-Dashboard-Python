"""Schemas for correlation matrix and sector heatmap analytics."""

from datetime import datetime

from pydantic import BaseModel, Field, field_validator


class AnalyticsUniverseRequest(BaseModel):
    tickers: list[str] | None = None
    use_holdings: bool = False
    period: str = "6mo"

    @field_validator("tickers")
    @classmethod
    def normalize_tickers(cls, value: list[str] | None) -> list[str] | None:
        if value is None:
            return None
        cleaned = [t.strip().upper() for t in value if t and str(t).strip()]
        return cleaned or None

    @field_validator("period")
    @classmethod
    def normalize_period(cls, value: str) -> str:
        return value.strip().lower()


class CorrelationRequest(AnalyticsUniverseRequest):
    period: str = "6mo"


class SectorHeatmapRequest(AnalyticsUniverseRequest):
    period: str = "1mo"
    metric: str = Field(default="period_return", description="period_return | day_change")

    @field_validator("metric")
    @classmethod
    def normalize_metric(cls, value: str) -> str:
        return value.strip().lower()


class CorrelationPair(BaseModel):
    ticker_a: str
    ticker_b: str
    correlation: float


class CorrelationResponse(BaseModel):
    tickers: list[str]
    period: str
    observations: int
    matrix: list[list[float]]
    pairs: list[CorrelationPair] = Field(default_factory=list)
    avg_correlation: float
    disclaimer: str
    generated_at: datetime
    provider: str | None = None


class SectorCell(BaseModel):
    ticker: str
    name: str | None = None
    sector: str
    industry: str | None = None
    period_return: float | None = None
    day_change: float | None = None
    value: float | None = None
    price: float | None = None
    market_cap: float | None = None


class SectorSummary(BaseModel):
    sector: str
    ticker_count: int
    avg_value: float | None = None
    best_ticker: str
    worst_ticker: str
    members: list[SectorCell] = Field(default_factory=list)


class SectorHeatmapResponse(BaseModel):
    tickers: list[str]
    period: str
    metric: str
    cells: list[SectorCell]
    sectors: list[SectorSummary]
    disclaimer: str
    generated_at: datetime
    provider: str | None = None
