"""Watchlist repository."""

from sqlalchemy import func
from sqlalchemy.orm import Session

from api.schemas_stock import WatchlistCreate, WatchlistUpdate
from database.models import Watchlist


class WatchlistRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def list_items(self, page: int = 1, page_size: int = 20) -> tuple[list[Watchlist], int]:
        query = self.db.query(Watchlist).order_by(Watchlist.symbol)
        total = query.count()
        items = query.offset((page - 1) * page_size).limit(page_size).all()
        return items, total

    def get_by_id(self, item_id: int) -> Watchlist | None:
        return self.db.query(Watchlist).filter(Watchlist.id == item_id).first()

    def get_by_ticker(self, ticker: str) -> Watchlist | None:
        return self.db.query(Watchlist).filter(Watchlist.symbol == ticker.upper()).first()

    def create(self, payload: WatchlistCreate, name: str | None = None) -> Watchlist:
        item = Watchlist(symbol=payload.ticker, company_name=name)
        self.db.add(item)
        self.db.commit()
        self.db.refresh(item)
        return item

    def update(self, item: Watchlist, payload: WatchlistUpdate) -> Watchlist:
        if payload.company_name is not None:
            item.company_name = payload.company_name
        self.db.commit()
        self.db.refresh(item)
        return item

    def delete(self, item: Watchlist) -> None:
        self.db.delete(item)
        self.db.commit()

    def count(self) -> int:
        return self.db.query(func.count(Watchlist.id)).scalar() or 0

    def all_tickers(self) -> list[str]:
        rows = self.db.query(Watchlist.symbol).all()
        return [r[0] for r in rows]
