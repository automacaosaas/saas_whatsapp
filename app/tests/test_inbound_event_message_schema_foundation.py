from datetime import timedelta

import pytest
from sqlalchemy import create_engine, event, inspect, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import app.models  # noqa: F401
from app.core.database import Base
from app.models.inbound_event import InboundEvent
from app.models.inbound_message import InboundMessage
from app.models.message_log import MessageLog
from app.models.workspace import Workspace
from app.utils.datetime_utils import now_utc


EVENT_COLUMNS = {
    "id",
    "workspace_id",
    "environment",
    "provider",
    "provider_account_reference",
    "provider_event_id",
    "event_kind",
    "schema_version",
    "authenticity_result",
    "received_at",
    "provider_occurred_at",
    "payload_reference",
    "payload_fingerprint",
    "processing_state",
    "attempt_count",
    "next_attempt_at",
    "processed_at",
    "last_failure_code",
    "processing_locked_by",
    "processing_lock_token",
    "processing_locked_at",
    "processing_lock_expires_at",
    "processing_fence",
    "last_attempt_at",
    "max_attempts",
    "processing_version",
    "created_at",
    "updated_at",
}
MESSAGE_COLUMNS = {
    "id",
    "workspace_id",
    "environment",
    "provider",
    "provider_account_reference",
    "inbound_event_id",
    "provider_message_id",
    "channel",
    "sender_external_id",
    "sender_identity_normalization_version",
    "message_type",
    "provider_occurred_at",
    "received_at",
    "ordering_key",
    "provider_sequence",
    "content_reference",
    "content_fingerprint",
    "processing_state",
    "processing_version",
    "processed_at",
    "reply_to_provider_message_id",
    "created_at",
    "updated_at",
}


@pytest.fixture
def database():
    engine = create_engine(
        "sqlite:///:memory:",
        future=True,
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    @event.listens_for(engine, "connect")
    def enable_foreign_keys(dbapi_connection, _connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    session_local = sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)
    Base.metadata.create_all(bind=engine)
    try:
        with session_local() as db:
            yield engine, db
    finally:
        engine.dispose()


def create_workspace(db, name: str) -> Workspace:
    workspace = Workspace(name=name, type="personal")
    db.add(workspace)
    db.commit()
    db.refresh(workspace)
    return workspace


def event_values(workspace_id: int, suffix: str, **overrides) -> dict:
    values = {
        "workspace_id": workspace_id,
        "environment": "staging",
        "provider": "meta",
        "provider_account_reference": "account-main",
        "provider_event_id": f"event-{suffix}",
        "event_kind": "messages",
        "schema_version": "whatsapp-webhook-v1",
        "authenticity_result": "verified",
        "received_at": now_utc(),
        "payload_reference": f"vault://inbound/event-{suffix}",
        "payload_fingerprint": "a" * 64,
        "processing_state": "pending",
        "attempt_count": 0,
    }
    values.update(overrides)
    return values


def message_values(inbound_event: InboundEvent, suffix: str, **overrides) -> dict:
    values = {
        "workspace_id": inbound_event.workspace_id,
        "environment": inbound_event.environment,
        "provider": inbound_event.provider,
        "provider_account_reference": inbound_event.provider_account_reference,
        "inbound_event_id": inbound_event.id,
        "provider_message_id": f"message-{suffix}",
        "channel": "whatsapp",
        "sender_external_id": f"sender-{suffix}",
        "sender_identity_normalization_version": "whatsapp-e164-v1",
        "message_type": "text",
        "provider_occurred_at": now_utc(),
        "received_at": now_utc(),
        "ordering_key": f"sender-{suffix}",
        "provider_sequence": f"sequence-{suffix}",
        "content_reference": f"vault://inbound/message-{suffix}",
        "content_fingerprint": "b" * 64,
        "processing_state": "pending",
        "processing_version": "inbound-materialization-v1",
    }
    values.update(overrides)
    return values


def create_event(db, workspace: Workspace, suffix: str) -> InboundEvent:
    inbound_event = InboundEvent(**event_values(workspace.id, suffix))
    db.add(inbound_event)
    db.commit()
    db.refresh(inbound_event)
    return inbound_event


def test_schema_exposes_minimized_metadata_without_read_or_attendance_state(database):
    engine, _db = database
    inspector = inspect(engine)

    assert {column["name"] for column in inspector.get_columns("inbound_events")} == EVENT_COLUMNS
    assert {column["name"] for column in inspector.get_columns("inbound_messages")} == MESSAGE_COLUMNS
    for forbidden in {
        "payload",
        "raw_payload",
        "content",
        "body",
        "read",
        "read_at",
        "attended",
        "attended_at",
        "access_token",
        "credential",
    }:
        assert forbidden not in EVENT_COLUMNS | MESSAGE_COLUMNS


def test_named_constraints_indexes_and_scoped_foreign_key_are_present(database):
    engine, _db = database
    inspector = inspect(engine)
    event_uniques = {
        item["name"]: tuple(item["column_names"])
        for item in inspector.get_unique_constraints("inbound_events")
    }
    message_uniques = {
        item["name"]: tuple(item["column_names"])
        for item in inspector.get_unique_constraints("inbound_messages")
    }
    message_foreign_keys = {
        item["name"]: item for item in inspector.get_foreign_keys("inbound_messages")
    }
    event_indexes = {item["name"] for item in inspector.get_indexes("inbound_events")}
    message_indexes = {item["name"] for item in inspector.get_indexes("inbound_messages")}

    assert event_uniques["uq_inbound_events_external_identity"] == (
        "workspace_id",
        "environment",
        "provider",
        "provider_account_reference",
        "provider_event_id",
    )
    assert message_uniques["uq_inbound_messages_external_identity"] == (
        "workspace_id",
        "environment",
        "provider",
        "provider_account_reference",
        "provider_message_id",
    )
    assert message_foreign_keys["fk_inbound_messages_scoped_event"]["constrained_columns"] == [
        "workspace_id",
        "environment",
        "provider",
        "provider_account_reference",
        "inbound_event_id",
    ]
    assert "ix_inbound_events_workspace_processing_due" in event_indexes
    assert "ix_inbound_messages_workspace_processing" in message_indexes


def test_valid_event_and_message_preserve_relationship_and_explicit_states(database):
    _engine, db = database
    workspace = create_workspace(db, "Inbound")
    inbound_event = create_event(db, workspace, "valid")
    inbound_message = InboundMessage(**message_values(inbound_event, "valid"))
    db.add(inbound_message)
    db.commit()

    assert inbound_event.processing_state == "pending"
    assert inbound_event.attempt_count == 0
    assert inbound_message.processing_state == "pending"
    assert inbound_message.inbound_event is inbound_event
    assert inbound_event.messages == [inbound_message]


def test_event_external_identity_is_deduplicated_per_scope(database):
    _engine, db = database
    workspace = create_workspace(db, "Event dedupe")
    values = event_values(workspace.id, "duplicate")
    db.add(InboundEvent(**values))
    db.commit()
    db.add(InboundEvent(**values))

    with pytest.raises(IntegrityError):
        db.commit()
    db.rollback()

    assert len(db.scalars(select(InboundEvent)).all()) == 1


def test_message_external_identity_is_deduplicated_per_scope(database):
    _engine, db = database
    workspace = create_workspace(db, "Message dedupe")
    inbound_event = create_event(db, workspace, "message-dedupe")
    values = message_values(inbound_event, "duplicate")
    db.add(InboundMessage(**values))
    db.commit()
    db.add(InboundMessage(**values))

    with pytest.raises(IntegrityError):
        db.commit()
    db.rollback()

    assert len(db.scalars(select(InboundMessage)).all()) == 1


@pytest.mark.parametrize(
    ("field", "value"),
    (
        ("environment", "unknown"),
        ("provider", " "),
        ("provider_event_id", ""),
        ("authenticity_result", "trusted"),
        ("payload_fingerprint", "short"),
        ("attempt_count", -1),
    ),
)
def test_invalid_event_identity_and_state_are_rejected(database, field, value):
    _engine, db = database
    workspace = create_workspace(db, f"Invalid event {field}")
    db.add(InboundEvent(**event_values(workspace.id, field, **{field: value})))

    with pytest.raises(IntegrityError):
        db.commit()
    db.rollback()


@pytest.mark.parametrize(
    ("field", "value"),
    (
        ("provider_message_id", " "),
        ("channel", ""),
        ("sender_external_id", " "),
        ("content_fingerprint", "short"),
        ("processing_state", "read"),
        ("processing_version", ""),
    ),
)
def test_invalid_message_identity_and_state_are_rejected(database, field, value):
    _engine, db = database
    workspace = create_workspace(db, f"Invalid message {field}")
    inbound_event = create_event(db, workspace, field)
    db.add(InboundMessage(**message_values(inbound_event, field, **{field: value})))

    with pytest.raises(IntegrityError):
        db.commit()
    db.rollback()


def test_processing_bundles_are_fail_closed(database):
    _engine, db = database
    workspace = create_workspace(db, "Processing bundles")
    inbound_event = InboundEvent(
        **event_values(
            workspace.id,
            "invalid-bundle",
            processing_state="processed",
            processed_at=None,
        )
    )
    db.add(inbound_event)

    with pytest.raises(IntegrityError):
        db.commit()
    db.rollback()

    valid_event = create_event(db, workspace, "message-bundle")
    db.add(
        InboundMessage(
            **message_values(
                valid_event,
                "invalid-bundle",
                processing_state="pending",
                processed_at=now_utc(),
            )
        )
    )
    with pytest.raises(IntegrityError):
        db.commit()
    db.rollback()


@pytest.mark.parametrize(
    ("scope_field", "scope_value"),
    (
        ("workspace_id", 2),
        ("environment", "production"),
        ("provider", "other-provider"),
        ("provider_account_reference", "other-account"),
    ),
)
def test_message_cannot_reference_event_from_different_scope(
    database,
    scope_field,
    scope_value,
):
    _engine, db = database
    workspace = create_workspace(db, "Scoped event")
    if scope_field == "workspace_id":
        create_workspace(db, "Other workspace")
    inbound_event = create_event(db, workspace, f"scope-{scope_field}")
    db.add(
        InboundMessage(
            **message_values(
                inbound_event,
                f"scope-{scope_field}",
                **{scope_field: scope_value},
            )
        )
    )

    with pytest.raises(IntegrityError):
        db.commit()
    db.rollback()


def test_caller_rollback_leaves_no_inbound_rows(database):
    _engine, db = database
    workspace = create_workspace(db, "Rollback")
    inbound_event = InboundEvent(**event_values(workspace.id, "rollback"))
    db.add(inbound_event)
    db.flush()
    db.add(InboundMessage(**message_values(inbound_event, "rollback")))
    db.flush()
    db.rollback()

    assert db.scalar(select(InboundEvent.id)) is None
    assert db.scalar(select(InboundMessage.id)) is None


def test_legacy_message_log_remains_independent(database):
    _engine, db = database

    assert db.scalar(select(MessageLog.id)) is None
    assert not hasattr(MessageLog, "workspace_id")
    assert not hasattr(MessageLog, "inbound_event_id")


def test_valid_retryable_and_processed_bundles_are_accepted(database):
    _engine, db = database
    workspace = create_workspace(db, "Valid states")
    retry_at = now_utc() + timedelta(minutes=5)
    retryable = InboundEvent(
        **event_values(
            workspace.id,
            "retryable",
            processing_state="retryable_failed",
            attempt_count=1,
            next_attempt_at=retry_at,
            last_failure_code="transient_database_error",
        )
    )
    db.add(retryable)
    db.commit()

    processed_at = now_utc()
    processed = InboundEvent(
        **event_values(
            workspace.id,
            "processed",
            processing_state="processed",
            processed_at=processed_at,
        )
    )
    db.add(processed)
    db.commit()

    assert retryable.next_attempt_at == retry_at
    assert processed.processed_at == processed_at
