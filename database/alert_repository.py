"""Alerts repository."""

from sqlalchemy import func
from sqlalchemy.orm import Session

from api.schemas_alert import AlertCreate, AlertUpdate
from database.models import Alert, AlertStatus


class AlertRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def list_alerts(
        self,
        page: int = 1,
        page_size: int = 20,
        status: AlertStatus | None = None,
    ) -> tuple[list[Alert], int]:
        query = self.db.query(Alert).order_by(Alert.created_at.desc())
        if status is not None:
            query = query.filter(Alert.status == status)
        total = query.count()
        items = query.offset((page - 1) * page_size).limit(page_size).all()
        return items, total

    def get_by_id(self, alert_id: int) -> Alert | None:
        return self.db.query(Alert).filter(Alert.id == alert_id).first()

    def get_active(self) -> list[Alert]:
        return self.db.query(Alert).filter(Alert.status == AlertStatus.ACTIVE).all()

    def create(self, payload: AlertCreate) -> Alert:
        alert = Alert(
            symbol=payload.ticker,
            condition=payload.condition,
            target_price=payload.target_price,
            threshold=payload.threshold,
            email=str(payload.email) if payload.email else "",
            telegram_chat_id=payload.telegram_chat_id,
            notify_email=payload.notify_email,
            notify_telegram=payload.notify_telegram,
            notify_desktop=payload.notify_desktop,
            desktop_delivered=False,
            message=payload.message,
            status=AlertStatus.ACTIVE,
        )
        self.db.add(alert)
        self.db.commit()
        self.db.refresh(alert)
        return alert

    def update(self, alert: Alert, payload: AlertUpdate) -> Alert:
        data = payload.model_dump(exclude_unset=True)
        if "ticker" in data:
            data["symbol"] = data.pop("ticker")
        for key, value in data.items():
            setattr(alert, key, value)
        self.db.commit()
        self.db.refresh(alert)
        return alert

    def delete(self, alert: Alert) -> None:
        self.db.delete(alert)
        self.db.commit()

    def save(self, alert: Alert) -> Alert:
        self.db.commit()
        self.db.refresh(alert)
        return alert

    def count(self) -> int:
        return self.db.query(func.count(Alert.id)).scalar() or 0
