import os
from queue import Queue
from threading import Event, Thread
from uuid import uuid4

import pytest
from sqlalchemy import func, select, update
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import sessionmaker

from app.models.outbound_dispatch_attempt import OutboundDispatchAttempt
from app.services.send_time_revalidation_service import (
    FencedSendTimeRevalidationService,
    SendTimeRevalidationDisposition,
    SendTimeRevalidationService,
)
from app.tests.test_delivery_preparation_postgresql import (  # noqa: F401
    isolated_postgresql,
    postgresql_head,
)
from app.tests.test_send_time_revalidation_service import (
    create_dispatch_graph,
    dispatch_context,
    dispatch_evidence,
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
    reason="Send-time revalidation tests require an explicit disposable database URL.",
)


def session_factory(engine):
    return sessionmaker(
        bind=engine,
        autoflush=False,
        expire_on_commit=False,
        future=True,
    )


def create_postgresql_dispatch(engine, suffix):
    with session_factory(engine)() as db:
        current_time = to_utc(db.scalar(select(func.clock_timestamp())))
        graph = create_dispatch_graph(
            db,
            suffix,
            current_time=current_time,
            lease_seconds=30,
        )
        context = dispatch_context(*graph)
        evidence = dispatch_evidence(db, context, current_time)
        owner = graph[-1].dispatch_owner
        attempt_id = graph[-1].id
    return current_time, context, evidence, owner, attempt_id


def test_postgresql_fenced_decision_commits_once(postgresql_head):
    current_time, context, evidence, owner, attempt_id = create_postgresql_dispatch(
        postgresql_head,
        "901",
    )
    with session_factory(postgresql_head)() as db:
        result = FencedSendTimeRevalidationService(db).evaluate_and_record(
            context=context,
            evidence_result=evidence,
            evaluated_at=current_time,
            dispatch_owner=owner,
        )
        assert result.recorded
        db.commit()

    with session_factory(postgresql_head)() as db:
        attempt = db.get(OutboundDispatchAttempt, attempt_id)
        assert attempt.revalidation_decision == "passed"
        assert attempt.revalidation_primary_reason == "send_time_revalidation_passed"
        assert attempt.provider_outcome == "not_started"

        repeated = FencedSendTimeRevalidationService(db).evaluate_and_record(
            context=context,
            evidence_result=evidence,
            evaluated_at=current_time,
            dispatch_owner=owner,
        )
        assert repeated.disposition is SendTimeRevalidationDisposition.DECISION_ALREADY_RECORDED


def test_postgresql_caller_rollback_removes_decision(postgresql_head):
    current_time, context, evidence, owner, attempt_id = create_postgresql_dispatch(
        postgresql_head,
        "902",
    )
    with session_factory(postgresql_head)() as db:
        result = FencedSendTimeRevalidationService(db).evaluate_and_record(
            context=context,
            evidence_result=evidence,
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


def test_postgresql_row_lock_blocks_competing_fence_mutation(postgresql_head):
    current_time, context, evidence, owner, attempt_id = create_postgresql_dispatch(
        postgresql_head,
        "903",
    )
    evaluator_started = Event()
    release_evaluator = Event()
    outcomes = Queue()

    class BlockingEvaluator:
        def evaluate(self, inner_context, inner_evidence, evaluated_at):
            evaluator_started.set()
            if not release_evaluator.wait(timeout=5):
                raise RuntimeError("Timed out waiting for PostgreSQL contention test.")
            return SendTimeRevalidationService().evaluate(
                inner_context,
                inner_evidence,
                evaluated_at,
            )

    def record_decision():
        try:
            with session_factory(postgresql_head)() as db:
                result = FencedSendTimeRevalidationService(
                    db,
                    evaluator=BlockingEvaluator(),
                ).evaluate_and_record(
                    context=context,
                    evidence_result=evidence,
                    evaluated_at=current_time,
                    dispatch_owner=owner,
                )
                db.commit()
                outcomes.put(result)
        except Exception as error:
            outcomes.put(error)

    worker = Thread(target=record_decision, daemon=True)
    worker.start()
    if not evaluator_started.wait(timeout=5):
        release_evaluator.set()
        worker.join(timeout=5)
        outcome = outcomes.get_nowait()
        if isinstance(outcome, Exception):
            raise outcome
        pytest.fail(f"Worker stopped before evaluator: {outcome.disposition.value}")
    try:
        with session_factory(postgresql_head)() as competing:
            competing.execute(
                select(func.set_config("lock_timeout", "250ms", True))
            ).scalar_one()
            with pytest.raises(OperationalError):
                competing.execute(
                    update(OutboundDispatchAttempt)
                    .where(OutboundDispatchAttempt.id == attempt_id)
                    .values(dispatch_token=str(uuid4()))
                )
            competing.rollback()
    finally:
        release_evaluator.set()
        worker.join(timeout=5)

    assert not worker.is_alive()
    outcome = outcomes.get_nowait()
    if isinstance(outcome, Exception):
        raise outcome
    assert outcome.recorded

    with session_factory(postgresql_head)() as db:
        attempt = db.get(OutboundDispatchAttempt, attempt_id)
        assert attempt.dispatch_token == context.dispatch_token
        assert attempt.revalidation_decision == "passed"


def test_postgresql_conditional_update_detects_fence_loss(postgresql_head):
    current_time, context, evidence, owner, attempt_id = create_postgresql_dispatch(
        postgresql_head,
        "904",
    )

    class StaleEvaluator:
        def __init__(self, db):
            self.db = db

        def evaluate(self, inner_context, inner_evidence, evaluated_at):
            self.db.execute(
                update(OutboundDispatchAttempt)
                .where(OutboundDispatchAttempt.id == attempt_id)
                .values(dispatch_token=str(uuid4()))
            )
            return SendTimeRevalidationService().evaluate(
                inner_context,
                inner_evidence,
                evaluated_at,
            )

    with session_factory(postgresql_head)() as db:
        result = FencedSendTimeRevalidationService(
            db,
            evaluator=StaleEvaluator(db),
        ).evaluate_and_record(
            context=context,
            evidence_result=evidence,
            evaluated_at=current_time,
            dispatch_owner=owner,
        )

        assert result.disposition is SendTimeRevalidationDisposition.FENCE_LOST
        assert db.scalar(
            select(OutboundDispatchAttempt.revalidation_decision).where(
                OutboundDispatchAttempt.id == attempt_id
            )
        ) is None
        db.rollback()
