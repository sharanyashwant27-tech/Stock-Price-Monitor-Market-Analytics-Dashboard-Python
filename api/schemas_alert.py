"""Pydantic schemas for price alerts."""

from datetime import datetime

from pydantic import BaseModel, EmailStr, Field, computed_field, field_validator, model_validator

from database.models import AlertCondition, AlertStatus


class AlertCreate(BaseModel):
    ticker: str = Field(..., min_length=1, max_length=16)
    condition: AlertCondition
    target_price: float | None = Field(default=None, gt=0)
    threshold: float | None = Field(
        default=None,
        description="Percent change %, RSI level, or volume multiplier depending on condition",
    )
    email: EmailStr | None = None
    telegram_chat_id: str | None = Field(default=None, max_length=64)
    notify_email: bool = False
    notify_telegram: bool = False
    notify_desktop: bool = True
    message: str | None = Field(default=None, max_length=1000)

    @field_validator("ticker")
    @classmethod
    def normalize_ticker(cls, value: str) -> str:
        return value.strip().upper()

    @field_validator("telegram_chat_id")
    @classmethod
    def normalize_chat_id(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned or None

    @model_validator(mode="after")
    def validate_condition_fields(self) -> "AlertCreate":
        if self.condition in {AlertCondition.ABOVE, AlertCondition.BELOW}:
            if self.target_price is None:
                raise ValueError("target_price is required for price above/below alerts")
        elif self.condition == AlertCondition.PERCENT_CHANGE:
            if self.threshold is None:
                self.threshold = 5.0
        elif self.condition == AlertCondition.RSI_OVERBOUGHT:
            if self.threshold is None:
                self.threshold = 70.0
        elif self.condition == AlertCondition.RSI_OVERSOLD:
            if self.threshold is None:
                self.threshold = 30.0
        elif self.condition == AlertCondition.VOLUME_SPIKE:
            if self.threshold is None:
                self.threshold = 2.0

        if self.notify_email and not self.email:
            raise ValueError("email is required when notify_email is true")
        if self.notify_telegram and not self.telegram_chat_id:
            raise ValueError("telegram_chat_id is required when notify_telegram is true")
        if not (self.notify_email or self.notify_telegram or self.notify_desktop):
            raise ValueError("Enable at least one notification channel")
        return self


class AlertUpdate(BaseModel):
    condition: AlertCondition | None = None
    target_price: float | None = Field(default=None, gt=0)
    threshold: float | None = None
    email: EmailStr | None = None
    telegram_chat_id: str | None = Field(default=None, max_length=64)
    notify_email: bool | None = None
    notify_telegram: bool | None = None
    notify_desktop: bool | None = None
    message: str | None = Field(default=None, max_length=1000)
    status: AlertStatus | None = None


class AlertOut(BaseModel):
    id: int
    symbol: str
    condition: AlertCondition
    target_price: float | None
    email: str | None
    status: AlertStatus
    threshold: float | None = None
    telegram_chat_id: str | None = None
    notify_email: bool = True
    notify_telegram: bool = False
    notify_desktop: bool = True
    desktop_delivered: bool = False
    message: str | None = None
    triggered_at: datetime | None = None
    last_price: float | None = None
    last_value: float | None = None
    created_at: datetime

    model_config = {"from_attributes": True}

    @computed_field
    @property
    def ticker(self) -> str:
        return self.symbol


class DesktopNotification(BaseModel):
    alert_id: int
    ticker: str
    condition: str
    title: str
    body: str
    triggered_at: datetime | None
    last_price: float | None
    last_value: float | None


class PaginatedAlerts(BaseModel):
    total: int
    page: int
    page_size: int
    items: list[AlertOut]
