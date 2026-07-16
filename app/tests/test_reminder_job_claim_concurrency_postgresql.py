import os
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from threading import Barrier, Event
from time import perf_counter
from uuid import UUID

import pytest
from sqlalchemy import func, select, text, update
from sqlalchemy.exc import OperationalError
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
    outbound_values,
)
from app.utils.datetime_utils import now_utc


POSTGRESQL_URL = os.getenv("DELIVERY_PREPARATION_POSTGRESQL_URL")
POSTGRESQL_REQUIRED = os.getenv("REQUIRE_DELIVERY_PREPARATION_POSTGRESQL") == "1"
LEASE_DURATION = timedelta(seconds=60)

if POSTGRESQL_REQUIRED and not POSTGRESQL_URL:
    raise RuntimeError(
        "REQUIRE_DELIVERY_PREPARATION_POSTGRESQL=1 requires DELIVERY_PREPARATION_POSTGRESQL_URL."
    )

pytestmark = pytest.mark.skipif(
    not POSTGRESQL_URL,
    reason="PostgreSQL claim concurrency requires explicit DELIVERY_PREPARATION_POSTGRESQL_URL.",
)


def claim_service(db, *, lock_timeout_seconds: int = 5) -> ReminderJobClaimService:
    def sqlite_clock_must_not_run():
        raise AssertionError("PostgreSQL concurrency tests must use the database clock.")

    return ReminderJobClaimService(
        db,
        sqlite_clock=sqlite_clock_must_not_run,
        lock_timeout=timedelta(seconds=lock_timeout_seconds),
    )


def create_due_job(db, suffix: str, **overrides):
    workspace, event_model, recipient, rule = create_graph(db, suffix)
    job = create_job(
        db,
        workspace,
        event_model,
        recipient,
        rule,
        scheduled_for=overrides.pop("scheduled_for", now_utc() - timedelta(minutes=10)),
        environment=overrides.pop("environment", "staging"),
        attempt_count=overrides.pop("attempt_count", 0),
        max_attempts=overrides.pop("max_attempts", 5),
        idempotency_key=overrides.pop("idempotency_key", f"pg:concurrency:{suffix}"),
        **overrides,
    )
    return workspace, event_model, recipient, rule, job


def create_jobs(db, suffix: str, count: int, **overrides):
    workspace, event_model, recipient, rule = create_graph(db, suffix)
    base_time = overrides.pop("base_time", now_utc() - timedelta(minutes=20))
    jobs = [
        create_job(
            db,
            workspace,
            event_model,
            recipient,
            rule,
            scheduled_for=base_time + timedelta(seconds=index),
            environment=overrides.get("environment", "staging"),
            attempt_count=overrides.get("attempt_count", 0),
            max_attempts=overrides.get("max_attempts", 5),
            idempotency_key=f"pg:concurrency:{suffix}:{index}",
            status=overrides.get("status", "pending"),
        )
        for index in range(count)
    ]
    return workspace, event_model, recipient, rule, jobs


def concurrent_results(worker_count: int, operation):
    barrier = Barrier(worker_count, timeout=20)

    def coordinated(index: int):
        barrier.wait()
        return operation(index)

    with ThreadPoolExecutor(max_workers=worker_count) as executor:
        futures = [executor.submit(coordinated, index) for index in range(worker_count)]
        return [future.result(timeout=30) for future in futures]


def persisted_job(session_local, job_id: int) -> ReminderJob:
    with session_local() as db:
        job = db.get(ReminderJob, job_id)
        assert job is not None
        return job


def test_concurrent_individual_claim_has_one_winner_and_one_attempt(postgresql_head):
    session_local = sessionmaker(bind=postgresql_head, expire_on_commit=False, future=True)
    with session_local() as db:
        workspace, _event, _recipient, _rule, job = create_due_job(db, "individual-race")
        workspace_id = workspace.id
        job_id = job.id

    def claim(index: int):
        with session_local() as db:
            result = claim_service(db).claim_job(
                workspace_id=workspace_id,
                job_id=job_id,
                environment="staging",
                owner=f"individual-worker-{index}",
                lease_duration=LEASE_DURATION,
            )
            db.commit()
            return result

    results = concurrent_results(2, claim)
    winners = [result for result in results if result.claimed]
    losers = [result for result in results if not result.claimed]

    assert len(winners) == 1
    assert len(losers) == 1
    assert losers[0].reason in {
        ClaimFailureReason.ACTIVE_LEASE,
        ClaimFailureReason.CONTENTION_LOST,
    }
    saved = persisted_job(session_local, job_id)
    assert saved.status == "locked"
    assert saved.attempt_count == 1
    assert saved.locked_by == winners[0].claimed_job.owner
    assert saved.lock_token == winners[0].claimed_job.lock_token
    assert UUID(saved.lock_token).version == 4
    assert saved.outbound_message_id is None
    with session_local() as db:
        assert db.scalar(select(func.count()).select_from(OutboundMessage)) == 0


def test_ten_workers_respect_final_attempt_limit(postgresql_head):
    session_local = sessionmaker(bind=postgresql_head, expire_on_commit=False, future=True)
    with session_local() as db:
        workspace, _event, _recipient, _rule, job = create_due_job(
            db,
            "attempt-limit-race",
            attempt_count=2,
            max_attempts=3,
        )
        workspace_id = workspace.id
        job_id = job.id

    def claim(index: int):
        with session_local() as db:
            result = claim_service(db).claim_job(
                workspace_id=workspace_id,
                job_id=job_id,
                environment="staging",
                owner=f"attempt-worker-{index}",
                lease_duration=LEASE_DURATION,
            )
            db.commit()
            return result

    results = concurrent_results(10, claim)
    assert sum(result.claimed for result in results) == 1
    saved = persisted_job(session_local, job_id)
    assert saved.attempt_count == saved.max_attempts == 3

    with session_local() as db:
        later = claim_service(db).claim_job(
            workspace_id=workspace_id,
            job_id=job_id,
            environment="staging",
            owner="attempt-worker-later",
            lease_duration=LEASE_DURATION,
        )
        db.rollback()
    assert not later.claimed
    assert persisted_job(session_local, job_id).attempt_count == 3


@pytest.mark.parametrize("job_count", [10, 3])
def test_concurrent_batches_are_disjoint_and_cover_available_jobs(postgresql_head, job_count):
    session_local = sessionmaker(bind=postgresql_head, expire_on_commit=False, future=True)
    with session_local() as db:
        workspace, _event, _recipient, _rule, jobs = create_jobs(
            db,
            f"batch-race-{job_count}",
            job_count,
        )
        workspace_id = workspace.id
        expected_ids = {job.id for job in jobs}

    def claim_batch(index: int):
        with session_local() as db:
            result = claim_service(db).claim_due_jobs(
                workspace_id=workspace_id,
                environment="staging",
                owner=f"batch-worker-{index}",
                lease_duration=LEASE_DURATION,
                limit=5,
            )
            db.commit()
            return result

    batch_a, batch_b = concurrent_results(2, claim_batch)
    ids_a = {claim.job_id for claim in batch_a.claims}
    ids_b = {claim.job_id for claim in batch_b.claims}

    assert ids_a.isdisjoint(ids_b)
    assert ids_a | ids_b == expected_ids
    assert len(ids_a) <= 5
    assert len(ids_b) <= 5
    all_claims = (*batch_a.claims, *batch_b.claims)
    assert len({claim.lock_token for claim in all_claims}) == job_count

    with session_local() as db:
        saved_jobs = db.scalars(
            select(ReminderJob).where(ReminderJob.id.in_(expected_ids))
        ).all()
        assert {job.attempt_count for job in saved_jobs} == {1}
        assert all(job.status == "locked" for job in saved_jobs)
        assert db.scalar(select(func.count()).select_from(OutboundMessage)) == 0


def test_skip_locked_skips_held_first_row_and_preserves_visible_order(postgresql_head):
    session_local = sessionmaker(bind=postgresql_head, expire_on_commit=False, future=True)
    with session_local() as db:
        workspace, event_model, recipient, rule, jobs = create_jobs(
            db,
            "skip-locked",
            3,
            base_time=now_utc() - timedelta(minutes=30),
        )
        future_job = create_job(
            db,
            workspace,
            event_model,
            recipient,
            rule,
            scheduled_for=now_utc() + timedelta(hours=1),
            environment="staging",
            attempt_count=0,
            max_attempts=5,
            idempotency_key="pg:concurrency:skip-locked:future",
        )
        failed_job = create_job(
            db,
            workspace,
            event_model,
            recipient,
            rule,
            scheduled_for=now_utc() - timedelta(hours=1),
            environment="staging",
            status="failed",
            attempt_count=0,
            max_attempts=5,
            idempotency_key="pg:concurrency:skip-locked:failed",
        )
        workspace_id = workspace.id
        locked_job_id = jobs[0].id
        expected_ids = [jobs[1].id, jobs[2].id]

    row_locked = Event()
    release_row = Event()

    def hold_first_row():
        with session_local() as db:
            db.execute(
                select(ReminderJob.id)
                .where(ReminderJob.id == locked_job_id)
                .with_for_update()
            ).scalar_one()
            row_locked.set()
            assert release_row.wait(15)
            db.rollback()

    with ThreadPoolExecutor(max_workers=1) as executor:
        holder = executor.submit(hold_first_row)
        assert row_locked.wait(10)
        started = perf_counter()
        try:
            with session_local() as db:
                result = claim_service(db, lock_timeout_seconds=1).claim_due_jobs(
                    workspace_id=workspace_id,
                    environment="staging",
                    owner="skip-locked-worker",
                    lease_duration=LEASE_DURATION,
                    limit=2,
                )
                db.commit()
        finally:
            release_row.set()
        elapsed = perf_counter() - started
        holder.result(timeout=20)

    assert elapsed < 1.5
    assert [claim.job_id for claim in result.claims] == expected_ids
    assert locked_job_id not in {claim.job_id for claim in result.claims}
    saved_locked = persisted_job(session_local, locked_job_id)
    assert saved_locked.status == "pending"
    assert saved_locked.attempt_count == 0
    assert persisted_job(session_local, future_job.id).attempt_count == 0
    assert persisted_job(session_local, failed_job.id).attempt_count == 0


def test_batches_preserve_workspace_and_environment_under_concurrency(postgresql_head):
    session_local = sessionmaker(bind=postgresql_head, expire_on_commit=False, future=True)
    with session_local() as db:
        workspace_a, event_a, recipient_a, rule_a = create_graph(db, "scope-a")
        workspace_b, event_b, recipient_b, rule_b = create_graph(db, "scope-b")
        scoped_jobs: dict[tuple[int, str], set[int]] = {}
        for workspace, event_model, recipient, rule, environment, count in (
            (workspace_a, event_a, recipient_a, rule_a, "staging", 3),
            (workspace_a, event_a, recipient_a, rule_a, "production", 2),
            (workspace_b, event_b, recipient_b, rule_b, "staging", 3),
        ):
            ids = set()
            for index in range(count):
                job = create_job(
                    db,
                    workspace,
                    event_model,
                    recipient,
                    rule,
                    scheduled_for=now_utc() - timedelta(minutes=10, seconds=index),
                    environment=environment,
                    attempt_count=0,
                    max_attempts=5,
                    idempotency_key=(
                        f"pg:concurrency:scope:{workspace.id}:{environment}:{index}"
                    ),
                )
                ids.add(job.id)
            scoped_jobs[(workspace.id, environment)] = ids

    scopes = [
        (workspace_a.id, "staging"),
        (workspace_a.id, "production"),
        (workspace_b.id, "staging"),
    ]

    def claim_scope(index: int):
        workspace_id, environment = scopes[index]
        with session_local() as db:
            result = claim_service(db).claim_due_jobs(
                workspace_id=workspace_id,
                environment=environment,
                owner=f"scope-worker-{index}",
                lease_duration=LEASE_DURATION,
                limit=5,
            )
            db.commit()
            return workspace_id, environment, {claim.job_id for claim in result.claims}

    results = concurrent_results(3, claim_scope)
    for workspace_id, environment, claimed_ids in results:
        assert claimed_ids == scoped_jobs[(workspace_id, environment)]

    with session_local() as db:
        jobs = db.scalars(select(ReminderJob)).all()
        assert all(job.attempt_count == 1 for job in jobs)
        assert all(job.locked_by is not None for job in jobs)


def test_expired_lease_reclaim_has_one_winner_and_stale_worker_cannot_mutate(postgresql_head):
    session_local = sessionmaker(bind=postgresql_head, expire_on_commit=False, future=True)
    old_token = str(UUID("00000000-0000-4000-8000-000000000999"))
    with session_local() as db:
        workspace, _event, _recipient, _rule, job = create_due_job(
            db,
            "reclaim-race",
            status="locked",
            locked_at=now_utc() - timedelta(minutes=3),
            locked_by="stale-worker",
            lock_token=old_token,
            lock_expires_at=now_utc() - timedelta(minutes=2),
            attempt_count=1,
        )
        workspace_id = workspace.id
        job_id = job.id

    def reclaim(index: int):
        with session_local() as db:
            result = claim_service(db).claim_job(
                workspace_id=workspace_id,
                job_id=job_id,
                environment="staging",
                owner=f"reclaim-worker-{index}",
                lease_duration=LEASE_DURATION,
            )
            db.commit()
            return result

    results = concurrent_results(2, reclaim)
    winner = next(result for result in results if result.claimed)
    assert sum(result.claimed for result in results) == 1
    saved = persisted_job(session_local, job_id)
    assert saved.attempt_count == 2
    assert saved.lock_token == winner.claimed_job.lock_token
    assert saved.lock_token != old_token
    assert saved.locked_by == winner.claimed_job.owner

    with session_local() as db:
        service = claim_service(db)
        stale_validation = service.validate_claim(
            workspace_id=workspace_id,
            job_id=job_id,
            environment="staging",
            owner="stale-worker",
            lock_token=old_token,
        )
        stale_renew = service.renew_claim(
            workspace_id=workspace_id,
            job_id=job_id,
            environment="staging",
            owner="stale-worker",
            lock_token=old_token,
            lease_duration=LEASE_DURATION,
        )
        stale_release = service.release_claim(
            workspace_id=workspace_id,
            job_id=job_id,
            environment="staging",
            owner="stale-worker",
            lock_token=old_token,
        )
        winner_validation = service.validate_claim(
            workspace_id=workspace_id,
            job_id=job_id,
            environment="staging",
            owner=winner.claimed_job.owner,
            lock_token=winner.claimed_job.lock_token,
        )
        db.rollback()

    assert not stale_validation.valid
    assert not stale_renew.applied
    assert not stale_release.applied
    assert winner_validation.valid
    preserved = persisted_job(session_local, job_id)
    assert preserved.lock_token == winner.claimed_job.lock_token
    assert preserved.locked_by == winner.claimed_job.owner
    assert preserved.attempt_count == 2


def test_renew_reclaim_and_renew_release_races_end_in_complete_states(postgresql_head):
    session_local = sessionmaker(bind=postgresql_head, expire_on_commit=False, future=True)
    with session_local() as db:
        workspace, _event, _recipient, _rule, active_job = create_due_job(
            db,
            "renew-active",
        )
        active_claim = claim_service(db).claim_job(
            workspace_id=workspace.id,
            job_id=active_job.id,
            environment="staging",
            owner="active-owner",
            lease_duration=LEASE_DURATION,
        )
        db.commit()
        workspace_id = workspace.id
        active_job_id = active_job.id

    def active_race(index: int):
        with session_local() as db:
            service = claim_service(db)
            if index == 0:
                result = service.renew_claim(
                    workspace_id=workspace_id,
                    job_id=active_job_id,
                    environment="staging",
                    owner="active-owner",
                    lock_token=active_claim.claimed_job.lock_token,
                    lease_duration=timedelta(seconds=120),
                )
            else:
                result = service.claim_job(
                    workspace_id=workspace_id,
                    job_id=active_job_id,
                    environment="staging",
                    owner="reclaim-too-early",
                    lease_duration=LEASE_DURATION,
                )
            db.commit()
            return result

    renewed, early_reclaim = concurrent_results(2, active_race)
    assert renewed.applied
    assert not early_reclaim.claimed
    active_saved = persisted_job(session_local, active_job_id)
    assert active_saved.lock_token == active_claim.claimed_job.lock_token
    assert active_saved.locked_by == "active-owner"
    assert active_saved.attempt_count == 1

    def renew_or_release(index: int):
        with session_local() as db:
            service = claim_service(db)
            if index == 0:
                result = service.renew_claim(
                    workspace_id=workspace_id,
                    job_id=active_job_id,
                    environment="staging",
                    owner="active-owner",
                    lock_token=active_claim.claimed_job.lock_token,
                    lease_duration=timedelta(seconds=120),
                )
            else:
                result = service.release_claim(
                    workspace_id=workspace_id,
                    job_id=active_job_id,
                    environment="staging",
                    owner="active-owner",
                    lock_token=active_claim.claimed_job.lock_token,
                )
            db.commit()
            return result

    renewal_result, release_result = concurrent_results(2, renew_or_release)
    assert release_result.applied
    assert renewal_result.applied or renewal_result.reason is ClaimFailureReason.OWNERSHIP_LOST
    released = persisted_job(session_local, active_job_id)
    assert released.status == "pending"
    assert released.attempt_count == 1
    assert (
        released.locked_at,
        released.locked_by,
        released.lock_token,
        released.lock_expires_at,
    ) == (None, None, None, None)

    expired_token = str(UUID("00000000-0000-4000-8000-000000001000"))
    with session_local() as db:
        workspace, _event, _recipient, _rule, expired_job = create_due_job(
            db,
            "renew-expired",
            status="locked",
            locked_at=now_utc() - timedelta(minutes=3),
            locked_by="expired-owner",
            lock_token=expired_token,
            lock_expires_at=now_utc() - timedelta(minutes=2),
            attempt_count=1,
        )
        expired_workspace_id = workspace.id
        expired_job_id = expired_job.id

    def expired_race(index: int):
        with session_local() as db:
            service = claim_service(db)
            if index == 0:
                result = service.renew_claim(
                    workspace_id=expired_workspace_id,
                    job_id=expired_job_id,
                    environment="staging",
                    owner="expired-owner",
                    lock_token=expired_token,
                    lease_duration=LEASE_DURATION,
                )
            else:
                result = service.claim_job(
                    workspace_id=expired_workspace_id,
                    job_id=expired_job_id,
                    environment="staging",
                    owner="expired-reclaimer",
                    lease_duration=LEASE_DURATION,
                )
            db.commit()
            return result

    expired_renew, expired_reclaim = concurrent_results(2, expired_race)
    assert not expired_renew.applied
    assert expired_reclaim.claimed
    expired_saved = persisted_job(session_local, expired_job_id)
    assert expired_saved.lock_token == expired_reclaim.claimed_job.lock_token
    assert expired_saved.locked_by == "expired-reclaimer"
    assert expired_saved.attempt_count == 2


def test_uncommitted_claim_times_out_then_rollback_allows_clean_retry(postgresql_head):
    session_local = sessionmaker(bind=postgresql_head, expire_on_commit=False, future=True)
    with session_local() as db:
        workspace, _event, _recipient, _rule, job = create_due_job(db, "rollback-race")
        workspace_id = workspace.id
        job_id = job.id

    first_claim_ready = Event()
    contender_finished = Event()
    first_rolled_back = Event()

    def first_worker():
        with session_local() as db:
            result = claim_service(db).claim_job(
                workspace_id=workspace_id,
                job_id=job_id,
                environment="staging",
                owner="rollback-worker",
                lease_duration=LEASE_DURATION,
            )
            assert result.claimed
            first_claim_ready.set()
            assert contender_finished.wait(15)
            db.rollback()
            first_rolled_back.set()
            return result.claimed_job.lock_token

    def contender():
        assert first_claim_ready.wait(10)
        with session_local() as db:
            try:
                claim_service(db, lock_timeout_seconds=1).claim_job(
                    workspace_id=workspace_id,
                    job_id=job_id,
                    environment="staging",
                    owner="retry-worker",
                    lease_duration=LEASE_DURATION,
                )
            except OperationalError:
                db.rollback()
                timed_out = True
            else:
                db.rollback()
                timed_out = False
            finally:
                contender_finished.set()

            assert first_rolled_back.wait(15)
            retried = claim_service(db).claim_job(
                workspace_id=workspace_id,
                job_id=job_id,
                environment="staging",
                owner="retry-worker",
                lease_duration=LEASE_DURATION,
            )
            db.commit()
            return timed_out, retried

    with ThreadPoolExecutor(max_workers=2) as executor:
        first_future = executor.submit(first_worker)
        contender_future = executor.submit(contender)
        reverted_token = first_future.result(timeout=30)
        timed_out, retried = contender_future.result(timeout=30)

    assert timed_out
    assert retried.claimed
    assert retried.claimed_job.lock_token != reverted_token
    saved = persisted_job(session_local, job_id)
    assert saved.locked_by == "retry-worker"
    assert saved.lock_token == retried.claimed_job.lock_token
    assert saved.attempt_count == 1


def test_external_rollback_controls_batch_renew_and_release(postgresql_head):
    session_local = sessionmaker(bind=postgresql_head, expire_on_commit=False, future=True)
    with session_local() as db:
        workspace, _event, _recipient, _rule, jobs = create_jobs(db, "rollback-operations", 2)
        workspace_id = workspace.id
        job_ids = [job.id for job in jobs]

    with session_local() as db:
        batch = claim_service(db).claim_due_jobs(
            workspace_id=workspace_id,
            environment="staging",
            owner="rollback-batch",
            lease_duration=LEASE_DURATION,
            limit=2,
        )
        assert batch.claimed_count == 2
        db.rollback()

    with session_local() as db:
        rolled_back = db.scalars(
            select(ReminderJob).where(ReminderJob.id.in_(job_ids)).order_by(ReminderJob.id)
        ).all()
        assert all(job.status == "pending" for job in rolled_back)
        assert all(job.attempt_count == 0 for job in rolled_back)
        assert all(job.lock_token is None for job in rolled_back)

        acquired = claim_service(db).claim_job(
            workspace_id=workspace_id,
            job_id=job_ids[0],
            environment="staging",
            owner="rollback-owner",
            lease_duration=LEASE_DURATION,
        )
        db.commit()
        original_expiry = acquired.claimed_job.lock_expires_at

        renewed = claim_service(db).renew_claim(
            workspace_id=workspace_id,
            job_id=job_ids[0],
            environment="staging",
            owner="rollback-owner",
            lock_token=acquired.claimed_job.lock_token,
            lease_duration=timedelta(seconds=120),
        )
        assert renewed.applied
        db.rollback()

    assert persisted_job(session_local, job_ids[0]).lock_expires_at == original_expiry

    with session_local() as db:
        released = claim_service(db).release_claim(
            workspace_id=workspace_id,
            job_id=job_ids[0],
            environment="staging",
            owner="rollback-owner",
            lock_token=acquired.claimed_job.lock_token,
        )
        assert released.applied
        db.rollback()

    preserved = persisted_job(session_local, job_ids[0])
    assert preserved.status == "locked"
    assert preserved.lock_token == acquired.claimed_job.lock_token
    assert preserved.attempt_count == 1


def test_outbox_dual_link_and_legacy_lease_fail_closed_under_contention(postgresql_head):
    session_local = sessionmaker(bind=postgresql_head, expire_on_commit=False, future=True)
    with session_local() as db:
        canonical_workspace, _event, _recipient, _rule, canonical_job = create_due_job(
            db,
            "canonical-outbox-race",
        )
        db.add(
            OutboundMessage(
                **canonical_outbound_values(
                    canonical_job,
                    "pg:concurrency:canonical-outbox",
                )
            )
        )
        db.commit()

        divergent_workspace, _event, _recipient, _rule, divergent_job = create_due_job(
            db,
            "dual-link-race",
        )
        canonical = OutboundMessage(
            **canonical_outbound_values(
                divergent_job,
                "pg:concurrency:dual-canonical",
            )
        )
        legacy = OutboundMessage(**outbound_values("pg:concurrency:dual-legacy"))
        db.add_all([canonical, legacy])
        db.commit()
        db.execute(
            update(ReminderJob)
            .where(ReminderJob.id == divergent_job.id)
            .values(outbound_message_id=legacy.id)
        )
        db.commit()

        legacy_workspace, _event, _recipient, _rule, legacy_job = create_due_job(
            db,
            "legacy-lease-race",
            status="locked",
            locked_at=now_utc() - timedelta(minutes=3),
            locked_by="legacy-worker",
        )
        targets = (
            (canonical_workspace.id, canonical_job.id),
            (divergent_workspace.id, divergent_job.id),
            (legacy_workspace.id, legacy_job.id),
        )

    def claim_target(index: int):
        workspace_id, job_id = targets[index % len(targets)]
        with session_local() as db:
            result = claim_service(db).claim_job(
                workspace_id=workspace_id,
                job_id=job_id,
                environment="staging",
                owner=f"fail-closed-worker-{index}",
                lease_duration=LEASE_DURATION,
            )
            db.commit()
            return index % len(targets), result

    results = concurrent_results(9, claim_target)
    assert all(not result.claimed for _target, result in results)
    reasons_by_target = {
        target: {result.reason for current, result in results if current == target}
        for target in range(3)
    }
    assert reasons_by_target[0] == {ClaimFailureReason.ALREADY_PREPARED}
    assert reasons_by_target[1] == {ClaimFailureReason.INVALID_LEGACY_STATE}
    assert reasons_by_target[2] == {ClaimFailureReason.INVALID_LEGACY_STATE}

    for _workspace_id, job_id in targets:
        assert persisted_job(session_local, job_id).attempt_count == 0
    assert persisted_job(session_local, legacy_job.id).lock_token is None
    with session_local() as db:
        assert db.scalar(select(func.count()).select_from(OutboundMessage)) == 3


def test_cross_workspace_and_environment_operations_do_not_mutate_claim(postgresql_head):
    session_local = sessionmaker(bind=postgresql_head, expire_on_commit=False, future=True)
    with session_local() as db:
        workspace_a, _event, _recipient, _rule, job = create_due_job(db, "tenant-a")
        workspace_b, _event, _recipient, _rule = create_graph(db, "tenant-b")
        acquired = claim_service(db).claim_job(
            workspace_id=workspace_a.id,
            job_id=job.id,
            environment="staging",
            owner="tenant-owner",
            lease_duration=LEASE_DURATION,
        )
        db.commit()
        workspace_a_id = workspace_a.id
        workspace_b_id = workspace_b.id
        job_id = job.id
        token = acquired.claimed_job.lock_token

    operations = ("claim", "renew", "release", "validate")

    def wrong_scope(index: int):
        operation = operations[index % len(operations)]
        wrong_workspace = index < len(operations)
        workspace_id = workspace_b_id if wrong_workspace else workspace_a_id
        environment = "staging" if wrong_workspace else "production"
        with session_local() as db:
            service = claim_service(db)
            if operation == "claim":
                result = service.claim_job(
                    workspace_id=workspace_id,
                    job_id=job_id,
                    environment=environment,
                    owner="wrong-scope",
                    lease_duration=LEASE_DURATION,
                )
            elif operation == "renew":
                result = service.renew_claim(
                    workspace_id=workspace_id,
                    job_id=job_id,
                    environment=environment,
                    owner="tenant-owner",
                    lock_token=token,
                    lease_duration=timedelta(seconds=120),
                )
            elif operation == "release":
                result = service.release_claim(
                    workspace_id=workspace_id,
                    job_id=job_id,
                    environment=environment,
                    owner="tenant-owner",
                    lock_token=token,
                )
            else:
                result = service.validate_claim(
                    workspace_id=workspace_id,
                    job_id=job_id,
                    environment=environment,
                    owner="tenant-owner",
                    lock_token=token,
                )
            db.rollback()
            return result

    results = concurrent_results(8, wrong_scope)
    assert all(
        not getattr(result, "claimed", False)
        and not getattr(result, "applied", False)
        and not getattr(result, "valid", False)
        for result in results
    )

    with session_local() as db:
        valid = claim_service(db).validate_claim(
            workspace_id=workspace_a_id,
            job_id=job_id,
            environment="staging",
            owner="tenant-owner",
            lock_token=token,
        )
        db.rollback()
    assert valid.valid
    saved = persisted_job(session_local, job_id)
    assert saved.lock_token == token
    assert saved.locked_by == "tenant-owner"
    assert saved.attempt_count == 1


def test_claim_service_has_no_operational_integrations_or_internal_commit(postgresql_head):
    service_source = (
        __import__(
            "inspect"
        ).getsource(ReminderJobClaimService)
    )
    forbidden_names = (
        "DeliveryEligibilityService",
        "DeliveryGuard",
        "OptOutGuard",
        "ConsentGuard",
        "ChannelPolicyGuard",
        "TemplateGuard",
        "WhatsAppService",
        "dispatcher",
        "scheduler",
        "provider",
    )
    assert "commit(" not in service_source
    assert all(name not in service_source for name in forbidden_names)

    session_local = sessionmaker(bind=postgresql_head, expire_on_commit=False, future=True)
    with session_local() as db:
        assert db.scalar(select(func.count()).select_from(OutboundMessage)) == 0
        assert db.scalar(text("SELECT current_setting('transaction_isolation')")) == "read committed"
