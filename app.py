"""Stock Price Monitor - FastAPI entrypoint."""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from loguru import logger

from api import api_router
from config import APP_VERSION
from config.settings import get_settings
from database.database import SessionLocal, init_db
from database.seed import seed_database
from services.scheduler import start_scheduler, stop_scheduler
from utils.helpers import register_exception_handlers
from utils.logger import setup_logging


@asynccontextmanager
async def lifespan(_: FastAPI):
    setup_logging()
    settings = get_settings()
    logger.info("Starting {} v{}", settings.app_name, APP_VERSION)
    init_db()
    db = SessionLocal()
    try:
        seed_database(db)
    finally:
        db.close()
    start_scheduler()
    yield
    stop_scheduler()
    logger.info("Application shutdown complete")


def create_app() -> FastAPI:
    settings = get_settings()
    application = FastAPI(
        title=settings.app_name,
        version=APP_VERSION,
        description="REST API for live stock prices, portfolio, alerts, and reports.",
        lifespan=lifespan,
    )
    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    register_exception_handlers(application)
    application.include_router(api_router)

    @application.get("/health")
    def health() -> dict:
        return {"status": "ok", "app": settings.app_name, "version": APP_VERSION}

    return application


app = create_app()


if __name__ == "__main__":
    import uvicorn

    cfg = get_settings()
    uvicorn.run(
        "app:app",
        host=cfg.api_host,
        port=cfg.api_port,
        reload=cfg.debug,
    )
