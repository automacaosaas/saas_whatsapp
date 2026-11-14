from collections.abc import Generator
from typing import Any

from sqlalchemy import create_engine, event
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.core.config import settings

# O maior id que cabe numa coluna inteira do SQLite (e no BIGINT do PostgreSQL). Um id de rota fora de 1..MAX_ID não
# existe: vira 404 antes de chegar ao banco, que quebraria com OverflowError e responderia 500.
MAX_ID = 2**63 - 1


def valid_id(value: int) -> bool:
    return 0 < value <= MAX_ID


class Base(DeclarativeBase):
    pass


# Com o SQLite, quem quer escrever espera a vez até 30 segundos (o padrão do Python é 5). O app de sempre e a porta só
# do webhook (app/webhook_only.py) são dois processos no mesmo arquivo: com 5 segundos, um "database is locked" de
# passagem fazia a mensagem do cliente falhar.
SQLITE_BUSY_TIMEOUT_SECONDS = 30


def get_connect_args(database_url: str) -> dict[str, Any]:
    if database_url.startswith("sqlite"):
        return {"check_same_thread": False, "timeout": SQLITE_BUSY_TIMEOUT_SECONDS}
    return {}


def _enable_sqlite_foreign_keys(dbapi_connection, _connection_record) -> None:
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.close()


def build_engine(database_url: str | None = None):
    resolved_url = database_url or settings.database_url
    # hide_parameters: um erro do banco que vai para o log não leva os valores do comando (telefones, textos de
    # mensagens, e-mails), só o comando.
    engine = create_engine(
        resolved_url, future=True, connect_args=get_connect_args(resolved_url), hide_parameters=True
    )
    if engine.dialect.name == "sqlite":
        # O SQLite só confere as chaves estrangeiras quando cada conexão pede. Sem isso, um pedido que ainda gravava
        # quando a empresa foi apagada deixaria linhas órfãs. As migrações (alembic/env.py) usam um motor próprio.
        event.listen(engine, "connect", _enable_sqlite_foreign_keys)
    return engine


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
