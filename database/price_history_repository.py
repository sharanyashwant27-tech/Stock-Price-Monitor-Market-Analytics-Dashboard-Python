"""Price history repository."""

from datetime import datetime, timezone

from sqlalchemy import desc
from sqlalchemy.orm import Session

from database.models import PriceHistory


class PriceHistoryRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def add(
        self,
        symbol: str,
        price: float,
        volume: float | None = None,
        at: datetime | None = None,
    ) -> PriceHistory:
        row = PriceHistory(
            symbol=symbol.upper(),
            price=price,
            volume=volume,
            datetime=at or datetime.now(timezone.utc),
        )
        self.db.add(row)
        self.db.commit()
        self.db.refresh(row)
        return row

    def add_many(self, rows: list[dict]) -> int:
        objects = [
            PriceHistory(
                symbol=str(r["symbol"]).upper(),
                price=float(r["price"]),
                volume=r.get("volume"),
                datetime=r.get("datetime") or datetime.now(timezone.utc),
            )
            for r in rows
            if r.get("price") is not None
        ]
        if not objects:
            return 0
        self.db.add_all(objects)
        self.db.commit()
        return len(objects)

    def latest(self, symbol: str, limit: int = 100) -> list[PriceHistory]:
        return (
            self.db.query(PriceHistory)
            .filter(PriceHistory.symbol == symbol.upper())
            .order_by(desc(PriceHistory.datetime))
            .limit(limit)
            .all()
        )

    def list_for_symbol(
        self, symbol: str, page: int = 1, page_size: int = 50
    ) -> tuple[list[PriceHistory], int]:
        query = (
            self.db.query(PriceHistory)
            .filter(PriceHistory.symbol == symbol.upper())
            .order_by(desc(PriceHistory.datetime))
        )
        total = query.count()
        items = query.offset((page - 1) * page_size).limit(page_size).all()
        return items, total
