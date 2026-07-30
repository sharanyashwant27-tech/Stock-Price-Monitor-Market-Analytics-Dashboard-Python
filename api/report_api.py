"""Reports and market overview API routes."""

from pathlib import Path

from fastapi import APIRouter, Depends, Query
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from api.deps import get_database
from api.schemas_news import NewsFeedResponse
from api.schemas_report import MarketOverview, ReportRequest, ReportResponse
from services.market_service import MarketService
from services.news_service import NewsService
from reports.report_generator import ReportService
from utils.helpers import NotFoundError

router = APIRouter(tags=["reports"])


@router.get("/market/overview", response_model=MarketOverview)
def market_overview(
    refresh: bool = Query(False, description="Bypass server cache and refetch quotes"),
) -> MarketOverview:
    return MarketOverview(**MarketService().overview(refresh=refresh))


@router.get("/market/indices")
def market_indices(
    refresh: bool = Query(False, description="Bypass server cache and refetch quotes"),
) -> dict:
    """Fast indices-only feed for live monitoring (cached)."""
    return MarketService().indices(refresh=refresh)


@router.get("/news", response_model=NewsFeedResponse)
def get_news(
    ticker: str | None = Query(None, description="Optional ticker for company headlines"),
    limit: int = Query(12, ge=1, le=30),
) -> NewsFeedResponse:
    return NewsFeedResponse(**NewsService().get_news(ticker=ticker, limit=limit))


@router.post("/reports/generate", response_model=ReportResponse)
def generate_report(
    payload: ReportRequest,
    db: Session = Depends(get_database),
) -> ReportResponse:
    result = ReportService(db).generate(payload.report_type, payload.format)
    return ReportResponse(**result)


@router.get("/reports/download/{filename}")
def download_report(filename: str, db: Session = Depends(get_database)) -> FileResponse:
    from config.settings import get_settings

    path = get_settings().exports_dir / Path(filename).name
    if not path.exists() or not path.is_file():
        raise NotFoundError(f"Report '{filename}' not found")
    return FileResponse(path=path, filename=path.name, media_type="application/octet-stream")
