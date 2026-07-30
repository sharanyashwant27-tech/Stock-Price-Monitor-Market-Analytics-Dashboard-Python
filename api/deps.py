"""FastAPI dependency helpers."""

from collections.abc import Generator

from sqlalchemy.orm import Session

from database.database import get_db


def get_database() -> Generator[Session, None, None]:
    yield from get_db()
