"""INSERT que não falha quando a linha já existe (ON CONFLICT DO NOTHING), no SQLite e no PostgreSQL.

Dois pedidos ao mesmo tempo gravando a mesma chave (a mesma foto do cérebro, o contador do mês, a mesma ação) não
dão erro: um grava e o outro encontra a linha pronta. Quem chama faz o commit.
"""

from typing import Any

from sqlalchemy.orm import Session


def insert_once(db: Session, model: type, values: dict[str, Any], conflict_columns: list[str]) -> bool:
    """Grava a linha se a chave única `conflict_columns` ainda não existe. Devolve True quando gravou."""
    dialect = db.get_bind().dialect.name
    if dialect == "postgresql":
        from sqlalchemy.dialects.postgresql import insert
    elif dialect == "sqlite":
        from sqlalchemy.dialects.sqlite import insert
    else:  # o app só roda nesses dois bancos
        raise RuntimeError(f"banco sem suporte para insert_once: {dialect}")
    statement = insert(model).values(**values).on_conflict_do_nothing(index_elements=conflict_columns)
    return db.execute(statement).rowcount == 1
