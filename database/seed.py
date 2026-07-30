"""Seed sample watchlist, portfolio, and alert data."""

from datetime import datetime, timezone

from loguru import logger
from sqlalchemy.orm import Session

from database.models import (
    Alert,
    AlertCondition,
    AlertNotification,
    AlertStatus,
    Portfolio,
    Watchlist,
)


SAMPLE_WATCHLIST = [
    {"symbol": "AAPL", "company_name": "Apple Inc."},
    {"symbol": "MSFT", "company_name": "Microsoft Corporation"},
    {"symbol": "GOOGL", "company_name": "Alphabet Inc."},
    {"symbol": "AMZN", "company_name": "Amazon.com Inc."},
    {"symbol": "NVDA", "company_name": "NVIDIA Corporation"},
    {"symbol": "TSLA", "company_name": "Tesla Inc."},
    {"symbol": "META", "company_name": "Meta Platforms Inc."},
    {"symbol": "JPM", "company_name": "JPMorgan Chase & Co."},
]

SAMPLE_PORTFOLIO = [
    {
        "symbol": "AAPL",
        "quantity": 25.0,
        "buy_price": 150.0,
        "purchase_date": datetime(2024, 1, 15, tzinfo=timezone.utc),
    },
    {
        "symbol": "MSFT",
        "quantity": 15.0,
        "buy_price": 320.0,
        "purchase_date": datetime(2024, 3, 10, tzinfo=timezone.utc),
    },
    {
        "symbol": "NVDA",
        "quantity": 10.0,
        "buy_price": 450.0,
        "purchase_date": datetime(2024, 6, 1, tzinfo=timezone.utc),
    },
    {
        "symbol": "JPM",
        "quantity": 20.0,
        "buy_price": 145.0,
        "purchase_date": datetime(2023, 11, 20, tzinfo=timezone.utc),
    },
]

SAMPLE_ALERTS = [
    {
        "symbol": "AAPL",
        "condition": AlertCondition.ABOVE,
        "target_price": 250.0,
        "email": "alerts@example.com",
        "status": AlertStatus.ACTIVE,
        "notify_email": True,
        "notify_desktop": True,
        "message": "AAPL breakout target",
    },
    {
        "symbol": "TSLA",
        "condition": AlertCondition.BELOW,
        "target_price": 150.0,
        "email": "alerts@example.com",
        "status": AlertStatus.ACTIVE,
        "telegram_chat_id": "123456789",
        "notify_email": True,
        "notify_telegram": True,
        "notify_desktop": True,
        "message": "TSLA buy-the-dip level",
    },
    {
        "symbol": "NVDA",
        "condition": AlertCondition.PERCENT_CHANGE,
        "target_price": None,
        "threshold": 4.0,
        "email": "alerts@example.com",
        "status": AlertStatus.ACTIVE,
        "notify_email": True,
        "notify_desktop": True,
        "message": "NVDA large daily move",
    },
]


def seed_database(db: Session, force: bool = False) -> dict[str, int]:
    """Insert sample data if tables are empty (or when force=True)."""
    counts = {"watchlist": 0, "portfolio": 0, "alerts": 0}

    if force:
        db.query(AlertNotification).delete()
        db.query(Alert).delete()
        db.query(Portfolio).delete()
        db.query(Watchlist).delete()
        db.commit()

    if db.query(Watchlist).count() == 0:
        for item in SAMPLE_WATCHLIST:
            db.add(Watchlist(**item))
        counts["watchlist"] = len(SAMPLE_WATCHLIST)

    if db.query(Portfolio).count() == 0:
        for item in SAMPLE_PORTFOLIO:
            db.add(Portfolio(**item))
        counts["portfolio"] = len(SAMPLE_PORTFOLIO)

    if db.query(Alert).count() == 0:
        for item in SAMPLE_ALERTS:
            db.add(Alert(**item))
        counts["alerts"] = len(SAMPLE_ALERTS)

    db.commit()
    logger.info("Database seeded: {}", counts)
    return counts
