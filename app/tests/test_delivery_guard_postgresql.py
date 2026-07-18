import os
from datetime import timedelta, timezone
from time import perf_counter

import pytest
from sqlalchemy import event, func, select, text, update
from sqlalchemy.orm import sessionmaker

from app.models.outbound_message import OutboundMessage
from app.models.reminder_job import ReminderJob
from app.models.workspace import Workspace
from app.services.delivery_guard import DeliveryGuardDecision, DeliveryGuardReason
from app.tests.test_delivery_guard import (
    EVALUATED_AT,
    context_for,
    create_claimed_job,
    eligibility_result,
    evidence_for,
    guard,
)
from app.tests.test_delivery_preparation_postgresql import (  # noqa: F401
    isolated_postgresql,
    postgresql_head,
)


POSTGRESQL_URL = os.getenv("DELIVERY_PREPARATION_POSTGRESQL_URL")
POSTGRESQL_REQUIRED = os.getenv("REQUIRE_DELIVERY_PREPARATION_POSTGRESQL") == "1"

if POSTGRESQL_REQUIRED and not POSTGRESQL_URL:
    raise RuntimeError(
        "REQUIRE_DELIVERY_PREPARATION_POSTGRESQL=1 requires DELIVERY_PREPARATION_POSTGRESQL_URL."
    )

pytestmark = pytest.mark.skipif(
    not POSTGRESQL_URL,
    reason="DeliveryGuard PostgreSQL safety requires explicit DELIVERY_PREPARATION_POSTGRESQL_URL.",
)


def test_postgresql_pass_tenant_isolation_and_read_only(postgresql_head):
    session_local = sessionmaker(bind=postgresql_head, expire_on_commit=False, future=True)
    with session_local() as db:
        workspace_a, job_a = create_claimed_job(db, workspace_name="Guard PG A")
        workspace_b, job_b = create_claimed_job(
            db,
            workspace_name="Guard PG B",
            destination="+15550138888",
        )
        before_jobs = db.scalar(select(func.count()).select_from(ReminderJob))
        before_outbox = db.scalar(select(func.count()).select_from(OutboundMessage))
        snapshot = (
            job_a.status,
            job_a.attempt_count,
            job_a.locked_at,
            job_a.locked_by,
            job_a.lock_token,
            job_a.lock_expires_at,
        )

        passed = guard(db).evaluate(context_for(workspace_a.id, job_a.id))
        hidden = guard(db).evaluate(
            context_for(
                workspace_a.id,
                job_b.id,
                eligibility_evidence=evidence_for(workspace_a.id),
            )
        )

        assert passed.decision is DeliveryGuardDecision.PASSED
        assert hidden.decision is DeliveryGuardDecision.INDETERMINATE
        assert hidden.primary_reason is DeliveryGuardReason.JOB_NOT_FOUND_OR_OUT_OF_SCOPE
        assert "+15550138888" not in repr(hidden)
        assert db.scalar(select(func.count()).select_from(ReminderJob)) == before_jobs
        assert db.scalar(select(func.count()).select_from(OutboundMessage)) == before_outbox
        assert (
            job_a.status,
            job_a.attempt_count,
            job_a.locked_at,
            job_a.locked_by,
            job_a.lock_token,
            job_a.lock_expires_at,
        ) == snapshot


def test_postgresql_timezone_equivalence_preserves_fixed_instant(postgresql_head):
    session_local = sessionmaker(bind=postgresql_head, expire_on_commit=False, future=True)
    with session_local() as db:
        workspace, job = create_claimed_job(db, workspace_name="Guard PG timezone")
        offset_result = eligibility_result(
            workspace_id=workspace.id,
            evaluated_at=EVALUATED_AT.astimezone(timezone(timedelta(hours=-3))),
        )
        context = context_for(
            workspace.id,
            job.id,
            eligibility_evidence=evidence_for(workspace.id, result=offset_result),
        )

        result = guard(db).evaluate(context)

        assert result.decision is DeliveryGuardDecision.PASSED
        assert result.evaluated_at == EVALUATED_AT
        assert result.evaluated_at.utcoffset() == timedelta(0)


def test_postgresql_guard_queries_do_not_request_row_locks(postgresql_head):
    session_local = sessionmaker(bind=postgresql_head, expire_on_commit=False, future=True)
    with session_local() as setup:
        workspace, job = create_claimed_job(setup, workspace_name="Guard PG no lock")
        workspace_id = workspace.id
        job_id = job.id

    statements = []

    @event.listens_for(postgresql_head, "before_cursor_execute")
    def capture(_connection, _cursor, statement, _parameters, _context, _executemany):
        statements.append(statement.upper())

    try:
        with session_local() as reader, session_local() as writer:
            result = guard(reader).evaluate(context_for(workspace_id, job_id))
            writer.execute(text("SET LOCAL lock_timeout = '750ms'"))
            started = perf_counter()
            affected = writer.execute(
                update(ReminderJob)
                .where(ReminderJob.workspace_id == workspace_id, ReminderJob.id == job_id)
                .values(failure_reason="guard-pg-writer")
            ).rowcount
            writer.commit()
            elapsed = perf_counter() - started
            reader.rollback()
    finally:
        event.remove(postgresql_head, "before_cursor_execute", capture)

    assert result.decision is DeliveryGuardDecision.PASSED
    assert affected == 1
    assert elapsed < 0.75
    guard_selects = [statement for statement in statements if statement.lstrip().startswith("SELECT")]
    assert guard_selects
    assert not any(
        lock_clause in statement
        for statement in guard_selects
        for lock_clause in ("FOR UPDATE", "FOR NO KEY UPDATE", "FOR SHARE", "FOR KEY SHARE")
    )


def test_postgresql_read_committed_visibility_between_evaluations(postgresql_head):
    session_local = sessionmaker(bind=postgresql_head, expire_on_commit=False, future=True)
    with session_local() as setup:
        workspace, job = create_claimed_job(setup, workspace_name="Guard PG visibility")
        workspace_id = workspace.id
        job_id = job.id

    with session_local() as writer, session_local() as reader:
        writer.execute(
            update(ReminderJob)
            .where(ReminderJob.workspace_id == workspace_id, ReminderJob.id == job_id)
            .values(status="cancelled")
        )

        before_commit = guard(reader).evaluate(context_for(workspace_id, job_id))
        assert before_commit.decision is DeliveryGuardDecision.PASSED

        writer.commit()
        after_commit = guard(reader).evaluate(context_for(workspace_id, job_id))

        assert after_commit.decision is DeliveryGuardDecision.BLOCKED
        assert DeliveryGuardReason.JOB_CANCELLED in after_commit.reason_codes


def test_postgresql_guard_does_not_autoflush_caller_state(postgresql_head):
    session_local = sessionmaker(bind=postgresql_head, expire_on_commit=False, future=True)
    with session_local() as db:
        workspace, job = create_claimed_job(db, workspace_name="Guard PG autoflush")
        context = context_for(workspace.id, job.id)
        pending = Workspace(name="GUARD-PG-UNFLUSHED", type="personal")
        db.add(pending)
        flushes = []
        event.listen(db, "before_flush", lambda *args: flushes.append(True))

        result = guard(db).evaluate(context)

        assert result.decision is DeliveryGuardDecision.PASSED
        assert flushes == []
        assert pending in db.new
        assert pending.id is None
        db.rollback()
