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


def test_optimize_endpoint(client, monkeypatch):
    from datetime import datetime, timezone

    def _fake(
        self,
        *,
        tickers=None,
        period="1y",
        risk_free_rate=0.04,
        objective="max_sharpe",
        target_return=None,
        frontier_points=25,
        use_holdings=False,
    ):
        return {
            "tickers": ["AAPL", "MSFT"],
            "period": period,
            "objective": objective,
            "risk_free_rate": risk_free_rate,
            "target_return": target_return,
            "observations": 100,
            "weights": [
                {
                    "ticker": "AAPL",
                    "weight": 0.6,
                    "weight_percent": 60.0,
                    "expected_return": 0.12,
                    "volatility": 0.2,
                },
                {
                    "ticker": "MSFT",
                    "weight": 0.4,
                    "weight_percent": 40.0,
                    "expected_return": 0.1,
                    "volatility": 0.18,
                },
            ],
            "expected_return": 0.112,
            "volatility": 0.17,
            "sharpe_ratio": 0.42,
            "efficient_frontier": [
                {"expected_return": 0.1, "volatility": 0.16, "sharpe_ratio": 0.375}
            ],
            "correlation": [
                {"ticker_a": "AAPL", "ticker_b": "MSFT", "correlation": 0.55}
            ],
            "current_portfolio": None,
            "disclaimer": "test",
            "generated_at": datetime(2024, 6, 1, tzinfo=timezone.utc),
            "provider": "mock",
        }

    monkeypatch.setattr(
        "api.portfolio_api.PortfolioOptimizationService.optimize",
        _fake,
    )
    response = client.post(
        "/api/v1/portfolio/optimize",
        json={
            "tickers": ["AAPL", "MSFT"],
            "period": "1y",
            "objective": "max_sharpe",
            "risk_free_rate": 0.04,
        },
    )
    assert response.status_code == 200
    body = response.json()
    assert body["tickers"] == ["AAPL", "MSFT"]
    assert abs(sum(w["weight"] for w in body["weights"]) - 1.0) < 1e-9


def test_risk_analyze_endpoint(client, monkeypatch):
    from datetime import datetime, timezone

    def _fake(
        self,
        *,
        tickers=None,
        use_holdings=False,
        period="1y",
        confidence=0.95,
        risk_free_rate=0.04,
        benchmark="SPY",
        weights=None,
    ):
        return {
            "tickers": ["AAPL", "MSFT"],
            "benchmark": benchmark,
            "period": period,
            "confidence": confidence,
            "risk_free_rate": risk_free_rate,
            "observations": 100,
            "weights": [
                {"ticker": "AAPL", "weight": 0.5, "weight_percent": 50.0},
                {"ticker": "MSFT", "weight": 0.5, "weight_percent": 50.0},
            ],
            "portfolio": {
                "label": "PORTFOLIO",
                "total_return": 0.1,
                "expected_return": 0.12,
                "volatility": 0.2,
                "sharpe_ratio": 0.4,
                "sortino_ratio": 0.5,
                "var": 0.02,
                "cvar": 0.03,
                "max_drawdown": -0.15,
                "max_drawdown_date": datetime(2024, 3, 1, tzinfo=timezone.utc),
                "beta": 1.1,
                "skewness": -0.2,
                "kurtosis": 1.0,
                "best_day": 0.03,
                "worst_day": -0.04,
                "positive_days_pct": 52.0,
                "weights": [
                    {"ticker": "AAPL", "weight": 0.5, "weight_percent": 50.0},
                    {"ticker": "MSFT", "weight": 0.5, "weight_percent": 50.0},
                ],
            },
            "assets": [
                {
                    "ticker": "AAPL",
                    "label": "AAPL",
                    "total_return": 0.12,
                    "expected_return": 0.14,
                    "volatility": 0.22,
                    "sharpe_ratio": 0.45,
                    "sortino_ratio": 0.55,
                    "var": 0.025,
                    "cvar": 0.035,
                    "max_drawdown": -0.18,
                    "max_drawdown_date": datetime(2024, 2, 1, tzinfo=timezone.utc),
                    "beta": 1.2,
                    "skewness": -0.1,
                    "kurtosis": 0.8,
                    "best_day": 0.04,
                    "worst_day": -0.05,
                    "positive_days_pct": 53.0,
                }
            ],
            "drawdown_series": [
                {"date": datetime(2024, 1, 2, tzinfo=timezone.utc), "drawdown": 0.0}
            ],
            "rolling_volatility_series": [
                {"date": datetime(2024, 2, 1, tzinfo=timezone.utc), "volatility": 0.2}
            ],
            "return_histogram": [
                {"bin_start": -0.02, "bin_end": 0.0, "count": 10}
            ],
            "var_threshold": 0.02,
            "disclaimer": "test",
            "generated_at": datetime(2024, 6, 1, tzinfo=timezone.utc),
            "provider": "mock",
        }

    monkeypatch.setattr("api.risk_api.RiskAnalysisService.analyze", _fake)
    response = client.post(
        "/api/v1/risk/analyze",
        json={"tickers": ["AAPL", "MSFT"], "period": "1y", "confidence": 0.95},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["benchmark"] == "SPY"
    assert body["portfolio"]["var"] == 0.02


def test_correlation_endpoint(client, monkeypatch):
    from datetime import datetime, timezone

    def _fake(self, *, tickers=None, use_holdings=False, period="6mo"):
        return {
            "tickers": ["AAPL", "MSFT"],
            "period": period,
            "observations": 80,
            "matrix": [[1.0, 0.5], [0.5, 1.0]],
            "pairs": [{"ticker_a": "AAPL", "ticker_b": "MSFT", "correlation": 0.5}],
            "avg_correlation": 0.5,
            "disclaimer": "test",
            "generated_at": datetime(2024, 6, 1, tzinfo=timezone.utc),
            "provider": "mock",
        }

    monkeypatch.setattr(
        "services.analytics_service.MarketAnalyticsService.correlation_matrix",
        _fake,
    )
    response = client.post(
        "/api/v1/analytics/correlation",
        json={"tickers": ["AAPL", "MSFT"], "period": "6mo"},
    )
    assert response.status_code == 200
    assert response.json()["matrix"][0][1] == 0.5


def test_sector_heatmap_endpoint(client, monkeypatch):
    from datetime import datetime, timezone

    def _fake(self, *, tickers=None, use_holdings=False, period="1mo", metric="period_return"):
        return {
            "tickers": ["AAPL", "JPM"],
            "period": period,
            "metric": metric,
            "cells": [
                {
                    "ticker": "AAPL",
                    "name": "Apple",
                    "sector": "Technology",
                    "industry": "Consumer Electronics",
                    "period_return": 0.05,
                    "day_change": 0.01,
                    "value": 0.05,
                    "price": 190.0,
                    "market_cap": 3e12,
                }
            ],
            "sectors": [
                {
                    "sector": "Technology",
                    "ticker_count": 1,
                    "avg_value": 0.05,
                    "best_ticker": "AAPL",
                    "worst_ticker": "AAPL",
                    "members": [],
                }
            ],
            "disclaimer": "test",
            "generated_at": datetime(2024, 6, 1, tzinfo=timezone.utc),
            "provider": "mock",
        }

    monkeypatch.setattr(
        "services.analytics_service.MarketAnalyticsService.sector_heatmap",
        _fake,
    )
    response = client.post(
        "/api/v1/analytics/sector-heatmap",
        json={"tickers": ["AAPL", "JPM"], "period": "1mo", "metric": "period_return"},
    )
    assert response.status_code == 200
    assert response.json()["sectors"][0]["sector"] == "Technology"


def test_insider_endpoint(client, monkeypatch):
    from datetime import datetime, timezone

    def _fake(self, ticker, *, limit=50):
        return {
            "ticker": ticker.upper(),
            "transactions": [
                {
                    "date": datetime(2024, 6, 1, tzinfo=timezone.utc),
                    "insider": "Cook Timothy",
                    "position": "CEO",
                    "transaction": "Purchase",
                    "shares": 1000.0,
                    "value": 150000.0,
                    "text": "Purchase",
                    "ownership": "D",
                    "url": None,
                    "side": "buy",
                }
            ],
            "purchases_summary": [{"label": "Purchases", "shares": 1000.0, "transactions": 1.0}],
            "institutional_holders": [
                {
                    "date_reported": datetime(2024, 3, 31, tzinfo=timezone.utc),
                    "holder": "Vanguard",
                    "pct_held": 0.08,
                    "shares": 1e9,
                    "value": 1e11,
                    "pct_change": 0.01,
                }
            ],
            "major_holders": {
                "insiders_percent_held": 0.001,
                "institutions_percent_held": 0.62,
                "institutions_float_percent_held": 0.63,
                "institutions_count": 5500.0,
            },
            "insider_roster": [],
            "summary": {
                "transaction_count": 1,
                "buy_count": 1,
                "sell_count": 0,
                "net_shares": 1000.0,
                "institutional_holder_count": 1,
                "insiders_percent_held": 0.001,
                "institutions_percent_held": 0.62,
                "institutions_count": 5500.0,
            },
            "disclaimer": "test",
            "generated_at": datetime(2024, 6, 1, tzinfo=timezone.utc),
            "provider": "mock",
        }

    monkeypatch.setattr("api.insider_api.InsiderService.get_insider_data", _fake)
    response = client.get("/api/v1/insider/AAPL", params={"limit": 25})
    assert response.status_code == 200
    body = response.json()
    assert body["ticker"] == "AAPL"
    assert body["summary"]["buy_count"] == 1
    assert body["institutional_holders"][0]["holder"] == "Vanguard"


def test_options_expirations_endpoint(client, monkeypatch):
    from datetime import datetime, timezone

    def _fake(self, ticker):
        return {
            "ticker": ticker.upper(),
            "expirations": ["2024-06-21", "2024-07-19"],
            "underlying_price": 100.0,
            "generated_at": datetime(2024, 6, 1, tzinfo=timezone.utc),
            "provider": "mock",
        }

    monkeypatch.setattr("api.options_api.OptionsService.get_expirations", _fake)
    response = client.get("/api/v1/options/AAPL/expirations")
    assert response.status_code == 200
    assert response.json()["expirations"][0] == "2024-06-21"


def test_lstm_endpoint(client, monkeypatch):
    from datetime import datetime, timezone

    def _fake(
        self,
        ticker,
        *,
        horizon_days=7,
        history_period="1y",
        lookback=20,
        hidden_size=16,
        epochs=40,
    ):
        return {
            "ticker": ticker.upper(),
            "model": "lstm",
            "history_period": history_period,
            "horizon_days": horizon_days,
            "lookback": lookback,
            "hidden_size": hidden_size,
            "epochs": epochs,
            "last_close": 100.0,
            "last_date": datetime(2024, 6, 1, tzinfo=timezone.utc),
            "predicted_close": 102.5,
            "expected_change_percent": 2.5,
            "outlook": "bullish",
            "confidence": 62.0,
            "metrics": {"mae": 1.0, "rmse": 1.2, "r2": 0.4, "mape": 1.1},
            "training_loss": [{"epoch": 1, "loss": 0.2}, {"epoch": 2, "loss": 0.1}],
            "final_train_loss": 0.1,
            "history": [{"date": datetime(2024, 5, 30, tzinfo=timezone.utc), "close": 99.0}],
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

    monkeypatch.setattr("api.lstm_api.LSTMForecastService.forecast", _fake)
    response = client.get(
        "/api/v1/lstm/AAPL",
        params={"horizon_days": 5, "lookback": 15, "epochs": 20},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["model"] == "lstm"
    assert body["predicted_close"] == pytest.approx(102.5)
    assert body["training_loss"][1]["loss"] == pytest.approx(0.1)


def test_options_chain_endpoint(client, monkeypatch):
    from datetime import datetime, timezone

    def _fake(self, ticker, *, expiration=None, strike_window=15):
        return {
            "ticker": ticker.upper(),
            "expiration": expiration or "2024-06-21",
            "expirations": ["2024-06-21", "2024-07-19"],
            "underlying_price": 100.0,
            "calls": [
                {
                    "contract_symbol": "AAPL240621C00100000",
                    "side": "call",
                    "strike": 100.0,
                    "last_price": 5.0,
                    "bid": 4.9,
                    "ask": 5.1,
                    "mid": 5.0,
                    "change": 0.1,
                    "percent_change": 2.0,
                    "volume": 100.0,
                    "open_interest": 1000.0,
                    "implied_volatility": 0.28,
                    "in_the_money": False,
                    "last_trade_date": datetime(2024, 6, 1, tzinfo=timezone.utc),
                    "currency": "USD",
                }
            ],
            "puts": [],
            "summary": {
                "call_count": 1,
                "put_count": 0,
                "call_volume": 100.0,
                "put_volume": 0.0,
                "call_open_interest": 1000.0,
                "put_open_interest": 0.0,
                "put_call_volume_ratio": None,
                "put_call_oi_ratio": None,
                "atm_strike": 100.0,
                "atm_call_iv": 0.28,
                "atm_put_iv": None,
                "underlying_price": 100.0,
            },
            "iv_smile": [{"strike": 100.0, "call_iv": 0.28, "put_iv": None, "mid_iv": 0.28}],
            "disclaimer": "test",
            "generated_at": datetime(2024, 6, 1, tzinfo=timezone.utc),
            "provider": "mock",
        }

    monkeypatch.setattr("api.options_api.OptionsService.get_chain", _fake)
    response = client.get(
        "/api/v1/options/AAPL",
        params={"expiration": "2024-06-21", "strike_window": 10},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["ticker"] == "AAPL"
    assert body["calls"][0]["strike"] == 100.0
    assert body["summary"]["atm_call_iv"] == pytest.approx(0.28)
