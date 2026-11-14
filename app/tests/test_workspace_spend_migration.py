"""Migração 0026_workspace_spend no SQLite (spec "A lua do mês", §7.1): a tabela da lua de cada empresa e a coluna do
valor incluído, com as regras nomeadas; o preenchimento pelo mês de São Paulo a partir de ai_usage e da voz de
usage_counters (com a cortesia das chamadas que falharam); downgrade limpo de volta à 0025, upgrade de novo; nenhuma
diferença entre os modelos e o banco."""

import re
import sqlite3

import pytest

from app.tests.test_delivery_preparation_schema_migration import CURRENT_HEAD, connect, run_alembic, table_columns

REVISION_0025 = "0025_mira_ai_evolution"
REVISION_0026 = "0026_workspace_spend"
NOW = "2026-11-15 12:00:00"
CONSTRAINTS = {
    "ck_workspace_spend_counters_amounts",
    "ck_workspace_spend_counters_period",
    "uq_workspace_spend_counters_workspace_period",
    "fk_workspace_spend_counters_workspace_id_workspaces",
}
MONEY = (
    "counted_micro_usd", "reserved_micro_usd", "bonus_micro_usd", "chat_micro_usd", "voice_micro_usd",
    "documents_micro_usd", "site_micro_usd", "creation_micro_usd", "customer_micro_usd", "system_micro_usd",
    "courtesy_micro_usd",
)
COLUMNS = {"id", "workspace_id", "period", *MONEY, "reserved_until", "created_at", "updated_at"}


def schema_sql(connection: sqlite3.Connection) -> str:
    return " ".join(row[0] for row in connection.execute("SELECT sql FROM sqlite_master WHERE sql IS NOT NULL"))


def tables(connection: sqlite3.Connection) -> set[str]:
    return {row[0] for row in connection.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}


def usage(connection: sqlite3.Connection, workspace_id, task: str, cost: int, *, when: str = NOW, outcome: str = "ok",
          origin: str = "request", model: str = "claude-sonnet-5-5", served: str | None = None, write_1h: int = 0,
          batch: int = 0) -> None:
    connection.execute(
        "INSERT INTO ai_usage (workspace_id, task, tier, model_requested, model_served, outcome, cost_micro_usd, "
        "origin, cache_write_1h_tokens, batch, created_at) VALUES (?, ?, 'deep', ?, ?, ?, ?, ?, ?, ?, ?)",
        (workspace_id, task, model, served, outcome, cost, origin, write_1h, batch, when),
    )


def seed_0025(connection: sqlite3.Connection) -> None:
    for wid, plan in ((1, "pro"), (2, "studio")):
        connection.execute(
            "INSERT INTO workspaces (id, name, type, created_at, updated_at) VALUES (?, ?, 'business', ?, ?)",
            (wid, f"Empresa {wid}", NOW, NOW),
        )
        connection.execute(
            "INSERT INTO accounts (id, workspace_id, name, email, password_hash, plan, created_at, updated_at) "
            "VALUES (?, ?, 'Dono', ?, 'hash', ?, ?, ?)",
            (wid, wid, f"dono{wid}@example.com", plan, NOW, NOW),
        )
    # A conversa do dono com a gravação de 1 hora das camadas comuns: 1.000 tokens × 3,9 vão para system.
    usage(connection, 1, "owner_chat", 10_000, write_1h=1_000, served="claude-sonnet-5-5")
    # 02:00 UTC do dia 1º ainda é 31/10 em São Paulo: cai em outubro.
    usage(connection, 1, "owner_chat", 500, when="2026-11-01 02:00:00")
    usage(connection, 1, "customer_reply", 300, model="claude-haiku-5-5", write_1h=2_000)  # sem desconto
    usage(connection, 1, "doc_extract", 1_000, model="claude-haiku-5-5", write_1h=1_000)  # 1.000 × 0,19
    usage(connection, 1, "site_read", 50_000, model="claude-opus-5-5")
    usage(connection, 1, "carousel", 20_000, model="claude-opus-5-5")  # à parte da lua
    usage(connection, 1, "owner_chat", 700, outcome="refusal")  # falha: custo da Luvela, dentro da cortesia
    # Cortada no teto, com 100 tokens de gravação das camadas comuns (390): a cortesia anota só o medido (1.610).
    usage(connection, 1, "owner_chat", 2_000, outcome="truncated", write_1h=100, served="claude-sonnet-5-5")
    usage(connection, 1, "site_read", 1_200, outcome="unreadable", model="claude-opus-5-5")  # o site não deu para ler
    usage(connection, 1, "carousel", 300, outcome="refusal", model="claude-opus-5-5")  # falha fora da lua: sem cortesia
    usage(connection, 1, "owner_chat", 100, outcome="invalid", origin="background")  # idem
    usage(connection, 1, "watch", 15, model="claude-haiku-5-5")  # o vigia nunca enche
    usage(connection, 1, "sleep", 900, origin="background", batch=1, model="claude-haiku-5-5")
    usage(connection, 1, "owner_chat", 400, origin="eval")
    usage(connection, 1, "owner_chat", 0, outcome="api_error")  # sem custo: nada a somar
    usage(connection, None, "watch", 99)  # script da equipe, sem empresa
    voice = "INSERT INTO usage_counters (workspace_id, period, metric, used, updated_at) VALUES (?, ?, ?, ?, ?)"
    connection.execute(voice, (1, "2026-11", "voice_seconds", 61, NOW))
    connection.execute(voice, (2, "2026-10", "voice_seconds", 30, NOW))
    connection.execute(voice, (2, "2026-11", "owner_requests", 9, NOW))
    connection.commit()


EXPECTED = {
    # workspace, mês: counted, chat, voice, documents, site, creation, customer, system, courtesy
    # (as falhas não enchem a lua para trás: 700 + 2.000 + 1.200 + 300 + 100 a mais em system; a cortesia anota o
    # medido das três que eram de um pedido, em tarefa que enche a lua: 700 + 1.610 + 1.200)
    (1, "2026-11"): (62_904, 6_400, 5_694, 810, 50_000, 20_000, 0, 9_705, 3_510),
    (1, "2026-10"): (500, 500, 0, 0, 0, 0, 0, 0, 0),
    (2, "2026-10"): (2_800, 0, 2_800, 0, 0, 0, 0, 0, 0),
}


def counters(connection: sqlite3.Connection) -> dict:
    rows = connection.execute(
        "SELECT workspace_id, period, counted_micro_usd, chat_micro_usd, voice_micro_usd, documents_micro_usd, "
        "site_micro_usd, creation_micro_usd, customer_micro_usd, system_micro_usd, courtesy_micro_usd, "
        "reserved_micro_usd, bonus_micro_usd, reserved_until FROM workspace_spend_counters"
    ).fetchall()
    out = {}
    for row in rows:
        assert row[11:] == (0, 0, None)  # nenhuma reserva nem bônus no preenchimento
        out[(row[0], row[1])] = tuple(row[2:11])
    return out


@pytest.fixture()
def upgraded(tmp_path):
    database_path = tmp_path / "spend.db"
    run_alembic(database_path, "upgrade", REVISION_0025)
    with connect(database_path) as connection:
        seed_0025(connection)
    run_alembic(database_path, "upgrade", "head")
    return database_path


def test_0026_sits_under_the_head() -> None:
    # A 0027 (o número de teste do WhatsApp) e a 0028 (as novas tentativas e as marcas) vêm por cima da 0026.
    assert CURRENT_HEAD == "0028_whatsapp_retry_and_marks"


def test_0026_creates_the_table_and_column_with_named_constraints(upgraded) -> None:
    with connect(upgraded) as connection:
        assert connection.execute("SELECT version_num FROM alembic_version").fetchone()[0] == CURRENT_HEAD  # 0027 por cima
        assert "workspace_spend_counters" in tables(connection)
        assert table_columns(connection, "workspace_spend_counters") == COLUMNS
        assert "ai_allowance_micro_usd" in table_columns(connection, "workspaces")
        assert connection.execute("SELECT ai_allowance_micro_usd FROM workspaces").fetchall() == [(None,), (None,)]
        sql = schema_sql(connection)
        for name in CONSTRAINTS:
            assert name in sql, name
        workspaces_sql = connection.execute("SELECT sql FROM sqlite_master WHERE name = 'workspaces'").fetchone()[0]
        assert "AUTOINCREMENT" in workspaces_sql  # a 0023 continua valendo

        insert = (
            "INSERT INTO workspace_spend_counters (workspace_id, period, counted_micro_usd, created_at, updated_at) "
            "VALUES (?, ?, ?, ?, ?)"
        )
        connection.execute(insert, (2, "2026-12", 1, NOW, NOW))
        with pytest.raises(sqlite3.IntegrityError, match="UNIQUE"):
            connection.execute(insert, (2, "2026-12", 1, NOW, NOW))  # uma linha por empresa e mês
        with pytest.raises(sqlite3.IntegrityError, match="ck_workspace_spend_counters_amounts"):
            connection.execute(insert, (2, "2027-01", -1, NOW, NOW))
        with pytest.raises(sqlite3.IntegrityError, match="ck_workspace_spend_counters_amounts"):
            connection.execute("UPDATE workspace_spend_counters SET courtesy_micro_usd = -1 WHERE period = '2026-12'")
        with pytest.raises(sqlite3.IntegrityError, match="ck_workspace_spend_counters_period"):
            connection.execute(insert, (2, "dez/26", 1, NOW, NOW))
        with pytest.raises(sqlite3.IntegrityError, match="FOREIGN KEY"):
            connection.execute(insert, (99, "2027-02", 1, NOW, NOW))
        assert connection.execute(
            "SELECT reserved_micro_usd, bonus_micro_usd, system_micro_usd, courtesy_micro_usd "
            "FROM workspace_spend_counters WHERE period = '2026-12'"
        ).fetchall() == [(0, 0, 0, 0)]
        connection.rollback()


def test_0026_backfills_ai_usage_and_voice_by_sao_paulo_month(upgraded) -> None:
    with connect(upgraded) as connection:
        found = counters(connection)
        assert found == EXPECTED
        for counted, chat, voice, documents, site, *_, system, courtesy in found.values():
            assert counted == chat + voice + documents + site  # carrossel fora
            assert courtesy <= system  # a cortesia já está dentro do custo da Luvela
        # O custo de verdade do mês fecha com ai_usage mais a voz (a cortesia não entra de novo).
        counted, _, voice, _, _, creation, customer, system, _ = found[(1, "2026-11")]
        spent = connection.execute(
            "SELECT SUM(cost_micro_usd) FROM ai_usage WHERE workspace_id = 1 AND created_at >= '2026-11-01 03:00:00'"
        ).fetchone()[0]
        assert counted + creation + customer + system == spent + voice
        assert connection.execute("PRAGMA foreign_key_check").fetchall() == []


def test_0026_downgrade_to_0025_and_upgrade_again(upgraded) -> None:
    with connect(upgraded) as connection:
        connection.execute("UPDATE workspaces SET ai_allowance_micro_usd = 7 WHERE id = 1")
        connection.execute("UPDATE workspace_spend_counters SET reserved_micro_usd = 5, bonus_micro_usd = 3")
        connection.commit()
    run_alembic(upgraded, "downgrade", REVISION_0025)
    with connect(upgraded) as connection:
        assert connection.execute("SELECT version_num FROM alembic_version").fetchone()[0] == REVISION_0025
        assert "workspace_spend_counters" not in tables(connection)
        assert "ai_allowance_micro_usd" not in table_columns(connection, "workspaces")
        sql = schema_sql(connection)
        for name in CONSTRAINTS:
            assert name not in sql, name
        # O que a 0025 sabe guardar continua lá: o gasto em ai_usage e a voz em usage_counters.
        assert connection.execute("SELECT COUNT(*) FROM ai_usage").fetchone()[0] == 16
        assert connection.execute("SELECT SUM(used) FROM usage_counters WHERE metric = 'voice_seconds'").fetchone() == (91,)
        workspaces_sql = connection.execute("SELECT sql FROM sqlite_master WHERE name = 'workspaces'").fetchone()[0]
        assert "AUTOINCREMENT" in workspaces_sql
        assert connection.execute("PRAGMA foreign_key_check").fetchall() == []
    run_alembic(upgraded, "upgrade", "head")
    with connect(upgraded) as connection:
        assert connection.execute("SELECT version_num FROM alembic_version").fetchone()[0] == CURRENT_HEAD
        assert counters(connection) == EXPECTED  # refeita do que ficou guardado
        assert connection.execute("SELECT ai_allowance_micro_usd FROM workspaces").fetchall() == [(None,), (None,)]


def test_alembic_check_reports_no_drift_for_the_0026_schema(upgraded) -> None:
    result = run_alembic(upgraded, "check", check=False)
    combined = f"{result.stdout}\n{result.stderr}"
    assert "No new upgrade operations detected" in combined or "FAILED: New upgrade operations detected" in combined
    for name in ("workspace_spend_counters", "ai_allowance_micro_usd", *MONEY, "reserved_until"):
        assert f"'{name}'" not in combined, name
    assert "uq_workspace_spend_counters_workspace_period" not in combined


def _constraint_names(sql: str) -> set[str]:
    return set(re.findall(r"CONSTRAINT (\w+)", sql))


def test_models_create_the_same_named_rules_as_the_migration(tmp_path, upgraded) -> None:
    from sqlalchemy import text

    from app.core.database import Base, build_engine

    engine = build_engine(f"sqlite:///{tmp_path / 'models.db'}")
    try:
        Base.metadata.create_all(engine)
        with engine.connect() as connection:
            model_sql = connection.execute(
                text("SELECT sql FROM sqlite_master WHERE name = 'workspace_spend_counters'")
            ).scalar_one()
    finally:
        engine.dispose()
    with connect(upgraded) as connection:
        migration_sql = connection.execute(
            "SELECT sql FROM sqlite_master WHERE name = 'workspace_spend_counters'"
        ).fetchone()[0]
    assert _constraint_names(model_sql) == _constraint_names(migration_sql) == CONSTRAINTS
