"""Migração 0024_mira_brain_v2 no PostgreSQL: só roda com DELIVERY_PREPARATION_POSTGRESQL_URL (um banco de teste)."""

import os

import pytest
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.exc import IntegrityError

from app.tests.test_delivery_preparation_postgresql import _run_alembic, isolated_postgresql  # noqa: F401

REVISION_0023 = "0023_ids_never_reused"
CURRENT_HEAD = "0028_whatsapp_retry_and_marks"
POSTGRESQL_URL = os.getenv("DELIVERY_PREPARATION_POSTGRESQL_URL")
NEW_TABLES = (
    "brain_snapshots",
    "brain_gaps",
    "mira_actions",
    "owner_reminders",
    "ai_usage",
    "usage_counters",
    "mira_signals",
    "documents",
    "access_logs",
)
KNOWN_HISTORICAL_INDEXES = {"ix_message_logs_id", "ix_pending_reminders_id", "ix_reminders_id", "ix_users_id"}

pytestmark = pytest.mark.skipif(
    not POSTGRESQL_URL,
    reason="PostgreSQL schema validation requires explicit DELIVERY_PREPARATION_POSTGRESQL_URL.",
)


def seed_0023(connection) -> None:
    connection.execute(
        text(
            "INSERT INTO workspaces (id, name, type, created_at, updated_at) "
            "VALUES (1, 'Clínica', 'business', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)"
        )
    )
    for layer, fact_text in (("identity", "Nome: Clínica"), ("customers", "Maria paga dia 5"), ("finance", "Aceita Pix")):
        connection.execute(
            text(
                "INSERT INTO brain_facts (workspace_id, layer, text, source, created_at) "
                "VALUES (1, :layer, :text, 'owner', CURRENT_TIMESTAMP)"
            ),
            {"layer": layer, "text": fact_text},
        )


def insert_fact(connection, fact_text: str, **columns) -> int:
    values = {"workspace_id": 1, "layer": "identity", "text": fact_text, "source": "owner", **columns}
    keys = ", ".join(f'"{k}"' for k in values)
    marks = ", ".join(f":{k}" for k in values)
    extra = ", created_at" + (", confirmed_at" if values.get("status", "confirmed") == "confirmed" else "")
    now = ", CURRENT_TIMESTAMP" * extra.count(",")
    statement = f"INSERT INTO brain_facts ({keys}{extra}) VALUES ({marks}{now}) RETURNING id"
    return connection.execute(text(statement), values).scalar_one()


def test_postgresql_upgrade_keeps_data_and_enforces_the_new_rules(isolated_postgresql) -> None:  # noqa: F811
    _run_alembic(isolated_postgresql.url, "upgrade", REVISION_0023)
    engine = create_engine(isolated_postgresql.url, future=True)
    try:
        with engine.begin() as connection:
            seed_0023(connection)
        _run_alembic(isolated_postgresql.url, "upgrade", "head")

        inspector = inspect(engine)
        for table in NEW_TABLES:
            assert inspector.has_table(table), table
        fact_indexes = {index["name"]: index for index in inspector.get_indexes("brain_facts")}
        assert fact_indexes["uq_brain_facts_workspace_key_current"]["unique"]
        assert "status" in str(fact_indexes["uq_brain_facts_workspace_layer_text_current"]["dialect_options"])
        checks = {item["name"] for item in inspector.get_check_constraints("brain_facts")}
        assert {"ck_brain_facts_status", "ck_brain_facts_private_layers", "ck_brain_facts_closed"} <= checks
        assert "fk_brain_facts_superseded_by_id_brain_facts" in {fk["name"] for fk in inspector.get_foreign_keys("brain_facts")}
        assert "uq_brain_facts_workspace_layer_text" not in {u["name"] for u in inspector.get_unique_constraints("brain_facts")}

        with engine.connect() as connection:
            rows = connection.execute(
                text("SELECT layer, status, visibility, confirmed_at = created_at FROM brain_facts ORDER BY id")
            ).all()
            assert rows == [
                ("identity", "confirmed", "public", True),
                ("customers", "confirmed", "internal", True),
                ("finance", "confirmed", "public", True),
            ]

        with engine.begin() as connection:
            current = insert_fact(connection, "Sábado: 9h às 13h", key="hours.sat")
            insert_fact(connection, "Sábado: 9h às 12h", key="hours.sat", status="proposed", source="site")
            connection.execute(
                text(
                    "INSERT INTO brain_facts (workspace_id, layer, text, source, status, valid_to, superseded_by_id, "
                    "created_at) VALUES (1, 'identity', 'Sábado: 9h às 13h', 'site', 'superseded', CURRENT_TIMESTAMP, "
                    ":newer, CURRENT_TIMESTAMP)"
                ),
                {"newer": current},
            )
        for columns, name in (
            ({"key": "hours.sat"}, "uq_brain_facts_workspace_key_current"),
            ({"layer": "customers", "visibility": "public"}, "ck_brain_facts_private_layers"),
        ):
            with pytest.raises(IntegrityError, match=name):
                with engine.begin() as connection:
                    insert_fact(connection, "Outro valor", **columns)
        with engine.begin() as connection:
            connection.execute(text("DELETE FROM brain_facts WHERE id = :id"), {"id": current})
            left = connection.execute(text("SELECT COUNT(*) FROM brain_facts WHERE text LIKE 'Sábado%'")).scalar_one()
            assert left == 1  # o proposto fica; o histórico do apagado saiu em cascata
    finally:
        engine.dispose()


def test_postgresql_downgrade_reupgrade_and_alembic_check(isolated_postgresql) -> None:  # noqa: F811
    _run_alembic(isolated_postgresql.url, "upgrade", REVISION_0023)
    engine = create_engine(isolated_postgresql.url, future=True)
    try:
        with engine.begin() as connection:
            seed_0023(connection)
        _run_alembic(isolated_postgresql.url, "upgrade", "head")
        with engine.begin() as connection:
            insert_fact(connection, "Atende delivery", status="proposed", source="inference")
        _run_alembic(isolated_postgresql.url, "downgrade", REVISION_0023)  # passa pela 0025 também
        inspector = inspect(engine)
        assert not any(inspector.has_table(table) for table in NEW_TABLES)
        assert "status" not in {column["name"] for column in inspector.get_columns("brain_facts")}
        assert "segment" not in {column["name"] for column in inspector.get_columns("workspaces")}
        assert "uq_brain_facts_workspace_layer_text" in {u["name"] for u in inspector.get_unique_constraints("brain_facts")}
        with engine.connect() as connection:
            assert connection.execute(text("SELECT COUNT(*) FROM brain_facts")).scalar_one() == 3

        _run_alembic(isolated_postgresql.url, "upgrade", "head")
        current = _run_alembic(isolated_postgresql.url, "current")
        assert f"{CURRENT_HEAD} (head)" in current.stdout
        check = _run_alembic(isolated_postgresql.url, "check", check=False)
        combined = f"{check.stdout}\n{check.stderr}"
        assert "('add_table'" not in combined and "('remove_table'" not in combined
        for name in (*NEW_TABLES, "uq_brain_facts_workspace_key_current", "ix_agent_threads_snapshot_id"):
            assert f"'{name}'" not in combined, name
        found = {name for name in KNOWN_HISTORICAL_INDEXES if name in combined}
        assert found in (set(), KNOWN_HISTORICAL_INDEXES)
    finally:
        engine.dispose()
