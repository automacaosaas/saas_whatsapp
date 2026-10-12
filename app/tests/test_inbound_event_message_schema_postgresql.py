import os
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.exc import IntegrityError

from app.tests.test_delivery_preparation_postgresql import _run_alembic, isolated_postgresql
from app.tests.test_delivery_preparation_snapshot_schema_postgresql import insert_0015_legacy_graph


REVISION_0018 = "0018_send_time_dispatch_claim_decision_schema_foundation"
REVISION_0019 = "0019_inbound_event_message_schema_foundation"
REVISION_0020 = "0020_inbound_processing_claim_schema_foundation"
POSTGRESQL_URL = os.getenv("DELIVERY_PREPARATION_POSTGRESQL_URL")
POSTGRESQL_REQUIRED = os.getenv("REQUIRE_DELIVERY_PREPARATION_POSTGRESQL") == "1"
KNOWN_HISTORICAL_INDEXES = {
    "ix_message_logs_id",
    "ix_pending_reminders_id",
    "ix_reminders_id",
    "ix_users_id",
}

if POSTGRESQL_REQUIRED and not POSTGRESQL_URL:
    raise RuntimeError(
        "REQUIRE_DELIVERY_PREPARATION_POSTGRESQL=1 requires DELIVERY_PREPARATION_POSTGRESQL_URL."
    )

pytestmark = pytest.mark.skipif(
    not POSTGRESQL_URL,
    reason="PostgreSQL inbound schema validation requires explicit DELIVERY_PREPARATION_POSTGRESQL_URL.",
)


@pytest.fixture
def postgresql_head(isolated_postgresql):
    _run_alembic(isolated_postgresql.url, "upgrade", "head")
    engine = create_engine(isolated_postgresql.url, future=True)
    try:
        yield engine
    finally:
        engine.dispose()


def insert_workspace(connection, workspace_id: int, name: str) -> None:
    connection.execute(
        text(
            "INSERT INTO workspaces (id, name, type, created_at, updated_at) "
            "VALUES (:id, :name, 'personal', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)"
        ),
        {"id": workspace_id, "name": name},
    )


def insert_event(connection, suffix: str, workspace_id: int = 1) -> int:
    return connection.execute(
        text(
            """
            INSERT INTO inbound_events (
                workspace_id, environment, provider, provider_account_reference,
                provider_event_id, event_kind, schema_version, authenticity_result,
                received_at, processing_state, attempt_count, created_at, updated_at
            ) VALUES (
                :workspace_id, 'staging', 'meta', 'account-main', :provider_event_id,
                'messages', 'whatsapp-webhook-v1', 'verified', CURRENT_TIMESTAMP,
                'pending', 0, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP
            ) RETURNING id
            """
        ),
        {"workspace_id": workspace_id, "provider_event_id": f"event-{suffix}"},
    ).scalar_one()


def insert_message(connection, inbound_event_id: int, suffix: str, workspace_id: int = 1) -> int:
    return connection.execute(
        text(
            """
            INSERT INTO inbound_messages (
                workspace_id, environment, provider, provider_account_reference,
                inbound_event_id, provider_message_id, channel, sender_external_id,
                message_type, received_at, processing_state, processing_version,
                created_at, updated_at
            ) VALUES (
                :workspace_id, 'staging', 'meta', 'account-main', :inbound_event_id,
                :provider_message_id, 'whatsapp', :sender_external_id, 'text',
                CURRENT_TIMESTAMP, 'pending', 'inbound-materialization-v1',
                CURRENT_TIMESTAMP, CURRENT_TIMESTAMP
            ) RETURNING id
            """
        ),
        {
            "workspace_id": workspace_id,
            "inbound_event_id": inbound_event_id,
            "provider_message_id": f"message-{suffix}",
            "sender_external_id": f"sender-{suffix}",
        },
    ).scalar_one()


def test_postgresql_schema_has_scoped_keys_constraints_and_no_read_state(postgresql_head):
    inspector = inspect(postgresql_head)
    event_columns = {item["name"] for item in inspector.get_columns("inbound_events")}
    message_columns = {item["name"] for item in inspector.get_columns("inbound_messages")}
    event_uniques = {item["name"] for item in inspector.get_unique_constraints("inbound_events")}
    message_uniques = {
        item["name"] for item in inspector.get_unique_constraints("inbound_messages")
    }
    message_foreign_keys = {
        item["name"]: item for item in inspector.get_foreign_keys("inbound_messages")
    }

    assert {"uq_inbound_events_external_identity", "uq_inbound_events_scope_id"} <= event_uniques
    assert "uq_inbound_messages_external_identity" in message_uniques
    assert message_foreign_keys["fk_inbound_messages_scoped_event"]["constrained_columns"] == [
        "workspace_id",
        "environment",
        "provider",
        "provider_account_reference",
        "inbound_event_id",
    ]
    assert not {"read", "read_at", "attended", "attended_at"} & (
        event_columns | message_columns
    )


def test_postgresql_upgrade_preserves_legacy_rows_without_inbound_backfill(isolated_postgresql):
    _run_alembic(isolated_postgresql.url, "upgrade", REVISION_0018)
    engine = create_engine(isolated_postgresql.url, future=True)
    try:
        insert_0015_legacy_graph(engine)
        with engine.connect() as connection:
            before = connection.execute(
                text("SELECT id, workspace_id, status, idempotency_key FROM outbound_messages")
            ).all()

        _run_alembic(isolated_postgresql.url, "upgrade", REVISION_0019)
        with engine.connect() as connection:
            after = connection.execute(
                text("SELECT id, workspace_id, status, idempotency_key FROM outbound_messages")
            ).all()
            assert after == before
            assert connection.execute(text("SELECT COUNT(*) FROM inbound_events")).scalar_one() == 0
            assert connection.execute(text("SELECT COUNT(*) FROM inbound_messages")).scalar_one() == 0
    finally:
        engine.dispose()


@pytest.mark.parametrize(
    ("kind", "constraint_name"),
    (
        ("event", "uq_inbound_events_external_identity"),
        ("message", "uq_inbound_messages_external_identity"),
    ),
)
def test_postgresql_concurrent_external_identity_allows_one_winner(
    postgresql_head,
    kind,
    constraint_name,
):
    with postgresql_head.begin() as connection:
        insert_workspace(connection, 1, "Concurrent inbound")
        event_id = insert_event(connection, "shared") if kind == "message" else None

    barrier = Barrier(2, timeout=10)

    def insert_duplicate(index: int) -> tuple[str, str | None]:
        try:
            with postgresql_head.begin() as connection:
                barrier.wait()
                if kind == "event":
                    insert_event(connection, "duplicate")
                else:
                    assert event_id is not None
                    insert_message(connection, event_id, "duplicate")
            return "committed", None
        except IntegrityError as error:
            return "conflict", getattr(error.orig.diag, "constraint_name", None)

    with ThreadPoolExecutor(max_workers=2) as executor:
        outcomes = list(executor.map(insert_duplicate, range(2)))

    assert sorted(status for status, _constraint in outcomes) == ["committed", "conflict"]
    assert {constraint for status, constraint in outcomes if status == "conflict"} == {
        constraint_name
    }


def test_postgresql_scoped_foreign_key_rejects_cross_workspace(postgresql_head):
    with postgresql_head.begin() as connection:
        insert_workspace(connection, 1, "Workspace A")
        insert_workspace(connection, 2, "Workspace B")
        event_id = insert_event(connection, "tenant-a", workspace_id=1)

    with pytest.raises(IntegrityError) as error:
        with postgresql_head.begin() as connection:
            insert_message(connection, event_id, "cross-tenant", workspace_id=2)

    assert getattr(error.value.orig.diag, "constraint_name", None) == (
        "fk_inbound_messages_scoped_event"
    )


def test_postgresql_rollback_downgrade_reupgrade_and_alembic_check(
    isolated_postgresql,
):
    _run_alembic(isolated_postgresql.url, "upgrade", REVISION_0019)
    engine = create_engine(isolated_postgresql.url, future=True)
    try:
        with engine.begin() as connection:
            insert_workspace(connection, 1, "Rollback inbound")
        connection = engine.connect()
        transaction = connection.begin()
        insert_event(connection, "rollback")
        transaction.rollback()
        connection.close()
        with engine.connect() as connection:
            assert connection.execute(text("SELECT COUNT(*) FROM inbound_events")).scalar_one() == 0

        _run_alembic(isolated_postgresql.url, "downgrade", REVISION_0018)
        assert not inspect(engine).has_table("inbound_events")
        assert not inspect(engine).has_table("inbound_messages")
        _run_alembic(isolated_postgresql.url, "upgrade", REVISION_0019)
        assert inspect(engine).has_table("inbound_events")
        assert inspect(engine).has_table("inbound_messages")
        current = _run_alembic(isolated_postgresql.url, "current")
        assert REVISION_0019 in current.stdout
        assert "(head)" not in current.stdout
        _run_alembic(isolated_postgresql.url, "upgrade", REVISION_0020)
        check = _run_alembic(isolated_postgresql.url, "check", check=False)
        combined = f"{check.stdout}\n{check.stderr}"
        assert "('add_table'" not in combined
        assert "('remove_table'" not in combined
        for name in (
            "uq_inbound_events_external_identity",
            "uq_inbound_messages_external_identity",
            "fk_inbound_messages_scoped_event",
        ):
            assert name not in combined
        found_indexes = {name for name in KNOWN_HISTORICAL_INDEXES if name in combined}
        assert found_indexes in (set(), KNOWN_HISTORICAL_INDEXES)
    finally:
        engine.dispose()
