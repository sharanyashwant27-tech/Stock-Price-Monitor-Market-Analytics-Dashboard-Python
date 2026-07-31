"""Pydantic schemas for stock and watchlist endpoints."""

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field, computed_field, field_validator


class WatchlistCreate(BaseModel):
    ticker: str = Field(..., min_length=1, max_length=16, examples=["AAPL"])
    symbol: str | None = Field(default=None, min_length=1, max_length=16)

    @field_validator("ticker", "symbol")
    @classmethod
    def normalize_symbol(cls, value: str | None) -> str | None:
        if value is None:
            return None
        symbol = value.strip().upper()
        if not symbol.replace(".", "").replace("-", "").isalnum():
            raise ValueError("Symbol must be alphanumeric (dots/hyphens allowed)")
        return symbol

    def resolved_symbol(self) -> str:
        return (self.symbol or self.ticker).upper()


class WatchlistUpdate(BaseModel):
    company_name: str | None = Field(default=None, max_length=255)


class WatchlistItemOut(BaseModel):
    id: int
    symbol: str
    company_name: str | None
    created_at: datetime

    model_config = {"from_attributes": True}

    @computed_field
    @property
    def ticker(self) -> str:
        return self.symbol

    @computed_field
    @property
    def name(self) -> str | None:
        return self.company_name


class StockQuote(BaseModel):
    ticker: str
    name: str | None = None
    price: float | None = None
    previous_close: float | None = None
    open: float | None = None
    day_high: float | None = None
    day_low: float | None = None
    volume: int | None = None
    market_cap: float | None = None
    pe_ratio: float | None = None
    dividend_yield: float | None = None
    change: float | None = None
    change_percent: float | None = None
    currency: str | None = "USD"
    exchange: str | None = None
    sector: str | None = None
    industry: str | None = None
    provider: str | None = None
    fetched_at: datetime


class CurrencyConversion(BaseModel):
    amount: float
    from_currency: str
    to_currency: str
    rate: float
    converted: float
    pair: str
    fetched_at: datetime


class ComparisonPoint(BaseModel):
    date: datetime
    value: float


class ComparisonSeries(BaseModel):
    ticker: str
    points: list[ComparisonPoint]


class MultiStockComparison(BaseModel):
    period: str
    interval: str
    series: list[ComparisonSeries]
    normalized: bool = True


class StockSearchResult(BaseModel):
    ticker: str
    name: str | None = None
    exchange: str | None = None
    quote_type: str | None = None


class HistoricalBar(BaseModel):
    date: datetime
    open: float
    high: float
    low: float
    close: float
    volume: int


class HistoricalDataResponse(BaseModel):
    ticker: str
    period: str
    interval: str
    bars: list[HistoricalBar]
    indicators: dict[str, list[Any]] | None = None
    provider: str | None = None


class PriceHistoryOut(BaseModel):
    id: int
    symbol: str
    price: float
    volume: float | None
    datetime: datetime

    model_config = {"from_attributes": True}


class PaginatedPriceHistory(BaseModel):
    total: int
    page: int
    page_size: int
    items: list[PriceHistoryOut]


class PaginatedWatchlist(BaseModel):
    total: int
    page: int
    page_size: int
    items: list[WatchlistItemOut]
