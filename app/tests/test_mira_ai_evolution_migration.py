"""Migração 0025_mira_ai_evolution no SQLite (docs/MIRA_IA_EVOLUCAO.md): dados da 0024 preservados, colunas novas com
os valores certos, regras novas valendo no banco, downgrade limpo de volta à 0024, upgrade de novo, nenhuma diferença
entre os modelos e o banco (alembic check) e as mesmas regras nomeadas nos dois."""

import re
import sqlite3

import pytest

from app.tests.test_delivery_preparation_schema_migration import CURRENT_HEAD, connect, run_alembic, table_columns

REVISION_0024 = "0024_mira_brain_v2"
REVISION_0025 = "0025_mira_ai_evolution"
NOW = "2026-11-09 12:00:00"
NEW_TABLES = {
    "ai_batches",
    "ai_batch_items",
    "ai_spend_counters",
    "learning_runs",
    "rede_mira_aggregates",
    "playbook_proposals",
}
NEW_INDEXES = {
    "ix_ai_batches_status",
    "ix_ai_batches_created_at",
    "ix_ai_batch_items_status_kind",
    "ix_ai_batch_items_workspace_created",
    "ix_ai_batch_items_batch_id",
    "ix_learning_runs_status_created",
    "ix_learning_runs_batch_item_id",
    "ix_playbook_proposals_status_created",
    "ix_playbook_proposals_dedupe_key",
    "ix_mira_actions_workspace_origin_status",
    "ix_mira_actions_run_id",
}
NEW_CONSTRAINTS = {
    "ck_ai_batches_kind",
    "ck_ai_batches_status",
    "ck_ai_batches_api_key_slot",
    "ck_ai_batches_request_count",
    "ck_ai_batches_reserved_micro_usd",
    "ck_ai_batches_cost_micro_usd",
    "uq_ai_batches_anthropic_batch_id",
    "fk_ai_batch_items_batch_id_ai_batches",
    "fk_ai_batch_items_workspace_id_workspaces",
    "ck_ai_batch_items_kind",
    "ck_ai_batch_items_status",
    "ck_ai_batch_items_workspace",
    "ck_ai_batch_items_attempt",
    "ck_ai_batch_items_reserved_micro_usd",
    "ck_ai_batch_items_cost_micro_usd",
    "uq_ai_batch_items_dedupe_key",
    "ck_ai_spend_counters_micro_usd",
    "ck_ai_spend_counters_period",
    "ck_ai_spend_counters_scope",
    "uq_ai_spend_counters_period_scope",
    "fk_learning_runs_workspace_id_workspaces",
    "fk_learning_runs_batch_item_id_ai_batch_items",
    "fk_learning_runs_thread_id_agent_threads",
    "ck_learning_runs_kind",
    "ck_learning_runs_status",
    "ck_learning_runs_proposals",
    "uq_learning_runs_workspace_kind_run_date",
    "ck_rede_mira_aggregates_n_workspaces",
    "ck_rede_mira_aggregates_denominator",
    "ck_rede_mira_aggregates_window_weeks",
    "ck_rede_mira_aggregates_period",
    "uq_rede_mira_aggregates_cell",
    "ck_playbook_proposals_kind",
    "ck_playbook_proposals_status",
    "ck_ai_usage_origin",
    "ck_ai_usage_advisor_calls",
    "ck_ai_usage_advisor_cost_micro_usd",
    "ck_mira_actions_origin",
    "fk_mira_actions_run_id_learning_runs",
}
# O que já existia nas tabelas recriadas (modo batch) e precisa continuar lá.
KEPT_CONSTRAINTS = {
    "ck_ai_usage_cost_micro_usd",
    "fk_ai_usage_workspace_id_workspaces",
    "ck_mira_actions_level",
    "ck_mira_actions_status",
    "uq_mira_actions_workspace_idempotency_key",
    "fk_mira_actions_thread_id_agent_threads",
    "fk_mira_actions_message_id_agent_messages",
    "fk_mira_actions_workspace_id_workspaces",
    "fk_owner_reminders_source_action_id_mira_actions",
    "ck_workspaces_type",
    "ck_brain_facts_status",
}
KEPT_INDEXES = {
    "ix_ai_usage_workspace_created",
    "ix_ai_usage_created_at",
    "ix_mira_actions_workspace_created",
    "ix_mira_actions_thread_id",
    "ix_mira_actions_message_id",
    "uq_brain_facts_workspace_layer_text_current",
    "uq_brain_facts_workspace_key_current",
}
AI_USAGE_COLUMNS = {
    "origin",
    "advisor_model",
    "advisor_calls",
    "advisor_input_tokens",
    "advisor_output_tokens",
    "advisor_cache_read_tokens",
    "advisor_cache_write_tokens",
    "advisor_cost_micro_usd",
    "iterations",
}
WORKSPACE_COLUMNS = {
    "learning_sleep",
    "learning_network",
    "learning_changed_at",
    "learning_paused_until",
    "ai_background_daily_cap_micro_usd",
    "internal",
}


def names(connection: sqlite3.Connection, kind: str) -> set[str]:
    return {row[0] for row in connection.execute("SELECT name FROM sqlite_master WHERE type = ?", (kind,))}


def schema_sql(connection: sqlite3.Connection) -> str:
    return " ".join(row[0] for row in connection.execute("SELECT sql FROM sqlite_master WHERE sql IS NOT NULL"))


def table_sql(connection: sqlite3.Connection, name: str) -> str:
    return connection.execute("SELECT sql FROM sqlite_master WHERE name = ?", (name,)).fetchone()[0]


def seed_0024(connection: sqlite3.Connection) -> None:
    """Uma empresa da Fase 1: conversa, ações (uma da conversa, uma conta a pagar de nota), uso de IA, sinal e fato."""
    connection.execute(
        "INSERT INTO workspaces (id, name, type, created_at, updated_at) VALUES (1, 'Clínica', 'business', ?, ?)",
        (NOW, NOW),
    )
    connection.execute(
        "INSERT INTO accounts (id, workspace_id, name, email, password_hash, plan, created_at, updated_at) "
        "VALUES (1, 1, 'Luiz', 'luiz@example.com', 'hash', 'pro', ?, ?)",
        (NOW, NOW),
    )
    connection.execute(
        "INSERT INTO agent_threads (id, workspace_id, title, created_at, updated_at) VALUES ('t1', 1, 'Oi', ?, ?)",
        (NOW, NOW),
    )
    connection.execute(
        "INSERT INTO agent_messages (id, thread_id, role, text, created_at) VALUES ('m1', 't1', 'user', 'oi', ?)",
        (NOW,),
    )
    action = (
        "INSERT INTO mira_actions (id, workspace_id, thread_id, message_id, type, payload, level, status, "
        "idempotency_key, created_at, updated_at) VALUES (?, 1, ?, ?, ?, ?, ?, ?, ?, ?, ?)"
    )
    connection.execute(
        action, ("a-chat", "t1", "m1", "create_reminder", '{"title": "Pagar"}', "N3", "executed", "k1", NOW, NOW)
    )
    connection.execute(
        action,
        ("a-doc", None, None, "create_payable", '{"documentId": "d1", "installment": 1}', "N2", "pending", "k2", NOW, NOW),
    )
    connection.execute(
        "INSERT INTO owner_reminders (id, workspace_id, kind, title, due_at, repeat, status, source_action_id, "
        "created_at, updated_at) VALUES ('r1', 1, 'reminder', 'Pagar', ?, 'none', 'open', 'a-chat', ?, ?)",
        (NOW, NOW, NOW),
    )
    connection.execute(
        "INSERT INTO ai_usage (workspace_id, task, tier, model_requested, outcome, cost_micro_usd, created_at) "
        "VALUES (1, 'owner_chat', 'deep', 'claude-sonnet-5-5', 'ok', 640, ?)",
        (NOW,),
    )
    connection.execute(
        "INSERT INTO mira_signals (workspace_id, kind, reason, value, created_at) VALUES (1, 'gap', 'knowledge', 'horário', ?)",
        (NOW,),
    )
    connection.execute(
        "INSERT INTO brain_facts (workspace_id, layer, text, source, created_at, confirmed_at) "
        "VALUES (1, 'identity', 'Sábado: 9h às 13h', 'owner', ?, ?)",
        (NOW, NOW),
    )
    connection.commit()


@pytest.fixture()
def upgraded(tmp_path):
    database_path = tmp_path / "ia.db"
    run_alembic(database_path, "upgrade", REVISION_0024)
    with connect(database_path) as connection:
        seed_0024(connection)
    run_alembic(database_path, "upgrade", "head")
    return database_path


def test_upgrade_keeps_the_0024_data_and_fills_the_new_columns(upgraded) -> None:
    with connect(upgraded) as connection:
        assert connection.execute("SELECT version_num FROM alembic_version").fetchone()[0] == CURRENT_HEAD  # 0026 por cima
        assert NEW_TABLES <= names(connection, "table")
        assert NEW_INDEXES | KEPT_INDEXES <= names(connection, "index")
        sql = schema_sql(connection)
        for name in NEW_CONSTRAINTS | KEPT_CONSTRAINTS:
            assert name in sql, name
        assert "AUTOINCREMENT" in table_sql(connection, "workspaces")  # a 0023 continua valendo
        assert "WHERE status IN ('proposed', 'confirmed')" in table_sql(connection, "uq_brain_facts_workspace_layer_text_current")
        assert AI_USAGE_COLUMNS <= table_columns(connection, "ai_usage")
        assert WORKSPACE_COLUMNS <= table_columns(connection, "workspaces")
        assert {"origin", "run_id"} <= table_columns(connection, "mira_actions")
        # Ações antigas: da conversa, menos a conta a pagar que nasceu de uma nota fiscal.
        assert connection.execute("SELECT id, origin, run_id FROM mira_actions ORDER BY id").fetchall() == [
            ("a-chat", "chat", None),
            ("a-doc", "document", None),
        ]
        assert connection.execute(
            "SELECT origin, advisor_model, advisor_calls, advisor_input_tokens, advisor_output_tokens, "
            "advisor_cache_read_tokens, advisor_cache_write_tokens, advisor_cost_micro_usd, iterations, cost_micro_usd "
            "FROM ai_usage"
        ).fetchall() == [("request", None, 0, 0, 0, 0, 0, 0, None, 640)]
        assert connection.execute(
            "SELECT learning_sleep, learning_network, learning_changed_at, learning_paused_until, "
            "ai_background_daily_cap_micro_usd, internal FROM workspaces"
        ).fetchall() == [(1, 1, None, None, None, 0)]
        assert connection.execute("SELECT verified_at FROM brain_facts").fetchall() == [(None,)]
        assert connection.execute("SELECT topic, value FROM mira_signals").fetchall() == [(None, "horário")]
        assert connection.execute("SELECT source_action_id FROM owner_reminders").fetchall() == [("a-chat",)]
        assert connection.execute("PRAGMA foreign_key_check").fetchall() == []


def _batch(connection: sqlite3.Connection, batch_id: str = "b1", **values) -> None:
    row = {"id": batch_id, "kind": "sleep", "created_at": NOW, "updated_at": NOW, **values}
    keys = ", ".join(row)
    connection.execute(f"INSERT INTO ai_batches ({keys}) VALUES ({', '.join('?' for _ in row)})", tuple(row.values()))


def _item(connection: sqlite3.Connection, item_id: str, **values) -> None:
    row = {
        "id": item_id,
        "workspace_id": 1,
        "kind": "sleep",
        "task": "sleep",
        "model": "claude-haiku-5-5",
        "dedupe_key": f"sleep:1:{item_id}",
        "created_at": NOW,
        "updated_at": NOW,
        **values,
    }
    keys = ", ".join(row)
    connection.execute(
        f"INSERT INTO ai_batch_items ({keys}) VALUES ({', '.join('?' for _ in row)})", tuple(row.values())
    )


def _run(connection: sqlite3.Connection, run_id: str, run_date: str = "2026-11-10", **values) -> None:
    row = {
        "id": run_id,
        "workspace_id": 1,
        "kind": "sleep",
        "run_date": run_date,
        "as_of": NOW,
        "created_at": NOW,
        "updated_at": NOW,
        **values,
    }
    keys = ", ".join(row)
    connection.execute(f"INSERT INTO learning_runs ({keys}) VALUES ({', '.join('?' for _ in row)})", tuple(row.values()))


def _aggregate(connection: sqlite3.Connection, **values) -> None:
    row = {
        "period": "2026-W46",
        "window_weeks": 4,
        "segment": "beleza",
        "metric": "place_coverage",
        "dimension": "hours.sat",
        "n_workspaces": 5,
        "computed_at": NOW,
        **values,
    }
    keys = ", ".join(f'"{k}"' for k in row)
    connection.execute(
        f"INSERT INTO rede_mira_aggregates ({keys}) VALUES ({', '.join('?' for _ in row)})", tuple(row.values())
    )


def test_batch_and_spend_tables_enforce_their_rules(upgraded) -> None:
    with connect(upgraded) as connection:
        _batch(connection)
        with pytest.raises(sqlite3.IntegrityError, match="ck_ai_batches_kind"):
            _batch(connection, "b2", kind="eval")
        with pytest.raises(sqlite3.IntegrityError, match="ck_ai_batches_status"):
            _batch(connection, "b3", status="done")
        with pytest.raises(sqlite3.IntegrityError, match="ck_ai_batches_api_key_slot"):
            _batch(connection, "b4", api_key_slot="eval")
        _batch(connection, "b5", anthropic_batch_id="msgbatch_1")
        with pytest.raises(sqlite3.IntegrityError, match="UNIQUE"):
            _batch(connection, "b6", anthropic_batch_id="msgbatch_1")

        _item(connection, "i1", batch_id="b1")
        assert connection.execute("SELECT status, attempt, reserved_micro_usd FROM ai_batch_items").fetchall() == [
            ("pending", 0, 0)
        ]
        with pytest.raises(sqlite3.IntegrityError, match="UNIQUE"):
            _item(connection, "i2", dedupe_key="sleep:1:i1")  # rodar o mesmo trabalho de novo não cria outro
        with pytest.raises(sqlite3.IntegrityError, match="ck_ai_batch_items_workspace"):
            _item(connection, "i3", workspace_id=None)  # o Sono é sempre de uma empresa
        _item(connection, "i4", workspace_id=None, kind="rede_review", task="rede_review")  # a Rede, não
        with pytest.raises(sqlite3.IntegrityError, match="ck_ai_batch_items_status"):
            _item(connection, "i5", status="done")
        with pytest.raises(sqlite3.IntegrityError, match="ck_ai_batch_items_cost_micro_usd"):
            _item(connection, "i6", cost_micro_usd=-1)

        counter = "INSERT INTO ai_spend_counters (period, scope, micro_usd, updated_at) VALUES (?, ?, ?, ?)"
        connection.execute(counter, ("2026-11", "all", 24815, NOW))
        with pytest.raises(sqlite3.IntegrityError, match="UNIQUE"):
            connection.execute(counter, ("2026-11", "all", 1, NOW))
        with pytest.raises(sqlite3.IntegrityError, match="ck_ai_spend_counters_scope"):
            connection.execute(counter, ("2026-11", "request", 1, NOW))
        with pytest.raises(sqlite3.IntegrityError, match="ck_ai_spend_counters_period"):
            connection.execute(counter, ("nov/26", "eval", 1, NOW))
        with pytest.raises(sqlite3.IntegrityError, match="ck_ai_spend_counters_micro_usd"):
            connection.execute(counter, ("2026-12", "eval", -1, NOW))

        usage = (
            "INSERT INTO ai_usage (workspace_id, task, tier, model_requested, outcome, cost_micro_usd, origin, "
            "advisor_cost_micro_usd, created_at) VALUES (1, 'customer_reply', 'reply', 'claude-haiku-5-5', 'ok', ?, ?, ?, ?)"
        )
        connection.execute(usage, (24815, "eval", 24316, NOW))
        with pytest.raises(sqlite3.IntegrityError, match="ck_ai_usage_origin"):
            connection.execute(usage, (100, "cron", 0, NOW))
        with pytest.raises(sqlite3.IntegrityError, match="ck_ai_usage_advisor_cost_micro_usd"):
            connection.execute(usage, (499, "request", 24316, NOW))  # o total sempre inclui a parte do conselheiro
        connection.commit()


def test_learning_and_rede_tables_enforce_their_rules(upgraded) -> None:
    with connect(upgraded) as connection:
        _run(connection, "run-1", status="prepared")
        with pytest.raises(sqlite3.IntegrityError, match="UNIQUE"):
            _run(connection, "run-2")  # uma rodada por empresa, tipo e dia
        _run(connection, "run-3", kind="weekly_summary", status="applied")
        with pytest.raises(sqlite3.IntegrityError, match="ck_learning_runs_kind"):
            _run(connection, "run-4", "2026-11-11", kind="network")
        with pytest.raises(sqlite3.IntegrityError, match="ck_learning_runs_status"):
            _run(connection, "run-5", "2026-11-12", status="ingested")
        with pytest.raises(sqlite3.IntegrityError, match="ck_mira_actions_origin"):
            connection.execute("UPDATE mira_actions SET origin = 'cron' WHERE id = 'a-chat'")  # whatsapp vale (0027)
        connection.execute("UPDATE mira_actions SET origin = 'sleep', run_id = 'run-1' WHERE id = 'a-doc'")
        with pytest.raises(sqlite3.IntegrityError, match="FOREIGN KEY"):
            connection.execute("UPDATE mira_actions SET run_id = 'nao-existe' WHERE id = 'a-chat'")

        _aggregate(connection)
        with pytest.raises(sqlite3.IntegrityError, match="ck_rede_mira_aggregates_n_workspaces"):
            _aggregate(connection, metric="owner_asks", n_workspaces=4)  # menos de 5 empresas nunca
        with pytest.raises(sqlite3.IntegrityError, match="ck_rede_mira_aggregates_denominator"):
            _aggregate(connection, metric="feedback", denominator=4)
        with pytest.raises(sqlite3.IntegrityError, match="UNIQUE"):
            _aggregate(connection)
        with pytest.raises(sqlite3.IntegrityError, match="ck_rede_mira_aggregates_window_weeks"):
            _aggregate(connection, metric="cohort", window_weeks=2)
        with pytest.raises(sqlite3.IntegrityError, match="ck_rede_mira_aggregates_period"):
            _aggregate(connection, metric="cohort", period="2026-11")
        assert connection.execute('SELECT dimension, "release" FROM rede_mira_aggregates').fetchall() == [("hours.sat", "")]

        proposal = (
            "INSERT INTO playbook_proposals (id, period, segment, kind, dedupe_key, payload, evidence, status, "
            "created_at, updated_at) VALUES (?, '2026-W46', 'beleza', ?, 'h', '{}', '[]', ?, ?, ?)"
        )
        connection.execute(proposal, ("p1", "new_place", "new", NOW, NOW))
        with pytest.raises(sqlite3.IntegrityError, match="ck_playbook_proposals_kind"):
            connection.execute(proposal, ("p2", "rewrite_prompt", "new", NOW, NOW))
        with pytest.raises(sqlite3.IntegrityError, match="ck_playbook_proposals_status"):
            connection.execute(proposal, ("p3", "routine_idea", "live", NOW, NOW))
        connection.commit()


def test_deleting_a_run_an_item_a_batch_or_a_thread_only_unlinks(upgraded) -> None:
    with connect(upgraded) as connection:
        _batch(connection)
        _item(connection, "i1", batch_id="b1")
        _run(connection, "run-1", status="submitted", batch_item_id="i1", thread_id="t1")
        connection.execute("UPDATE mira_actions SET origin = 'sleep', run_id = 'run-1' WHERE id = 'a-doc'")
        connection.commit()

        connection.execute("DELETE FROM ai_batches WHERE id = 'b1'")
        assert connection.execute("SELECT batch_id FROM ai_batch_items").fetchall() == [(None,)]
        connection.execute("DELETE FROM ai_batch_items WHERE id = 'i1'")
        assert connection.execute("SELECT batch_item_id, thread_id FROM learning_runs").fetchall() == [(None, "t1")]
        connection.execute("DELETE FROM agent_messages")
        connection.execute("UPDATE mira_actions SET thread_id = NULL")
        connection.execute("DELETE FROM agent_threads WHERE id = 't1'")
        assert connection.execute("SELECT thread_id FROM learning_runs").fetchall() == [(None,)]
        connection.execute("DELETE FROM learning_runs WHERE id = 'run-1'")
        assert connection.execute("SELECT origin, run_id FROM mira_actions WHERE id = 'a-doc'").fetchall() == [
            ("sleep", None)
        ]
        assert connection.execute("PRAGMA foreign_key_check").fetchall() == []
        connection.commit()


def test_downgrade_returns_to_0024_with_the_old_data_and_reupgrade_restores(upgraded) -> None:
    with connect(upgraded) as connection:
        _batch(connection)
        _item(connection, "i1", batch_id="b1", status="submitted", reserved_micro_usd=2500)
        _run(connection, "run-1", status="submitted", batch_item_id="i1", input_refs='{"M1": "m1"}', counts='{"duplicates": 1}')
        connection.execute("UPDATE mira_actions SET origin = 'sleep', run_id = 'run-1' WHERE id = 'a-chat'")
        connection.execute("UPDATE brain_facts SET verified_at = ?", (NOW,))
        connection.execute("UPDATE mira_signals SET topic = 'hours.sat'")
        connection.execute("UPDATE workspaces SET learning_sleep = 0, internal = 1, ai_background_daily_cap_micro_usd = 0")
        connection.execute("UPDATE ai_usage SET origin = 'background', advisor_calls = 1, iterations = '{\"items\": []}'")
        connection.execute("INSERT INTO ai_spend_counters (period, scope, micro_usd, updated_at) VALUES ('2026-11', 'all', 9, ?)", (NOW,))
        _aggregate(connection)
        connection.commit()

    run_alembic(upgraded, "downgrade", REVISION_0024)

    with connect(upgraded) as connection:
        assert connection.execute("SELECT version_num FROM alembic_version").fetchone()[0] == REVISION_0024
        assert not NEW_TABLES & names(connection, "table")
        assert not NEW_INDEXES & names(connection, "index")
        assert KEPT_INDEXES <= names(connection, "index")
        sql = schema_sql(connection)
        for name in NEW_CONSTRAINTS:
            assert name not in sql, name
        for name in KEPT_CONSTRAINTS:
            assert name in sql, name
        assert not AI_USAGE_COLUMNS & table_columns(connection, "ai_usage")
        assert not WORKSPACE_COLUMNS & table_columns(connection, "workspaces")
        assert not {"origin", "run_id"} & table_columns(connection, "mira_actions")
        assert "verified_at" not in table_columns(connection, "brain_facts")
        assert "topic" not in table_columns(connection, "mira_signals")
        assert "AUTOINCREMENT" in table_sql(connection, "workspaces")
        assert "WHERE status IN ('proposed', 'confirmed')" in table_sql(connection, "uq_brain_facts_workspace_layer_text_current")
        # O que a 0024 sabe guardar continua lá.
        assert connection.execute("SELECT id, status FROM mira_actions ORDER BY id").fetchall() == [
            ("a-chat", "executed"),
            ("a-doc", "pending"),
        ]
        assert connection.execute("SELECT cost_micro_usd FROM ai_usage").fetchall() == [(640,)]
        assert connection.execute("SELECT text FROM brain_facts").fetchall() == [("Sábado: 9h às 13h",)]
        assert connection.execute("SELECT source_action_id FROM owner_reminders").fetchall() == [("a-chat",)]
        assert connection.execute("PRAGMA foreign_key_check").fetchall() == []

    run_alembic(upgraded, "upgrade", "head")

    with connect(upgraded) as connection:
        assert connection.execute("SELECT version_num FROM alembic_version").fetchone()[0] == CURRENT_HEAD
        assert NEW_TABLES <= names(connection, "table") and NEW_INDEXES <= names(connection, "index")
        # A origem volta pela regra do upgrade: a da noite se perdeu no downgrade (anotado no docstring da migração).
        assert connection.execute("SELECT id, origin FROM mira_actions ORDER BY id").fetchall() == [
            ("a-chat", "chat"),
            ("a-doc", "document"),
        ]
        assert connection.execute("SELECT learning_sleep, internal FROM workspaces").fetchall() == [(1, 0)]


def test_alembic_check_reports_no_drift_for_the_0025_schema(upgraded) -> None:
    result = run_alembic(upgraded, "check", check=False)
    combined = f"{result.stdout}\n{result.stderr}"
    assert "No new upgrade operations detected" in combined or "FAILED: New upgrade operations detected" in combined
    assert "('add_table'" not in combined and "('remove_table'" not in combined
    for name in NEW_TABLES | NEW_INDEXES | AI_USAGE_COLUMNS | WORKSPACE_COLUMNS | {"verified_at", "topic", "run_id"}:
        assert f"'{name}'" not in combined, name


def _constraint_names(sql: str) -> set[str]:
    return set(re.findall(r"CONSTRAINT (\w+)", sql))


def test_models_create_the_same_named_rules_as_the_migration(tmp_path, upgraded) -> None:
    from app.core.database import Base, build_engine

    tables = (*sorted(NEW_TABLES), "ai_usage", "mira_actions")
    engine = build_engine(f"sqlite:///{tmp_path / 'modelos.db'}")
    try:
        Base.metadata.create_all(bind=engine)
        with engine.connect() as connection:
            model_tables = {
                name: connection.exec_driver_sql("SELECT sql FROM sqlite_master WHERE name = ?", (name,)).scalar()
                for name in tables
            }
            model_indexes = {
                row[0]
                for row in connection.exec_driver_sql(
                    "SELECT name FROM sqlite_master WHERE type = 'index' AND sql IS NOT NULL"
                )
            }
    finally:
        engine.dispose()
    with connect(upgraded) as connection:
        for name in tables:
            assert _constraint_names(model_tables[name]) == _constraint_names(table_sql(connection, name)), name
        migrated_indexes = {row[0] for row in connection.execute("SELECT name FROM sqlite_master WHERE type = 'index'")}
    assert NEW_INDEXES <= model_indexes and NEW_INDEXES <= migrated_indexes
