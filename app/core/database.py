from collections.abc import Generator
from typing import Any

from sqlalchemy import create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.core.config import settings


class Base(DeclarativeBase):
    pass


def get_connect_args(database_url: str) -> dict[str, Any]:
    return {"check_same_thread": False} if database_url.startswith("sqlite") else {}


def build_engine(database_url: str | None = None):
    resolved_url = database_url or settings.database_url
    return create_engine(resolved_url, future=True, connect_args=get_connect_args(resolved_url))


engine = build_engine()
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)


def init_db(target_engine: Engine | None = None, auto_create_tables: bool | None = None) -> bool:
    import app.models  # noqa: F401

    resolved_auto_create = settings.db_auto_create_tables if auto_create_tables is None else auto_create_tables
    if not resolved_auto_create:
        return False

    Base.metadata.create_all(bind=target_engine or engine)
    return True


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
