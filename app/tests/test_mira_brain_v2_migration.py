"""Migração 0024_mira_brain_v2 no SQLite (modo batch): dados antigos preservados, regras novas valendo, downgrade e
upgrade de novo, e nenhuma diferença entre os modelos e o banco (alembic check)."""

import sqlite3

import pytest

from app.tests.test_delivery_preparation_schema_migration import CURRENT_HEAD, connect, run_alembic, table_columns

REVISION_0023 = "0023_ids_never_reused"
REVISION_0024 = "0024_mira_brain_v2"
NOW = "2026-11-08 12:00:00"
LATER = "2026-11-09 12:00:00"
NEW_TABLES = {
    "brain_snapshots",
    "brain_gaps",
    "mira_actions",
    "owner_reminders",
    "ai_usage",
    "usage_counters",
    "mira_signals",
    "documents",
    "access_logs",
}
NEW_INDEXES = {
    "uq_brain_facts_workspace_layer_text_current",
    "uq_brain_facts_workspace_key_current",
    "ix_brain_facts_superseded_by_id",
    "ix_agent_threads_snapshot_id",
    "ix_mira_actions_workspace_created",
    "ix_mira_actions_thread_id",
    "ix_mira_actions_message_id",
    "ix_owner_reminders_workspace_status_due",
    "ix_ai_usage_workspace_created",
    "ix_ai_usage_created_at",
    "ix_mira_signals_workspace_created",
    "ix_documents_workspace_issued",
    "ix_documents_workspace_created",
    "ix_access_logs_account_created",
    "ix_access_logs_created_at",
}
NEW_CONSTRAINTS = {
    "ck_brain_facts_status",
    "ck_brain_facts_visibility",
    "ck_brain_facts_private_layers",
    "ck_brain_facts_closed",
    "ck_brain_facts_confirmed_at",
    "ck_brain_facts_superseded_by",
    "fk_brain_facts_superseded_by_id_brain_facts",
    "ck_agent_messages_via",
    "fk_agent_threads_snapshot_id_brain_snapshots",
    "ck_brain_snapshots_audience",
    "uq_brain_snapshots_workspace_audience_hash",
    "ck_brain_gaps_status",
    "uq_brain_gaps_workspace_key",
    "ck_mira_actions_level",
    "ck_mira_actions_status",
    "uq_mira_actions_workspace_idempotency_key",
    "fk_mira_actions_thread_id_agent_threads",
    "fk_mira_actions_message_id_agent_messages",
    "ck_owner_reminders_kind",
    "ck_owner_reminders_repeat",
    "ck_owner_reminders_repeat_day",
    "ck_owner_reminders_status",
    "uq_owner_reminders_source_action_id",
    "fk_owner_reminders_source_action_id_mira_actions",
    "ck_ai_usage_cost_micro_usd",
    "ck_usage_counters_used",
    "ck_usage_counters_period",
    "uq_usage_counters_workspace_period_metric",
    "ck_documents_status",
    "uq_documents_workspace_access_key",
}
NEW_FACT_COLUMNS = {"key", "status", "evidence", "source_ref", "visibility", "valid_to", "superseded_by_id", "confirmed_at"}
OLD_FACTS = [
    ("identity", "Nome: Clínica", "signup"),
    ("channels", "WhatsApp Business conectado", "connector:whatsapp"),
    ("customers", "Maria paga dia 5", "owner"),
    ("finance", "Aceita Pix", "site"),
    ("routines", "Lembrete 1 dia antes", "agent"),
]


def names(connection: sqlite3.Connection, kind: str) -> set[str]:
    return {row[0] for row in connection.execute("SELECT name FROM sqlite_master WHERE type = ?", (kind,))}


def schema_sql(connection: sqlite3.Connection) -> str:
    return " ".join(row[0] for row in connection.execute("SELECT sql FROM sqlite_master WHERE sql IS NOT NULL"))


def table_sql(connection: sqlite3.Connection, name: str) -> str:
    return connection.execute("SELECT sql FROM sqlite_master WHERE name = ?", (name,)).fetchone()[0]


def seed_0023(connection: sqlite3.Connection) -> None:
    connection.execute(
        "INSERT INTO workspaces (id, name, type, created_at, updated_at) VALUES (1, 'Clínica', 'business', ?, ?)",
        (NOW, NOW),
    )
    connection.execute(
        "INSERT INTO accounts (id, workspace_id, name, email, password_hash, plan, created_at, updated_at) "
        "VALUES (1, 1, 'Luiz', 'luiz@example.com', 'hash', 'studio', ?, ?)",
        (NOW, NOW),
    )
    for layer, text, source in OLD_FACTS:
        connection.execute(
            "INSERT INTO brain_facts (workspace_id, layer, text, source, created_at) VALUES (1, ?, ?, ?, ?)",
            (layer, text, source, NOW),
        )
    connection.execute(
        "INSERT INTO agent_threads (id, workspace_id, title, created_at, updated_at) VALUES ('t1', 1, 'Oi', ?, ?)",
        (NOW, NOW),
    )
    connection.execute(
        "INSERT INTO agent_messages (id, thread_id, role, text, created_at) VALUES ('m1', 't1', 'user', 'oi', ?)",
        (NOW,),
    )
    connection.commit()


@pytest.fixture()
def upgraded(tmp_path):
    database_path = tmp_path / "brain-v2.db"
    run_alembic(database_path, "upgrade", REVISION_0023)
    with connect(database_path) as connection:
        seed_0023(connection)
    run_alembic(database_path, "upgrade", "head")
    return database_path


def fact(connection: sqlite3.Connection, text: str, **columns) -> int:
    values = {"workspace_id": 1, "layer": "identity", "text": text, "source": "owner", "created_at": NOW, **columns}
    if values.get("status", "confirmed") == "confirmed":
        values.setdefault("confirmed_at", NOW)
    keys = ", ".join(f'"{k}"' for k in values)
    marks = ", ".join("?" for _ in values)
    return connection.execute(f"INSERT INTO brain_facts ({keys}) VALUES ({marks})", tuple(values.values())).lastrowid


def test_upgrade_keeps_old_facts_as_confirmed_with_the_layer_visibility(upgraded) -> None:
    with connect(upgraded) as connection:
        assert connection.execute("SELECT version_num FROM alembic_version").fetchone()[0] == CURRENT_HEAD
        assert NEW_FACT_COLUMNS <= table_columns(connection, "brain_facts")
        rows = connection.execute(
            "SELECT layer, status, visibility, confirmed_at = created_at, valid_to, superseded_by_id, key "
            "FROM brain_facts ORDER BY id"
        ).fetchall()
        assert rows == [
            ("identity", "confirmed", "public", 1, None, None, None),
            ("channels", "confirmed", "public", 1, None, None, None),
            ("customers", "confirmed", "internal", 1, None, None, None),
            ("finance", "confirmed", "public", 1, None, None, None),
            ("routines", "confirmed", "internal", 1, None, None, None),
        ]
        assert connection.execute("SELECT via FROM agent_messages").fetchall() == [("text",)]
        assert connection.execute("SELECT segment, snapshot_id FROM workspaces, agent_threads").fetchall() == [(None, None)]
        assert "AUTOINCREMENT" in table_sql(connection, "workspaces")
        assert NEW_TABLES <= names(connection, "table")
        assert NEW_INDEXES <= names(connection, "index")
        sql = schema_sql(connection)
        for name in NEW_CONSTRAINTS | {"ck_brain_facts_layer", "ck_workspaces_type", "ck_agent_messages_role"}:
            assert name in sql, name
        assert "uq_brain_facts_workspace_layer_text UNIQUE" not in sql  # o UNIQUE antigo virou o índice parcial
        assert "WHERE status IN ('proposed', 'confirmed')" in table_sql(connection, "uq_brain_facts_workspace_layer_text_current")
        assert connection.execute("PRAGMA foreign_key_check").fetchall() == []


def test_unique_text_and_key_only_count_facts_in_force(upgraded) -> None:
    with connect(upgraded) as connection:
        current = fact(connection, "Sábado: 9h às 13h", key="hours.sat")
        with pytest.raises(sqlite3.IntegrityError, match="UNIQUE"):
            fact(connection, "Sábado: 9h às 13h")
        fact(connection, "Sábado: 9h às 13h", status="superseded", valid_to=LATER, superseded_by_id=current)
        with pytest.raises(sqlite3.IntegrityError, match="UNIQUE"):
            fact(connection, "Sábado: 9h às 12h", key="hours.sat")
        fact(connection, "Sábado: 9h às 12h", key="hours.sat", status="proposed", source="site")
        fact(connection, "Sábado: 10h às 12h", key="hours.sat", status="rejected", valid_to=LATER)
        connection.commit()


@pytest.mark.parametrize(
    ("columns", "constraint"),
    [
        ({"layer": "customers", "visibility": "public"}, "ck_brain_facts_private_layers"),
        ({"status": "superseded"}, "ck_brain_facts_closed"),
        ({"status": "confirmed", "confirmed_at": None}, "ck_brain_facts_confirmed_at"),
        ({"superseded_by_id": 1}, "ck_brain_facts_superseded_by"),
        ({"status": "forgotten"}, "ck_brain_facts_status"),
        ({"visibility": "everyone"}, "ck_brain_facts_visibility"),
    ],
)
def test_fact_lifecycle_checks(upgraded, columns, constraint) -> None:
    with connect(upgraded) as connection:
        with pytest.raises(sqlite3.IntegrityError, match=constraint):
            fact(connection, "Informação", **columns)


def test_deleting_a_fact_takes_its_history_and_snapshots_unfreeze(upgraded) -> None:
    with connect(upgraded) as connection:
        newest = fact(connection, "Versão 3")
        middle = fact(connection, "Versão 2", status="superseded", valid_to=LATER, superseded_by_id=newest)
        fact(connection, "Versão 1", status="superseded", valid_to=LATER, superseded_by_id=middle)
        connection.execute(
            "INSERT INTO brain_snapshots (workspace_id, audience, hash, text, created_at) VALUES (1, 'owner', 'h', 'f', ?)",
            (NOW,),
        )
        connection.execute("UPDATE agent_threads SET snapshot_id = 1")
        connection.execute("DELETE FROM brain_facts WHERE id = ?", (newest,))
        connection.execute("DELETE FROM brain_snapshots")
        assert connection.execute("SELECT text FROM brain_facts WHERE text LIKE 'Versão%'").fetchall() == []
        assert connection.execute("SELECT snapshot_id FROM agent_threads").fetchall() == [(None,)]
        with pytest.raises(sqlite3.IntegrityError, match="ck_brain_snapshots_audience"):
            connection.execute(
                "INSERT INTO brain_snapshots (workspace_id, audience, hash, text, created_at) VALUES (1, 'all', 'h', 'f', ?)",
                (NOW,),
            )
        with pytest.raises(sqlite3.IntegrityError, match="ck_agent_messages_via"):
            connection.execute("UPDATE agent_messages SET via = 'telepathy'")


def test_new_tables_enforce_their_rules(upgraded) -> None:
    with connect(upgraded) as connection:
        action = (
            "INSERT INTO mira_actions (id, workspace_id, thread_id, message_id, type, payload, level, status, "
            "idempotency_key, created_at, updated_at) VALUES (?, 1, 't1', 'm1', 'create_reminder', '{}', ?, ?, ?, ?, ?)"
        )
        connection.execute(action, ("a1", "N3", "executed", "k1", NOW, NOW))
        with pytest.raises(sqlite3.IntegrityError, match="UNIQUE"):
            connection.execute(action, ("a2", "N3", "pending", "k1", NOW, NOW))
        with pytest.raises(sqlite3.IntegrityError, match="ck_mira_actions_level"):
            connection.execute(action, ("a3", "N4", "pending", "k3", NOW, NOW))
        with pytest.raises(sqlite3.IntegrityError, match="ck_mira_actions_status"):
            connection.execute(action, ("a4", "N2", "approved", "k4", NOW, NOW))

        reminder = (
            "INSERT INTO owner_reminders (id, workspace_id, kind, title, due_at, repeat, repeat_day, status, "
            "source_action_id, created_at, updated_at) VALUES (?, 1, ?, 'Pagar', ?, ?, ?, 'open', ?, ?, ?)"
        )
        connection.execute(reminder, ("r1", "payable", NOW, "monthly", 31, "a1", NOW, NOW))
        with pytest.raises(sqlite3.IntegrityError, match="UNIQUE"):
            connection.execute(reminder, ("r2", "reminder", NOW, "none", None, "a1", NOW, NOW))
        with pytest.raises(sqlite3.IntegrityError, match="ck_owner_reminders_repeat_day"):
            connection.execute(reminder, ("r3", "reminder", NOW, "monthly", 32, None, NOW, NOW))
        with pytest.raises(sqlite3.IntegrityError, match="ck_owner_reminders_kind"):
            connection.execute(reminder, ("r4", "bill", NOW, "none", None, None, NOW, NOW))
        connection.execute("DELETE FROM mira_actions WHERE id = 'a1'")
        assert connection.execute("SELECT source_action_id FROM owner_reminders").fetchall() == [(None,)]

        counter = "INSERT INTO usage_counters (workspace_id, period, metric, used, updated_at) VALUES (1, ?, ?, ?, ?)"
        connection.execute(counter, ("2026-11", "owner_requests", 3, NOW))
        with pytest.raises(sqlite3.IntegrityError, match="UNIQUE"):
            connection.execute(counter, ("2026-11", "owner_requests", 1, NOW))
        with pytest.raises(sqlite3.IntegrityError, match="ck_usage_counters_period"):
            connection.execute(counter, ("nov/26", "owner_requests", 1, NOW))
        with pytest.raises(sqlite3.IntegrityError, match="ck_usage_counters_used"):
            connection.execute(counter, ("2026-12", "owner_requests", -1, NOW))

        document = (
            "INSERT INTO documents (id, workspace_id, kind, access_key, status, source, created_at, updated_at) "
            "VALUES (?, 1, 'nfe', ?, ?, 'upload', ?, ?)"
        )
        connection.execute(document, ("d1", "3" * 44, "review", NOW, NOW))
        connection.execute(document, ("d2", None, "pending", NOW, NOW))
        connection.execute(document, ("d3", None, "pending", NOW, NOW))  # sem chave, quantas quiser
        with pytest.raises(sqlite3.IntegrityError, match="UNIQUE"):
            connection.execute(document, ("d4", "3" * 44, "review", NOW, NOW))
        with pytest.raises(sqlite3.IntegrityError, match="ck_documents_status"):
            connection.execute(document, ("d5", None, "archived", NOW, NOW))

        # Registro de acesso sem chave estrangeira: aceita a conta que já foi apagada.
        connection.execute("INSERT INTO access_logs (account_id, event, ip, created_at) VALUES (999, 'login', '::1', ?)", (NOW,))
        connection.commit()


def test_downgrade_drops_v2_only_data_and_reupgrade_restores_the_schema(upgraded) -> None:
    with connect(upgraded) as connection:
        newest = fact(connection, "Sábado: 9h às 13h", key="hours.sat")
        fact(connection, "Sábado: 9h às 12h", status="superseded", valid_to=LATER, superseded_by_id=newest)
        fact(connection, "Atende delivery", status="proposed", source="inference")
        connection.execute("UPDATE workspaces SET segment = 'beleza'")
        connection.execute("UPDATE agent_messages SET via = 'voice'")
        connection.execute(
            "INSERT INTO brain_snapshots (workspace_id, audience, hash, text, created_at) VALUES (1, 'owner', 'h', 'f', ?)",
            (NOW,),
        )
        connection.execute("UPDATE agent_threads SET snapshot_id = 1")
        connection.execute("INSERT INTO access_logs (account_id, event, created_at) VALUES (1, 'login', ?)", (NOW,))
        connection.commit()

    # Desce até a 0023 passando pela 0025 (docs/MIRA_IA_EVOLUCAO.md), que também desce com os dados no lugar.
    run_alembic(upgraded, "downgrade", REVISION_0023)

    with connect(upgraded) as connection:
        assert connection.execute("SELECT version_num FROM alembic_version").fetchone()[0] == REVISION_0023
        assert not NEW_TABLES & names(connection, "table")
        assert not NEW_INDEXES & names(connection, "index")
        assert not NEW_FACT_COLUMNS & table_columns(connection, "brain_facts")
        assert "via" not in table_columns(connection, "agent_messages")
        assert "snapshot_id" not in table_columns(connection, "agent_threads")
        assert "segment" not in table_columns(connection, "workspaces")
        assert "AUTOINCREMENT" in table_sql(connection, "workspaces")
        assert "uq_brain_facts_workspace_layer_text UNIQUE" in table_sql(connection, "brain_facts")
        texts = [row[0] for row in connection.execute("SELECT text FROM brain_facts ORDER BY id")]
        assert texts == [text for _layer, text, _source in OLD_FACTS] + ["Sábado: 9h às 13h"]
        assert connection.execute("SELECT COUNT(*) FROM agent_messages").fetchone()[0] == 1
        assert connection.execute("PRAGMA foreign_key_check").fetchall() == []
        with pytest.raises(sqlite3.IntegrityError, match="UNIQUE"):
            connection.execute(
                "INSERT INTO brain_facts (workspace_id, layer, text, source, created_at) VALUES (1, 'identity', 'Nome: Clínica', 'owner', ?)",
                (NOW,),
            )

    run_alembic(upgraded, "upgrade", "head")

    with connect(upgraded) as connection:
        assert connection.execute("SELECT version_num FROM alembic_version").fetchone()[0] == CURRENT_HEAD
        assert NEW_TABLES <= names(connection, "table") and NEW_INDEXES <= names(connection, "index")
        statuses = connection.execute("SELECT DISTINCT status FROM brain_facts").fetchall()
        assert statuses == [("confirmed",)]


def test_alembic_check_reports_no_drift_for_the_new_schema(upgraded) -> None:
    result = run_alembic(upgraded, "check", check=False)
    combined = f"{result.stdout}\n{result.stderr}"
    assert "No new upgrade operations detected" in combined or "FAILED: New upgrade operations detected" in combined
    assert "('add_table'" not in combined and "('remove_table'" not in combined
    for name in NEW_TABLES | NEW_INDEXES | NEW_FACT_COLUMNS | {"segment", "snapshot_id", "via"}:
        assert f"'{name}'" not in combined, name


def test_models_create_the_same_partial_indexes(tmp_path, upgraded) -> None:
    from app.core.database import Base, build_engine

    engine = build_engine(f"sqlite:///{tmp_path / 'modelos.db'}")
    try:
        Base.metadata.create_all(bind=engine)
        with engine.connect() as connection:
            model_sql = {
                row[0]: row[1]
                for row in connection.exec_driver_sql(
                    "SELECT name, sql FROM sqlite_master WHERE type = 'index' AND tbl_name = 'brain_facts'"
                )
            }
    finally:
        engine.dispose()
    with connect(upgraded) as connection:
        migrated = {
            row[0]: row[1]
            for row in connection.execute(
                "SELECT name, sql FROM sqlite_master WHERE type = 'index' AND tbl_name = 'brain_facts'"
            )
        }
    for name in ("uq_brain_facts_workspace_layer_text_current", "uq_brain_facts_workspace_key_current"):
        assert model_sql[name] == migrated[name]
