"""API package - FastAPI routers."""

from fastapi import APIRouter

from api import alert_api, portfolio_api, prediction_api, report_api, stock_api

API_PREFIX = "/api/v1"
api_router = APIRouter(prefix=API_PREFIX)
api_router.include_router(stock_api.router)
api_router.include_router(portfolio_api.router)
api_router.include_router(alert_api.router)
api_router.include_router(report_api.router)
api_router.include_router(prediction_api.router)

__all__ = ["api_router"]
