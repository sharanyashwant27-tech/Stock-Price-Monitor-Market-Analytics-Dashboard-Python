"""Stock and watchlist API routes."""

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from api.deps import get_database
from api.schemas_stock import (
    CurrencyConversion,
    HistoricalDataResponse,
    MultiStockComparison,
    PaginatedPriceHistory,
    PaginatedWatchlist,
    PriceHistoryOut,
    StockQuote,
    StockSearchResult,
    WatchlistCreate,
    WatchlistItemOut,
    WatchlistUpdate,
)
from database.price_history_repository import PriceHistoryRepository
from services.providers import provider_status
from services.stock_service import StockService
from services.watchlist_service import WatchlistService

router = APIRouter(tags=["stocks"])


@router.get("/providers/status")
def get_providers_status() -> dict:
    """Active market-data provider and which optional API keys are configured."""
    return provider_status()


@router.get("/stocks/search", response_model=list[StockSearchResult])
def search_stocks(
    q: str = Query(..., min_length=1, description="Search query or ticker"),
    limit: int = Query(10, ge=1, le=25),
) -> list[StockSearchResult]:
    results = StockService().search(q, limit=limit)
    return [StockSearchResult(**r) for r in results]


@router.get("/stocks/convert", response_model=CurrencyConversion)
def convert_currency(
    amount: float = Query(..., ge=0),
    from_currency: str = Query("USD", min_length=3, max_length=3),
    to_currency: str = Query("EUR", min_length=3, max_length=3),
) -> CurrencyConversion:
    return CurrencyConversion(
        **StockService().convert_currency(amount, from_currency, to_currency)
    )


@router.get("/stocks/compare", response_model=MultiStockComparison)
def compare_stocks(
    tickers: str = Query(..., description="Comma-separated tickers"),
    period: str = Query("6mo"),
    interval: str = Query("1d"),
    normalized: bool = Query(True),
) -> MultiStockComparison:
    ticker_list = [t.strip() for t in tickers.split(",") if t.strip()]
    data = StockService().compare_stocks(
        ticker_list, period=period, interval=interval, normalized=normalized
    )
    return MultiStockComparison(**data)


@router.get("/stocks/{ticker}/quote", response_model=StockQuote)
def get_stock_quote(ticker: str) -> StockQuote:
    return StockQuote(**StockService().get_quote(ticker))


@router.get("/stocks/{ticker}/history", response_model=HistoricalDataResponse)
def get_stock_history(
    ticker: str,
    period: str = Query("6mo"),
    interval: str = Query("1d"),
    indicators: str = Query(
        "sma,ema,bollinger",
        description="Comma-separated indicator names",
    ),
) -> HistoricalDataResponse:
    indicator_list = [i.strip() for i in indicators.split(",") if i.strip()]
    data = StockService().get_history(
        ticker,
        period=period,
        interval=interval,
        indicators=indicator_list,
        include_indicators=True,
    )
    return HistoricalDataResponse(**data)


@router.get("/price-history/{symbol}", response_model=PaginatedPriceHistory)
def list_price_history(
    symbol: str,
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_database),
) -> PaginatedPriceHistory:
    items, total = PriceHistoryRepository(db).list_for_symbol(
        symbol, page=page, page_size=page_size
    )
    return PaginatedPriceHistory(
        total=total,
        page=page,
        page_size=page_size,
        items=[PriceHistoryOut.model_validate(i) for i in items],
    )


@router.get("/watchlist", response_model=PaginatedWatchlist)
def list_watchlist(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_database),
) -> PaginatedWatchlist:
    result = WatchlistService(db).list_items(page=page, page_size=page_size)
    return PaginatedWatchlist(
        total=result["total"],
        page=result["page"],
        page_size=result["page_size"],
        items=[WatchlistItemOut.model_validate(i) for i in result["items"]],
    )


@router.get("/watchlist/quotes", response_model=list[StockQuote])
def watchlist_quotes(db: Session = Depends(get_database)) -> list[StockQuote]:
    quotes = WatchlistService(db).live_quotes()
    return [StockQuote(**q) for q in quotes]


@router.post("/watchlist", response_model=WatchlistItemOut, status_code=201)
def add_watchlist_item(
    payload: WatchlistCreate,
    db: Session = Depends(get_database),
) -> WatchlistItemOut:
    item = WatchlistService(db).add(payload)
    return WatchlistItemOut.model_validate(item)


@router.patch("/watchlist/{item_id}", response_model=WatchlistItemOut)
def update_watchlist_item(
    item_id: int,
    payload: WatchlistUpdate,
    db: Session = Depends(get_database),
) -> WatchlistItemOut:
    item = WatchlistService(db).update(item_id, payload)
    return WatchlistItemOut.model_validate(item)


@router.delete("/watchlist/{item_id}", status_code=204)
def delete_watchlist_item(
    item_id: int,
    db: Session = Depends(get_database),
) -> None:
    WatchlistService(db).remove(item_id)
