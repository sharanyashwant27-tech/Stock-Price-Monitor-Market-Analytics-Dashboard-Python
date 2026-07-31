"""Schemas for insider trading and institutional ownership."""

from datetime import datetime

from pydantic import BaseModel, Field


class InsiderTransaction(BaseModel):
    date: datetime | None = None
    insider: str | None = None
    position: str | None = None
    transaction: str | None = None
    shares: float | None = None
    value: float | None = None
    text: str | None = None
    ownership: str | None = None
    url: str | None = None
    side: str | None = None


class InsiderPurchaseSummaryRow(BaseModel):
    label: str | None = None
    shares: float | None = None
    transactions: float | None = None


class InstitutionalHolder(BaseModel):
    date_reported: datetime | None = None
    holder: str | None = None
    pct_held: float | None = None
    shares: float | None = None
    value: float | None = None
    pct_change: float | None = None


class MajorHolders(BaseModel):
    insiders_percent_held: float | None = None
    institutions_percent_held: float | None = None
    institutions_float_percent_held: float | None = None
    institutions_count: float | None = None


class InsiderRosterEntry(BaseModel):
    name: str | None = None
    position: str | None = None
    most_recent_transaction: str | None = None
    latest_transaction_date: datetime | None = None
    shares_owned_directly: float | None = None
    position_direct_date: datetime | None = None
    url: str | None = None


class InsiderSummary(BaseModel):
    transaction_count: int = 0
    buy_count: int = 0
    sell_count: int = 0
    net_shares: float = 0
    institutional_holder_count: int = 0
    insiders_percent_held: float | None = None
    institutions_percent_held: float | None = None
    institutions_count: float | None = None


class InsiderOwnershipResponse(BaseModel):
    ticker: str
    transactions: list[InsiderTransaction] = Field(default_factory=list)
    purchases_summary: list[InsiderPurchaseSummaryRow] = Field(default_factory=list)
    institutional_holders: list[InstitutionalHolder] = Field(default_factory=list)
    major_holders: MajorHolders
    insider_roster: list[InsiderRosterEntry] = Field(default_factory=list)
    summary: InsiderSummary
    disclaimer: str
    generated_at: datetime
    provider: str | None = None
