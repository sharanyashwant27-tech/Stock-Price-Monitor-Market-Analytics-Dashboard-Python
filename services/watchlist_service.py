"""Watchlist business logic."""

from sqlalchemy.orm import Session

from database.watchlist_repository import WatchlistRepository
from api.schemas_stock import WatchlistCreate, WatchlistUpdate
from services.stock_service import StockService
from utils.helpers import NotFoundError, ValidationAppError


class WatchlistService:
    def __init__(self, db: Session) -> None:
        self.repo = WatchlistRepository(db)
        self.stocks = StockService()

    def list_items(self, page: int = 1, page_size: int = 20) -> dict:
        page = max(1, page)
        page_size = min(max(1, page_size), 100)
        items, total = self.repo.list_items(page=page, page_size=page_size)
        return {
            "total": total,
            "page": page,
            "page_size": page_size,
            "items": items,
        }

    def add(self, payload: WatchlistCreate):
        if self.repo.get_by_ticker(payload.ticker):
            raise ValidationAppError(f"{payload.ticker} is already on the watchlist")
        quote = self.stocks.get_quote(payload.ticker, rich=True)
        name = quote.get("name")
        return self.repo.create(payload, name=name)

    def update(self, item_id: int, payload: WatchlistUpdate):
        item = self.repo.get_by_id(item_id)
        if not item:
            raise NotFoundError(f"Watchlist item {item_id} not found")
        return self.repo.update(item, payload)

    def remove(self, item_id: int) -> None:
        item = self.repo.get_by_id(item_id)
        if not item:
            raise NotFoundError(f"Watchlist item {item_id} not found")
        self.repo.delete(item)

    def live_quotes(self) -> list[dict]:
        tickers = self.repo.all_tickers()
        if not tickers:
            return []
        return self.stocks.get_quotes(tickers)
