import os
from datetime import timedelta
from uuid import UUID

import pytest
from sqlalchemy import event, func, select
from sqlalchemy.orm import sessionmaker

from app.models.outbound_message import OutboundMessage
from app.models.reminder_job import ReminderJob
from app.services.reminder_job_claim_service import (
    ClaimFailureReason,
    ReminderJobClaimService,
)
from app.tests.test_delivery_preparation_postgresql import (  # noqa: F401
    isolated_postgresql,
    postgresql_head,
)
from app.tests.test_delivery_preparation_schema_foundation import (
    canonical_outbound_values,
    create_graph,
    create_job,
)
from app.utils.datetime_utils import now_utc


POSTGRESQL_URL = os.getenv("DELIVERY_PREPARATION_POSTGRESQL_URL")
POSTGRESQL_REQUIRED = os.getenv("REQUIRE_DELIVERY_PREPARATION_POSTGRESQL") == "1"

if POSTGRESQL_REQUIRED and not POSTGRESQL_URL:
    raise RuntimeError(
        "REQUIRE_DELIVERY_PREPARATION_POSTGRESQL=1 requires DELIVERY_PREPARATION_POSTGRESQL_URL."
    )

pytestmark = pytest.mark.skipif(
    not POSTGRESQL_URL,
    reason="PostgreSQL claim validation requires explicit DELIVERY_PREPARATION_POSTGRESQL_URL.",
)


class TokenSequence:
    def __init__(self, start: int = 1):
        self._next = start

    def __call__(self) -> str:
        token = str(UUID(int=self._next, version=4))
        self._next += 1
        return token


def create_due_postgresql_job(db, suffix: str, **overrides):
    workspace, event_model, recipient, rule = create_graph(db, suffix)
    job = create_job(
        db,
        workspace,
        event_model,
        recipient,
        rule,
        scheduled_for=overrides.pop("scheduled_for", now_utc() - timedelta(minutes=5)),
        environment=overrides.pop("environment", "staging"),
        attempt_count=overrides.pop("attempt_count", 0),
        max_attempts=overrides.pop("max_attempts", 3),
        idempotency_key=overrides.pop("idempotency_key", f"pg:claim:{suffix}"),
        **overrides,
    )
    return workspace, event_model, recipient, rule, job


def service(db, start: int = 1):
    def sqlite_clock_must_not_run():
        raise AssertionError("PostgreSQL claims must use the database clock.")

    return ReminderJobClaimService(
        db,
        token_generator=TokenSequence(start),
        sqlite_clock=sqlite_clock_must_not_run,
    )


def test_postgresql_individual_claim_uses_database_clock_and_external_transaction(postgresql_head):
    session_local = sessionmaker(bind=postgresql_head, expire_on_commit=False, future=True)
    with session_local() as db:
        workspace, _event, _recipient, _rule, job = create_due_postgresql_job(db, "individual")
        claim_service = service(db)
        result = claim_service.claim_job(
            workspace_id=workspace.id,
            job_id=job.id,
            environment="staging",
            owner="pg-worker-a",
            lease_duration=timedelta(seconds=60),
        )
        transaction_now = db.scalar(select(func.transaction_timestamp()))

        assert result.claimed
        assert result.claimed_job.locked_at == transaction_now
        assert result.claimed_job.lock_expires_at - result.claimed_job.locked_at == timedelta(seconds=60)
        assert result.claimed_job.attempt_count == 1
        db.rollback()

        rolled_back = db.get(ReminderJob, job.id)
        assert rolled_back.status == "pending"
        assert rolled_back.attempt_count == 0
        assert rolled_back.lock_token is None

        committed = claim_service.claim_job(
            workspace_id=workspace.id,
            job_id=job.id,
            environment="staging",
            owner="pg-worker-a",
            lease_duration=timedelta(seconds=60),
        )
        db.commit()
        db.expire_all()
        saved = db.get(ReminderJob, job.id)
        assert saved.lock_token == committed.claimed_job.lock_token
        assert saved.attempt_count == 1


def test_postgresql_batch_uses_skip_locked_order_and_individual_tokens(postgresql_head):
    session_local = sessionmaker(bind=postgresql_head, expire_on_commit=False, future=True)
    with session_local() as db:
        workspace, event_model, recipient, rule = create_graph(db, "batch")
        scheduled_times = (
            now_utc() - timedelta(minutes=3),
            now_utc() - timedelta(minutes=2),
            now_utc() - timedelta(minutes=1),
        )
        jobs = [
            create_job(
                db,
                workspace,
                event_model,
                recipient,
                rule,
                scheduled_for=scheduled_for,
                environment="staging",
                attempt_count=0,
                max_attempts=3,
                idempotency_key=f"pg:claim:batch:{index}",
            )
            for index, scheduled_for in enumerate(scheduled_times, start=1)
        ]
        statements: list[str] = []

        @event.listens_for(postgresql_head, "before_cursor_execute")
        def capture_statement(_connection, _cursor, statement, _parameters, _context, _executemany):
            statements.append(statement)

        try:
            result = service(db, 100).claim_due_jobs(
                workspace_id=workspace.id,
                environment="staging",
                owner="pg-worker-batch",
                lease_duration=timedelta(seconds=60),
                limit=3,
            )
        finally:
            event.remove(postgresql_head, "before_cursor_execute", capture_statement)

        assert [item.job_id for item in result.claims] == [job.id for job in jobs]
        assert len({item.lock_token for item in result.claims}) == 3
        assert [item.attempt_count for item in result.claims] == [1, 1, 1]
        assert any("FOR UPDATE SKIP LOCKED" in statement.upper() for statement in statements)
        assert db.query(OutboundMessage).count() == 0
        db.commit()


def test_postgresql_renew_and_release_preserve_attempts(postgresql_head):
    session_local = sessionmaker(bind=postgresql_head, expire_on_commit=False, future=True)
    with session_local() as db:
        workspace, _event, _recipient, _rule, job = create_due_postgresql_job(db, "renew-release")
        claim_service = service(db, 200)
        acquired = claim_service.claim_job(
            workspace_id=workspace.id,
            job_id=job.id,
            environment="staging",
            owner="pg-worker",
            lease_duration=timedelta(seconds=15),
        )
        db.commit()

        renewed = claim_service.renew_claim(
            workspace_id=workspace.id,
            job_id=job.id,
            environment="staging",
            owner="pg-worker",
            lock_token=acquired.claimed_job.lock_token,
            lease_duration=timedelta(seconds=60),
        )
        assert renewed.applied
        assert renewed.claimed_job.lock_token == acquired.claimed_job.lock_token
        assert renewed.claimed_job.attempt_count == 1
        db.commit()

        released = claim_service.release_claim(
            workspace_id=workspace.id,
            job_id=job.id,
            environment="staging",
            owner="pg-worker",
            lock_token=acquired.claimed_job.lock_token,
        )
        assert released.applied
        db.commit()
        db.expire_all()
        saved = db.get(ReminderJob, job.id)
        assert saved.status == "pending"
        assert saved.attempt_count == 1
        assert (saved.locked_at, saved.locked_by, saved.lock_token, saved.lock_expires_at) == (
            None,
            None,
            None,
            None,
        )


def test_postgresql_expired_lease_is_reclaimed_and_old_token_loses_ownership(postgresql_head):
    session_local = sessionmaker(bind=postgresql_head, expire_on_commit=False, future=True)
    with session_local() as db:
        old_token = str(UUID(int=300, version=4))
        workspace, _event, _recipient, _rule, job = create_due_postgresql_job(
            db,
            "reclaim",
            status="locked",
            locked_at=now_utc() - timedelta(minutes=2),
            locked_by="pg-worker-old",
            lock_token=old_token,
            lock_expires_at=now_utc() - timedelta(minutes=1),
            attempt_count=1,
        )
        claim_service = service(db, 301)
        reclaimed = claim_service.claim_job(
            workspace_id=workspace.id,
            job_id=job.id,
            environment="staging",
            owner="pg-worker-new",
            lease_duration=timedelta(seconds=60),
        )
        assert reclaimed.claimed
        assert reclaimed.claimed_job.lock_token != old_token
        assert reclaimed.claimed_job.attempt_count == 2

        stale_release = claim_service.release_claim(
            workspace_id=workspace.id,
            job_id=job.id,
            environment="staging",
            owner="pg-worker-old",
            lock_token=old_token,
        )
        assert not stale_release.applied
        assert stale_release.reason is ClaimFailureReason.OWNERSHIP_LOST
        db.refresh(job)
        assert job.lock_token == reclaimed.claimed_job.lock_token
        assert job.attempt_count == 2


def test_postgresql_existing_outbox_blocks_claim_without_attempt_increment(postgresql_head):
    session_local = sessionmaker(bind=postgresql_head, expire_on_commit=False, future=True)
    with session_local() as db:
        workspace, _event, _recipient, _rule, job = create_due_postgresql_job(db, "outbox")
        db.add(OutboundMessage(**canonical_outbound_values(job, "pg:claim:outbox")))
        db.commit()

        result = service(db, 400).claim_job(
            workspace_id=workspace.id,
            job_id=job.id,
            environment="staging",
            owner="pg-worker",
            lease_duration=timedelta(seconds=60),
        )
        db.refresh(job)
        assert not result.claimed
        assert result.reason is ClaimFailureReason.ALREADY_PREPARED
        assert job.attempt_count == 0
        assert db.query(OutboundMessage).count() == 1
