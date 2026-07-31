"""LSTM forecasting API routes."""

from fastapi import APIRouter, Query

from api.schemas_lstm import LSTMForecastResponse
from services.lstm_service import LSTMForecastService

router = APIRouter(prefix="/lstm", tags=["lstm"])


@router.get("/{ticker}", response_model=LSTMForecastResponse)
def lstm_forecast(
    ticker: str,
    horizon_days: int = Query(7, ge=1, le=30, description="Forecast horizon in business days"),
    history_period: str = Query("1y", description="Training history period"),
    lookback: int = Query(20, ge=5, le=60, description="LSTM lookback window (days)"),
    hidden_size: int = Query(16, ge=4, le=64, description="LSTM hidden units"),
    epochs: int = Query(40, ge=5, le=200, description="Training epochs"),
) -> LSTMForecastResponse:
    data = LSTMForecastService().forecast(
        ticker,
        horizon_days=horizon_days,
        history_period=history_period,
        lookback=lookback,
        hidden_size=hidden_size,
        epochs=epochs,
    )
    return LSTMForecastResponse(**data)
