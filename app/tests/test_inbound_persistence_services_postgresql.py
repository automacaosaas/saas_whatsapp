import os
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from threading import Barrier

import pytest
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import sessionmaker

from app.models.inbound_event import InboundEvent
from app.models.inbound_message import InboundMessage
from app.models.workspace import Workspace
from app.services.inbound_event_persistence_service import (
    InboundEventPersistenceService,
    InboundPersistenceError,
    InboundPersistenceReason,
    InboundPersistenceStatus,
)
from app.services.inbound_message_persistence_service import InboundMessagePersistenceService
from app.tests.test_delivery_preparation_postgresql import _run_alembic, isolated_postgresql
from app.tests.test_inbound_persistence_services import event_request, message_request


POSTGRESQL_REQUIRED = os.getenv("REQUIRE_DELIVERY_PREPARATION_POSTGRESQL") == "1"
POSTGRESQL_URL = os.getenv("DELIVERY_PREPARATION_POSTGRESQL_URL")

pytestmark = pytest.mark.skipif(
    not POSTGRESQL_URL,
    reason=(
        "PostgreSQL test database not configured. "
        "REQUIRE_DELIVERY_PREPARATION_POSTGRESQL=1 requires "
        "DELIVERY_PREPARATION_POSTGRESQL_URL."
        if POSTGRESQL_REQUIRED
        else "PostgreSQL test database not configured."
    ),
)


@pytest.fixture
def postgresql_head(isolated_postgresql):
    _run_alembic(isolated_postgresql.url, "upgrade", "head")
    engine = create_engine(isolated_postgresql.url, future=True)
    try:
        yield engine
    finally:
        engine.dispose()


def session_factory(engine):
    return sessionmaker(bind=engine, autoflush=False, expire_on_commit=False, future=True)


def create_workspace(engine, workspace_id: int, name: str) -> None:
    with session_factory(engine)() as db:
        db.add(Workspace(id=workspace_id, name=name, type="personal"))
        db.commit()


def test_postgresql_concurrent_event_redelivery_has_one_canonical_row(postgresql_head):
    create_workspace(postgresql_head, 1, "Concurrent event")
    barrier = Barrier(2, timeout=20)
    request = event_request(1, "concurrent")

    def worker(_index):
        with session_factory(postgresql_head)() as db:
            barrier.wait()
            result = InboundEventPersistenceService(db).persist(request)
            db.commit()
            return result.status, result.inbound_event_id

    with ThreadPoolExecutor(max_workers=2) as executor:
        outcomes = list(executor.map(worker, range(2)))

    assert sorted(status.value for status, _event_id in outcomes) == ["created", "existing"]
    assert len({event_id for _status, event_id in outcomes}) == 1
    with session_factory(postgresql_head)() as db:
        assert db.scalar(select(func.count()).select_from(InboundEvent)) == 1


def test_postgresql_concurrent_message_redelivery_has_one_canonical_row(postgresql_head):
    create_workspace(postgresql_head, 1, "Concurrent message")
    with session_factory(postgresql_head)() as db:
        event_result = InboundEventPersistenceService(db).persist(event_request(1, "message-parent"))
        db.commit()
    request = message_request(event_result.inbound_event_id, 1, "concurrent")
    barrier = Barrier(2, timeout=20)

    def worker(_index):
        with session_factory(postgresql_head)() as db:
            barrier.wait()
            result = InboundMessagePersistenceService(db).persist(request)
            db.commit()
            return result.status, result.inbound_message_id

    with ThreadPoolExecutor(max_workers=2) as executor:
        outcomes = list(executor.map(worker, range(2)))

    assert sorted(status.value for status, _message_id in outcomes) == ["created", "existing"]
    assert len({message_id for _status, message_id in outcomes}) == 1
    with session_factory(postgresql_head)() as db:
        assert db.scalar(select(func.count()).select_from(InboundMessage)) == 1


def test_postgresql_concurrent_conflicting_payload_fails_closed(postgresql_head):
    create_workspace(postgresql_head, 1, "Concurrent conflict")
    barrier = Barrier(2, timeout=20)
    requests = (
        event_request(1, "payload-conflict", payload_fingerprint="a" * 64),
        event_request(1, "payload-conflict", payload_fingerprint="b" * 64),
    )

    def worker(request):
        with session_factory(postgresql_head)() as db:
            barrier.wait()
            try:
                result = InboundEventPersistenceService(db).persist(request)
                db.commit()
                return result.status.value
            except InboundPersistenceError as error:
                db.rollback()
                return error.reason.value

    with ThreadPoolExecutor(max_workers=2) as executor:
        outcomes = list(executor.map(worker, requests))

    assert sorted(outcomes) == ["created", "event_identity_conflict"]
    with session_factory(postgresql_head)() as db:
        assert db.scalar(select(func.count()).select_from(InboundEvent)) == 1


def test_postgresql_scope_isolation_and_composite_event_integrity(postgresql_head):
    create_workspace(postgresql_head, 1, "Tenant A")
    create_workspace(postgresql_head, 2, "Tenant B")
    with session_factory(postgresql_head)() as db:
        request_a = event_request(1, provider_event_id="shared")
        event_a = InboundEventPersistenceService(db).persist(request_a)
        event_b = InboundEventPersistenceService(db).persist(replace(request_a, workspace_id=2))
        event_dev = InboundEventPersistenceService(db).persist(
            replace(request_a, environment="development")
        )
        db.commit()

        assert {event_a.status, event_b.status, event_dev.status} == {
            InboundPersistenceStatus.CREATED
        }
        with pytest.raises(InboundPersistenceError) as captured:
            InboundMessagePersistenceService(db).persist(
                message_request(event_a.inbound_event_id, 2, provider_message_id="cross-tenant")
            )
        assert captured.value.reason is InboundPersistenceReason.EVENT_NOT_FOUND_OR_NOT_VISIBLE


def test_postgresql_caller_rollback_leaves_no_partial_event_or_message(postgresql_head):
    create_workspace(postgresql_head, 1, "Caller rollback")
    with session_factory(postgresql_head)() as db:
        event_result = InboundEventPersistenceService(db).persist(event_request(1, "rollback"))
        InboundMessagePersistenceService(db).persist(
            message_request(event_result.inbound_event_id, 1, "rollback")
        )
        db.rollback()

    with session_factory(postgresql_head)() as db:
        assert db.scalar(select(func.count()).select_from(InboundEvent)) == 0
        assert db.scalar(select(func.count()).select_from(InboundMessage)) == 0
