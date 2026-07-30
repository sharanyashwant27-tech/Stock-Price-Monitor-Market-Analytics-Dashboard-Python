"""SQLAlchemy database session and engine setup."""

from collections.abc import Generator

from sqlalchemy import create_engine, event, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from config.settings import get_settings


settings = get_settings()

connect_args: dict = {}
if settings.database_url.startswith("sqlite"):
    connect_args = {"check_same_thread": False}

engine = create_engine(
    settings.database_url,
    connect_args=connect_args,
    echo=settings.debug and False,
)


@event.listens_for(engine, "connect")
def _set_sqlite_pragma(dbapi_connection, connection_record) -> None:  # type: ignore[no-untyped-def]
    if settings.database_url.startswith("sqlite"):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()


SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


class Base(DeclarativeBase):
    """Declarative base for ORM models."""


def get_db() -> Generator[Session, None, None]:
    """Yield a database session for FastAPI dependencies."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db() -> None:
    """Create schema tables; migrate away from legacy table names if present."""
    from database import models  # noqa: F401
    from sqlalchemy import inspect

    if settings.database_url.startswith("sqlite"):
        inspector = inspect(engine)
        legacy = {
            "watchlist_items",
            "portfolio_holdings",
            "price_alerts",
        }
        existing = set(inspector.get_table_names())
        if legacy & existing and not ({"watchlist", "portfolio", "alerts"} <= existing):
            with engine.begin() as conn:
                for table in (
                    "alert_notifications",
                    "price_alerts",
                    "portfolio_holdings",
                    "watchlist_items",
                ):
                    conn.execute(text(f"DROP TABLE IF EXISTS {table}"))

    Base.metadata.create_all(bind=engine)
