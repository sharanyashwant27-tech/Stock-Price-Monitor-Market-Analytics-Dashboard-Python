"""Correlation matrix and sector heatmap API routes."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from api.deps import get_database
from api.schemas_analytics import (
    CorrelationRequest,
    CorrelationResponse,
    SectorHeatmapRequest,
    SectorHeatmapResponse,
)

router = APIRouter(prefix="/analytics", tags=["analytics"])


@router.post("/correlation", response_model=CorrelationResponse)
def correlation_matrix(
    payload: CorrelationRequest,
    db: Session = Depends(get_database),
) -> CorrelationResponse:
    from services.analytics_service import MarketAnalyticsService

    data = MarketAnalyticsService(db).correlation_matrix(
        tickers=payload.tickers,
        use_holdings=payload.use_holdings,
        period=payload.period,
    )
    return CorrelationResponse(**data)


@router.post("/sector-heatmap", response_model=SectorHeatmapResponse)
def sector_heatmap(
    payload: SectorHeatmapRequest,
    db: Session = Depends(get_database),
) -> SectorHeatmapResponse:
    from services.analytics_service import MarketAnalyticsService

    data = MarketAnalyticsService(db).sector_heatmap(
        tickers=payload.tickers,
        use_holdings=payload.use_holdings,
        period=payload.period,
        metric=payload.metric,
    )
    return SectorHeatmapResponse(**data)
