from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
import os
from threading import Event
import time

import pytest
from sqlalchemy import func, select, text
from sqlalchemy.orm import sessionmaker

from app.models.outbound_message import OutboundMessage
from app.models.reminder_job import ReminderJob
from app.services.delivery_preparation_composition import create_delivery_preparation_service
from app.services.delivery_preparation_service import (
    DeliveryPreparationDecision,
    DeliveryPreparationReason,
    DeliveryPreparationRollbackRequired,
)
from app.tests.test_delivery_preparation_integration import (
    OWNER,
    TOKEN,
    TrackingSession,
    StaticPreparationGuardEvidenceResolver,
    add_opt_out,
    assert_outbox_snapshot,
    create_graph,
    prepare,
)
from app.tests.test_delivery_preparation_postgresql import (  # noqa: F401
    isolated_postgresql,
    postgresql_head,
)
from app.utils.datetime_utils import to_utc


POSTGRESQL_URL = os.getenv("DELIVERY_PREPARATION_POSTGRESQL_URL")
POSTGRESQL_REQUIRED = os.getenv("REQUIRE_DELIVERY_PREPARATION_POSTGRESQL") == "1"

if POSTGRESQL_REQUIRED and not POSTGRESQL_URL:
    raise RuntimeError(
        "REQUIRE_DELIVERY_PREPARATION_POSTGRESQL=1 requires DELIVERY_PREPARATION_POSTGRESQL_URL."
    )

pytestmark = pytest.mark.skipif(
    not POSTGRESQL_URL,
    reason="Delivery preparation integration requires an explicit disposable PostgreSQL URL.",
)


def session_factory(engine):
    return sessionmaker(
        bind=engine,
        class_=TrackingSession,
        autoflush=True,
        expire_on_commit=False,
        future=True,
    )


def database_now(db):
    return to_utc(db.scalar(select(func.clock_timestamp())))


def create_pg_graph(db, suffix: str, **kwargs):
    evaluated_at = database_now(db)
    return create_graph(db, suffix, evaluated_at=evaluated_at, **kwargs)


def build_pg_service(db):
    return create_delivery_preparation_service(
        db,
        eligibility_max_age=timedelta(minutes=5),
        template_provider_status_max_age=timedelta(hours=1),
        minimum_remaining_lease=timedelta(minutes=1),
        dispatch_max_attempts=4,
        sqlite_clock=lambda: pytest.fail("SQLite clock used on PostgreSQL"),
        guard_evidence_resolver=StaticPreparationGuardEvidenceResolver(),
    )


def configure_transaction(db):
    db.execute(text("SET LOCAL lock_timeout = '8s'"))
    db.execute(text("SET LOCAL statement_timeout = '15s'"))


def test_postgresql_real_happy_path_uses_database_clock_and_no_internal_commit(postgresql_head):
    session_local = session_factory(postgresql_head)
    with session_local() as db:
        graph = create_pg_graph(db, "pg-happy")
        configure_transaction(db)
        result = prepare(build_pg_service(db), graph)
        outbound = db.get(OutboundMessage, result.outbound_message_id)
        db.refresh(graph.job)

        assert result.disposition is DeliveryPreparationDecision.PREPARED
        assert result.evaluated_at >= graph.evaluated_at
        assert result.evaluated_at.utcoffset() == timedelta(0)
        assert_outbox_snapshot(outbound, graph, expected_evaluated_at=result.evaluated_at)
        assert graph.job.status == "sent_to_outbox"
        assert graph.job.attempt_count == 1
        assert graph.job.lock_token is None
        assert db.commit_calls == db.rollback_calls == db.close_calls == 0
        job_id = graph.job.id
        db.commit()

    with session_local() as verification:
        assert verification.get(ReminderJob, job_id).status == "sent_to_outbox"
        assert verification.scalar(select(func.count()).select_from(OutboundMessage)) == 1


def test_postgresql_prepared_rollback_restores_claim_and_removes_outbox(postgresql_head):
    session_local = session_factory(postgresql_head)
    with session_local() as db:
        graph = create_pg_graph(db, "pg-rollback")
        job_id = graph.job.id
        assert prepare(build_pg_service(db), graph).disposition is DeliveryPreparationDecision.PREPARED
        db.rollback()

    with session_local() as verification:
        job = verification.get(ReminderJob, job_id)
        assert job.status == "locked"
        assert job.lock_token == TOKEN
        assert verification.scalar(select(func.count()).select_from(OutboundMessage)) == 0


def test_postgresql_real_blocked_and_indeterminate_paths_preserve_contract(postgresql_head):
    session_local = session_factory(postgresql_head)
    with session_local() as db:
        blocked = create_pg_graph(db, "pg-blocked")
        add_opt_out(db, blocked)
        blocked_result = prepare(build_pg_service(db), blocked)
        assert blocked_result.disposition is DeliveryPreparationDecision.BLOCKED
        db.rollback()

        stale_now = database_now(db)
        stale = create_graph(
            db,
            "pg-stale",
            evaluated_at=stale_now,
            template_last_synced_at=stale_now - timedelta(hours=2),
        )
        stale_job_id = stale.job.id
        with pytest.raises(DeliveryPreparationRollbackRequired) as error:
            prepare(build_pg_service(db), stale)
        assert error.value.result.disposition is DeliveryPreparationDecision.INDETERMINATE
        assert error.value.result.primary_reason is DeliveryPreparationReason.ELIGIBILITY_INDETERMINATE
        db.rollback()

    with session_local() as verification:
        assert verification.get(ReminderJob, stale_job_id).status == "locked"
        assert verification.scalar(
            select(func.count()).select_from(OutboundMessage).where(
                OutboundMessage.reminder_job_id == stale_job_id
            )
        ) == 0


def test_postgresql_already_prepared_and_binding_conflict_fail_closed(postgresql_head):
    session_local = session_factory(postgresql_head)
    with session_local() as db:
        graph = create_pg_graph(db, "pg-already")
        first = prepare(build_pg_service(db), graph)
        db.commit()

        second = prepare(build_pg_service(db), graph)
        assert second.disposition is DeliveryPreparationDecision.ALREADY_PREPARED
        assert second.outbound_message_id == first.outbound_message_id
        db.rollback()

        outbound = db.get(OutboundMessage, first.outbound_message_id)
        outbound.provider_route_key = "different-route"
        db.commit()
        with pytest.raises(DeliveryPreparationRollbackRequired) as error:
            prepare(build_pg_service(db), graph)
        assert error.value.result.disposition is DeliveryPreparationDecision.INVALID_STATE
        assert error.value.result.primary_reason is DeliveryPreparationReason.OUTBOX_CONFLICT
        db.rollback()

        assert db.scalar(select(func.count()).select_from(OutboundMessage)) == 1


def test_postgresql_scope_environment_and_ownership_fail_without_outbox(postgresql_head):
    session_local = session_factory(postgresql_head)
    with session_local() as db:
        graph = create_pg_graph(db, "pg-scope")
        other = create_pg_graph(db, "pg-other")
        service = build_pg_service(db)

        invisible = service.prepare_claimed_job(
            workspace_id=other.workspace.id,
            job_id=graph.job.id,
            environment="staging",
            owner=OWNER,
            lock_token=TOKEN,
        )
        wrong_environment = service.prepare_claimed_job(
            workspace_id=graph.workspace.id,
            job_id=graph.job.id,
            environment="development",
            owner=OWNER,
            lock_token=TOKEN,
        )
        with pytest.raises(DeliveryPreparationRollbackRequired) as error:
            service.prepare_claimed_job(
                workspace_id=graph.workspace.id,
                job_id=graph.job.id,
                environment="staging",
                owner="other-worker",
                lock_token=TOKEN,
            )

        assert invisible.primary_reason is DeliveryPreparationReason.JOB_NOT_FOUND_OR_NOT_VISIBLE
        assert wrong_environment.primary_reason is DeliveryPreparationReason.JOB_NOT_FOUND_OR_NOT_VISIBLE
        assert error.value.result.disposition is DeliveryPreparationDecision.OWNERSHIP_LOST
        db.rollback()
        assert db.scalar(select(func.count()).select_from(OutboundMessage)) == 0


def test_postgresql_uncommitted_preparation_visibility_is_transactional(postgresql_head):
    session_local = session_factory(postgresql_head)
    with session_local() as setup:
        graph = create_pg_graph(setup, "pg-visibility")
        job_id = graph.job.id
        workspace_id = graph.workspace.id

    session_a = session_local()
    session_b = session_local()
    try:
        job_a = session_a.get(ReminderJob, job_id)
        graph_a = SimpleGraph(workspace_id, job_a)
        result = prepare(build_pg_service(session_a), graph_a)
        assert result.disposition is DeliveryPreparationDecision.PREPARED

        assert session_b.scalar(
            select(func.count()).select_from(OutboundMessage).where(
                OutboundMessage.reminder_job_id == job_id
            )
        ) == 0
        assert session_b.get(ReminderJob, job_id).status == "locked"

        session_a.commit()
        session_b.expire_all()
        assert session_b.scalar(
            select(func.count()).select_from(OutboundMessage).where(
                OutboundMessage.reminder_job_id == job_id
            )
        ) == 1
        assert session_b.get(ReminderJob, job_id).status == "sent_to_outbox"
    finally:
        session_a.close()
        session_b.close()


class SimpleGraph:
    def __init__(self, workspace_id: int, job: ReminderJob):
        self.workspace = type("WorkspaceRef", (), {"id": workspace_id})()
        self.job = job


def test_postgresql_real_composition_preserves_row_lock_serialization(postgresql_head):
    session_local = session_factory(postgresql_head)
    with session_local() as setup:
        graph = create_pg_graph(setup, "pg-row-lock")
        job_id = graph.job.id
        workspace_id = graph.workspace.id

    first_resolver_entered = Event()
    release_first = Event()
    second_resolver_entered = Event()

    def worker(first: bool):
        with session_local() as db:
            configure_transaction(db)
            job = db.get(ReminderJob, job_id)
            graph_ref = SimpleGraph(workspace_id, job)
            service = build_pg_service(db)
            original_resolve = service._context_resolver.resolve

            def notifying_resolve(**kwargs):
                if first:
                    first_resolver_entered.set()
                    assert release_first.wait(10)
                else:
                    second_resolver_entered.set()
                return original_resolve(**kwargs)

            service._context_resolver.resolve = notifying_resolve
            if not first:
                assert first_resolver_entered.wait(10)
            result = prepare(service, graph_ref)
            db.commit()
            return result.disposition

    with ThreadPoolExecutor(max_workers=2) as executor:
        first_future = executor.submit(worker, True)
        assert first_resolver_entered.wait(10)
        second_future = executor.submit(worker, False)
        time.sleep(0.3)
        assert not second_resolver_entered.is_set()
        release_first.set()
        first_result = first_future.result(timeout=20)
        second_result = second_future.result(timeout=20)

    assert first_result is DeliveryPreparationDecision.PREPARED
    assert second_result is DeliveryPreparationDecision.ALREADY_PREPARED
    assert second_resolver_entered.is_set()
    with session_local() as verification:
        assert verification.scalar(
            select(func.count()).select_from(OutboundMessage).where(
                OutboundMessage.reminder_job_id == job_id
            )
        ) == 1
