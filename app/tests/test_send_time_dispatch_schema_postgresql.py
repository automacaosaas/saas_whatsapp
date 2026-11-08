import os

import pytest
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.exc import IntegrityError

from app.tests.test_delivery_preparation_postgresql import _run_alembic, isolated_postgresql
from app.tests.test_delivery_preparation_snapshot_schema_postgresql import insert_0015_legacy_graph


REVISION_0017 = "0017_template_rendering_provider_component_schema_foundation"
REVISION_0018 = "0018_send_time_dispatch_claim_decision_schema_foundation"
REVISION_0019 = "0019_inbound_event_message_schema_foundation"
REVISION_0020 = "0020_inbound_processing_claim_schema_foundation"
CURRENT_HEAD = "0021_business_agent_foundation"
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
    reason="PostgreSQL dispatch schema validation requires explicit DELIVERY_PREPARATION_POSTGRESQL_URL.",
)


@pytest.fixture
def postgresql_head(isolated_postgresql):
    _run_alembic(isolated_postgresql.url, "upgrade", "head")
    engine = create_engine(isolated_postgresql.url, future=True)
    try:
        yield engine
    finally:
        engine.dispose()


def insert_active_attempt(connection, suffix: str) -> None:
    connection.execute(
        text(
            """
            INSERT INTO outbound_dispatch_attempts (
                workspace_id, outbound_message_id, attempt_id, provider_request_id,
                dispatch_owner, dispatch_token, dispatch_locked_at,
                dispatch_lock_expires_at, claim_status, provider_outcome,
                created_at, updated_at
            ) VALUES (
                1, 1, :attempt_id, :request_id, 'worker-a', :token,
                CURRENT_TIMESTAMP, CURRENT_TIMESTAMP + INTERVAL '5 minutes',
                'active', 'not_started', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP
            )
            """
        ),
        {
            "attempt_id": suffix * 36,
            "request_id": f"request-{suffix}",
            "token": suffix.upper() * 36,
        },
    )


def test_postgresql_schema_has_tenant_fk_constraints_and_partial_index(postgresql_head):
    inspector = inspect(postgresql_head)
    columns = {item["name"]: item for item in inspector.get_columns("outbound_dispatch_attempts")}
    checks = {item["name"] for item in inspector.get_check_constraints("outbound_dispatch_attempts")}
    foreign_keys = {
        item["name"]: item for item in inspector.get_foreign_keys("outbound_dispatch_attempts")
    }

    assert {
        "attempt_id",
        "dispatch_token",
        "revalidation_decision",
        "provider_outcome",
    } <= set(columns)
    assert all(columns[name]["default"] is None for name in columns if name != "id")
    assert {
        "ck_outbound_dispatch_attempts_claim_end_bundle",
        "ck_outbound_dispatch_attempts_revalidation_bundle",
        "ck_outbound_dispatch_attempts_provider_outcome_bundle",
        "ck_outbound_dispatch_attempts_release_resolved",
        "ck_outbound_dispatch_attempts_lost_unresolved",
    } <= checks
    assert foreign_keys["fk_dispatch_attempts_workspace_outbound"]["constrained_columns"] == [
        "workspace_id",
        "outbound_message_id",
    ]
    with postgresql_head.connect() as connection:
        definition = connection.execute(
            text(
                "SELECT indexdef FROM pg_indexes WHERE schemaname = current_schema() "
                "AND indexname = 'uq_dispatch_attempts_unresolved_outbound'"
            )
        ).scalar_one()
    assert "UNIQUE INDEX" in definition
    assert "claim_status" in definition
    assert "active" in definition and "lost" in definition


def test_postgresql_upgrade_preserves_0017_rows_without_attempt_backfill(isolated_postgresql):
    _run_alembic(isolated_postgresql.url, "upgrade", REVISION_0017)
    engine = create_engine(isolated_postgresql.url, future=True)
    try:
        insert_0015_legacy_graph(engine)
        with engine.connect() as connection:
            before = connection.execute(
                text(
                    "SELECT id, workspace_id, status, attempt_count, idempotency_key "
                    "FROM outbound_messages ORDER BY id"
                )
            ).all()

        _run_alembic(isolated_postgresql.url, "upgrade", REVISION_0018)
        with engine.connect() as connection:
            after = connection.execute(
                text(
                    "SELECT id, workspace_id, status, attempt_count, idempotency_key "
                    "FROM outbound_messages ORDER BY id"
                )
            ).all()
            assert after == before
            assert connection.execute(
                text("SELECT COUNT(*) FROM outbound_dispatch_attempts")
            ).scalar_one() == 0
    finally:
        engine.dispose()


def test_postgresql_prevents_concurrent_unresolved_claim_and_cross_workspace(postgresql_head):
    insert_0015_legacy_graph(postgresql_head)
    with postgresql_head.begin() as connection:
        insert_active_attempt(connection, "a")

    with pytest.raises(IntegrityError) as duplicate_error:
        with postgresql_head.begin() as connection:
            insert_active_attempt(connection, "b")
    assert getattr(duplicate_error.value.orig.diag, "constraint_name", None) == (
        "uq_dispatch_attempts_unresolved_outbound"
    )

    with postgresql_head.begin() as connection:
        connection.execute(
            text(
                "UPDATE outbound_dispatch_attempts SET claim_status = 'released', "
                "claim_ended_at = CURRENT_TIMESTAMP, claim_end_reason = 'revalidation_blocked' "
                "WHERE attempt_id = :attempt_id"
            ),
            {"attempt_id": "a" * 36},
        )
        connection.execute(
            text(
                "INSERT INTO workspaces (id, name, type, created_at, updated_at) "
                "VALUES (2, 'Other', 'personal', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)"
            )
        )
    with pytest.raises(IntegrityError) as tenant_error:
        with postgresql_head.begin() as connection:
            connection.execute(
                text(
                    """
                    INSERT INTO outbound_dispatch_attempts (
                        workspace_id, outbound_message_id, attempt_id, provider_request_id,
                        dispatch_owner, dispatch_token, dispatch_locked_at,
                        dispatch_lock_expires_at, claim_status, provider_outcome,
                        created_at, updated_at
                    ) VALUES (
                        2, 1, :attempt_id, 'request-c', 'worker-c', :token,
                        CURRENT_TIMESTAMP, CURRENT_TIMESTAMP + INTERVAL '5 minutes',
                        'active', 'not_started', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP
                    )
                    """
                ),
                {"attempt_id": "c" * 36, "token": "C" * 36},
            )
    assert getattr(tenant_error.value.orig.diag, "constraint_name", None) == (
        "fk_dispatch_attempts_workspace_outbound"
    )


def test_postgresql_unknown_outcome_is_unresolved_and_cannot_be_released(postgresql_head):
    insert_0015_legacy_graph(postgresql_head)
    with postgresql_head.begin() as connection:
        connection.execute(
            text(
                """
                INSERT INTO outbound_dispatch_attempts (
                    workspace_id, outbound_message_id, attempt_id, provider_request_id,
                    dispatch_owner, dispatch_token, dispatch_locked_at,
                    dispatch_lock_expires_at, claim_status, claim_ended_at,
                    claim_end_reason, revalidation_decision,
                    revalidation_primary_reason, revalidation_reason_codes,
                    revalidation_evaluated_at, revalidation_valid_until,
                    revalidation_retryable, provider_outcome, provider_invoked_at,
                    provider_outcome_recorded_at, provider_reason_code,
                    created_at, updated_at
                ) VALUES (
                    1, 1, :attempt_id, 'request-unknown', 'worker-a', :token,
                    CURRENT_TIMESTAMP - INTERVAL '3 minutes',
                    CURRENT_TIMESTAMP + INTERVAL '2 minutes',
                    'lost', CURRENT_TIMESTAMP, 'ownership_lost_after_connection_loss',
                    'passed', 'all_checks_passed', '["all_checks_passed"]'::json,
                    CURRENT_TIMESTAMP - INTERVAL '2 minutes',
                    CURRENT_TIMESTAMP + INTERVAL '1 minute', false,
                    'unknown', CURRENT_TIMESTAMP - INTERVAL '1 minute',
                    CURRENT_TIMESTAMP, 'connection_lost', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP
                )
                """
            ),
            {"attempt_id": "d" * 36, "token": "D" * 36},
        )

    with pytest.raises(IntegrityError) as error:
        with postgresql_head.begin() as connection:
            connection.execute(
                text(
                    "UPDATE outbound_dispatch_attempts SET claim_status = 'released' "
                    "WHERE attempt_id = :attempt_id"
                ),
                {"attempt_id": "d" * 36},
            )
    assert getattr(error.value.orig.diag, "constraint_name", None) == (
        "ck_outbound_dispatch_attempts_release_resolved"
    )


def test_postgresql_downgrade_reupgrade_and_alembic_check(isolated_postgresql):
    _run_alembic(isolated_postgresql.url, "upgrade", REVISION_0018)
    engine = create_engine(isolated_postgresql.url, future=True)
    try:
        _run_alembic(isolated_postgresql.url, "downgrade", REVISION_0017)
        assert not inspect(engine).has_table("outbound_dispatch_attempts")
        _run_alembic(isolated_postgresql.url, "upgrade", REVISION_0018)
        assert inspect(engine).has_table("outbound_dispatch_attempts")
        _run_alembic(isolated_postgresql.url, "upgrade", REVISION_0019)
        _run_alembic(isolated_postgresql.url, "upgrade", REVISION_0020)
        _run_alembic(isolated_postgresql.url, "upgrade", "head")
        current = _run_alembic(isolated_postgresql.url, "current")
        assert f"{CURRENT_HEAD} (head)" in current.stdout
        check = _run_alembic(isolated_postgresql.url, "check", check=False)
        combined = f"{check.stdout}\n{check.stderr}"
        assert "('add_table'" not in combined
        assert "uq_dispatch_attempts_unresolved_outbound" not in combined
        assert "ix_dispatch_attempts_workspace_claim_lease" not in combined
        assert "ix_dispatch_attempts_workspace_outbound" not in combined
        found_indexes = {name for name in KNOWN_HISTORICAL_INDEXES if name in combined}
        assert found_indexes in (set(), KNOWN_HISTORICAL_INDEXES)
    finally:
        engine.dispose()
