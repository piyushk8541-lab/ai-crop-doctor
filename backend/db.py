"""
backend/db.py — SQLAlchemy 2.0 Database Engine & Session Management.

Supports PostgreSQL (`postgresql+psycopg2://...`) in production/Docker
and SQLite (`sqlite:///./data/crop_doctor.db`) for zero-setup local operation.
"""

from __future__ import annotations

from pathlib import Path
from typing import Generator

from sqlalchemy import create_engine, event
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from backend.config import get_settings


class Base(DeclarativeBase):
    pass


def build_engine(database_url: str) -> Engine:
    is_sqlite = database_url.startswith("sqlite")
    connect_args = {}
    if is_sqlite:
        connect_args["check_same_thread"] = False
        # Ensure parent directory exists for file-based SQLite DBs
        if database_url.startswith("sqlite:///") and not database_url.endswith(":memory:"):
            raw_path = database_url.replace("sqlite:///", "", 1)
            db_file = Path(raw_path)
            db_file.parent.mkdir(parents=True, exist_ok=True)

    engine = create_engine(
        database_url,
        connect_args=connect_args,
        pool_pre_ping=True,
        future=True,
    )

    if is_sqlite:

        @event.listens_for(engine, "connect")
        def _set_sqlite_pragma(dbapi_connection, _connection_record):  # type: ignore[no-untyped-def]
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON;")
            cursor.close()

    return engine


_settings = get_settings()
engine = build_engine(_settings.database_url)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine, class_=Session)


def configure_database(database_url: str) -> Engine:
    """Re-bind global engine/sessionmaker (used primarily by tests)."""
    global engine, SessionLocal
    engine = build_engine(database_url)
    SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine, class_=Session)
    return engine


def init_db() -> None:
    """Create all ORM tables if not present."""
    import backend.models_db  # noqa: F401

    Base.metadata.create_all(bind=engine)


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
