"""Insider trading and institutional ownership API routes."""

from fastapi import APIRouter, Query

from api.schemas_insider import InsiderOwnershipResponse
from services.insider_service import InsiderService

router = APIRouter(prefix="/insider", tags=["insider"])


@router.get("/{ticker}", response_model=InsiderOwnershipResponse)
def get_insider_data(
    ticker: str,
    limit: int = Query(50, ge=1, le=200, description="Max insider transactions to return"),
) -> InsiderOwnershipResponse:
    data = InsiderService().get_insider_data(ticker, limit=limit)
    return InsiderOwnershipResponse(**data)
