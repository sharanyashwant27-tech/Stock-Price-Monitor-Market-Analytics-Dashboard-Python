"""Options chain API routes."""

from fastapi import APIRouter, Query

from api.schemas_options import OptionsChainResponse, OptionsExpirationsResponse
from services.options_service import OptionsService

router = APIRouter(prefix="/options", tags=["options"])


@router.get("/{ticker}/expirations", response_model=OptionsExpirationsResponse)
def get_options_expirations(ticker: str) -> OptionsExpirationsResponse:
    data = OptionsService().get_expirations(ticker)
    return OptionsExpirationsResponse(**data)


@router.get("/{ticker}", response_model=OptionsChainResponse)
def get_options_chain(
    ticker: str,
    expiration: str | None = Query(
        None, description="Expiration date YYYY-MM-DD (default: nearest)"
    ),
    strike_window: int = Query(
        15,
        ge=1,
        le=100,
        description="Number of strikes above/below ATM to include",
    ),
) -> OptionsChainResponse:
    data = OptionsService().get_chain(
        ticker,
        expiration=expiration,
        strike_window=strike_window,
    )
    return OptionsChainResponse(**data)
