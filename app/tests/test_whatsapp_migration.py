"""Migrações 0027_whatsapp_test_number e 0028_whatsapp_retry_and_marks no SQLite.

0027: as cinco tabelas novas com as regras nomeadas e AUTOINCREMENT, a origem `whatsapp` nos cartões, os dados da 0026
intactos; downgrade limpo de volta à 0026 (sem as tabelas e sem os cartões de origem whatsapp, com a regra antiga),
upgrade de novo; nenhuma diferença entre os modelos e o banco.

0028: as tentativas dos eventos (`attempts`, `claimed_at`) e as marcas das mensagens (`owner_notified_at`,
`phone_number_id`), preenchidas para o que já estava guardado; downgrade de volta à 0027 e upgrade de novo."""

import re
import sqlite3

import pytest

from app.tests.test_delivery_preparation_schema_migration import CURRENT_HEAD, connect, run_alembic, table_columns

REVISION_0026 = "0026_workspace_spend"
REVISION_0027 = "0027_whatsapp_test_number"
REVISION_0028 = "0028_whatsapp_retry_and_marks"
NOW = "2026-11-13 12:00:00"
NEW_TABLES = {
    "whatsapp_accounts",
    "whatsapp_events",
    "customer_conversations",
    "customer_messages",
    "message_usage_daily",
}
NEW_INDEXES = {
    "ix_whatsapp_events_state_received",
    "ix_whatsapp_events_workspace_id",
    "ix_customer_conversations_workspace_updated",
    "ix_customer_messages_conversation_created",
    "ix_customer_messages_workspace_direction_created",
}
CONSTRAINTS = {
    "whatsapp_accounts": {
        "uq_whatsapp_accounts_phone_number_id",
        "uq_whatsapp_accounts_workspace_id",
        "ck_whatsapp_accounts_mode",
        "ck_whatsapp_accounts_credential_source",
        "ck_whatsapp_accounts_status",
        "ck_whatsapp_accounts_phone_number_id_not_blank",
        "fk_whatsapp_accounts_workspace_id_workspaces",
    },
    "whatsapp_events": {
        "uq_whatsapp_events_dedupe_key",
        "ck_whatsapp_events_kind",
        "ck_whatsapp_events_state",
        "fk_whatsapp_events_whatsapp_account_id_whatsapp_accounts",
        "fk_whatsapp_events_workspace_id_workspaces",
    },
    "customer_conversations": {
        "uq_customer_conversations_workspace_channel_phone",
        "ck_customer_conversations_channel",
        "fk_customer_conversations_workspace_id_workspaces",
        "fk_customer_conversations_whatsapp_account_id_whatsapp_accounts",
        "fk_customer_conversations_owner_thread_id_agent_threads",
    },
    "customer_messages": {
        "uq_customer_messages_provider_message_id",
        "uq_customer_messages_action_id",
        "ck_customer_messages_direction",
        "ck_customer_messages_sender",
        "ck_customer_messages_kind",
        "ck_customer_messages_route",
        "ck_customer_messages_status",
        "ck_customer_messages_direction_sender",
        "fk_customer_messages_workspace_id_workspaces",
        "fk_customer_messages_conversation_id_customer_conversations",
        "fk_customer_messages_action_id_mira_actions",
    },
    "message_usage_daily": {
        "uq_message_usage_daily_workspace_day_channel",
        "ck_message_usage_daily_channel",
        "fk_message_usage_daily_workspace_id_workspaces",
    },
}
COUNTERS = (
    "received_count", "sent_count", "simulated_count", "template_count", "delivered_count", "read_count",
    "failed_count", "billable_count", "free_count",
)


def names(connection: sqlite3.Connection, kind: str) -> set[str]:
    return {row[0] for row in connection.execute("SELECT name FROM sqlite_master WHERE type = ?", (kind,))}


def table_sql(connection: sqlite3.Connection, name: str) -> str:
    return connection.execute("SELECT sql FROM sqlite_master WHERE name = ?", (name,)).fetchone()[0]


def seed_0026(connection: sqlite3.Connection) -> None:
    for wid in (1, 2):
        connection.execute(
            "INSERT INTO workspaces (id, name, type, created_at, updated_at) VALUES (?, ?, 'business', ?, ?)",
            (wid, f"Empresa {wid}", NOW, NOW),
        )
        connection.execute(
            "INSERT INTO accounts (id, workspace_id, name, email, password_hash, plan, created_at, updated_at) "
            "VALUES (?, ?, 'Dono', ?, 'hash', 'pro', ?, ?)",
            (wid, wid, f"dono{wid}@example.com", NOW, NOW),
        )
    connection.execute(
        "INSERT INTO agent_threads (id, workspace_id, title, created_at, updated_at) VALUES ('t-1', 1, 'Conversa', ?, ?)",
        (NOW, NOW),
    )
    connection.execute(
        "INSERT INTO mira_actions (id, workspace_id, thread_id, type, payload, level, status, idempotency_key, origin, "
        "created_at, updated_at) VALUES ('a-chat', 1, 't-1', 'add_fact', '{}', 'N2', 'executed', 'k-1', 'chat', ?, ?)",
        (NOW, NOW),
    )
    connection.execute(
        "INSERT INTO workspace_spend_counters (workspace_id, period, counted_micro_usd, created_at, updated_at) "
        "VALUES (1, '2026-11', 42, ?, ?)",
        (NOW, NOW),
    )
    connection.commit()


@pytest.fixture()
def upgraded(tmp_path):
    database_path = tmp_path / "whatsapp.db"
    run_alembic(database_path, "upgrade", REVISION_0026)
    with connect(database_path) as connection:
        seed_0026(connection)
    run_alembic(database_path, "upgrade", "head")
    return database_path


def _account(connection, wid: int, number: str, *, mode: str = "test") -> int:
    cursor = connection.execute(
        "INSERT INTO whatsapp_accounts (workspace_id, phone_number_id, mode, created_at, updated_at) "
        "VALUES (?, ?, ?, ?, ?)",
        (wid, number, mode, NOW, NOW),
    )
    return cursor.lastrowid


def _conversation(connection, wid: int, account_id: int, phone: str = "5511987654321") -> int:
    cursor = connection.execute(
        "INSERT INTO customer_conversations (workspace_id, whatsapp_account_id, customer_phone, owner_thread_id, "
        "created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?)",
        (wid, account_id, phone, "t-1" if wid == 1 else None, NOW, NOW),
    )
    return cursor.lastrowid


def _message(connection, wid: int, conversation_id: int, *, direction="in", sender="customer", status="received",
             provider_id=None, action_id=None, kind="text", route="messages") -> None:
    connection.execute(
        "INSERT INTO customer_messages (workspace_id, conversation_id, direction, sender, kind, route, text, "
        "provider_message_id, status, action_id, created_at) VALUES (?, ?, ?, ?, ?, ?, 'oi', ?, ?, ?, ?)",
        (wid, conversation_id, direction, sender, kind, route, provider_id, status, action_id, NOW),
    )


def _event(connection, key: str, *, kind="message", state="pending") -> None:
    connection.execute(
        "INSERT INTO whatsapp_events (dedupe_key, field, kind, state, payload, received_at) "
        "VALUES (?, 'messages', ?, ?, '{}', ?)",
        (key, kind, state, NOW),
    )


def test_0028_is_the_head() -> None:
    assert CURRENT_HEAD == REVISION_0028


def test_upgrade_keeps_0026_data_and_creates_the_tables(upgraded) -> None:
    with connect(upgraded) as connection:
        assert connection.execute("SELECT version_num FROM alembic_version").fetchone()[0] == CURRENT_HEAD
        assert NEW_TABLES <= names(connection, "table")
        assert NEW_INDEXES <= names(connection, "index")
        for table, constraints in CONSTRAINTS.items():
            sql = table_sql(connection, table)
            assert "AUTOINCREMENT" in sql, table
            for name in constraints:
                assert name in sql, name
        assert set(COUNTERS) <= table_columns(connection, "message_usage_daily")
        assert "whatsapp" in table_sql(connection, "mira_actions")
        # O que já existia continua lá (mira_actions foi recriada no modo batch).
        assert connection.execute("SELECT id, origin, status FROM mira_actions").fetchall() == [
            ("a-chat", "chat", "executed")
        ]
        assert connection.execute("SELECT counted_micro_usd FROM workspace_spend_counters").fetchall() == [(42,)]
        assert {"ix_mira_actions_workspace_origin_status", "ix_mira_actions_run_id"} <= names(connection, "index")
        assert connection.execute("PRAGMA foreign_key_check").fetchall() == []


def test_the_new_rules_are_enforced(upgraded) -> None:
    with connect(upgraded) as connection:
        account = _account(connection, 1, "1000000000000001")
        defaults = connection.execute(
            "SELECT mode, credential_source, status FROM whatsapp_accounts WHERE id = ?", (account,)
        ).fetchone()
        assert defaults == ("test", "env", "active")
        with pytest.raises(sqlite3.IntegrityError, match="ck_whatsapp_accounts_mode"):
            _account(connection, 2, "2000000000000002", mode="prod")
        with pytest.raises(sqlite3.IntegrityError, match="UNIQUE"):
            _account(connection, 2, "1000000000000001")  # um número numa empresa só
        with pytest.raises(sqlite3.IntegrityError, match="UNIQUE"):
            _account(connection, 1, "3000000000000003")  # uma empresa, um número
        with pytest.raises(sqlite3.IntegrityError, match="ck_whatsapp_accounts_phone_number_id_not_blank"):
            _account(connection, 2, "   ")
        with pytest.raises(sqlite3.IntegrityError, match="FOREIGN KEY"):
            _account(connection, 99, "4000000000000004")

        conversation = _conversation(connection, 1, account)
        with pytest.raises(sqlite3.IntegrityError, match="UNIQUE"):
            _conversation(connection, 1, account)
        with pytest.raises(sqlite3.IntegrityError, match="ck_customer_conversations_channel"):
            connection.execute("UPDATE customer_conversations SET channel = 'sms' WHERE id = ?", (conversation,))

        _message(connection, 1, conversation, provider_id="wamid.1")
        with pytest.raises(sqlite3.IntegrityError, match="UNIQUE"):
            _message(connection, 1, conversation, provider_id="wamid.1")
        with pytest.raises(sqlite3.IntegrityError, match="ck_customer_messages_direction_sender"):
            _message(connection, 1, conversation, direction="in", sender="luvela")
        with pytest.raises(sqlite3.IntegrityError, match="ck_customer_messages_direction_sender"):
            _message(connection, 1, conversation, direction="out", sender="customer", status="accepted")
        with pytest.raises(sqlite3.IntegrityError, match="ck_customer_messages_status"):
            _message(connection, 1, conversation, status="queued")
        with pytest.raises(sqlite3.IntegrityError, match="ck_customer_messages_route"):
            _message(connection, 1, conversation, route="sms")
        _message(connection, 1, conversation, direction="out", sender="luvela", status="simulated", action_id="a-chat")
        with pytest.raises(sqlite3.IntegrityError, match="UNIQUE"):
            _message(connection, 1, conversation, direction="out", sender="owner", status="sent", action_id="a-chat")

        _event(connection, "message:wamid.1")
        with pytest.raises(sqlite3.IntegrityError, match="UNIQUE"):
            _event(connection, "message:wamid.1")
        with pytest.raises(sqlite3.IntegrityError, match="ck_whatsapp_events_kind"):
            _event(connection, "x:1", kind="reaction")
        with pytest.raises(sqlite3.IntegrityError, match="ck_whatsapp_events_state"):
            _event(connection, "x:2", state="queued")

        usage = "INSERT INTO message_usage_daily (workspace_id, day, channel, updated_at) VALUES (?, ?, ?, ?)"
        connection.execute(usage, (1, "2026-11-13", "whatsapp", NOW))
        assert connection.execute(f"SELECT {', '.join(COUNTERS)} FROM message_usage_daily").fetchone() == (0,) * 9
        with pytest.raises(sqlite3.IntegrityError, match="UNIQUE"):
            connection.execute(usage, (1, "2026-11-13", "whatsapp", NOW))
        with pytest.raises(sqlite3.IntegrityError, match="ck_message_usage_daily_channel"):
            connection.execute(usage, (1, "2026-11-14", "sms", NOW))

        connection.execute("UPDATE mira_actions SET origin = 'whatsapp' WHERE id = 'a-chat'")
        with pytest.raises(sqlite3.IntegrityError, match="ck_mira_actions_origin"):
            connection.execute("UPDATE mira_actions SET origin = 'cron' WHERE id = 'a-chat'")

        # Apagar a conversa leva as mensagens; apagar a ação só solta a mensagem; a conversa do dono, idem.
        connection.execute("DELETE FROM agent_threads WHERE id = 't-1'")
        assert connection.execute("SELECT owner_thread_id FROM customer_conversations").fetchall() == [(None,)]
        connection.execute("DELETE FROM mira_actions WHERE id = 'a-chat'")
        assert connection.execute("SELECT COUNT(*) FROM customer_messages WHERE action_id IS NOT NULL").fetchone() == (0,)
        connection.execute("DELETE FROM customer_conversations WHERE id = ?", (conversation,))
        assert connection.execute("SELECT COUNT(*) FROM customer_messages").fetchone() == (0,)
        connection.rollback()


def test_downgrade_to_0026_and_upgrade_again(upgraded) -> None:
    with connect(upgraded) as connection:
        account = _account(connection, 1, "1000000000000001")
        conversation = _conversation(connection, 1, account)
        connection.execute(
            "INSERT INTO mira_actions (id, workspace_id, thread_id, type, payload, level, status, idempotency_key, "
            "origin, created_at, updated_at) VALUES ('a-wa', 1, 't-1', 'whatsapp_reply', '{}', 'N2', 'pending', "
            "'k-wa', 'whatsapp', ?, ?)",
            (NOW, NOW),
        )
        _message(connection, 1, conversation, direction="out", sender="luvela", status="simulated", action_id="a-wa")
        _event(connection, "message:wamid.9")
        connection.commit()

    run_alembic(upgraded, "downgrade", REVISION_0026)
    with connect(upgraded) as connection:
        assert connection.execute("SELECT version_num FROM alembic_version").fetchone()[0] == REVISION_0026
        assert not NEW_TABLES & names(connection, "table")
        assert not NEW_INDEXES & names(connection, "index")
        assert connection.execute("SELECT id, origin FROM mira_actions").fetchall() == [("a-chat", "chat")]
        assert "whatsapp" not in table_sql(connection, "mira_actions")
        with pytest.raises(sqlite3.IntegrityError, match="ck_mira_actions_origin"):
            connection.execute("UPDATE mira_actions SET origin = 'whatsapp' WHERE id = 'a-chat'")
        assert connection.execute("SELECT counted_micro_usd FROM workspace_spend_counters").fetchall() == [(42,)]
        assert connection.execute("PRAGMA foreign_key_check").fetchall() == []

    run_alembic(upgraded, "upgrade", "head")
    with connect(upgraded) as connection:
        assert connection.execute("SELECT version_num FROM alembic_version").fetchone()[0] == CURRENT_HEAD
        assert NEW_TABLES <= names(connection, "table")
        assert connection.execute("SELECT COUNT(*) FROM whatsapp_accounts").fetchone() == (0,)
        connection.execute("UPDATE mira_actions SET origin = 'whatsapp' WHERE id = 'a-chat'")
        connection.rollback()


def test_alembic_check_reports_no_drift_for_the_0027_schema(upgraded) -> None:
    result = run_alembic(upgraded, "check", check=False)
    combined = f"{result.stdout}\n{result.stderr}"
    assert "No new upgrade operations detected" in combined or "FAILED: New upgrade operations detected" in combined
    assert "('add_table'" not in combined and "('remove_table'" not in combined
    every_name = set().union(*CONSTRAINTS.values()) | NEW_TABLES | NEW_INDEXES | {"mira_actions", "ck_mira_actions_origin"}
    for name in every_name:
        assert name not in combined, name


def _constraint_names(sql: str) -> set[str]:
    return set(re.findall(r"CONSTRAINT (\w+)", sql))


def test_models_create_the_same_named_rules_as_the_migration(tmp_path, upgraded) -> None:
    from sqlalchemy import text

    from app.core.database import Base, build_engine

    engine = build_engine(f"sqlite:///{tmp_path / 'models.db'}")
    try:
        Base.metadata.create_all(engine)
        with engine.connect() as connection:
            model_sql = {
                table: connection.execute(text("SELECT sql FROM sqlite_master WHERE name = :n"), {"n": table}).scalar_one()
                for table in NEW_TABLES
            }
            model_indexes = {
                row[0] for row in connection.execute(text("SELECT name FROM sqlite_master WHERE type = 'index'"))
            }
            actions_sql = connection.execute(text("SELECT sql FROM sqlite_master WHERE name = 'mira_actions'")).scalar_one()
    finally:
        engine.dispose()
    with connect(upgraded) as connection:
        for table in NEW_TABLES:
            migration_sql = table_sql(connection, table)
            assert _constraint_names(model_sql[table]) == _constraint_names(migration_sql) == CONSTRAINTS[table], table
            assert "AUTOINCREMENT" in model_sql[table], table
    assert NEW_INDEXES <= model_indexes
    assert "'whatsapp'" in actions_sql


# ---------- 0028: as novas tentativas dos eventos e as marcas das mensagens ----------

NEW_COLUMNS_0028 = {
    "whatsapp_events": {"attempts", "claimed_at"},
    "customer_messages": {"owner_notified_at", "phone_number_id"},
}
LATER = "2026-11-13 12:05:00"


def seed_0027(connection: sqlite3.Connection) -> dict[str, int]:
    """Duas empresas, cada uma com o seu número, conversas com entradas e saídas, e eventos em vários estados."""
    seed_0026(connection)
    first = _account(connection, 1, "1000000000000001")
    second = _account(connection, 2, "2000000000000002")
    talk_1 = _conversation(connection, 1, first)
    talk_2 = _conversation(connection, 2, second)
    connection.execute(
        "INSERT INTO customer_messages (workspace_id, conversation_id, direction, sender, kind, route, text, "
        "provider_message_id, status, created_at) VALUES (1, ?, 'in', 'customer', 'text', 'messages', 'oi', "
        "'wamid.in1', 'received', ?)",
        (talk_1, NOW),
    )
    connection.execute(
        "INSERT INTO customer_messages (workspace_id, conversation_id, direction, sender, kind, route, text, "
        "provider_message_id, status, created_at) VALUES (1, ?, 'out', 'luvela', 'text', 'api', 'olá', "
        "'wamid.out1', 'sent', ?)",
        (talk_1, LATER),
    )
    connection.execute(
        "INSERT INTO customer_messages (workspace_id, conversation_id, direction, sender, kind, route, text, "
        "provider_message_id, status, created_at) VALUES (2, ?, 'in', 'customer', 'audio', 'standby', 'bom dia', "
        "'wamid.in2', 'received', ?)",
        (talk_2, LATER),
    )
    _event(connection, "message:wamid.in1", state="done")
    _event(connection, "message:wamid.in2", state="processing")
    _event(connection, "status:wamid.out1:sent", kind="status", state="pending")
    _event(connection, "message:wamid.bad", state="failed")
    connection.commit()
    return {"talk_1": talk_1, "talk_2": talk_2}


@pytest.fixture()
def at_0027(tmp_path):
    database_path = tmp_path / "whatsapp_0027.db"
    run_alembic(database_path, "upgrade", REVISION_0027)
    with connect(database_path) as connection:
        seed_0027(connection)
    return database_path


def _messages_0028(connection: sqlite3.Connection) -> list[tuple]:
    return connection.execute(
        "SELECT provider_message_id, direction, text, status, created_at, owner_notified_at, phone_number_id "
        "FROM customer_messages ORDER BY id"
    ).fetchall()


def _assert_backfilled(connection: sqlite3.Connection) -> None:
    assert _messages_0028(connection) == [
        # Entrada guardada antes da 0028: o passo do dono já tinha acontecido (na mesma hora em que chegou).
        ("wamid.in1", "in", "oi", "received", NOW, NOW, "1000000000000001"),
        # Saída: sem marca do dono; o número é o da conta da conversa.
        ("wamid.out1", "out", "olá", "sent", LATER, None, "1000000000000001"),
        # A outra empresa fica com o número dela, nunca com o da primeira.
        ("wamid.in2", "in", "bom dia", "received", LATER, LATER, "2000000000000002"),
    ]
    assert connection.execute(
        "SELECT dedupe_key, state, attempts, claimed_at FROM whatsapp_events ORDER BY id"
    ).fetchall() == [
        ("message:wamid.in1", "done", 0, None),
        ("message:wamid.in2", "processing", 0, None),
        ("status:wamid.out1:sent", "pending", 0, None),
        ("message:wamid.bad", "failed", 0, None),
    ]


def test_0028_keeps_the_rows_and_backfills_the_marks(at_0027) -> None:
    with connect(at_0027) as connection:
        for table, columns in NEW_COLUMNS_0028.items():
            assert not columns & table_columns(connection, table), table

    run_alembic(at_0027, "upgrade", REVISION_0028)
    with connect(at_0027) as connection:
        assert connection.execute("SELECT version_num FROM alembic_version").fetchone()[0] == REVISION_0028
        for table, columns in NEW_COLUMNS_0028.items():
            assert columns <= table_columns(connection, table), table
        _assert_backfilled(connection)
        # Evento novo sem `attempts` começa do zero (default do banco); a coluna não aceita nulo.
        _event(connection, "message:wamid.new")
        assert connection.execute(
            "SELECT attempts, claimed_at FROM whatsapp_events WHERE dedupe_key = 'message:wamid.new'"
        ).fetchone() == (0, None)
        with pytest.raises(sqlite3.IntegrityError, match="NOT NULL"):
            connection.execute("UPDATE whatsapp_events SET attempts = NULL WHERE dedupe_key = 'message:wamid.new'")
        # As tabelas continuam com AUTOINCREMENT e com as regras nomeadas da 0027.
        for table in NEW_COLUMNS_0028:
            sql = table_sql(connection, table)
            assert "AUTOINCREMENT" in sql, table
            for name in CONSTRAINTS[table]:
                assert name in sql, name
        assert NEW_INDEXES <= names(connection, "index")
        assert connection.execute("PRAGMA foreign_key_check").fetchall() == []
        connection.rollback()


def test_0028_downgrade_to_0027_and_upgrade_again(at_0027) -> None:
    run_alembic(at_0027, "upgrade", REVISION_0028)
    with connect(at_0027) as connection:
        connection.execute(
            "UPDATE whatsapp_events SET attempts = 3, claimed_at = ? WHERE dedupe_key = 'message:wamid.in2'", (LATER,)
        )
        connection.commit()

    run_alembic(at_0027, "downgrade", REVISION_0027)
    with connect(at_0027) as connection:
        assert connection.execute("SELECT version_num FROM alembic_version").fetchone()[0] == REVISION_0027
        for table, columns in NEW_COLUMNS_0028.items():
            assert not columns & table_columns(connection, table), table
        assert connection.execute(
            "SELECT provider_message_id, direction, text, status FROM customer_messages ORDER BY id"
        ).fetchall() == [
            ("wamid.in1", "in", "oi", "received"),
            ("wamid.out1", "out", "olá", "sent"),
            ("wamid.in2", "in", "bom dia", "received"),
        ]
        assert connection.execute("SELECT COUNT(*) FROM whatsapp_events").fetchone() == (4,)
        for table in NEW_COLUMNS_0028:
            assert "AUTOINCREMENT" in table_sql(connection, table), table
        assert NEW_INDEXES <= names(connection, "index")
        assert connection.execute("PRAGMA foreign_key_check").fetchall() == []

    run_alembic(at_0027, "upgrade", "head")
    with connect(at_0027) as connection:
        assert connection.execute("SELECT version_num FROM alembic_version").fetchone()[0] == CURRENT_HEAD
        _assert_backfilled(connection)  # as tentativas voltam do zero; as marcas são refeitas
