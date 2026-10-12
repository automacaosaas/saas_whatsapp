from datetime import timedelta
from pathlib import Path

import pytest
from sqlalchemy import BigInteger, Integer, String, inspect, select
from sqlalchemy.exc import IntegrityError

from app.models.inbound_event import InboundEvent
from app.models.inbound_message import InboundMessage
from app.tests.test_delivery_preparation_schema_migration import (
    NOW,
    connect,
    run_alembic,
    table_columns,
)
from app.tests.test_delivery_preparation_snapshot_schema_migration import (
    index_columns,
    table_sql,
)
from app.tests.test_inbound_event_message_schema_foundation import (
    create_workspace,
    database,
    event_values,
)
from app.utils.datetime_utils import now_utc


REVISION_0019 = "0019_inbound_event_message_schema_foundation"
REVISION_0020 = "0020_inbound_processing_claim_schema_foundation"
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
EVENT_ONLY_CLAIM_COLUMNS = CLAIM_COLUMNS - {"processing_version"}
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


def active_claim_values(**overrides) -> dict:
    locked_at = now_utc()
    values = {
        "processing_state": "processing",
        "attempt_count": 1,
        "processing_locked_by": "worker-a",
        "processing_lock_token": "12345678-1234-1234-1234-123456789abc",
        "processing_locked_at": locked_at,
        "processing_lock_expires_at": locked_at + timedelta(minutes=5),
        "processing_fence": 1,
        "last_attempt_at": locked_at,
        "max_attempts": 3,
        "processing_version": "inbound-processing-v1",
    }
    values.update(overrides)
    return values


def initialized_pending_values(**overrides) -> dict:
    values = {
        "processing_state": "pending",
        "attempt_count": 0,
        "processing_fence": 0,
        "max_attempts": 3,
        "processing_version": "inbound-processing-v1",
    }
    values.update(overrides)
    return values


def insert_0019_event(connection, event_id: int, state: str) -> None:
    connection.execute(
        """
        INSERT INTO inbound_events (
            id, workspace_id, environment, provider, provider_account_reference,
            provider_event_id, event_kind, schema_version, authenticity_result,
            received_at, processing_state, attempt_count, created_at, updated_at
        ) VALUES (?, 1, 'staging', 'meta', 'account-main', ?, 'messages',
                  'whatsapp-webhook-v1', 'verified', ?, ?, 0, ?, ?)
        """,
        (event_id, f"event-{event_id}", NOW, state, NOW, NOW),
    )


def test_model_exposes_nullable_claim_columns_without_defaults(database):
    engine, _db = database
    columns = {item["name"]: item for item in inspect(engine).get_columns("inbound_events")}

    assert CLAIM_COLUMNS <= columns.keys()
    for name in CLAIM_COLUMNS:
        assert columns[name]["nullable"] is True
        assert columns[name]["default"] is None
    assert isinstance(columns["processing_locked_by"]["type"], String)
    assert isinstance(columns["processing_lock_token"]["type"], String)
    assert isinstance(columns["processing_fence"]["type"], BigInteger)
    assert isinstance(columns["max_attempts"]["type"], Integer)
    assert isinstance(columns["processing_version"]["type"], String)


def test_model_has_named_claim_constraints_and_tenant_scoped_indexes(database):
    engine, _db = database
    inspector = inspect(engine)
    constraints = {item["name"] for item in inspector.get_check_constraints("inbound_events")}
    indexes = {
        item["name"]: tuple(item["column_names"])
        for item in inspector.get_indexes("inbound_events")
    }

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


def test_legacy_all_null_bundle_and_inbound_message_compatibility(database):
    _engine, db = database
    workspace = create_workspace(db, "Legacy claim")
    inbound_event = InboundEvent(
        **event_values(
            workspace.id,
            "legacy-processing",
            processing_state="processing",
        )
    )
    db.add(inbound_event)
    db.commit()

    assert all(getattr(inbound_event, field) is None for field in CLAIM_COLUMNS)
    assert not EVENT_ONLY_CLAIM_COLUMNS.intersection(InboundMessage.__table__.columns.keys())
    assert InboundMessage.__table__.columns["processing_version"].nullable is False


def test_complete_active_and_initialized_inactive_bundles_are_valid(database):
    _engine, db = database
    workspace = create_workspace(db, "Valid claim bundles")
    active = InboundEvent(
        **event_values(workspace.id, "active", **active_claim_values())
    )
    inactive = InboundEvent(
        **event_values(workspace.id, "inactive", **initialized_pending_values())
    )
    db.add_all([active, inactive])
    db.commit()

    assert active.processing_fence == 1
    assert active.processing_lock_token is not None
    assert inactive.processing_fence == 0
    assert inactive.processing_locked_by is None


@pytest.mark.parametrize(
    "overrides",
    (
        {"processing_locked_by": " "},
        {"processing_lock_token": "short"},
        {"processing_version": " "},
        {"processing_lock_expires_at": None},
        {"processing_lock_expires_at": now_utc() - timedelta(minutes=1)},
        {"processing_fence": 0},
        {"last_attempt_at": None},
        {"max_attempts": 0},
        {"max_attempts": 0, "attempt_count": 1},
    ),
)
def test_invalid_active_claim_bundles_fail_closed(database, overrides):
    _engine, db = database
    workspace = create_workspace(db, "Invalid active claim")
    db.add(
        InboundEvent(
            **event_values(
                workspace.id,
                "invalid-active",
                **active_claim_values(**overrides),
            )
        )
    )

    with pytest.raises(IntegrityError):
        db.commit()
    db.rollback()


@pytest.mark.parametrize(
    "overrides",
    (
        {"max_attempts": 3},
        {"processing_fence": -1, "max_attempts": 3, "processing_version": "v1"},
        {
            "processing_fence": 1,
            "last_attempt_at": now_utc(),
            "max_attempts": 3,
            "processing_version": "v1",
        },
        {
            "processing_state": "pending",
            "attempt_count": 1,
            "processing_locked_by": "worker-a",
            "processing_lock_token": "12345678-1234-1234-1234-123456789abc",
            "processing_locked_at": now_utc(),
            "processing_lock_expires_at": now_utc() + timedelta(minutes=5),
            "processing_fence": 1,
            "last_attempt_at": now_utc(),
            "max_attempts": 3,
            "processing_version": "v1",
        },
        {
            "processing_state": "processing",
            "attempt_count": 1,
            "processing_fence": 1,
            "last_attempt_at": now_utc(),
            "max_attempts": 3,
            "processing_version": "v1",
        },
    ),
)
def test_partial_or_incompatible_initialized_bundles_fail_closed(database, overrides):
    _engine, db = database
    workspace = create_workspace(db, "Invalid initialized claim")
    db.add(InboundEvent(**event_values(workspace.id, "invalid-initialized", **overrides)))

    with pytest.raises(IntegrityError):
        db.commit()
    db.rollback()


def test_upgrade_from_0019_preserves_legacy_rows_without_semantic_backfill(tmp_path):
    database_path = tmp_path / "legacy-inbound-claim.db"
    run_alembic(database_path, "upgrade", REVISION_0019)
    with connect(database_path) as connection:
        connection.execute(
            "INSERT INTO workspaces (id, name, type, created_at, updated_at) "
            "VALUES (1, 'Inbound claim', 'personal', ?, ?)",
            (NOW, NOW),
        )
        insert_0019_event(connection, 1, "pending")
        insert_0019_event(connection, 2, "processing")
        connection.commit()

    run_alembic(database_path, "upgrade", REVISION_0020)

    with connect(database_path) as connection:
        rows = connection.execute(
            "SELECT processing_locked_by, processing_lock_token, processing_locked_at, "
            "processing_lock_expires_at, processing_fence, last_attempt_at, max_attempts, "
            "processing_version FROM inbound_events ORDER BY id"
        ).fetchall()
        assert rows == [(None,) * 8, (None,) * 8]
        assert connection.execute("SELECT version_num FROM alembic_version").fetchone()[0] == (
            REVISION_0020
        )


def test_0020_schema_constraints_indexes_and_revision_are_explicit(tmp_path):
    database_path = tmp_path / "inbound-claim-schema.db"
    run_alembic(database_path, "upgrade", REVISION_0020)

    with connect(database_path) as connection:
        inbound_sql = table_sql(connection, "inbound_events")
        assert CLAIM_COLUMNS <= table_columns(connection, "inbound_events")
        for name in CLAIM_CONSTRAINTS:
            assert name in inbound_sql
        assert index_columns(connection, "ix_inbound_events_workspace_claim_selection") == (
            "workspace_id",
            "environment",
            "processing_state",
            "next_attempt_at",
            "received_at",
            "id",
        )
        assert index_columns(connection, "ix_inbound_events_workspace_claim_lease") == (
            "workspace_id",
            "environment",
            "processing_state",
            "processing_lock_expires_at",
        )


def test_0020_downgrade_reupgrade_is_reversible(tmp_path):
    database_path = tmp_path / "inbound-claim-cycle.db"
    run_alembic(database_path, "upgrade", REVISION_0020)
    run_alembic(database_path, "downgrade", REVISION_0019)

    with connect(database_path) as connection:
        assert not CLAIM_COLUMNS.intersection(table_columns(connection, "inbound_events"))
        assert connection.execute("SELECT version_num FROM alembic_version").fetchone()[0] == (
            REVISION_0019
        )

    run_alembic(database_path, "upgrade", REVISION_0020)
    with connect(database_path) as connection:
        assert CLAIM_COLUMNS <= table_columns(connection, "inbound_events")
        assert connection.execute("SELECT version_num FROM alembic_version").fetchone()[0] == (
            REVISION_0020
        )


def test_0020_migration_has_no_backfill_or_runtime_activation():
    migration_path = (
        Path(__file__).resolve().parents[2]
        / "alembic/versions/0020_inbound_processing_claim_schema_foundation.py"
    )
    source = migration_path.read_text(encoding="utf-8")

    assert 'revision = "0020_inbound_processing_claim_schema_foundation"' in source
    assert 'down_revision = "0019_inbound_event_message_schema_foundation"' in source
    assert "op.execute" not in source
    assert "server_default" not in source
    assert "InboundProcessingClaimService" not in source
    assert "FOR UPDATE" not in source
    assert "WHATSAPP_REAL_SEND_ENABLED" not in source


def test_0020_alembic_check_has_no_inbound_claim_drift(tmp_path):
    database_path = tmp_path / "inbound-claim-check.db"
    run_alembic(database_path, "upgrade", REVISION_0020)
    result = run_alembic(database_path, "check", check=False)
    combined = f"{result.stdout}\n{result.stderr}"

    if result.returncode == 0:
        assert "No new upgrade operations detected" in combined
    else:
        assert "FAILED: New upgrade operations detected" in combined
        for name in CLAIM_COLUMNS | CLAIM_CONSTRAINTS | {
            "ix_inbound_events_workspace_claim_selection",
            "ix_inbound_events_workspace_claim_lease",
        }:
            assert name not in combined


def test_caller_rollback_removes_initialized_claim_row(database):
    _engine, db = database
    workspace = create_workspace(db, "Claim rollback")
    inbound_event = InboundEvent(
        **event_values(workspace.id, "rollback", **initialized_pending_values())
    )
    db.add(inbound_event)
    db.flush()
    db.rollback()

    assert db.scalar(select(InboundEvent.id).where(InboundEvent.id == inbound_event.id)) is None
