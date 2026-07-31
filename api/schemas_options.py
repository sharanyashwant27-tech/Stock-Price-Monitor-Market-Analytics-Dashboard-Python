"""Schemas for options chain endpoints."""

from datetime import datetime

from pydantic import BaseModel, Field


class OptionContract(BaseModel):
    contract_symbol: str | None = None
    side: str
    strike: float | None = None
    last_price: float | None = None
    bid: float | None = None
    ask: float | None = None
    mid: float | None = None
    change: float | None = None
    percent_change: float | None = None
    volume: float | None = None
    open_interest: float | None = None
    implied_volatility: float | None = None
    in_the_money: bool | None = None
    last_trade_date: datetime | None = None
    currency: str | None = None


class OptionsSummary(BaseModel):
    call_count: int = 0
    put_count: int = 0
    call_volume: float = 0
    put_volume: float = 0
    call_open_interest: float = 0
    put_open_interest: float = 0
    put_call_volume_ratio: float | None = None
    put_call_oi_ratio: float | None = None
    atm_strike: float | None = None
    atm_call_iv: float | None = None
    atm_put_iv: float | None = None
    underlying_price: float | None = None


class IVSmilePoint(BaseModel):
    strike: float
    call_iv: float | None = None
    put_iv: float | None = None
    mid_iv: float | None = None


class OptionsExpirationsResponse(BaseModel):
    ticker: str
    expirations: list[str] = Field(default_factory=list)
    underlying_price: float | None = None
    generated_at: datetime
    provider: str | None = None


class OptionsChainResponse(BaseModel):
    ticker: str
    expiration: str
    expirations: list[str] = Field(default_factory=list)
    underlying_price: float | None = None
    calls: list[OptionContract] = Field(default_factory=list)
    puts: list[OptionContract] = Field(default_factory=list)
    summary: OptionsSummary
    iv_smile: list[IVSmilePoint] = Field(default_factory=list)
    disclaimer: str
    generated_at: datetime
    provider: str | None = None
