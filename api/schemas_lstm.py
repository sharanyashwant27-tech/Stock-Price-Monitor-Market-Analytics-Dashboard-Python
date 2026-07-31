"""Schemas for LSTM price forecasting."""

from datetime import datetime

from pydantic import BaseModel, Field


class LSTMMetrics(BaseModel):
    mae: float | None = None
    rmse: float | None = None
    r2: float | None = None
    mape: float | None = None


class LSTMHistoryPoint(BaseModel):
    date: datetime
    close: float


class LSTMForecastPoint(BaseModel):
    date: datetime
    day: int
    predicted: float
    low: float
    high: float


class LSTMTrainLossPoint(BaseModel):
    epoch: int
    loss: float


class LSTMForecastResponse(BaseModel):
    ticker: str
    model: str = "lstm"
    history_period: str
    horizon_days: int = Field(..., ge=1, le=30)
    lookback: int
    hidden_size: int
    epochs: int
    last_close: float
    last_date: datetime
    predicted_close: float
    expected_change_percent: float
    outlook: str
    confidence: float
    metrics: LSTMMetrics
    training_loss: list[LSTMTrainLossPoint] = Field(default_factory=list)
    final_train_loss: float | None = None
    history: list[LSTMHistoryPoint]
    forecast: list[LSTMForecastPoint]
    disclaimer: str
    generated_at: datetime
    provider: str | None = None
