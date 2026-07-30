"""Price alert management and evaluation (Email / Telegram / Desktop)."""

from __future__ import annotations

from datetime import datetime, timezone

from loguru import logger
from sqlalchemy.orm import Session

from database.models import Alert, AlertCondition, AlertNotification, AlertStatus
from database.alert_repository import AlertRepository
from api.schemas_alert import AlertCreate, AlertUpdate
from services.email_service import EmailService
from services.stock_service import StockService
from services.telegram_service import TelegramService
from utils.helpers import NotFoundError


class AlertService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.repo = AlertRepository(db)
        self.stocks = StockService()
        self.email = EmailService()
        self.telegram = TelegramService()

    def list_alerts(
        self,
        page: int = 1,
        page_size: int = 20,
        status: AlertStatus | None = None,
    ) -> dict:
        page = max(1, page)
        page_size = min(max(1, page_size), 100)
        items, total = self.repo.list_alerts(page=page, page_size=page_size, status=status)
        return {
            "total": total,
            "page": page,
            "page_size": page_size,
            "items": items,
        }

    def create(self, payload: AlertCreate):
        self.stocks.get_quote(payload.ticker)
        return self.repo.create(payload)

    def update(self, alert_id: int, payload: AlertUpdate):
        alert = self.repo.get_by_id(alert_id)
        if not alert:
            raise NotFoundError(f"Alert {alert_id} not found")
        return self.repo.update(alert, payload)

    def delete(self, alert_id: int) -> None:
        alert = self.repo.get_by_id(alert_id)
        if not alert:
            raise NotFoundError(f"Alert {alert_id} not found")
        self.repo.delete(alert)

    def pending_desktop(self) -> list[dict]:
        rows = (
            self.db.query(Alert)
            .filter(
                Alert.status == AlertStatus.TRIGGERED,
                Alert.notify_desktop.is_(True),
                Alert.desktop_delivered.is_(False),
            )
            .order_by(Alert.triggered_at.desc())
            .limit(20)
            .all()
        )
        payload = []
        for alert in rows:
            title = f"Alert: {alert.symbol} ({alert.condition.value})"
            body = (
                f"{alert.message or 'Condition met'} | "
                f"price={alert.last_price} value={alert.last_value}"
            )
            payload.append(
                {
                    "alert_id": alert.id,
                    "ticker": alert.symbol,
                    "condition": alert.condition.value,
                    "title": title,
                    "body": body,
                    "triggered_at": alert.triggered_at,
                    "last_price": alert.last_price,
                    "last_value": alert.last_value,
                }
            )
        return payload

    def mark_desktop_delivered(self, alert_ids: list[int]) -> int:
        count = 0
        for alert_id in alert_ids:
            alert = self.db.query(Alert).filter(Alert.id == alert_id).first()
            if alert and not alert.desktop_delivered:
                alert.desktop_delivered = True
                count += 1
        self.db.commit()
        return count

    def _evaluate(self, alert: Alert, quote: dict) -> tuple[bool, float | None, float | None]:
        """Return (triggered, last_price, metric_value)."""
        price = quote.get("price")
        condition = alert.condition

        if condition == AlertCondition.ABOVE:
            if price is None or alert.target_price is None:
                return False, price, None
            return price >= alert.target_price, price, price

        if condition == AlertCondition.BELOW:
            if price is None or alert.target_price is None:
                return False, price, None
            return price <= alert.target_price, price, price

        if condition == AlertCondition.PERCENT_CHANGE:
            change_pct = quote.get("change_percent")
            threshold = abs(alert.threshold or 5.0)
            if change_pct is None:
                return False, price, None
            return abs(change_pct) >= threshold, price, change_pct

        history = self.stocks.get_history(
            alert.symbol,
            period="3mo",
            interval="1d",
            indicators=["rsi"],
            include_indicators=True,
        )
        indicators = history.get("indicators") or {}
        bars = history.get("bars") or []

        if condition in {AlertCondition.RSI_OVERBOUGHT, AlertCondition.RSI_OVERSOLD}:
            rsi_vals = indicators.get("rsi_14") or []
            rsi_val = next((v for v in reversed(rsi_vals) if v is not None), None)
            if rsi_val is None:
                return False, price, None
            if condition == AlertCondition.RSI_OVERBOUGHT:
                level = alert.threshold or 70.0
                return rsi_val >= level, price, rsi_val
            level = alert.threshold or 30.0
            return rsi_val <= level, price, rsi_val

        if condition == AlertCondition.VOLUME_SPIKE:
            if len(bars) < 6:
                return False, price, None
            volumes = [b["volume"] for b in bars[:-1] if b.get("volume")]
            if not volumes:
                return False, price, None
            avg_vol = sum(volumes[-20:]) / max(len(volumes[-20:]), 1)
            latest = bars[-1]["volume"]
            mult = alert.threshold or 2.0
            ratio = (latest / avg_vol) if avg_vol else 0.0
            return ratio >= mult, price, ratio

        return False, price, None

    def check_alerts(self) -> list[dict]:
        active = self.repo.get_active()
        triggered: list[dict] = []
        if not active:
            return triggered

        tickers = list({a.symbol for a in active})
        quotes = {q["ticker"]: q for q in self.stocks.get_quotes(tickers)}

        for alert in active:
            quote = quotes.get(alert.symbol) or {}
            try:
                met, price, metric = self._evaluate(alert, quote)
            except Exception as exc:  # noqa: BLE001
                logger.warning("Alert {} evaluation failed: {}", alert.id, exc)
                continue

            alert.last_price = price
            alert.last_value = metric
            if not met:
                self.repo.save(alert)
                continue

            alert.status = AlertStatus.TRIGGERED
            alert.triggered_at = datetime.now(timezone.utc)
            alert.desktop_delivered = False
            subject = f"[Stock Alert] {alert.symbol} {alert.condition.value}"
            body = (
                f"Alert triggered for {alert.symbol}.\n"
                f"Condition: {alert.condition.value}\n"
                f"Target price: {alert.target_price}\n"
                f"Threshold: {alert.threshold}\n"
                f"Current price: {price}\n"
                f"Metric value: {metric}\n"
                f"Message: {alert.message or 'N/A'}\n"
                f"Time (UTC): {alert.triggered_at.isoformat()}\n"
            )

            channels: dict[str, bool] = {}

            if alert.notify_email and alert.email:
                ok, detail = self.email.send_alert_email(alert.email, subject, body)
                self.db.add(
                    AlertNotification(alert_id=alert.id, channel="email", success=ok, detail=detail)
                )
                channels["email"] = ok

            if alert.notify_telegram and alert.telegram_chat_id:
                ok, detail = self.telegram.send_alert(
                    alert.telegram_chat_id, f"{subject}\n\n{body}"
                )
                self.db.add(
                    AlertNotification(
                        alert_id=alert.id, channel="telegram", success=ok, detail=detail
                    )
                )
                channels["telegram"] = ok

            if alert.notify_desktop:
                self.db.add(
                    AlertNotification(
                        alert_id=alert.id,
                        channel="desktop",
                        success=True,
                        detail="Queued for dashboard desktop notification",
                    )
                )
                channels["desktop"] = True

            if not channels:
                self.db.add(
                    AlertNotification(
                        alert_id=alert.id,
                        channel="log",
                        success=True,
                        detail="No channel enabled; alert marked triggered",
                    )
                )

            self.repo.save(alert)
            triggered.append(
                {
                    "alert_id": alert.id,
                    "ticker": alert.symbol,
                    "price": price,
                    "metric": metric,
                    "condition": alert.condition.value,
                    "channels": channels,
                }
            )
            logger.info("Alert {} triggered for {} ({})", alert.id, alert.symbol, alert.condition)

        return triggered
