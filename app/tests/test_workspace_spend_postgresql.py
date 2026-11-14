"""Migração 0026_workspace_spend no PostgreSQL: só roda com DELIVERY_PREPARATION_POSTGRESQL_URL (um banco de teste).

O preenchimento usa o mês de São Paulo pela expressão do PostgreSQL (AT TIME ZONE), a voz de usage_counters e o
mesmo desconto da gravação de 1 hora das camadas comuns, e anota a cortesia das chamadas que falharam; o downgrade
volta à 0025 e o upgrade refaz os contadores."""

import os

import pytest
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.exc import IntegrityError

from app.tests.test_delivery_preparation_postgresql import _run_alembic, isolated_postgresql  # noqa: F401

REVISION_0025 = "0025_mira_ai_evolution"
CURRENT_HEAD = "0028_whatsapp_retry_and_marks"
POSTGRESQL_URL = os.getenv("DELIVERY_PREPARATION_POSTGRESQL_URL")

pytestmark = pytest.mark.skipif(
    not POSTGRESQL_URL,
    reason="PostgreSQL schema validation requires explicit DELIVERY_PREPARATION_POSTGRESQL_URL.",
)


def seed_0025(connection) -> None:
    connection.execute(
        text(
            "INSERT INTO workspaces (id, name, type, created_at, updated_at) "
            "VALUES (1, 'Clínica', 'business', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)"
        )
    )
    usage = text(
        "INSERT INTO ai_usage (workspace_id, task, tier, model_requested, outcome, cost_micro_usd, origin, "
        "cache_write_1h_tokens, created_at) VALUES (1, :task, 'deep', 'claude-sonnet-5-5', :outcome, :cost, :origin, "
        ":write, CAST(:when AS TIMESTAMPTZ))"
    )
    for task, outcome, cost, origin, write, when in (
        ("owner_chat", "ok", 10_000, "request", 1_000, "2026-11-15 12:00:00+00"),
        ("owner_chat", "ok", 500, "request", 0, "2026-11-01 02:00:00+00"),  # 31/10 em São Paulo
        ("carousel", "ok", 20_000, "request", 0, "2026-11-15 12:00:00+00"),
        ("owner_chat", "refusal", 700, "request", 0, "2026-11-15 12:00:00+00"),
        ("owner_chat", "truncated", 2_000, "request", 100, "2026-11-15 12:00:00+00"),  # medido: 2.000 - 390
        ("carousel", "refusal", 300, "request", 0, "2026-11-15 12:00:00+00"),  # falha fora da lua: sem cortesia
        ("sleep", "ok", 900, "background", 0, "2026-11-15 12:00:00+00"),
    ):
        connection.execute(
            usage, {"task": task, "outcome": outcome, "cost": cost, "origin": origin, "write": write, "when": when}
        )
    connection.execute(
        text(
            "INSERT INTO usage_counters (workspace_id, period, metric, used, updated_at) "
            "VALUES (1, '2026-11', 'voice_seconds', 61, CURRENT_TIMESTAMP)"
        )
    )


def counters(connection) -> dict:
    rows = connection.execute(
        text(
            "SELECT period, counted_micro_usd, chat_micro_usd, voice_micro_usd, creation_micro_usd, system_micro_usd, "
            "courtesy_micro_usd FROM workspace_spend_counters WHERE workspace_id = 1"
        )
    ).all()
    return {row[0]: tuple(row[1:]) for row in rows}


EXPECTED = {
    # ..., system (com as falhas inteiras), courtesy (o medido das falhas de um pedido em tarefa que enche a lua)
    "2026-11": (6_100 + 5_694, 6_100, 5_694, 20_000, 3_900 + 700 + 900 + 2_000 + 300, 700 + 1_610),
    "2026-10": (500, 500, 0, 0, 0, 0),
}


def test_postgresql_0026_backfill_downgrade_and_reupgrade(isolated_postgresql) -> None:  # noqa: F811
    _run_alembic(isolated_postgresql.url, "upgrade", REVISION_0025)
    engine = create_engine(isolated_postgresql.url, future=True)
    try:
        with engine.begin() as connection:
            seed_0025(connection)
        _run_alembic(isolated_postgresql.url, "upgrade", "head")
        inspector = inspect(engine)
        assert inspector.has_table("workspace_spend_counters")
        assert "ai_allowance_micro_usd" in {column["name"] for column in inspector.get_columns("workspaces")}
        checks = {item["name"] for item in inspector.get_check_constraints("workspace_spend_counters")}
        assert {"ck_workspace_spend_counters_amounts", "ck_workspace_spend_counters_period"} <= checks
        uniques = {item["name"] for item in inspector.get_unique_constraints("workspace_spend_counters")}
        assert "uq_workspace_spend_counters_workspace_period" in uniques
        foreign = {item["name"] for item in inspector.get_foreign_keys("workspace_spend_counters")}
        assert "fk_workspace_spend_counters_workspace_id_workspaces" in foreign
        with engine.connect() as connection:
            assert counters(connection) == EXPECTED
        with pytest.raises(IntegrityError, match="ck_workspace_spend_counters_amounts"):
            with engine.begin() as connection:
                connection.execute(
                    text(
                        "INSERT INTO workspace_spend_counters (workspace_id, period, counted_micro_usd, created_at, "
                        "updated_at) VALUES (1, '2027-01', -1, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)"
                    )
                )

        _run_alembic(isolated_postgresql.url, "downgrade", REVISION_0025)
        inspector = inspect(engine)
        assert not inspector.has_table("workspace_spend_counters")
        assert "ai_allowance_micro_usd" not in {column["name"] for column in inspector.get_columns("workspaces")}

        _run_alembic(isolated_postgresql.url, "upgrade", "head")
        assert f"{CURRENT_HEAD} (head)" in _run_alembic(isolated_postgresql.url, "current").stdout
        with engine.connect() as connection:
            assert counters(connection) == EXPECTED
        check = _run_alembic(isolated_postgresql.url, "check", check=False)
        combined = f"{check.stdout}\n{check.stderr}"
        assert "'workspace_spend_counters'" not in combined and "'ai_allowance_micro_usd'" not in combined
    finally:
        engine.dispose()
