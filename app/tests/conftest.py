"""Fixtures da API do painel (Mira): banco SQLite temporário, sem agendador, IA desligada e limites zerados."""

from collections import OrderedDict
from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session, sessionmaker

import app.models  # noqa: F401
from app.core import rate_limit
from app.core.config import settings
from app.core.database import Base, build_engine, get_db
from app.main import app


@pytest.fixture(autouse=True)
def fresh_ai_budget() -> Generator[None, None, None]:
    """O orçamento de IA guarda em memória, por processo, a soma do mês e as pausas de um limite da Anthropic (trip):
    cada teste começa e termina do zero, para uma pausa de um teste não barrar a IA do próximo."""
    from app.services.business import ai_budget

    ai_budget.reset_cache()
    yield
    ai_budget.reset_cache()


@pytest.fixture()
def session_factory(tmp_path) -> Generator[sessionmaker, None, None]:
    # O mesmo motor do app (com as chaves estrangeiras do SQLite ligadas), num arquivo temporário.
    engine = build_engine(f"sqlite:///{tmp_path / 'business.db'}")
    Base.metadata.create_all(bind=engine)
    yield sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)
    engine.dispose()


@pytest.fixture()
def client(session_factory, monkeypatch) -> Generator[TestClient, None, None]:
    def override_get_db() -> Generator[Session, None, None]:
        db = session_factory()
        try:
            yield db
        finally:
            db.close()

    monkeypatch.setattr(settings, "scheduler_enabled", False)
    monkeypatch.setattr(settings, "db_auto_create_tables", False)
    monkeypatch.setattr(settings, "anthropic_api_key", "")
    monkeypatch.setattr(settings, "app_env", "development")
    # O limitador guarda as tentativas em memória; cada teste começa do zero.
    monkeypatch.setattr(rate_limit, "_buckets", OrderedDict())
    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
