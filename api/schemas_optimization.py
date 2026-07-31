"""Schemas for portfolio optimization."""

from datetime import datetime

from pydantic import BaseModel, Field, field_validator


class OptimizeRequest(BaseModel):
    tickers: list[str] | None = Field(
        default=None,
        description="Tickers to optimize. If omitted and use_holdings=true, uses portfolio holdings.",
    )
    use_holdings: bool = Field(
        default=False,
        description="When true (and tickers omitted), optimize using current portfolio symbols.",
    )
    period: str = Field(default="1y", description="History period: 3mo | 6mo | 1y | 2y | 5y")
    risk_free_rate: float = Field(default=0.04, ge=0.0, le=0.25)
    objective: str = Field(
        default="max_sharpe",
        description="max_sharpe | min_volatility | target_return",
    )
    target_return: float | None = Field(
        default=None,
        description="Annualized target return (decimal) when objective=target_return",
    )
    frontier_points: int = Field(default=25, ge=5, le=60)

    @field_validator("tickers")
    @classmethod
    def normalize_tickers(cls, value: list[str] | None) -> list[str] | None:
        if value is None:
            return None
        cleaned = [t.strip().upper() for t in value if t and str(t).strip()]
        return cleaned or None

    @field_validator("objective")
    @classmethod
    def normalize_objective(cls, value: str) -> str:
        return value.strip().lower()

    @field_validator("period")
    @classmethod
    def normalize_period(cls, value: str) -> str:
        return value.strip().lower()


class OptimizedWeight(BaseModel):
    ticker: str
    weight: float
    weight_percent: float
    expected_return: float | None = None
    volatility: float | None = None


class FrontierPoint(BaseModel):
    expected_return: float
    volatility: float
    sharpe_ratio: float


class CorrelationPair(BaseModel):
    ticker_a: str
    ticker_b: str
    correlation: float


class CurrentPortfolioStats(BaseModel):
    weights: list[OptimizedWeight]
    expected_return: float
    volatility: float
    sharpe_ratio: float


class OptimizeResponse(BaseModel):
    tickers: list[str]
    period: str
    objective: str
    risk_free_rate: float
    target_return: float | None = None
    observations: int
    weights: list[OptimizedWeight]
    expected_return: float
    volatility: float
    sharpe_ratio: float
    efficient_frontier: list[FrontierPoint] = Field(default_factory=list)
    correlation: list[CorrelationPair] = Field(default_factory=list)
    current_portfolio: CurrentPortfolioStats | None = None
    disclaimer: str
    generated_at: datetime
    provider: str | None = None
