"""APScheduler background jobs for price refresh and alert checks."""

from datetime import datetime, timezone

from apscheduler.schedulers.background import BackgroundScheduler
from loguru import logger

from config.settings import get_settings
from database.database import SessionLocal
from database.price_history_repository import PriceHistoryRepository
from services.alert_service import AlertService
from services.watchlist_service import WatchlistService


scheduler = BackgroundScheduler()


def refresh_watchlist_prices() -> None:
    """Fetch live watchlist quotes and persist rows into price_history."""
    db = SessionLocal()
    try:
        quotes = WatchlistService(db).live_quotes()
        rows = [
            {
                "symbol": q["ticker"],
                "price": q["price"],
                "volume": q.get("volume"),
                "datetime": q.get("fetched_at") or datetime.now(timezone.utc),
            }
            for q in quotes
            if q.get("price") is not None
        ]
        saved = PriceHistoryRepository(db).add_many(rows)
        logger.info(
            "Scheduled price refresh: {} quotes, {} price_history rows",
            len(quotes),
            saved,
        )
    except Exception as exc:  # noqa: BLE001
        logger.exception("Price refresh job failed: {}", exc)
    finally:
        db.close()


def evaluate_price_alerts() -> None:
    """Check active alerts against live prices."""
    db = SessionLocal()
    try:
        triggered = AlertService(db).check_alerts()
        if triggered:
            logger.info("Alert check: {} alert(s) triggered", len(triggered))
        else:
            logger.debug("Alert check: no alerts triggered")
    except Exception as exc:  # noqa: BLE001
        logger.exception("Alert check job failed: {}", exc)
    finally:
        db.close()


def start_scheduler() -> BackgroundScheduler:
    settings = get_settings()
    if not scheduler.running:
        scheduler.add_job(
            refresh_watchlist_prices,
            "interval",
            seconds=settings.price_refresh_interval,
            id="price_refresh",
            replace_existing=True,
            max_instances=1,
        )
        scheduler.add_job(
            evaluate_price_alerts,
            "interval",
            seconds=settings.alert_check_interval,
            id="alert_check",
            replace_existing=True,
            max_instances=1,
        )
        scheduler.start()
        logger.info(
            "Scheduler started (price every {}s, alerts every {}s)",
            settings.price_refresh_interval,
            settings.alert_check_interval,
        )
    return scheduler


def stop_scheduler() -> None:
    if scheduler.running:
        scheduler.shutdown(wait=False)
        logger.info("Scheduler stopped")
