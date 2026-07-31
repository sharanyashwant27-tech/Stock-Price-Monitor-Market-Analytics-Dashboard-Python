"""Schemas for risk analysis."""

from datetime import datetime

from pydantic import BaseModel, Field, field_validator


class RiskAnalyzeRequest(BaseModel):
    tickers: list[str] | None = Field(
        default=None,
        description="Tickers to analyze. Omit with use_holdings=true to use portfolio holdings.",
    )
    use_holdings: bool = False
    period: str = Field(default="1y", description="3mo | 6mo | 1y | 2y | 5y")
    confidence: float = Field(default=0.95, description="VaR confidence: 0.90 | 0.95 | 0.99")
    risk_free_rate: float = Field(default=0.04, ge=0.0, le=0.25)
    benchmark: str = Field(default="SPY", description="Benchmark ticker for beta")
    weights: list[float] | None = Field(
        default=None,
        description="Optional portfolio weights aligned with tickers (normalized if needed)",
    )

    @field_validator("tickers")
    @classmethod
    def normalize_tickers(cls, value: list[str] | None) -> list[str] | None:
        if value is None:
            return None
        cleaned = [t.strip().upper() for t in value if t and str(t).strip()]
        return cleaned or None

    @field_validator("benchmark")
    @classmethod
    def normalize_benchmark(cls, value: str) -> str:
        return value.strip().upper()

    @field_validator("period")
    @classmethod
    def normalize_period(cls, value: str) -> str:
        return value.strip().lower()


class RiskWeight(BaseModel):
    ticker: str
    weight: float
    weight_percent: float


class AssetRiskMetrics(BaseModel):
    ticker: str | None = None
    label: str | None = None
    total_return: float
    expected_return: float
    volatility: float
    sharpe_ratio: float
    sortino_ratio: float
    var: float
    cvar: float
    max_drawdown: float
    max_drawdown_date: datetime | None = None
    beta: float
    skewness: float
    kurtosis: float
    best_day: float
    worst_day: float
    positive_days_pct: float
    weights: list[RiskWeight] | None = None


class DrawdownPoint(BaseModel):
    date: datetime
    drawdown: float


class RollingVolPoint(BaseModel):
    date: datetime
    volatility: float


class HistogramBin(BaseModel):
    bin_start: float
    bin_end: float
    count: int


class RiskAnalyzeResponse(BaseModel):
    tickers: list[str]
    benchmark: str
    period: str
    confidence: float
    risk_free_rate: float
    observations: int
    weights: list[RiskWeight]
    portfolio: AssetRiskMetrics
    assets: list[AssetRiskMetrics]
    drawdown_series: list[DrawdownPoint] = Field(default_factory=list)
    rolling_volatility_series: list[RollingVolPoint] = Field(default_factory=list)
    return_histogram: list[HistogramBin] = Field(default_factory=list)
    var_threshold: float
    disclaimer: str
    generated_at: datetime
    provider: str | None = None
