"""Price alerts API routes."""

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from api.deps import get_database
from database.models import AlertStatus
from api.schemas_alert import (
    AlertCreate,
    AlertOut,
    AlertUpdate,
    DesktopNotification,
    PaginatedAlerts,
)
from services.alert_service import AlertService

router = APIRouter(prefix="/alerts", tags=["alerts"])


class DesktopAck(BaseModel):
    alert_ids: list[int] = Field(default_factory=list)


@router.get("", response_model=PaginatedAlerts)
def list_alerts(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    status: AlertStatus | None = Query(None),
    db: Session = Depends(get_database),
) -> PaginatedAlerts:
    result = AlertService(db).list_alerts(page=page, page_size=page_size, status=status)
    return PaginatedAlerts(
        total=result["total"],
        page=result["page"],
        page_size=result["page_size"],
        items=[AlertOut.model_validate(i) for i in result["items"]],
    )


@router.post("", response_model=AlertOut, status_code=201)
def create_alert(
    payload: AlertCreate,
    db: Session = Depends(get_database),
) -> AlertOut:
    alert = AlertService(db).create(payload)
    return AlertOut.model_validate(alert)


@router.patch("/{alert_id}", response_model=AlertOut)
def update_alert(
    alert_id: int,
    payload: AlertUpdate,
    db: Session = Depends(get_database),
) -> AlertOut:
    alert = AlertService(db).update(alert_id, payload)
    return AlertOut.model_validate(alert)


@router.delete("/{alert_id}", status_code=204)
def delete_alert(
    alert_id: int,
    db: Session = Depends(get_database),
) -> None:
    AlertService(db).delete(alert_id)


@router.post("/check")
def check_alerts(db: Session = Depends(get_database)) -> dict:
    triggered = AlertService(db).check_alerts()
    return {"checked": True, "triggered_count": len(triggered), "triggered": triggered}


@router.get("/delivery-status")
def alert_delivery_status() -> dict:
    """Whether Email / Telegram delivery is enabled (no secrets)."""
    from config.settings import get_settings
    from services.email_service import EmailService

    settings = get_settings()
    smtp_ready = bool(settings.smtp_user.strip() and settings.smtp_password.strip())
    email = EmailService()
    outbox = email.latest_outbox()
    log_mode = not (settings.alert_email_enabled and smtp_ready)
    return {
        "email_enabled": settings.alert_email_enabled,
        "smtp_configured": smtp_ready,
        "smtp_host": settings.smtp_host,
        "default_alert_email": settings.default_alert_email,
        "telegram_enabled": settings.alert_telegram_enabled,
        "telegram_configured": bool(settings.telegram_bot_token.strip()),
        "log_mode": log_mode,
        "outbox_dir": str(email.outbox_dir),
        "latest_outbox": outbox,
        "note": (
            "Local inbox is active (exports/email_outbox). "
            "Optional: set ALERT_EMAIL_ENABLED=true and SMTP_* in .env for real SMTP mail."
            if log_mode
            else f"SMTP email delivery is ON via {settings.smtp_host}."
        ),
    }


@router.get("/email-outbox/latest")
def latest_email_outbox() -> dict:
    """Return the most recent alert email saved to the local outbox."""
    from services.email_service import EmailService

    item = EmailService().latest_outbox()
    if not item:
        return {"found": False, "body": None, "path": None}
    return {"found": True, **item}


@router.get("/desktop/pending", response_model=list[DesktopNotification])
def pending_desktop(db: Session = Depends(get_database)) -> list[DesktopNotification]:
    return [DesktopNotification(**item) for item in AlertService(db).pending_desktop()]


@router.post("/desktop/ack")
def ack_desktop(payload: DesktopAck, db: Session = Depends(get_database)) -> dict:
    count = AlertService(db).mark_desktop_delivered(payload.alert_ids)
    return {"acknowledged": count}
