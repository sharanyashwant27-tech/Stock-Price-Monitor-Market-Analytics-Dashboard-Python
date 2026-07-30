"""Portfolio API routes."""

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from api.deps import get_database
from api.schemas_portfolio import (
    HoldingCreate,
    HoldingOut,
    HoldingUpdate,
    PaginatedHoldings,
    PortfolioSummary,
)
from services.portfolio_service import PortfolioService

router = APIRouter(prefix="/portfolio", tags=["portfolio"])


@router.get("", response_model=PaginatedHoldings)
def list_holdings(
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=100),
    db: Session = Depends(get_database),
) -> PaginatedHoldings:
    result = PortfolioService(db).list_holdings(page=page, page_size=page_size)
    return PaginatedHoldings(
        total=result["total"],
        page=result["page"],
        page_size=result["page_size"],
        items=[HoldingOut.model_validate(i) for i in result["items"]],
    )


@router.get("/summary", response_model=PortfolioSummary)
def portfolio_summary(db: Session = Depends(get_database)) -> PortfolioSummary:
    return PortfolioSummary(**PortfolioService(db).summary())


@router.post("/holdings", response_model=HoldingOut, status_code=201)
def add_holding(
    payload: HoldingCreate,
    db: Session = Depends(get_database),
) -> HoldingOut:
    holding = PortfolioService(db).add(payload)
    return HoldingOut.model_validate(holding)


@router.patch("/holdings/{holding_id}", response_model=HoldingOut)
def update_holding(
    holding_id: int,
    payload: HoldingUpdate,
    db: Session = Depends(get_database),
) -> HoldingOut:
    holding = PortfolioService(db).update(holding_id, payload)
    return HoldingOut.model_validate(holding)


@router.delete("/holdings/{holding_id}", status_code=204)
def delete_holding(
    holding_id: int,
    db: Session = Depends(get_database),
) -> None:
    PortfolioService(db).remove(holding_id)
