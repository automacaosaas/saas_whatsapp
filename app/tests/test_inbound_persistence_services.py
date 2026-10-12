from dataclasses import FrozenInstanceError, replace
from datetime import timedelta

import pytest
from sqlalchemy import create_engine, event, func, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, sessionmaker

import app.models  # noqa: F401
from app.core.database import Base
from app.models.inbound_event import InboundEvent
from app.models.inbound_message import InboundMessage
from app.models.workspace import Workspace
from app.services.inbound_event_persistence_service import (
    InboundEventPersistenceRequest,
    InboundEventPersistenceService,
    InboundPersistenceError,
    InboundPersistenceReason,
    InboundPersistenceStatus,
)
from app.services.inbound_message_persistence_service import (
    InboundMessagePersistenceRequest,
    InboundMessagePersistenceService,
)
from app.utils.datetime_utils import now_utc


@pytest.fixture
def database(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'inbound-a2.db'}", future=True)

    @event.listens_for(engine, "connect")
    def enable_foreign_keys(dbapi_connection, _connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    session_local = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False, future=True)
    Base.metadata.create_all(bind=engine)
    try:
        with session_local() as db:
            yield engine, session_local, db
    finally:
        engine.dispose()


def create_workspace(db: Session, name: str) -> Workspace:
    workspace = Workspace(name=name, type="personal")
    db.add(workspace)
    db.commit()
    return workspace


def event_request(workspace_id: int, suffix: str = "one", **changes) -> InboundEventPersistenceRequest:
    request = InboundEventPersistenceRequest(
        workspace_id=workspace_id,
        environment="staging",
        provider="meta",
        provider_account_reference="account-main",
        provider_event_id=f"event-{suffix}",
        event_kind="messages",
        schema_version="whatsapp-webhook-v1",
        authenticity_result="verified",
        received_at=now_utc(),
        provider_occurred_at=now_utc() - timedelta(seconds=1),
        payload_reference=f"vault://inbound/event-{suffix}",
        payload_fingerprint="a" * 64,
    )
    return replace(request, **changes)


def message_request(
    event_id: int,
    workspace_id: int,
    suffix: str = "one",
    **changes,
) -> InboundMessagePersistenceRequest:
    request = InboundMessagePersistenceRequest(
        workspace_id=workspace_id,
        environment="staging",
        provider="meta",
        provider_account_reference="account-main",
        inbound_event_id=event_id,
        provider_message_id=f"message-{suffix}",
        channel="whatsapp",
        sender_external_id="5511999999999",
        sender_identity_normalization_version="whatsapp-e164-v1",
        message_type="text",
        provider_occurred_at=now_utc() - timedelta(seconds=1),
        received_at=now_utc(),
        ordering_key="5511999999999",
        provider_sequence="sequence-one",
        content_reference=f"vault://inbound/message-{suffix}",
        content_fingerprint="b" * 64,
        processing_version="inbound-processing-v1",
    )
    return replace(request, **changes)


def persist_event(db: Session, request: InboundEventPersistenceRequest):
    return InboundEventPersistenceService(db).persist(request)


def persist_message(db: Session, request: InboundMessagePersistenceRequest):
    return InboundMessagePersistenceService(db).persist(request)


def test_services_persist_pending_rows_and_caller_rollback_is_atomic(database):
    _engine, session_local, db = database
    workspace = create_workspace(db, "Inbound rollback")

    event_result = persist_event(db, event_request(workspace.id))
    message_result = persist_message(
        db,
        message_request(event_result.inbound_event_id, workspace.id),
    )

    assert event_result.status is InboundPersistenceStatus.CREATED
    assert message_result.status is InboundPersistenceStatus.CREATED
    assert db.get(InboundEvent, event_result.inbound_event_id).processing_state == "pending"
    message = db.get(InboundMessage, message_result.inbound_message_id)
    assert message.processing_state == "pending"
    assert not hasattr(message, "read_at")
    assert not hasattr(message, "attended_at")

    db.rollback()
    with session_local() as observer:
        assert observer.scalar(select(func.count()).select_from(InboundEvent)) == 0
        assert observer.scalar(select(func.count()).select_from(InboundMessage)) == 0


def test_redelivery_reuses_canonical_rows_and_preserves_first_received_at(database):
    _engine, _session_local, db = database
    workspace = create_workspace(db, "Inbound idempotency")
    first_event_request = event_request(workspace.id)
    first_event = persist_event(db, first_event_request)
    first_message_request = message_request(first_event.inbound_event_id, workspace.id)
    first_message = persist_message(db, first_message_request)
    db.commit()

    repeated_event = persist_event(
        db,
        replace(first_event_request, received_at=first_event_request.received_at + timedelta(minutes=5)),
    )
    repeated_message = persist_message(
        db,
        replace(
            first_message_request,
            received_at=first_message_request.received_at + timedelta(minutes=5),
        ),
    )

    assert repeated_event.status is InboundPersistenceStatus.EXISTING
    assert repeated_event.inbound_event_id == first_event.inbound_event_id
    assert repeated_message.status is InboundPersistenceStatus.EXISTING
    assert repeated_message.inbound_message_id == first_message.inbound_message_id
    assert db.get(InboundEvent, first_event.inbound_event_id).received_at == first_event_request.received_at
    assert db.get(InboundMessage, first_message.inbound_message_id).received_at == (
        first_message_request.received_at
    )


@pytest.mark.parametrize(
    ("kind", "change", "reason"),
    (
        ("event", {"payload_fingerprint": "c" * 64}, InboundPersistenceReason.EVENT_IDENTITY_CONFLICT),
        ("message", {"content_fingerprint": "d" * 64}, InboundPersistenceReason.MESSAGE_IDENTITY_CONFLICT),
    ),
)
def test_identity_conflict_is_sanitized_and_session_remains_usable(database, kind, change, reason):
    _engine, _session_local, db = database
    workspace = create_workspace(db, "Inbound conflict")
    event_input = event_request(workspace.id)
    event_result = persist_event(db, event_input)
    message_input = message_request(event_result.inbound_event_id, workspace.id)
    if kind == "message":
        persist_message(db, message_input)
    db.commit()

    conflicting = replace(event_input if kind == "event" else message_input, **change)
    with pytest.raises(InboundPersistenceError) as captured:
        (persist_event if kind == "event" else persist_message)(db, conflicting)

    assert captured.value.reason is reason
    assert str(captured.value) == reason.value
    assert "vault://" not in repr(captured.value)
    assert "5511999999999" not in repr(captured.value)
    assert db.scalar(select(func.count()).select_from(Workspace)) == 1


def test_message_cannot_reference_event_outside_exact_scope(database):
    _engine, _session_local, db = database
    workspace_a = create_workspace(db, "Inbound A")
    workspace_b = create_workspace(db, "Inbound B")
    event_result = persist_event(db, event_request(workspace_a.id))
    db.commit()

    hidden_event_request = message_request(
        event_result.inbound_event_id,
        workspace_b.id,
        provider_message_id="message-cross-tenant",
    )
    with pytest.raises(InboundPersistenceError) as captured:
        persist_message(db, hidden_event_request)

    assert captured.value.reason is InboundPersistenceReason.EVENT_NOT_FOUND_OR_NOT_VISIBLE
    assert db.scalar(select(func.count()).select_from(InboundMessage)) == 0


def test_event_requires_visible_workspace(database):
    _engine, _session_local, db = database
    with pytest.raises(InboundPersistenceError) as captured:
        persist_event(db, event_request(999))
    assert captured.value.reason is InboundPersistenceReason.WORKSPACE_NOT_FOUND_OR_NOT_VISIBLE


def test_equal_external_ids_are_isolated_by_workspace_and_environment(database):
    _engine, _session_local, db = database
    workspace_a = create_workspace(db, "Tenant A")
    workspace_b = create_workspace(db, "Tenant B")
    request_a = event_request(workspace_a.id, provider_event_id="shared-event")
    request_b = replace(request_a, workspace_id=workspace_b.id)
    request_dev = replace(request_a, environment="development")

    results = [persist_event(db, item) for item in (request_a, request_b, request_dev)]
    db.commit()

    assert len({result.inbound_event_id for result in results}) == 3
    assert db.scalar(select(func.count()).select_from(InboundEvent)) == 3


def test_message_conflict_can_be_rolled_back_with_new_event_without_partial_row(database):
    _engine, _session_local, db = database
    workspace = create_workspace(db, "Inbound atomic")
    original_event = persist_event(db, event_request(workspace.id, "original"))
    original_message = message_request(original_event.inbound_event_id, workspace.id, "shared")
    persist_message(db, original_message)
    db.commit()

    new_event = persist_event(db, event_request(workspace.id, "new"))
    conflicting_message = replace(original_message, inbound_event_id=new_event.inbound_event_id)
    with pytest.raises(InboundPersistenceError) as captured:
        persist_message(db, conflicting_message)
    assert captured.value.reason is InboundPersistenceReason.MESSAGE_IDENTITY_CONFLICT

    db.rollback()
    assert db.scalar(select(func.count()).select_from(InboundEvent)) == 1
    assert db.scalar(select(func.count()).select_from(InboundMessage)) == 1


def test_requests_are_immutable_and_hide_sensitive_values(database):
    _engine, _session_local, db = database
    workspace = create_workspace(db, "Inbound repr")
    event_input = event_request(workspace.id)
    event_result = persist_event(db, event_input)
    message_input = message_request(event_result.inbound_event_id, workspace.id)

    for rendered in (repr(event_input), repr(message_input)):
        assert "account-main" not in rendered
        assert "5511999999999" not in rendered
        assert "vault://" not in rendered
        assert "event-one" not in rendered
        assert "message-one" not in rendered
    with pytest.raises(FrozenInstanceError):
        event_input.environment = "production"


@pytest.mark.parametrize(
    "invalid_request",
    (
        lambda request: replace(request, workspace_id=0),
        lambda request: replace(request, environment="unknown"),
        lambda request: replace(request, provider=" "),
        lambda request: replace(request, received_at=request.received_at.replace(tzinfo=None)),
        lambda request: replace(request, payload_fingerprint="not-a-sha256"),
    ),
)
def test_event_request_validation_fails_closed(database, invalid_request):
    _engine, _session_local, db = database
    workspace = create_workspace(db, "Inbound validation")
    with pytest.raises(InboundPersistenceError) as captured:
        persist_event(db, invalid_request(event_request(workspace.id)))
    assert captured.value.reason is InboundPersistenceReason.INVALID_REQUEST


def test_duplicate_lookup_does_not_autoflush_unrelated_caller_state(database):
    _engine, _session_local, db = database
    workspace = create_workspace(db, "Inbound no autoflush")
    request = event_request(workspace.id)
    created = persist_event(db, request)
    db.commit()
    invalid_pending_workspace = Workspace(name="Invalid pending", type="invalid")
    db.add(invalid_pending_workspace)

    existing = persist_event(db, request)

    assert existing.status is InboundPersistenceStatus.EXISTING
    assert existing.inbound_event_id == created.inbound_event_id
    assert invalid_pending_workspace in db.new
    db.expunge(invalid_pending_workspace)


def test_database_failure_is_sanitized_without_sensitive_query_details(database, monkeypatch):
    _engine, _session_local, db = database
    workspace = create_workspace(db, "Inbound sanitized failure")
    service = InboundEventPersistenceService(db)
    monkeypatch.setattr(
        service,
        "_load_existing",
        lambda _request: (_ for _ in ()).throw(SQLAlchemyError("secret-token vault://payload")),
    )

    with pytest.raises(InboundPersistenceError) as captured:
        service.persist(event_request(workspace.id))

    assert captured.value.reason is InboundPersistenceReason.PERSISTENCE_REJECTED
    assert str(captured.value) == "persistence_rejected"
    assert "secret-token" not in repr(captured.value)
    assert "vault://payload" not in repr(captured.value)
