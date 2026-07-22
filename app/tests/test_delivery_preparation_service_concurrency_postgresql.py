from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
import os
from threading import Barrier, Event
import time

import pytest
from sqlalchemy import func, insert, select, text, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from app.models.outbound_message import OutboundMessage
from app.models.reminder_job import ReminderJob
from app.services.delivery_eligibility_service import DeliveryEligibilityDecision
from app.services.delivery_guard import DeliveryGuardDecision
from app.services.delivery_preparation_service import (
    DeliveryPreparationDecision,
    DeliveryPreparationReason,
    DeliveryPreparationRollbackRequired,
    DeliveryPreparationService,
)
from app.services.reminder_job_claim_service import ReminderJobClaimService
from app.tests.test_delivery_preparation_postgresql import (  # noqa: F401
    isolated_postgresql,
    postgresql_head,
)
from app.tests.test_delivery_preparation_service import (
    DESTINATION,
    OTHER_TOKEN,
    OWNER,
    TOKEN,
    StubContextResolver,
    StubDeliveryGuard,
    StubEligibilityService,
    StubSnapshotBuilder,
    TrackingSession,
    inserted_outbox_values,
)
from app.tests.test_delivery_preparation_service_postgresql import (
    create_pg_claimed_job,
    pg_service,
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
    reason="Delivery preparation concurrency requires an explicit disposable PostgreSQL URL.",
)


def configure_transaction(db: Session) -> None:
    db.execute(text("SET LOCAL lock_timeout = '8s'"))
    db.execute(text("SET LOCAL statement_timeout = '15s'"))


def prepare_ids(
    service: DeliveryPreparationService,
    *,
    workspace_id: int,
    job_id: int,
    environment: str = "staging",
    owner: str = OWNER,
    lock_token: str = TOKEN,
):
    return service.prepare_claimed_job(
        workspace_id=workspace_id,
        job_id=job_id,
        environment=environment,
        owner=owner,
        lock_token=lock_token,
    )


def saved_state(session_local, job_id: int) -> tuple[ReminderJob, list[OutboundMessage]]:
    with session_local() as db:
        job = db.get(ReminderJob, job_id)
        assert job is not None
        outboxes = list(
            db.scalars(
                select(OutboundMessage).where(OutboundMessage.reminder_job_id == job_id)
            )
        )
        return job, outboxes


def assert_empty_lease(job: ReminderJob) -> None:
    assert (job.locked_at, job.locked_by, job.lock_token, job.lock_expires_at) == (
        None,
        None,
        None,
        None,
    )


def claim_service(db: Session, *, token: str = OTHER_TOKEN) -> ReminderJobClaimService:
    return ReminderJobClaimService(
        db,
        token_generator=lambda: token,
        sqlite_clock=lambda: (_ for _ in ()).throw(
            AssertionError("SQLite clock used on PostgreSQL")
        ),
        lock_timeout=timedelta(seconds=5),
    )


class NotifyingResolver(StubContextResolver):
    def __init__(self, contact_id: int, entered: Event):
        super().__init__(contact_id)
        self.entered = entered

    def resolve(self, *, job: ReminderJob, workspace_id=None, environment=None, evaluated_at):
        self.entered.set()
        return super().resolve(
            job=job,
            workspace_id=workspace_id,
            environment=environment,
            evaluated_at=evaluated_at,
        )


@pytest.mark.parametrize("worker_count", [2, 10])
def test_same_claim_concurrently_persists_exactly_one_outbox(postgresql_head, worker_count):
    session_local = sessionmaker(
        bind=postgresql_head,
        class_=TrackingSession,
        expire_on_commit=False,
        future=True,
    )
    with session_local() as setup:
        workspace, contact, job = create_pg_claimed_job(
            setup,
            suffix=f"same-claim-{worker_count}",
        )
        workspace_id = workspace.id
        contact_id = contact.id
        job_id = job.id
        attempt_count = job.attempt_count

    barrier = Barrier(worker_count, timeout=20)

    def worker(_index: int):
        with session_local() as db:
            configure_transaction(db)
            service, *_ = pg_service(db, contact_id)
            barrier.wait()
            result = prepare_ids(service, workspace_id=workspace_id, job_id=job_id)
            internal_calls = (db.commit_calls, db.rollback_calls, db.close_calls)
            db.commit()
            return result, internal_calls

    with ThreadPoolExecutor(max_workers=worker_count) as executor:
        futures = [executor.submit(worker, index) for index in range(worker_count)]
        results = [future.result(timeout=30) for future in futures]

    dispositions = [result.disposition for result, _calls in results]
    assert dispositions.count(DeliveryPreparationDecision.PREPARED) == 1
    assert dispositions.count(DeliveryPreparationDecision.ALREADY_PREPARED) == worker_count - 1
    assert all(calls == (0, 0, 0) for _result, calls in results)
    saved, outboxes = saved_state(session_local, job_id)
    assert saved.status == "sent_to_outbox"
    assert saved.attempt_count == attempt_count
    assert_empty_lease(saved)
    assert len(outboxes) == 1
    assert {result.outbound_message_id for result, _calls in results} == {outboxes[0].id}


@pytest.mark.parametrize("first_action", ["commit", "rollback"])
def test_row_lock_serializes_second_preparation(postgresql_head, first_action):
    session_local = sessionmaker(bind=postgresql_head, expire_on_commit=False, future=True)
    with session_local() as setup:
        workspace, contact, job = create_pg_claimed_job(
            setup,
            suffix=f"row-lock-{first_action}",
        )
        workspace_id = workspace.id
        contact_id = contact.id
        job_id = job.id

    first_at_builder = Event()
    release_first = Event()
    second_started = Event()
    second_resolver_entered = Event()

    def first_worker():
        def pause(_context):
            first_at_builder.set()
            assert release_first.wait(10)

        with session_local() as db:
            configure_transaction(db)
            service, *_ = pg_service(
                db,
                contact_id,
                builder=StubSnapshotBuilder(callback=pause),
            )
            result = prepare_ids(service, workspace_id=workspace_id, job_id=job_id)
            if first_action == "commit":
                db.commit()
            else:
                db.rollback()
            return result

    def second_worker():
        with session_local() as db:
            configure_transaction(db)
            resolver = NotifyingResolver(contact_id, second_resolver_entered)
            service, *_ = pg_service(db, contact_id, resolver=resolver)
            second_started.set()
            result = prepare_ids(service, workspace_id=workspace_id, job_id=job_id)
            db.commit()
            return result

    with ThreadPoolExecutor(max_workers=2) as executor:
        first_future = executor.submit(first_worker)
        assert first_at_builder.wait(10)
        second_future = executor.submit(second_worker)
        assert second_started.wait(10)
        assert not second_resolver_entered.wait(0.35)
        assert not second_future.done()
        release_first.set()
        first_result = first_future.result(timeout=20)
        second_result = second_future.result(timeout=20)

    assert first_result.disposition is DeliveryPreparationDecision.PREPARED
    expected_second = (
        DeliveryPreparationDecision.ALREADY_PREPARED
        if first_action == "commit"
        else DeliveryPreparationDecision.PREPARED
    )
    assert second_result.disposition is expected_second
    assert second_resolver_entered.is_set()
    saved, outboxes = saved_state(session_local, job_id)
    assert saved.status == "sent_to_outbox"
    assert saved.attempt_count == 1
    assert_empty_lease(saved)
    assert len(outboxes) == 1


def test_prepared_visibility_follows_external_commit_and_rollback(postgresql_head):
    session_local = sessionmaker(bind=postgresql_head, expire_on_commit=False, future=True)
    with session_local() as setup:
        workspace, contact, job = create_pg_claimed_job(setup, suffix="visibility-commit")
        workspace_id, contact_id, job_id = workspace.id, contact.id, job.id

    with session_local() as first, session_local() as observer:
        configure_transaction(first)
        result = prepare_ids(
            pg_service(first, contact_id)[0],
            workspace_id=workspace_id,
            job_id=job_id,
        )
        assert result.disposition is DeliveryPreparationDecision.PREPARED
        observer.expire_all()
        assert observer.get(ReminderJob, job_id).status == "locked"
        assert observer.scalar(
            select(func.count()).select_from(OutboundMessage).where(
                OutboundMessage.reminder_job_id == job_id
            )
        ) == 0
        first.commit()
        observer.expire_all()
        assert observer.get(ReminderJob, job_id).status == "sent_to_outbox"
        assert observer.scalar(
            select(func.count()).select_from(OutboundMessage).where(
                OutboundMessage.reminder_job_id == job_id
            )
        ) == 1

    with session_local() as setup:
        workspace, contact, job = create_pg_claimed_job(setup, suffix="visibility-rollback")
        workspace_id, contact_id, rollback_job_id = workspace.id, contact.id, job.id
    with session_local() as first, session_local() as observer:
        configure_transaction(first)
        result = prepare_ids(
            pg_service(first, contact_id)[0],
            workspace_id=workspace_id,
            job_id=rollback_job_id,
        )
        assert result.disposition is DeliveryPreparationDecision.PREPARED
        first.rollback()
        observer.expire_all()
        assert observer.get(ReminderJob, rollback_job_id).status == "locked"
        assert observer.scalar(
            select(func.count()).select_from(OutboundMessage).where(
                OutboundMessage.reminder_job_id == rollback_job_id
            )
        ) == 0


def test_blocked_commit_and_rollback_are_atomic(postgresql_head):
    session_local = sessionmaker(bind=postgresql_head, expire_on_commit=False, future=True)
    with session_local() as db:
        workspace, contact, job = create_pg_claimed_job(db, suffix="blocked-rollback")
        job_id = job.id
        contact_id = contact.id
        original_lease = (job.locked_at, job.locked_by, job.lock_token, job.lock_expires_at)
        result = prepare_ids(
            pg_service(
                db,
                contact_id,
                eligibility=StubEligibilityService(DeliveryEligibilityDecision.NOT_ELIGIBLE),
            )[0],
            workspace_id=workspace.id,
            job_id=job.id,
        )
        assert result.disposition is DeliveryPreparationDecision.BLOCKED
        db.rollback()

    restored, outboxes = saved_state(session_local, job_id)
    assert restored.status == "locked"
    assert (restored.locked_at, restored.locked_by, restored.lock_token, restored.lock_expires_at) == original_lease
    assert restored.attempt_count == 1
    assert outboxes == []

    with session_local() as db:
        saved = db.get(ReminderJob, job_id)
        result = prepare_ids(
            pg_service(
                db,
                contact_id,
                guard=StubDeliveryGuard(DeliveryGuardDecision.BLOCKED),
            )[0],
            workspace_id=saved.workspace_id,
            job_id=saved.id,
        )
        assert result.disposition is DeliveryPreparationDecision.BLOCKED
        db.commit()

    saved, outboxes = saved_state(session_local, job_id)
    assert saved.status == "skipped"
    assert saved.attempt_count == 1
    assert_empty_lease(saved)
    assert outboxes == []


@pytest.mark.parametrize("competition", ["blocked", "indeterminate", "blocked-blocked"])
def test_competing_domain_decisions_never_create_mixed_state(postgresql_head, competition):
    session_local = sessionmaker(bind=postgresql_head, expire_on_commit=False, future=True)
    with session_local() as setup:
        workspace, contact, job = create_pg_claimed_job(
            setup,
            suffix=f"decision-{competition}",
        )
        workspace_id, contact_id, job_id = workspace.id, contact.id, job.id
    barrier = Barrier(2, timeout=20)

    def worker(index: int):
        with session_local() as db:
            configure_transaction(db)
            if competition == "blocked-blocked" or (competition == "blocked" and index == 1):
                guard = StubDeliveryGuard(DeliveryGuardDecision.BLOCKED)
            elif competition == "indeterminate" and index == 1:
                guard = StubDeliveryGuard(DeliveryGuardDecision.INDETERMINATE)
            else:
                guard = StubDeliveryGuard(DeliveryGuardDecision.PASSED)
            service, *_ = pg_service(db, contact_id, guard=guard)
            barrier.wait()
            try:
                result = prepare_ids(service, workspace_id=workspace_id, job_id=job_id)
                db.commit()
                return result.disposition
            except DeliveryPreparationRollbackRequired as error:
                db.rollback()
                return error.result.disposition

    with ThreadPoolExecutor(max_workers=2) as executor:
        results = [future.result(timeout=30) for future in [executor.submit(worker, 0), executor.submit(worker, 1)]]

    saved, outboxes = saved_state(session_local, job_id)
    assert saved.attempt_count == 1
    assert_empty_lease(saved)
    if competition == "blocked-blocked":
        assert saved.status == "skipped"
        assert outboxes == []
        assert DeliveryPreparationDecision.BLOCKED in results
    elif competition == "blocked":
        assert (saved.status, len(outboxes)) in {("skipped", 0), ("sent_to_outbox", 1)}
        assert DeliveryPreparationDecision.BLOCKED in results or DeliveryPreparationDecision.PREPARED in results
    else:
        assert saved.status == "sent_to_outbox"
        assert len(outboxes) == 1
        assert DeliveryPreparationDecision.PREPARED in results


def test_claim_cannot_cross_committed_preparation(postgresql_head):
    session_local = sessionmaker(bind=postgresql_head, expire_on_commit=False, future=True)
    with session_local() as setup:
        workspace, contact, job = create_pg_claimed_job(
            setup,
            suffix="claim-versus-commit",
            lease_duration=timedelta(seconds=30),
        )
        workspace_id, contact_id, job_id = workspace.id, contact.id, job.id

    at_builder = Event()
    release = Event()

    def preparation():
        def pause(_context):
            at_builder.set()
            assert release.wait(10)

        with session_local() as db:
            configure_transaction(db)
            result = prepare_ids(
                pg_service(db, contact_id, builder=StubSnapshotBuilder(callback=pause))[0],
                workspace_id=workspace_id,
                job_id=job_id,
            )
            db.commit()
            return result

    def reclaim():
        with session_local() as db:
            configure_transaction(db)
            result = claim_service(db).claim_job(
                workspace_id=workspace_id,
                job_id=job_id,
                environment="staging",
                owner="reclaim-after-preparation",
                lease_duration=timedelta(seconds=30),
            )
            db.commit()
            return result

    with ThreadPoolExecutor(max_workers=2) as executor:
        prepared_future = executor.submit(preparation)
        assert at_builder.wait(10)
        reclaim_future = executor.submit(reclaim)
        time.sleep(0.15)
        release.set()
        prepared = prepared_future.result(timeout=20)
        reclaimed = reclaim_future.result(timeout=20)

    assert prepared.disposition is DeliveryPreparationDecision.PREPARED
    assert not reclaimed.claimed
    saved, outboxes = saved_state(session_local, job_id)
    assert saved.status == "sent_to_outbox"
    assert saved.attempt_count == 1
    assert_empty_lease(saved)
    assert len(outboxes) == 1


def test_expired_claim_can_be_reclaimed_after_preparation_rolls_back(postgresql_head):
    session_local = sessionmaker(bind=postgresql_head, expire_on_commit=False, future=True)
    with session_local() as setup:
        workspace, contact, job = create_pg_claimed_job(
            setup,
            suffix="claim-versus-rollback",
            lease_duration=timedelta(milliseconds=650),
        )
        workspace_id, contact_id, job_id = workspace.id, contact.id, job.id

    at_builder = Event()
    release = Event()

    def preparation():
        def pause(_context):
            at_builder.set()
            assert release.wait(10)

        with session_local() as db:
            configure_transaction(db)
            service, *_ = pg_service(
                db,
                contact_id,
                builder=StubSnapshotBuilder(callback=pause),
                minimum_remaining_lease=timedelta(milliseconds=5),
            )
            try:
                prepare_ids(service, workspace_id=workspace_id, job_id=job_id)
            except DeliveryPreparationRollbackRequired as error:
                db.rollback()
                return error.result
            raise AssertionError("Preparation should lose the expired lease.")

    def reclaim():
        with session_local() as db:
            configure_transaction(db)
            result = claim_service(db).claim_job(
                workspace_id=workspace_id,
                job_id=job_id,
                environment="staging",
                owner="replacement-worker",
                lease_duration=timedelta(seconds=30),
            )
            db.commit()
            return result

    with ThreadPoolExecutor(max_workers=2) as executor:
        preparation_future = executor.submit(preparation)
        assert at_builder.wait(10)
        time.sleep(0.8)
        reclaim_future = executor.submit(reclaim)
        time.sleep(0.15)
        assert not reclaim_future.done()
        release.set()
        lost = preparation_future.result(timeout=20)
        reclaimed = reclaim_future.result(timeout=20)

    assert lost.disposition is DeliveryPreparationDecision.OWNERSHIP_LOST
    assert reclaimed.claimed
    assert reclaimed.claimed_job.lock_token == OTHER_TOKEN
    saved, outboxes = saved_state(session_local, job_id)
    assert saved.status == "locked"
    assert saved.locked_by == "replacement-worker"
    assert saved.lock_token == OTHER_TOKEN
    assert saved.attempt_count == 2
    assert outboxes == []


def test_stale_token_after_reclaim_cannot_clear_new_lease(postgresql_head):
    session_local = sessionmaker(bind=postgresql_head, expire_on_commit=False, future=True)
    with session_local() as setup:
        workspace, contact, job = create_pg_claimed_job(
            setup,
            suffix="stale-after-reclaim",
            lease_duration=timedelta(seconds=-1),
        )
        workspace_id, contact_id, job_id = workspace.id, contact.id, job.id

    with session_local() as db:
        reclaimed = claim_service(db).claim_job(
            workspace_id=workspace_id,
            job_id=job_id,
            environment="staging",
            owner="replacement-worker",
            lease_duration=timedelta(seconds=30),
        )
        assert reclaimed.claimed
        db.commit()

    with session_local() as db:
        service, eligibility, guard, resolver, builder = pg_service(db, contact_id)
        with pytest.raises(DeliveryPreparationRollbackRequired) as error:
            prepare_ids(service, workspace_id=workspace_id, job_id=job_id)
        assert error.value.result.disposition is DeliveryPreparationDecision.OWNERSHIP_LOST
        assert eligibility.contexts == guard.contexts == resolver.calls == builder.contexts == []
        assert DESTINATION not in repr(error.value.result)
        assert TOKEN not in repr(error.value.result)
        db.rollback()

    saved, outboxes = saved_state(session_local, job_id)
    assert saved.locked_by == "replacement-worker"
    assert saved.lock_token == OTHER_TOKEN
    assert saved.attempt_count == 2
    assert outboxes == []


def test_token_changed_while_waiting_is_revalidated_before_dependencies(postgresql_head):
    session_local = sessionmaker(bind=postgresql_head, expire_on_commit=False, future=True)
    with session_local() as setup:
        workspace, contact, job = create_pg_claimed_job(setup, suffix="token-while-waiting")
        workspace_id, contact_id, job_id = workspace.id, contact.id, job.id

    ownership_changed = Event()
    release_change = Event()
    resolver_entered = Event()

    def change_owner():
        with session_local() as db:
            configure_transaction(db)
            database_now = to_utc(db.scalar(select(func.clock_timestamp())))
            db.execute(
                update(ReminderJob)
                .where(ReminderJob.id == job_id)
                .values(
                    locked_at=database_now,
                    locked_by="new-owner",
                    lock_token=OTHER_TOKEN,
                    lock_expires_at=database_now + timedelta(seconds=30),
                )
            )
            ownership_changed.set()
            assert release_change.wait(10)
            db.commit()

    def stale_prepare():
        with session_local() as db:
            configure_transaction(db)
            resolver = NotifyingResolver(contact_id, resolver_entered)
            service, *_ = pg_service(db, contact_id, resolver=resolver)
            try:
                prepare_ids(service, workspace_id=workspace_id, job_id=job_id)
            except DeliveryPreparationRollbackRequired as error:
                db.rollback()
                return error.result
            raise AssertionError("Stale preparation should fail closed.")

    with ThreadPoolExecutor(max_workers=2) as executor:
        change_future = executor.submit(change_owner)
        assert ownership_changed.wait(10)
        stale_future = executor.submit(stale_prepare)
        assert not resolver_entered.wait(0.3)
        assert not stale_future.done()
        release_change.set()
        change_future.result(timeout=20)
        result = stale_future.result(timeout=20)

    assert result.disposition is DeliveryPreparationDecision.OWNERSHIP_LOST
    assert result.primary_reason is DeliveryPreparationReason.OWNERSHIP_MISMATCH
    assert not resolver_entered.is_set()
    saved, outboxes = saved_state(session_local, job_id)
    assert saved.locked_by == "new-owner"
    assert saved.lock_token == OTHER_TOKEN
    assert saved.attempt_count == 1
    assert outboxes == []


def test_lease_expiring_during_preparation_rolls_back_outbox(postgresql_head):
    session_local = sessionmaker(bind=postgresql_head, expire_on_commit=False, future=True)
    with session_local() as db:
        workspace, contact, job = create_pg_claimed_job(
            db,
            suffix="lease-expires-mid-flight",
            lease_duration=timedelta(milliseconds=450),
        )
        service, *_ = pg_service(
            db,
            contact.id,
            builder=StubSnapshotBuilder(callback=lambda _context: time.sleep(0.55)),
            minimum_remaining_lease=timedelta(milliseconds=5),
        )
        with pytest.raises(DeliveryPreparationRollbackRequired) as error:
            prepare_ids(service, workspace_id=workspace.id, job_id=job.id)
        assert error.value.result.disposition is DeliveryPreparationDecision.OWNERSHIP_LOST
        assert db.scalar(
            select(func.count()).select_from(OutboundMessage).where(
                OutboundMessage.reminder_job_id == job.id
            )
        ) == 0
        job_id = job.id
        db.rollback()

    saved, outboxes = saved_state(session_local, job_id)
    assert saved.status == "locked"
    assert saved.lock_token == TOKEN
    assert saved.attempt_count == 1
    assert outboxes == []


@pytest.mark.parametrize(
    ("concurrent_action", "expected_disposition"),
    [
        ("commit", DeliveryPreparationDecision.ALREADY_PREPARED),
        ("rollback", DeliveryPreparationDecision.PREPARED),
    ],
)
def test_unique_conflict_waits_for_concurrent_resolution(
    postgresql_head,
    concurrent_action,
    expected_disposition,
):
    session_local = sessionmaker(bind=postgresql_head, expire_on_commit=False, future=True)
    with session_local() as setup:
        workspace, contact, job = create_pg_claimed_job(
            setup,
            suffix=f"unique-{concurrent_action}",
        )
        workspace_id, contact_id, job_id = workspace.id, contact.id, job.id
        evaluated_at = to_utc(setup.scalar(select(func.clock_timestamp())))
        context = StubContextResolver(contact_id).resolve(job=job, evaluated_at=evaluated_at)
        snapshot = StubSnapshotBuilder().build(context=context)
        seed_service, *_ = pg_service(setup, contact_id)
        values = inserted_outbox_values(seed_service, snapshot, job)

    inserted = Event()
    resolve_concurrent = Event()
    persistence_started = Event()

    def concurrent_insert():
        with session_local() as db:
            configure_transaction(db)
            db.execute(insert(OutboundMessage).values(**values))
            db.flush()
            inserted.set()
            assert resolve_concurrent.wait(10)
            if concurrent_action == "commit":
                db.commit()
            else:
                db.rollback()

    def persist():
        with session_local() as db:
            configure_transaction(db)
            current_job = db.get(ReminderJob, job_id)
            service, *_ = pg_service(db, contact_id)
            persistence_started.set()
            result = service._persist_preparation(current_job, snapshot, OWNER, TOKEN)
            assert db.scalar(select(func.count()).select_from(ReminderJob)) >= 1
            db.commit()
            return result

    with ThreadPoolExecutor(max_workers=2) as executor:
        insert_future = executor.submit(concurrent_insert)
        assert inserted.wait(10)
        persist_future = executor.submit(persist)
        assert persistence_started.wait(10)
        time.sleep(0.25)
        assert not persist_future.done()
        resolve_concurrent.set()
        insert_future.result(timeout=20)
        result = persist_future.result(timeout=20)

    assert result.disposition is expected_disposition
    saved, outboxes = saved_state(session_local, job_id)
    assert saved.status == "sent_to_outbox"
    assert saved.attempt_count == 1
    assert_empty_lease(saved)
    assert len(outboxes) == 1
    assert outboxes[0].id == result.outbound_message_id


def test_inconsistent_unique_conflict_fails_closed_and_keeps_savepoint_usable(postgresql_head):
    session_local = sessionmaker(bind=postgresql_head, expire_on_commit=False, future=True)
    with session_local() as setup:
        workspace, contact, job = create_pg_claimed_job(setup, suffix="unique-inconsistent")
        workspace_id, contact_id, job_id = workspace.id, contact.id, job.id
        evaluated_at = to_utc(setup.scalar(select(func.clock_timestamp())))
        context = StubContextResolver(contact_id).resolve(job=job, evaluated_at=evaluated_at)
        snapshot = StubSnapshotBuilder().build(context=context)
        service, *_ = pg_service(setup, contact_id)
        values = inserted_outbox_values(service, snapshot, job)
        values["body"] = "Conflicting snapshot"
        setup.execute(insert(OutboundMessage).values(**values))
        setup.commit()

    with session_local() as db:
        configure_transaction(db)
        current_job = db.get(ReminderJob, job_id)
        service, *_ = pg_service(db, contact_id)
        with pytest.raises(DeliveryPreparationRollbackRequired) as error:
            service._persist_preparation(current_job, snapshot, OWNER, TOKEN)
        assert error.value.result.disposition is DeliveryPreparationDecision.INVALID_STATE
        assert error.value.result.primary_reason is DeliveryPreparationReason.OUTBOX_CONFLICT
        assert db.scalar(select(func.count()).select_from(ReminderJob)) >= 1
        db.rollback()

    saved, outboxes = saved_state(session_local, job_id)
    assert saved.status == "locked"
    assert saved.lock_token == TOKEN
    assert saved.attempt_count == 1
    assert len(outboxes) == 1
    assert outboxes[0].body == "Conflicting snapshot"


def test_unexpected_integrity_error_is_not_treated_as_idempotency(postgresql_head):
    session_local = sessionmaker(bind=postgresql_head, expire_on_commit=False, future=True)
    with session_local() as db:
        workspace, contact, job = create_pg_claimed_job(db, suffix="unexpected-integrity")
        evaluated_at = to_utc(db.scalar(select(func.clock_timestamp())))
        context = StubContextResolver(contact.id).resolve(job=job, evaluated_at=evaluated_at)
        snapshot = StubSnapshotBuilder().build(context=context)
        service, *_ = pg_service(db, contact.id)
        original = service._outbox_values

        def invalid_values(current_snapshot, idempotency_key):
            values = original(current_snapshot, idempotency_key)
            values["workspace_id"] = workspace.id + 999999
            return values

        service._outbox_values = invalid_values
        with pytest.raises(IntegrityError) as error:
            service._persist_preparation(job, snapshot, OWNER, TOKEN)
        assert getattr(error.value.orig.diag, "constraint_name", None) in {
            "fk_outbound_messages_workspace_id_workspaces",
            "fk_outbound_messages_workspace_reminder_job",
        }
        assert db.scalar(select(func.count()).select_from(ReminderJob)) >= 1
        job_id = job.id
        db.rollback()

    saved, outboxes = saved_state(session_local, job_id)
    assert saved.status == "locked"
    assert saved.lock_token == TOKEN
    assert saved.attempt_count == 1
    assert outboxes == []


def test_zero_row_final_update_requires_integral_rollback(postgresql_head):
    session_local = sessionmaker(bind=postgresql_head, expire_on_commit=False, future=True)
    with session_local() as db:
        workspace, contact, job = create_pg_claimed_job(db, suffix="zero-final-update")
        service, *_ = pg_service(db, contact.id)
        service._conditional_finalize = lambda *_args, **_kwargs: False
        with pytest.raises(DeliveryPreparationRollbackRequired) as error:
            prepare_ids(service, workspace_id=workspace.id, job_id=job.id)
        assert error.value.result.disposition is DeliveryPreparationDecision.OWNERSHIP_LOST
        assert db.scalar(
            select(func.count()).select_from(OutboundMessage).where(
                OutboundMessage.reminder_job_id == job.id
            )
        ) == 0
        job_id = job.id
        db.rollback()

    saved, outboxes = saved_state(session_local, job_id)
    assert saved.status == "locked"
    assert saved.lock_token == TOKEN
    assert saved.attempt_count == 1
    assert outboxes == []


def test_dual_fk_divergence_fails_closed_for_concurrent_workers(postgresql_head):
    session_local = sessionmaker(bind=postgresql_head, expire_on_commit=False, future=True)
    with session_local() as setup:
        workspace, contact, job = create_pg_claimed_job(setup, suffix="dual-fk")
        legacy = OutboundMessage(
            workspace_id=None,
            reminder_job_id=None,
            user_id=None,
            phone_number=None,
            channel="whatsapp",
            message_type="text",
            body="Legacy divergent binding",
            status="pending",
            attempt_count=0,
            max_attempts=3,
            idempotency_key=f"legacy-divergent:{job.id}",
        )
        setup.add(legacy)
        setup.flush()
        job.outbound_message_id = legacy.id
        setup.commit()
        workspace_id, contact_id, job_id = workspace.id, contact.id, job.id
    barrier = Barrier(2, timeout=20)

    def worker():
        with session_local() as db:
            configure_transaction(db)
            service, *_ = pg_service(db, contact_id)
            barrier.wait()
            with pytest.raises(DeliveryPreparationRollbackRequired) as error:
                prepare_ids(service, workspace_id=workspace_id, job_id=job_id)
            db.rollback()
            return error.value.result

    with ThreadPoolExecutor(max_workers=2) as executor:
        futures = [executor.submit(worker) for _ in range(2)]
        results = [future.result(timeout=20) for future in futures]

    assert all(result.disposition is DeliveryPreparationDecision.INVALID_STATE for result in results)
    assert all(result.primary_reason is DeliveryPreparationReason.OUTBOX_CONFLICT for result in results)
    saved, outboxes = saved_state(session_local, job_id)
    assert saved.status == "locked"
    assert saved.attempt_count == 1
    assert saved.outbound_message_id is not None
    assert outboxes == []
    with session_local() as verification:
        legacy = verification.get(OutboundMessage, saved.outbound_message_id)
        assert legacy.reminder_job_id is None


def test_scope_and_production_competition_fail_closed_without_external_effects(postgresql_head):
    session_local = sessionmaker(bind=postgresql_head, expire_on_commit=False, future=True)
    with session_local() as setup:
        other_workspace, _other_contact, _other_job = create_pg_claimed_job(
            setup,
            suffix="scope-other",
        )
        workspace, contact, job = create_pg_claimed_job(setup, suffix="scope-target")
        workspace_id, contact_id, job_id = workspace.id, contact.id, job.id
        other_workspace_id = other_workspace.id

    attempts = [
        (other_workspace_id, "staging"),
        (workspace_id, "development"),
        (workspace_id, "production"),
    ]

    def wrong_scope(payload):
        candidate_workspace, environment = payload
        with session_local() as db:
            configure_transaction(db)
            service, eligibility, guard, resolver, builder = pg_service(db, contact_id)
            result = prepare_ids(
                service,
                workspace_id=candidate_workspace,
                job_id=job_id,
                environment=environment,
            )
            db.rollback()
            return result, eligibility, guard, resolver, builder

    with ThreadPoolExecutor(max_workers=3) as executor:
        results = list(executor.map(wrong_scope, attempts, timeout=30))
    assert all(
        result.primary_reason is DeliveryPreparationReason.JOB_NOT_FOUND_OR_NOT_VISIBLE
        for result, *_dependencies in results
    )
    assert all(
        eligibility.contexts == guard.contexts == resolver.calls == builder.contexts == []
        for _result, eligibility, guard, resolver, builder in results
    )

    with session_local() as db:
        result = prepare_ids(
            pg_service(db, contact_id)[0],
            workspace_id=workspace_id,
            job_id=job_id,
        )
        assert result.disposition is DeliveryPreparationDecision.PREPARED
        db.commit()
    saved, outboxes = saved_state(session_local, job_id)
    assert saved.status == "sent_to_outbox"
    assert len(outboxes) == 1

    with session_local() as setup:
        production_workspace, production_contact, production_job = create_pg_claimed_job(
            setup,
            suffix="production-blocked",
            environment="production",
        )
        production_workspace_id = production_workspace.id
        production_contact_id = production_contact.id
        production_job_id = production_job.id
    barrier = Barrier(4, timeout=20)

    def production_worker():
        with session_local() as db:
            configure_transaction(db)
            service, *_ = pg_service(
                db,
                production_contact_id,
                guard=StubDeliveryGuard(DeliveryGuardDecision.BLOCKED),
            )
            barrier.wait()
            result = prepare_ids(
                service,
                workspace_id=production_workspace_id,
                job_id=production_job_id,
                environment="production",
            )
            db.commit()
            return result.disposition

    with ThreadPoolExecutor(max_workers=4) as executor:
        dispositions = [future.result(timeout=30) for future in [executor.submit(production_worker) for _ in range(4)]]
    assert dispositions.count(DeliveryPreparationDecision.BLOCKED) == 1
    production_saved, production_outboxes = saved_state(session_local, production_job_id)
    assert production_saved.status == "skipped"
    assert production_saved.attempt_count == 1
    assert_empty_lease(production_saved)
    assert production_outboxes == []


@pytest.mark.parametrize("failure_point", ["eligibility", "guard", "builder"])
def test_dependency_failure_releases_row_lock_for_next_worker(postgresql_head, failure_point):
    session_local = sessionmaker(bind=postgresql_head, expire_on_commit=False, future=True)
    with session_local() as setup:
        workspace, contact, job = create_pg_claimed_job(
            setup,
            suffix=f"dependency-error-{failure_point}",
        )
        workspace_id, contact_id, job_id = workspace.id, contact.id, job.id

    dependency_entered = Event()
    release_failure = Event()
    next_resolver_entered = Event()

    class FailingEligibility(StubEligibilityService):
        def evaluate(self, context):
            dependency_entered.set()
            assert release_failure.wait(10)
            raise RuntimeError("controlled eligibility failure")

    class FailingGuard(StubDeliveryGuard):
        def evaluate(self, context):
            dependency_entered.set()
            assert release_failure.wait(10)
            raise RuntimeError("controlled guard failure")

    def failing_builder_callback(_context):
        dependency_entered.set()
        assert release_failure.wait(10)
        raise RuntimeError("controlled snapshot failure")

    def failing_worker():
        with session_local() as db:
            configure_transaction(db)
            kwargs = {}
            if failure_point == "eligibility":
                kwargs["eligibility"] = FailingEligibility()
            elif failure_point == "guard":
                kwargs["guard"] = FailingGuard()
            else:
                kwargs["builder"] = StubSnapshotBuilder(callback=failing_builder_callback)
            service, *_ = pg_service(db, contact_id, **kwargs)
            with pytest.raises(RuntimeError, match="controlled"):
                prepare_ids(service, workspace_id=workspace_id, job_id=job_id)
            db.rollback()

    def next_worker():
        with session_local() as db:
            configure_transaction(db)
            resolver = NotifyingResolver(contact_id, next_resolver_entered)
            service, *_ = pg_service(db, contact_id, resolver=resolver)
            result = prepare_ids(service, workspace_id=workspace_id, job_id=job_id)
            db.commit()
            return result

    with ThreadPoolExecutor(max_workers=2) as executor:
        failing_future = executor.submit(failing_worker)
        assert dependency_entered.wait(10)
        next_future = executor.submit(next_worker)
        assert not next_resolver_entered.wait(0.3)
        assert not next_future.done()
        release_failure.set()
        failing_future.result(timeout=20)
        result = next_future.result(timeout=20)

    assert result.disposition is DeliveryPreparationDecision.PREPARED
    saved, outboxes = saved_state(session_local, job_id)
    assert saved.status == "sent_to_outbox"
    assert saved.attempt_count == 1
    assert len(outboxes) == 1
