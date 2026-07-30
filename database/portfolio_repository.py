"""Portfolio repository."""

from sqlalchemy import func
from sqlalchemy.orm import Session

from api.schemas_portfolio import HoldingCreate, HoldingUpdate
from database.models import Portfolio


class PortfolioRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def list_holdings(self, page: int = 1, page_size: int = 50) -> tuple[list[Portfolio], int]:
        query = self.db.query(Portfolio).order_by(Portfolio.symbol)
        total = query.count()
        items = query.offset((page - 1) * page_size).limit(page_size).all()
        return items, total

    def get_all(self) -> list[Portfolio]:
        return self.db.query(Portfolio).order_by(Portfolio.symbol).all()

    def get_by_id(self, holding_id: int) -> Portfolio | None:
        return self.db.query(Portfolio).filter(Portfolio.id == holding_id).first()

    def get_by_ticker(self, ticker: str) -> Portfolio | None:
        return self.db.query(Portfolio).filter(Portfolio.symbol == ticker.upper()).first()

    def create(self, payload: HoldingCreate, name: str | None = None) -> Portfolio:
        _ = name
        holding = Portfolio(
            symbol=payload.ticker,
            quantity=payload.shares,
            buy_price=payload.avg_cost,
            purchase_date=payload.purchase_date,
        )
        self.db.add(holding)
        self.db.commit()
        self.db.refresh(holding)
        return holding

    def update(self, holding: Portfolio, payload: HoldingUpdate) -> Portfolio:
        data = payload.model_dump(exclude_unset=True)
        mapping = {"shares": "quantity", "avg_cost": "buy_price"}
        for key, value in data.items():
            attr = mapping.get(key, key)
            if attr in {"quantity", "buy_price", "purchase_date"}:
                setattr(holding, attr, value)
        self.db.commit()
        self.db.refresh(holding)
        return holding

    def delete(self, holding: Portfolio) -> None:
        self.db.delete(holding)
        self.db.commit()

    def count(self) -> int:
        return self.db.query(func.count(Portfolio.id)).scalar() or 0
