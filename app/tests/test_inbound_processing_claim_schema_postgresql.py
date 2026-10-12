import os

import pytest
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.exc import IntegrityError

from app.tests.test_delivery_preparation_postgresql import _run_alembic, isolated_postgresql
from app.tests.test_inbound_event_message_schema_postgresql import insert_workspace


REVISION_0019 = "0019_inbound_event_message_schema_foundation"
REVISION_0020 = "0020_inbound_processing_claim_schema_foundation"
POSTGRESQL_URL = os.getenv("DELIVERY_PREPARATION_POSTGRESQL_URL")
POSTGRESQL_REQUIRED = os.getenv("REQUIRE_DELIVERY_PREPARATION_POSTGRESQL") == "1"
CLAIM_COLUMNS = {
    "processing_locked_by",
    "processing_lock_token",
    "processing_locked_at",
    "processing_lock_expires_at",
    "processing_fence",
    "last_attempt_at",
    "max_attempts",
    "processing_version",
}
CLAIM_CONSTRAINTS = {
    "ck_inbound_events_claim_owner_not_blank",
    "ck_inbound_events_claim_token_length",
    "ck_inbound_events_claim_version_not_blank",
    "ck_inbound_events_claim_fence_nonnegative",
    "ck_inbound_events_claim_max_attempts_positive",
    "ck_inbound_events_claim_attempt_limit",
    "ck_inbound_events_claim_lease_window",
    "ck_inbound_events_claim_bundle",
}

if POSTGRESQL_REQUIRED and not POSTGRESQL_URL:
    raise RuntimeError(
        "REQUIRE_DELIVERY_PREPARATION_POSTGRESQL=1 requires DELIVERY_PREPARATION_POSTGRESQL_URL."
    )

pytestmark = pytest.mark.skipif(
    not POSTGRESQL_URL,
    reason="PostgreSQL inbound claim schema validation requires explicit database URL.",
)


@pytest.fixture
def postgresql_head(isolated_postgresql):
    _run_alembic(isolated_postgresql.url, "upgrade", "head")
    engine = create_engine(isolated_postgresql.url, future=True)
    try:
        yield engine
    finally:
        engine.dispose()


def insert_event(connection, suffix: str, state: str = "pending", workspace_id: int = 1) -> int:
    return connection.execute(
        text(
            """
            INSERT INTO inbound_events (
                workspace_id, environment, provider, provider_account_reference,
                provider_event_id, event_kind, schema_version, authenticity_result,
                received_at, processing_state, attempt_count, created_at, updated_at
            ) VALUES (
                :workspace_id, 'staging', 'meta', 'account-main', :provider_event_id,
                'messages', 'whatsapp-webhook-v1', 'verified', now(), :state, 0,
                now(), now()
            ) RETURNING id
            """
        ),
        {
            "workspace_id": workspace_id,
            "provider_event_id": f"claim-event-{suffix}",
            "state": state,
        },
    ).scalar_one()


def test_postgresql_claim_schema_is_nullable_named_and_tenant_scoped(postgresql_head):
    inspector = inspect(postgresql_head)
    columns = {item["name"]: item for item in inspector.get_columns("inbound_events")}
    constraints = {item["name"] for item in inspector.get_check_constraints("inbound_events")}
    indexes = {
        item["name"]: tuple(item["column_names"])
        for item in inspector.get_indexes("inbound_events")
    }

    assert CLAIM_COLUMNS <= columns.keys()
    assert all(columns[name]["nullable"] and columns[name]["default"] is None for name in CLAIM_COLUMNS)
    assert CLAIM_CONSTRAINTS <= constraints
    assert indexes["ix_inbound_events_workspace_claim_selection"] == (
        "workspace_id",
        "environment",
        "processing_state",
        "next_attempt_at",
        "received_at",
        "id",
    )
    assert indexes["ix_inbound_events_workspace_claim_lease"] == (
        "workspace_id",
        "environment",
        "processing_state",
        "processing_lock_expires_at",
    )


def test_postgresql_upgrade_preserves_0019_rows_without_semantic_backfill(isolated_postgresql):
    _run_alembic(isolated_postgresql.url, "upgrade", REVISION_0019)
    engine = create_engine(isolated_postgresql.url, future=True)
    try:
        with engine.begin() as connection:
            insert_workspace(connection, 1, "Legacy inbound claims")
            insert_event(connection, "pending", "pending")
            insert_event(connection, "processing", "processing")

        _run_alembic(isolated_postgresql.url, "upgrade", REVISION_0020)
        with engine.connect() as connection:
            rows = connection.execute(
                text(
                    """
                    SELECT processing_locked_by, processing_lock_token, processing_locked_at,
                           processing_lock_expires_at, processing_fence, last_attempt_at,
                           max_attempts, processing_version
                    FROM inbound_events ORDER BY id
                    """
                )
            ).all()
            assert rows == [(None,) * 8, (None,) * 8]
    finally:
        engine.dispose()


def test_postgresql_valid_claim_bundles_preserve_workspace_isolation(postgresql_head):
    with postgresql_head.begin() as connection:
        insert_workspace(connection, 1, "Workspace A")
        insert_workspace(connection, 2, "Workspace B")
        active_id = insert_event(connection, "active", workspace_id=1)
        inactive_id = insert_event(connection, "inactive", workspace_id=2)
        connection.execute(
            text(
                """
                UPDATE inbound_events
                SET processing_state = 'processing', attempt_count = 1,
                    processing_locked_by = 'worker-a',
                    processing_lock_token = '12345678-1234-1234-1234-123456789abc',
                    processing_locked_at = now(),
                    processing_lock_expires_at = now() + interval '5 minutes',
                    processing_fence = 1, last_attempt_at = now(), max_attempts = 3,
                    processing_version = 'inbound-processing-v1'
                WHERE id = :event_id AND workspace_id = 1
                """
            ),
            {"event_id": active_id},
        )
        connection.execute(
            text(
                """
                UPDATE inbound_events
                SET processing_fence = 0, max_attempts = 3,
                    processing_version = 'inbound-processing-v1'
                WHERE id = :event_id AND workspace_id = 2
                """
            ),
            {"event_id": inactive_id},
        )

    with postgresql_head.connect() as connection:
        rows = connection.execute(
            text(
                "SELECT workspace_id, processing_state, processing_fence "
                "FROM inbound_events ORDER BY workspace_id"
            )
        ).all()
        assert rows == [(1, "processing", 1), (2, "pending", 0)]


@pytest.mark.parametrize(
    "assignment",
    (
        "processing_locked_by = 'worker-a'",
        "processing_fence = -1, max_attempts = 3, processing_version = 'v1'",
        "processing_fence = 0, max_attempts = 0, processing_version = 'v1'",
        "processing_fence = 1, max_attempts = 3, processing_version = 'v1'",
        "processing_locked_at = now(), processing_lock_expires_at = now()",
    ),
)
def test_postgresql_invalid_claim_bundles_fail_closed(postgresql_head, assignment):
    with postgresql_head.begin() as connection:
        insert_workspace(connection, 1, "Invalid claim")
        event_id = insert_event(connection, "invalid")

    with pytest.raises(IntegrityError) as error:
        with postgresql_head.begin() as connection:
            connection.execute(
                text(f"UPDATE inbound_events SET {assignment} WHERE id = :event_id"),
                {"event_id": event_id},
            )

    assert getattr(error.value.orig.diag, "constraint_name", "").startswith(
        "ck_inbound_events_claim_"
    )


def test_postgresql_0020_downgrade_reupgrade_and_alembic_check(isolated_postgresql):
    _run_alembic(isolated_postgresql.url, "upgrade", REVISION_0020)
    engine = create_engine(isolated_postgresql.url, future=True)
    try:
        _run_alembic(isolated_postgresql.url, "downgrade", REVISION_0019)
        assert not CLAIM_COLUMNS.intersection(
            item["name"] for item in inspect(engine).get_columns("inbound_events")
        )

        _run_alembic(isolated_postgresql.url, "upgrade", REVISION_0020)
        assert CLAIM_COLUMNS <= {
            item["name"] for item in inspect(engine).get_columns("inbound_events")
        }
        current = _run_alembic(isolated_postgresql.url, "current")
        assert f"{REVISION_0020} (head)" in current.stdout

        check = _run_alembic(isolated_postgresql.url, "check", check=False)
        combined = f"{check.stdout}\n{check.stderr}"
        if check.returncode == 0:
            assert "No new upgrade operations detected" in combined
        else:
            assert "FAILED: New upgrade operations detected" in combined
            for name in CLAIM_COLUMNS | CLAIM_CONSTRAINTS:
                assert name not in combined
    finally:
        engine.dispose()
