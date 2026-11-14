"""Migrações 0027_whatsapp_test_number e 0028_whatsapp_retry_and_marks no PostgreSQL: só rodam com
DELIVERY_PREPARATION_POSTGRESQL_URL (um banco de teste).

0027: upgrade com as regras nomeadas (um número numa empresa só, direção e remetente, chave dos eventos, origem whatsapp
nos cartões), downgrade de volta à 0026 (sem as tabelas e sem os cartões de origem whatsapp) e upgrade de novo.
0028: as colunas novas preenchidas para o que já estava guardado, downgrade de volta à 0027 e upgrade de novo."""

import os

import pytest
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.exc import IntegrityError

from app.tests.test_delivery_preparation_postgresql import _run_alembic, isolated_postgresql  # noqa: F401

REVISION_0026 = "0026_workspace_spend"
REVISION_0027 = "0027_whatsapp_test_number"
CURRENT_HEAD = "0027_whatsapp_test_number"
POSTGRESQL_URL = os.getenv("DELIVERY_PREPARATION_POSTGRESQL_URL")
NEW_TABLES = ("whatsapp_accounts", "whatsapp_events", "customer_conversations", "customer_messages", "message_usage_daily")

pytestmark = pytest.mark.skipif(
    not POSTGRESQL_URL,
    reason="PostgreSQL schema validation requires explicit DELIVERY_PREPARATION_POSTGRESQL_URL.",
)


def seed_0026(connection) -> None:
    connection.execute(
        text(
            "INSERT INTO workspaces (id, name, type, created_at, updated_at) "
            "VALUES (1, 'Pizzaria', 'business', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)"
        )
    )
    connection.execute(
        text(
            "INSERT INTO mira_actions (id, workspace_id, type, payload, level, status, idempotency_key, origin, "
            "created_at, updated_at) VALUES ('a-chat', 1, 'add_fact', '{}', 'N2', 'executed', 'k-1', 'chat', "
            "CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)"
        )
    )


def _expect_violation(engine, name: str, sql: str) -> None:
    with pytest.raises(IntegrityError, match=name):
        with engine.begin() as connection:
            connection.execute(text(sql))


def test_postgresql_0027_upgrade_downgrade_and_reupgrade(isolated_postgresql) -> None:  # noqa: F811
    _run_alembic(isolated_postgresql.url, "upgrade", REVISION_0026)
    engine = create_engine(isolated_postgresql.url, future=True)
    try:
        with engine.begin() as connection:
            seed_0026(connection)
        _run_alembic(isolated_postgresql.url, "upgrade", "head")
        inspector = inspect(engine)
        for table in NEW_TABLES:
            assert inspector.has_table(table), table
        uniques = {item["name"] for item in inspector.get_unique_constraints("whatsapp_accounts")}
        assert {"uq_whatsapp_accounts_phone_number_id", "uq_whatsapp_accounts_workspace_id"} <= uniques
        checks = {item["name"] for item in inspector.get_check_constraints("customer_messages")}
        assert "ck_customer_messages_direction_sender" in checks
        foreign = {item["name"] for item in inspector.get_foreign_keys("customer_messages")}
        assert "fk_customer_messages_action_id_mira_actions" in foreign

        with engine.begin() as connection:
            account_id = connection.execute(
                text(
                    "INSERT INTO whatsapp_accounts (workspace_id, phone_number_id, created_at, updated_at) "
                    "VALUES (1, '1000000000000001', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP) RETURNING id"
                )
            ).scalar_one()
            conversation_id = connection.execute(
                text(
                    "INSERT INTO customer_conversations (workspace_id, whatsapp_account_id, customer_phone, "
                    "created_at, updated_at) VALUES (1, :account, '5511987654321', CURRENT_TIMESTAMP, "
                    "CURRENT_TIMESTAMP) RETURNING id"
                ),
                {"account": account_id},
            ).scalar_one()
            connection.execute(
                text(
                    "INSERT INTO whatsapp_events (dedupe_key, field, kind, payload, received_at) "
                    "VALUES ('message:wamid.1', 'messages', 'message', CAST('{}' AS JSON), CURRENT_TIMESTAMP)"
                )
            )
            connection.execute(text("UPDATE mira_actions SET origin = 'whatsapp' WHERE id = 'a-chat'"))
            row = connection.execute(
                text("SELECT mode, credential_source, status FROM whatsapp_accounts WHERE id = :id"), {"id": account_id}
            ).one()
            assert tuple(row) == ("test", "env", "active")
            connection.execute(
                text(
                    "INSERT INTO workspaces (id, name, type, created_at, updated_at) "
                    "VALUES (2, 'Outra', 'business', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)"
                )
            )
        _expect_violation(
            engine,
            "uq_whatsapp_accounts_phone_number_id",
            "INSERT INTO whatsapp_accounts (workspace_id, phone_number_id, created_at, updated_at) "
            "VALUES (2, '1000000000000001', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)",
        )
        _expect_violation(
            engine,
            "ck_customer_messages_direction_sender",
            "INSERT INTO customer_messages (workspace_id, conversation_id, direction, sender, kind, route, status, "
            f"created_at) VALUES (1, {conversation_id}, 'in', 'luvela', 'text', 'messages', 'received', "
            "CURRENT_TIMESTAMP)",
        )
        _expect_violation(
            engine,
            "uq_whatsapp_events_dedupe_key",
            "INSERT INTO whatsapp_events (dedupe_key, field, kind, payload, received_at) "
            "VALUES ('message:wamid.1', 'messages', 'message', CAST('{}' AS JSON), CURRENT_TIMESTAMP)",
        )
        _expect_violation(engine, "ck_mira_actions_origin", "UPDATE mira_actions SET origin = 'cron'")

        _run_alembic(isolated_postgresql.url, "downgrade", REVISION_0026)
        inspector = inspect(engine)
        for table in NEW_TABLES:
            assert not inspector.has_table(table), table
        with engine.connect() as connection:
            assert connection.execute(text("SELECT COUNT(*) FROM mira_actions")).scalar_one() == 0  # era whatsapp
        _expect_violation(
            engine,
            "ck_mira_actions_origin",
            "INSERT INTO mira_actions (id, workspace_id, type, payload, level, status, idempotency_key, origin, "
            "created_at, updated_at) VALUES ('a-wa', 1, 'x', '{}', 'N2', 'pending', 'k-2', 'whatsapp', "
            "CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)",
        )

        _run_alembic(isolated_postgresql.url, "upgrade", "head")
        assert f"{CURRENT_HEAD} (head)" in _run_alembic(isolated_postgresql.url, "current").stdout
        check = _run_alembic(isolated_postgresql.url, "check", check=False)
        combined = f"{check.stdout}\n{check.stderr}"
        for table in NEW_TABLES:
            assert f"'{table}'" not in combined, table
    finally:
        engine.dispose()


NEW_COLUMNS_0028 = {
    "whatsapp_events": {"attempts", "claimed_at"},
    "customer_messages": {"owner_notified_at", "phone_number_id"},
}


def _columns(engine, table: str) -> set[str]:
    return {column["name"] for column in inspect(engine).get_columns(table)}


def _seed_0027(connection) -> None:
    seed_0026(connection)
    account_id = connection.execute(
        text(
            "INSERT INTO whatsapp_accounts (workspace_id, phone_number_id, created_at, updated_at) "
            "VALUES (1, '1000000000000001', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP) RETURNING id"
        )
    ).scalar_one()
    conversation_id = connection.execute(
        text(
            "INSERT INTO customer_conversations (workspace_id, whatsapp_account_id, customer_phone, created_at, "
            "updated_at) VALUES (1, :account, '5511987654321', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP) RETURNING id"
        ),
        {"account": account_id},
    ).scalar_one()
    messages = (("wamid.in", "in", "customer", "received"), ("wamid.out", "out", "luvela", "sent"))
    for wamid, direction, sender, status in messages:
        connection.execute(
            text(
                "INSERT INTO customer_messages (workspace_id, conversation_id, direction, sender, kind, route, status, "
                "provider_message_id, created_at) VALUES (1, :conversation, :direction, :sender, 'text', 'messages', "
                ":status, :wamid, TIMESTAMPTZ '2026-11-13 12:00:00+00')"
            ),
            {
                "conversation": conversation_id,
                "direction": direction,
                "sender": sender,
                "status": status,
                "wamid": wamid,
            },
        )
    connection.execute(
        text(
            "INSERT INTO whatsapp_events (dedupe_key, field, kind, state, payload, received_at) "
            "VALUES ('message:wamid.in', 'messages', 'message', 'processing', CAST('{}' AS JSON), CURRENT_TIMESTAMP)"
        )
    )


def _assert_backfilled_0028(engine) -> None:
    with engine.connect() as connection:
        rows = connection.execute(
            text(
                "SELECT provider_message_id, owner_notified_at = created_at, owner_notified_at IS NULL, "
                "phone_number_id FROM customer_messages ORDER BY id"
            )
        ).all()
        assert [tuple(row) for row in rows] == [
            ("wamid.in", True, False, "1000000000000001"),
            ("wamid.out", None, True, "1000000000000001"),
        ]
        event = connection.execute(text("SELECT state, attempts, claimed_at FROM whatsapp_events")).one()
        assert tuple(event) == ("processing", 0, None)


def test_postgresql_0028_backfills_downgrades_and_reupgrades(isolated_postgresql) -> None:  # noqa: F811
    _run_alembic(isolated_postgresql.url, "upgrade", REVISION_0027)
    engine = create_engine(isolated_postgresql.url, future=True)
    try:
        with engine.begin() as connection:
            _seed_0027(connection)
        _run_alembic(isolated_postgresql.url, "upgrade", "head")
        for table, columns in NEW_COLUMNS_0028.items():
            assert columns <= _columns(engine, table), table
        _assert_backfilled_0028(engine)
        with engine.begin() as connection:
            connection.execute(
                text(
                    "INSERT INTO whatsapp_events (dedupe_key, field, kind, payload, received_at) "
                    "VALUES ('message:wamid.new', 'messages', 'message', CAST('{}' AS JSON), CURRENT_TIMESTAMP)"
                )
            )
            attempts = connection.execute(
                text("SELECT attempts FROM whatsapp_events WHERE dedupe_key = 'message:wamid.new'")
            ).scalar_one()
            assert attempts == 0
            connection.execute(text("DELETE FROM whatsapp_events WHERE dedupe_key = 'message:wamid.new'"))

        _run_alembic(isolated_postgresql.url, "downgrade", REVISION_0027)
        for table, columns in NEW_COLUMNS_0028.items():
            assert not columns & _columns(engine, table), table
        with engine.connect() as connection:
            assert connection.execute(text("SELECT COUNT(*) FROM customer_messages")).scalar_one() == 2

        _run_alembic(isolated_postgresql.url, "upgrade", "head")
        assert f"{CURRENT_HEAD} (head)" in _run_alembic(isolated_postgresql.url, "current").stdout
        _assert_backfilled_0028(engine)
        check = _run_alembic(isolated_postgresql.url, "check", check=False)
        combined = f"{check.stdout}\n{check.stderr}"
        for table in NEW_COLUMNS_0028:
            assert f"'{table}'" not in combined, table
    finally:
        engine.dispose()
