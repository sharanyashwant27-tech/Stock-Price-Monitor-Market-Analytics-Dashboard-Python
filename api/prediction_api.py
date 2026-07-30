"""AI price prediction API routes."""

from fastapi import APIRouter, Query

from api.schemas_prediction import PricePredictionResponse
from services.prediction_service import PredictionService

router = APIRouter(prefix="/predict", tags=["prediction"])


@router.get("/{ticker}", response_model=PricePredictionResponse)
def predict_price(
    ticker: str,
    horizon_days: int = Query(7, ge=1, le=30, description="Forecast horizon in business days"),
    history_period: str = Query("1y", description="Training history period"),
    model: str = Query(
        "ensemble",
        description="Model: ensemble | ridge | forest | boost",
    ),
) -> PricePredictionResponse:
    data = PredictionService().predict(
        ticker,
        horizon_days=horizon_days,
        history_period=history_period,
        model=model,
    )
    return PricePredictionResponse(**data)
