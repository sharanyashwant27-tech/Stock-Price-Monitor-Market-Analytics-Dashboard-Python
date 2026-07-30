"""Schemas for AI price prediction."""

from datetime import datetime

from pydantic import BaseModel, Field


class PredictionMetrics(BaseModel):
    mae: float | None = None
    rmse: float | None = None
    r2: float | None = None
    mape: float | None = None


class FeatureImportance(BaseModel):
    feature: str
    importance: float
    source_model: str | None = None


class HistoryPoint(BaseModel):
    date: datetime
    close: float


class ForecastPoint(BaseModel):
    date: datetime
    day: int
    predicted: float
    low: float
    high: float


class PricePredictionResponse(BaseModel):
    ticker: str
    model: str
    history_period: str
    horizon_days: int = Field(..., ge=1, le=30)
    last_close: float
    last_date: datetime
    predicted_close: float
    expected_change_percent: float
    outlook: str
    confidence: float
    metrics: PredictionMetrics
    feature_importance: list[FeatureImportance] = Field(default_factory=list)
    history: list[HistoryPoint]
    forecast: list[ForecastPoint]
    disclaimer: str
    generated_at: datetime
    provider: str | None = None
