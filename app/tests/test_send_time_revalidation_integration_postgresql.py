import os
from queue import Queue
from threading import Event, Thread
from uuid import uuid4

import pytest
from sqlalchemy import func, select, update
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import sessionmaker

from app.models.outbound_dispatch_attempt import OutboundDispatchAttempt
from app.services.send_time_guard_evidence_loader import (
    SendTimeComplianceEvidenceLoader,
    SendTimeDestinationPolicyEvidenceLoader,
    SendTimeGuardEvidenceLoader,
    SendTimeProviderCapabilityEvidenceLoader,
)
from app.services.send_time_revalidation_integration import (
    SendTimeRevalidationIntegrationService,
)
from app.services.send_time_revalidation_service import (
    FencedSendTimeRevalidationService,
    SendTimeRevalidationDisposition,
)
from app.tests.test_delivery_preparation_postgresql import (  # noqa: F401
    isolated_postgresql,
    postgresql_head,
)
from app.tests.test_send_time_guard_evidence_loader import StaticSource
from app.tests.test_send_time_revalidation_integration import (
    evidence_records,
    integration_service,
)
from app.tests.test_send_time_revalidation_service import (
    create_dispatch_graph,
    dispatch_context,
)
from app.utils.datetime_utils import to_utc


POSTGRESQL_URL = os.getenv("DELIVERY_PREPARATION_POSTGRESQL_URL")
POSTGRESQL_REQUIRED = os.getenv("REQUIRE_DELIVERY_PREPARATION_POSTGRESQL") == "1"

if POSTGRESQL_REQUIRED and not POSTGRESQL_URL:
    raise RuntimeError(
        "REQUIRE_DELIVERY_PREPARATION_POSTGRESQL=1 requires "
        "DELIVERY_PREPARATION_POSTGRESQL_URL."
    )

pytestmark = pytest.mark.skipif(
    not POSTGRESQL_URL,
    reason="Send-time integration safety requires an explicit disposable database URL.",
)


def session_factory(engine):
    return sessionmaker(
        bind=engine,
        autoflush=False,
        expire_on_commit=False,
        future=True,
    )


def create_postgresql_graph(engine, suffix):
    with session_factory(engine)() as db:
        current_time = to_utc(db.scalar(select(func.clock_timestamp())))
        values = create_dispatch_graph(
            db,
            suffix,
            current_time=current_time,
            lease_seconds=30,
        )
        return (
            current_time,
            dispatch_context(*values),
            values[-1].dispatch_owner,
            values[-1].id,
        )


def test_postgresql_real_components_commit_and_validate_same_attempt(postgresql_head):
    current_time, context, owner, attempt_id = create_postgresql_graph(
        postgresql_head,
        "1501",
    )
    with session_factory(postgresql_head)() as db:
        service = integration_service(db, context, evaluated_at=current_time)
        result = service.evaluate_and_record(
            context=context,
            evaluated_at=current_time,
            dispatch_owner=owner,
        )
        continuation = service.validate_continuation(
            context=context,
            dispatch_owner=owner,
        )
        assert result.recorded
        assert continuation.eligible
        db.commit()

    with session_factory(postgresql_head)() as db:
        attempt = db.get(OutboundDispatchAttempt, attempt_id)
        assert attempt.revalidation_decision == "passed"
        assert attempt.provider_outcome == "not_started"


def test_postgresql_integrated_rollback_removes_decision(postgresql_head):
    current_time, context, owner, attempt_id = create_postgresql_graph(
        postgresql_head,
        "1502",
    )
    with session_factory(postgresql_head)() as db:
        result = integration_service(db, context, evaluated_at=current_time).evaluate_and_record(
            context=context,
            evaluated_at=current_time,
            dispatch_owner=owner,
        )
        assert result.recorded
        db.rollback()

    with session_factory(postgresql_head)() as db:
        assert db.scalar(
            select(OutboundDispatchAttempt.revalidation_decision).where(
                OutboundDispatchAttempt.id == attempt_id
            )
        ) is None


def test_postgresql_token_change_during_evidence_load_loses_fence(postgresql_head):
    current_time, context, owner, attempt_id = create_postgresql_graph(
        postgresql_head,
        "1503",
    )
    records = evidence_records(context, current_time)
    source_started = Event()
    release_source = Event()
    outcomes = Queue()

    class BlockingSource(StaticSource):
        def load(self, *, db, context, evaluated_at):
            source_started.set()
            if not release_source.wait(timeout=5):
                raise RuntimeError("Timed out waiting for the TOCTOU test.")
            return super().load(db=db, context=context, evaluated_at=evaluated_at)

    def revalidate():
        try:
            with session_factory(postgresql_head)() as db:
                evidence_loader = SendTimeGuardEvidenceLoader(
                    compliance_loader=SendTimeComplianceEvidenceLoader(
                        db,
                        source=BlockingSource(records[0]),
                    ),
                    destination_loader=SendTimeDestinationPolicyEvidenceLoader(
                        db,
                        source=StaticSource(records[1]),
                    ),
                    provider_loader=SendTimeProviderCapabilityEvidenceLoader(
                        db,
                        source=StaticSource(records[2]),
                    ),
                )
                service = SendTimeRevalidationIntegrationService(
                    evidence_loader=evidence_loader,
                    fenced_revalidation=FencedSendTimeRevalidationService(db),
                )
                outcome = service.evaluate_and_record(
                    context=context,
                    evaluated_at=current_time,
                    dispatch_owner=owner,
                )
                db.rollback()
                outcomes.put(outcome)
        except Exception as error:
            outcomes.put(error)

    worker = Thread(target=revalidate, daemon=True)
    worker.start()
    assert source_started.wait(timeout=5)
    with session_factory(postgresql_head)() as competing:
        competing.execute(
            update(OutboundDispatchAttempt)
            .where(OutboundDispatchAttempt.id == attempt_id)
            .values(dispatch_token=str(uuid4()))
        )
        competing.commit()
    release_source.set()
    worker.join(timeout=5)

    assert not worker.is_alive()
    outcome = outcomes.get_nowait()
    if isinstance(outcome, Exception):
        raise outcome
    assert outcome.fenced_result.disposition is SendTimeRevalidationDisposition.OWNERSHIP_LOST
    with session_factory(postgresql_head)() as db:
        assert db.get(OutboundDispatchAttempt, attempt_id).revalidation_decision is None


def test_postgresql_final_validation_locks_fence_against_competing_worker(postgresql_head):
    current_time, context, owner, attempt_id = create_postgresql_graph(
        postgresql_head,
        "1504",
    )
    with session_factory(postgresql_head)() as db:
        result = integration_service(db, context, evaluated_at=current_time).evaluate_and_record(
            context=context,
            evaluated_at=current_time,
            dispatch_owner=owner,
        )
        assert result.recorded
        db.commit()

    validation_complete = Event()
    release_validator = Event()
    outcomes = Queue()

    def validate():
        try:
            with session_factory(postgresql_head)() as db:
                service = integration_service(db, context, evaluated_at=current_time)
                result = service.validate_continuation(
                    context=context,
                    dispatch_owner=owner,
                )
                validation_complete.set()
                if not release_validator.wait(timeout=5):
                    raise RuntimeError("Timed out holding the continuation fence.")
                db.rollback()
                outcomes.put(result)
        except Exception as error:
            outcomes.put(error)

    worker = Thread(target=validate, daemon=True)
    worker.start()
    assert validation_complete.wait(timeout=5)
    try:
        with session_factory(postgresql_head)() as competing:
            competing.execute(select(func.set_config("lock_timeout", "250ms", True))).scalar_one()
            with pytest.raises(OperationalError):
                competing.execute(
                    update(OutboundDispatchAttempt)
                    .where(OutboundDispatchAttempt.id == attempt_id)
                    .values(dispatch_token=str(uuid4()))
                )
            competing.rollback()
    finally:
        release_validator.set()
        worker.join(timeout=5)

    assert not worker.is_alive()
    outcome = outcomes.get_nowait()
    if isinstance(outcome, Exception):
        raise outcome
    assert outcome.eligible
