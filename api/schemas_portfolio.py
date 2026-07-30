"""Pydantic schemas for portfolio endpoints."""

from datetime import datetime

from pydantic import BaseModel, Field, computed_field, field_validator


class HoldingCreate(BaseModel):
    ticker: str = Field(..., min_length=1, max_length=16)
    shares: float = Field(..., gt=0)
    avg_cost: float = Field(..., gt=0)
    purchase_date: datetime | None = None

    @field_validator("ticker")
    @classmethod
    def normalize_ticker(cls, value: str) -> str:
        return value.strip().upper()


class HoldingUpdate(BaseModel):
    shares: float | None = Field(default=None, gt=0)
    avg_cost: float | None = Field(default=None, gt=0)
    purchase_date: datetime | None = None


class HoldingOut(BaseModel):
    id: int
    symbol: str
    quantity: float
    buy_price: float
    purchase_date: datetime | None

    model_config = {"from_attributes": True}

    @computed_field
    @property
    def ticker(self) -> str:
        return self.symbol

    @computed_field
    @property
    def shares(self) -> float:
        return self.quantity

    @computed_field
    @property
    def avg_cost(self) -> float:
        return self.buy_price

    @computed_field
    @property
    def name(self) -> str | None:
        return None


class HoldingPerformance(BaseModel):
    id: int
    ticker: str
    name: str | None
    shares: float
    avg_cost: float
    current_price: float | None
    market_value: float | None
    cost_basis: float
    gain_loss: float | None
    gain_loss_percent: float | None
    day_change: float | None = None
    day_change_percent: float | None = None
    weight_percent: float | None = None


class PortfolioSummary(BaseModel):
    total_cost: float
    total_market_value: float
    total_gain_loss: float
    total_gain_loss_percent: float
    holdings_count: int
    holdings: list[HoldingPerformance]


class PaginatedHoldings(BaseModel):
    total: int
    page: int
    page_size: int
    items: list[HoldingOut]
