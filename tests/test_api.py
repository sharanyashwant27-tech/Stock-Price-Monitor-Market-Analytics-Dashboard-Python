"""API and repository unit tests with isolated SQLite DB."""

from __future__ import annotations

import os
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

# Use in-memory DB before app imports bind engine for tests that patch get_db
os.environ["DATABASE_URL"] = "sqlite://"
os.environ["ALERT_EMAIL_ENABLED"] = "false"
os.environ["APP_ENV"] = "test"

from database.models import AlertCondition, AlertStatus  # noqa: E402
from api.deps import get_database  # noqa: E402
from database.database import Base  # noqa: E402
from app import create_app  # noqa: E402
from api.schemas_alert import AlertCreate  # noqa: E402
from api.schemas_portfolio import HoldingCreate  # noqa: E402
from api.schemas_stock import WatchlistCreate  # noqa: E402
from services.alert_service import AlertService  # noqa: E402
from services.portfolio_service import PortfolioService  # noqa: E402
from services.watchlist_service import WatchlistService  # noqa: E402


@pytest.fixture()
def db_session():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    TestingSession = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    Base.metadata.create_all(bind=engine)
    session = TestingSession()
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(bind=engine)


@pytest.fixture()
def client(db_session, monkeypatch):
    def _override_get_db():
        try:
            yield db_session
        finally:
            pass

    monkeypatch.setattr("app.start_scheduler", lambda: None)
    monkeypatch.setattr("app.stop_scheduler", lambda: None)
    monkeypatch.setattr("app.seed_database", lambda db, force=False: {})
    monkeypatch.setattr("app.init_db", lambda: None)

    app = create_app()
    app.dependency_overrides[get_database] = _override_get_db

    with TestClient(app) as test_client:
        yield test_client


def test_health(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_providers_status(client):
    response = client.get("/api/v1/providers/status")
    assert response.status_code == 200
    body = response.json()
    assert body["active"] == "yfinance"
    assert "yfinance" in body["supported"]
    assert "keys_configured" in body


def test_alert_delivery_status(client):
    response = client.get("/api/v1/alerts/delivery-status")
    assert response.status_code == 200
    body = response.json()
    assert "email_enabled" in body
    assert "smtp_configured" in body
    assert "note" in body
    assert "log_mode" in body
    assert "outbox_dir" in body


def test_email_outbox_latest_empty(client):
    response = client.get("/api/v1/alerts/email-outbox/latest")
    assert response.status_code == 200
    body = response.json()
    assert "found" in body


def test_watchlist_crud_with_mocked_quote(client, db_session, monkeypatch):
    monkeypatch.setattr(
        "services.stock_service.StockService.get_quote",
        lambda self, ticker, **kwargs: {
            "ticker": ticker.upper(),
            "name": "Test Corp",
            "price": 100.0,
            "previous_close": 99.0,
            "open": 99.5,
            "day_high": 101.0,
            "day_low": 98.0,
            "volume": 1_000_000,
            "market_cap": 1e9,
            "change": 1.0,
            "change_percent": 1.01,
            "currency": "USD",
            "exchange": "NMS",
            "fetched_at": "2024-01-01T00:00:00Z",
        },
    )
    monkeypatch.setattr(
        "services.stock_service.StockService.resolve_name",
        lambda self, ticker, **kwargs: "Test Corp",
    )

    response = client.post("/api/v1/watchlist", json={"ticker": "aapl"})
    assert response.status_code == 201
    body = response.json()
    assert body["ticker"] == "AAPL"
    assert body["symbol"] == "AAPL"
    item_id = body["id"]

    listed = client.get("/api/v1/watchlist")
    assert listed.status_code == 200
    assert listed.json()["total"] >= 1

    patched = client.patch(
        f"/api/v1/watchlist/{item_id}", json={"company_name": "Apple Inc."}
    )
    assert patched.status_code == 200
    assert patched.json()["company_name"] == "Apple Inc."

    deleted = client.delete(f"/api/v1/watchlist/{item_id}")
    assert deleted.status_code == 204


def test_portfolio_service_summary(db_session, monkeypatch):
    monkeypatch.setattr(
        "services.stock_service.StockService.get_quote",
        lambda self, ticker, **kwargs: {
            "ticker": ticker.upper(),
            "name": ticker.upper(),
            "price": 200.0,
            "previous_close": 190.0,
            "open": 191.0,
            "day_high": 201.0,
            "day_low": 189.0,
            "volume": 1000,
            "market_cap": 1e9,
            "change": 10.0,
            "change_percent": 5.26,
            "currency": "USD",
            "exchange": "NMS",
            "fetched_at": "2024-01-01T00:00:00Z",
        },
    )
    monkeypatch.setattr(
        "services.stock_service.StockService.resolve_name",
        lambda self, ticker, **kwargs: ticker.upper(),
    )
    monkeypatch.setattr(
        "services.stock_service.StockService.get_quotes",
        lambda self, tickers, **kwargs: [
            {
                "ticker": t.upper(),
                "name": t.upper(),
                "price": 200.0,
                "previous_close": 190.0,
                "open": 191.0,
                "day_high": 201.0,
                "day_low": 189.0,
                "volume": 1000,
                "market_cap": 1e9,
                "change": 10.0,
                "change_percent": 5.26,
                "currency": "USD",
                "exchange": "NMS",
                "fetched_at": "2024-01-01T00:00:00Z",
            }
            for t in tickers
        ],
    )

    service = PortfolioService(db_session)
    service.add(HoldingCreate(ticker="MSFT", shares=10, avg_cost=100))
    summary = service.summary()
    assert summary["holdings_count"] == 1
    assert summary["total_cost"] == 1000.0
    assert summary["total_market_value"] == 2000.0
    assert summary["total_gain_loss"] == 1000.0


def test_alert_trigger(db_session, monkeypatch):
    monkeypatch.setattr(
        "services.stock_service.StockService.get_quote",
        lambda self, ticker, **kwargs: {
            "ticker": ticker.upper(),
            "name": ticker.upper(),
            "price": 250.0,
            "previous_close": 240.0,
            "open": 241.0,
            "day_high": 251.0,
            "day_low": 239.0,
            "volume": 1000,
            "market_cap": 1e9,
            "change": 10.0,
            "change_percent": 4.0,
            "currency": "USD",
            "exchange": "NMS",
            "fetched_at": "2024-01-01T00:00:00Z",
        },
    )
    monkeypatch.setattr(
        "services.stock_service.StockService.get_quotes",
        lambda self, tickers, **kwargs: [
            {
                "ticker": t.upper(),
                "name": t.upper(),
                "price": 250.0,
                "previous_close": 240.0,
                "open": 241.0,
                "day_high": 251.0,
                "day_low": 239.0,
                "volume": 1000,
                "market_cap": 1e9,
                "change": 10.0,
                "change_percent": 4.0,
                "currency": "USD",
                "exchange": "NMS",
                "fetched_at": "2024-01-01T00:00:00Z",
            }
            for t in tickers
        ],
    )

    service = AlertService(db_session)
    service.create(
        AlertCreate(
            ticker="AAPL",
            condition=AlertCondition.ABOVE,
            target_price=200.0,
            email="test@example.com",
            notify_email=True,
            notify_telegram=False,
            notify_desktop=True,
            message="breakout",
        )
    )
    triggered = service.check_alerts()
    assert len(triggered) == 1
    assert triggered[0]["ticker"] == "AAPL"
    assert triggered[0]["channels"].get("email") is True
    assert triggered[0]["channels"].get("desktop") is True

    alerts, _ = service.repo.list_alerts(status=AlertStatus.TRIGGERED)
    assert len(alerts) == 1


def test_watchlist_duplicate(db_session, monkeypatch):
    monkeypatch.setattr(
        "services.stock_service.StockService.get_quote",
        lambda self, ticker, **kwargs: {"ticker": ticker.upper(), "price": 1.0},
    )
    monkeypatch.setattr(
        "services.stock_service.StockService.resolve_name",
        lambda self, ticker, **kwargs: "X",
    )
    service = WatchlistService(db_session)
    service.add(WatchlistCreate(ticker="NVDA"))
    with pytest.raises(Exception):
        service.add(WatchlistCreate(ticker="NVDA"))


def test_predict_endpoint(client, monkeypatch):
    from datetime import datetime, timezone

    def _fake(self, ticker, horizon_days=7, history_period="1y", model="ensemble"):
        return {
            "ticker": ticker.upper(),
            "model": model,
            "history_period": history_period,
            "horizon_days": horizon_days,
            "last_close": 100.0,
            "last_date": datetime(2024, 6, 1, tzinfo=timezone.utc),
            "predicted_close": 102.0,
            "expected_change_percent": 2.0,
            "outlook": "bullish",
            "confidence": 61.5,
            "metrics": {"mae": 1.0, "rmse": 1.2, "r2": 0.4, "mape": 1.1},
            "feature_importance": [
                {"feature": "return_1", "importance": 0.2, "source_model": "forest"}
            ],
            "history": [
                {"date": datetime(2024, 5, 30, tzinfo=timezone.utc), "close": 99.0}
            ],
            "forecast": [
                {
                    "date": datetime(2024, 6, 3, tzinfo=timezone.utc),
                    "day": 1,
                    "predicted": 101.0,
                    "low": 99.0,
                    "high": 103.0,
                }
            ],
            "disclaimer": "test",
            "generated_at": datetime(2024, 6, 1, tzinfo=timezone.utc),
            "provider": "mock",
        }

    monkeypatch.setattr("api.prediction_api.PredictionService.predict", _fake)
    response = client.get("/api/v1/predict/AAPL?horizon_days=5&model=ensemble")
    assert response.status_code == 200
    body = response.json()
    assert body["ticker"] == "AAPL"
    assert body["outlook"] == "bullish"
