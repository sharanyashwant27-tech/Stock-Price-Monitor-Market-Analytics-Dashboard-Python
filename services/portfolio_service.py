"""Portfolio tracking and performance calculations."""

from sqlalchemy.orm import Session

from api.schemas_portfolio import HoldingCreate, HoldingUpdate
from database.portfolio_repository import PortfolioRepository
from services.stock_service import StockService
from utils.helpers import NotFoundError, ValidationAppError


class PortfolioService:
    def __init__(self, db: Session) -> None:
        self.repo = PortfolioRepository(db)
        self.stocks = StockService()

    def list_holdings(self, page: int = 1, page_size: int = 50) -> dict:
        page = max(1, page)
        page_size = min(max(1, page_size), 100)
        items, total = self.repo.list_holdings(page=page, page_size=page_size)
        return {
            "total": total,
            "page": page,
            "page_size": page_size,
            "items": items,
        }

    def add(self, payload: HoldingCreate):
        if self.repo.get_by_ticker(payload.ticker):
            raise ValidationAppError(
                f"{payload.ticker} already exists in portfolio. Update the existing holding instead."
            )
        quote = self.stocks.get_quote(payload.ticker, rich=True)
        name = quote.get("name")
        return self.repo.create(payload, name=name)

    def update(self, holding_id: int, payload: HoldingUpdate):
        holding = self.repo.get_by_id(holding_id)
        if not holding:
            raise NotFoundError(f"Holding {holding_id} not found")
        return self.repo.update(holding, payload)

    def remove(self, holding_id: int) -> None:
        holding = self.repo.get_by_id(holding_id)
        if not holding:
            raise NotFoundError(f"Holding {holding_id} not found")
        self.repo.delete(holding)

    def summary(self) -> dict:
        holdings = self.repo.get_all()
        quotes = {
            q["ticker"]: q
            for q in self.stocks.get_quotes([h.symbol for h in holdings])
        } if holdings else {}

        performances = []
        total_cost = 0.0
        total_market = 0.0

        for h in holdings:
            cost_basis = h.quantity * h.buy_price
            total_cost += cost_basis
            quote = quotes.get(h.symbol, {})
            price = quote.get("price")
            market_value = (h.quantity * price) if price is not None else None
            if market_value is not None:
                total_market += market_value
            gain = (market_value - cost_basis) if market_value is not None else None
            gain_pct = (gain / cost_basis * 100) if gain is not None and cost_basis else None
            day_change = None
            day_change_pct = quote.get("change_percent")
            if quote.get("change") is not None:
                day_change = quote["change"] * h.quantity

            performances.append(
                {
                    "id": h.id,
                    "ticker": h.symbol,
                    "name": quote.get("name"),
                    "shares": h.quantity,
                    "avg_cost": h.buy_price,
                    "current_price": price,
                    "market_value": market_value,
                    "cost_basis": cost_basis,
                    "gain_loss": gain,
                    "gain_loss_percent": gain_pct,
                    "day_change": day_change,
                    "day_change_percent": day_change_pct,
                    "weight_percent": None,
                }
            )

        for p in performances:
            if p["market_value"] is not None and total_market > 0:
                p["weight_percent"] = p["market_value"] / total_market * 100

        total_gain = total_market - total_cost
        total_gain_pct = (total_gain / total_cost * 100) if total_cost else 0.0

        return {
            "total_cost": total_cost,
            "total_market_value": total_market,
            "total_gain_loss": total_gain,
            "total_gain_loss_percent": total_gain_pct,
            "holdings_count": len(holdings),
            "holdings": performances,
        }
