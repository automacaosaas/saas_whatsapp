from __future__ import annotations

from datetime import timedelta
import os

import pytest
from sqlalchemy import event, func, insert, select, text, update
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session, sessionmaker

from app.models.contact import Contact
from app.models.event import Event
from app.models.notification_recipient import NotificationRecipient
from app.models.outbound_message import OutboundMessage
from app.models.reminder_job import ReminderJob
from app.models.reminder_rule import ReminderRule
from app.models.workspace import Workspace
from app.services.delivery_preparation_service import (
    DeliveryPreparationDecision,
    DeliveryPreparationReason,
    DeliveryPreparationRollbackRequired,
    DeliveryPreparationService,
)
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
    StubDestinationGuard,
    StubEligibilityService,
    StubGuardEvidenceResolver,
    StubProviderCapabilityGuard,
    StubSnapshotBuilder,
    StubTemplateRenderingPipeline,
    TrackingSession,
    inserted_outbox_values,
)
from app.services.delivery_eligibility_service import DeliveryEligibilityDecision
from app.services.delivery_guard import DeliveryGuardDecision
from app.utils.datetime_utils import to_utc


POSTGRESQL_URL = os.getenv("DELIVERY_PREPARATION_POSTGRESQL_URL")
POSTGRESQL_REQUIRED = os.getenv("REQUIRE_DELIVERY_PREPARATION_POSTGRESQL") == "1"

if POSTGRESQL_REQUIRED and not POSTGRESQL_URL:
    raise RuntimeError(
        "REQUIRE_DELIVERY_PREPARATION_POSTGRESQL=1 requires DELIVERY_PREPARATION_POSTGRESQL_URL."
    )

pytestmark = pytest.mark.skipif(
    not POSTGRESQL_URL,
    reason="Delivery preparation service PostgreSQL tests require an explicit disposable database URL.",
)


def create_pg_claimed_job(
    db: Session,
    *,
    suffix: str,
    environment: str = "staging",
    token: str = TOKEN,
    lease_duration: timedelta = timedelta(seconds=60),
) -> tuple[Workspace, Contact, ReminderJob]:
    database_now = to_utc(db.scalar(select(func.clock_timestamp())))
    workspace = Workspace(name=f"PG preparation {suffix}", type="personal")
    db.add(workspace)
    db.flush()
    contact = Contact(
        workspace_id=workspace.id,
        name=f"PG contact {suffix}",
        phone=f"+551198{workspace.id:08d}",
        email=f"pg-preparation-{suffix}@example.invalid",
        kind="client",
    )
    db.add(contact)
    db.flush()
    event_record = Event(
        workspace_id=workspace.id,
        primary_contact_id=contact.id,
        type="appointment",
        status="scheduled",
        title=f"PG event {suffix}",
        starts_at=database_now + timedelta(days=1),
    )
    db.add(event_record)
    db.flush()
    recipient = NotificationRecipient(
        workspace_id=workspace.id,
        event_id=event_record.id,
        contact_id=contact.id,
        role="patient",
        channel="whatsapp",
        destination=DESTINATION,
        status="active",
        requires_response=False,
        response_status="not_required",
    )
    db.add(recipient)
    db.flush()
    rule = ReminderRule(
        workspace_id=workspace.id,
        event_id=event_record.id,
        notification_recipient_id=recipient.id,
        type="before_event",
        status="active",
        channel="whatsapp",
        template_key="appointment_reminder",
        max_attempts=3,
    )
    db.add(rule)
    db.flush()
    job = ReminderJob(
        workspace_id=workspace.id,
        event_id=event_record.id,
        notification_recipient_id=recipient.id,
        reminder_rule_id=rule.id,
        status="locked",
        channel="whatsapp",
        scheduled_for=database_now - timedelta(minutes=5),
        environment=environment,
        locked_at=database_now - timedelta(seconds=5),
        locked_by=OWNER,
        lock_token=token,
        lock_expires_at=database_now + lease_duration,
        attempt_count=1,
        max_attempts=3,
        last_attempt_at=database_now - timedelta(seconds=5),
        next_attempt_at=None,
        idempotency_key=f"pg-preparation:{workspace.id}:{suffix}",
        template_key="appointment_reminder",
    )
    db.add(job)
    db.commit()
    db.refresh(job)
    if isinstance(db, TrackingSession):
        db.commit_calls = 0
        db.rollback_calls = 0
    return workspace, contact, job


def pg_service(
    db: Session,
    contact_id: int,
    *,
    eligibility=None,
    guard=None,
    resolver=None,
    builder=None,
    minimum_remaining_lease: timedelta = timedelta(milliseconds=10),
):
    eligibility = eligibility or StubEligibilityService()
    guard = guard or StubDeliveryGuard()
    resolver = resolver or StubContextResolver(contact_id)
    builder = builder or StubSnapshotBuilder()
    service = DeliveryPreparationService(
        db,
        eligibility_service=eligibility,
        delivery_guard=guard,
        destination_guard=StubDestinationGuard(),
        provider_capability_guard=StubProviderCapabilityGuard(),
        guard_evidence_resolver=StubGuardEvidenceResolver(),
        context_resolver=resolver,
        template_rendering_pipeline=StubTemplateRenderingPipeline(),
        snapshot_builder=builder,
        eligibility_max_age=timedelta(minutes=5),
        minimum_remaining_lease=minimum_remaining_lease,
        dispatch_max_attempts=4,
        sqlite_clock=lambda: (_ for _ in ()).throw(AssertionError("SQLite clock used on PostgreSQL")),
    )
    return service, eligibility, guard, resolver, builder


def prepare(service: DeliveryPreparationService, job: ReminderJob, **overrides):
    payload = {
        "workspace_id": job.workspace_id,
        "job_id": job.id,
        "environment": job.environment,
        "owner": OWNER,
        "lock_token": TOKEN,
    }
    payload.update(overrides)
    return service.prepare_claimed_job(**payload)


def test_postgresql_uses_row_lock_database_clocks_on_conflict_and_external_commit(postgresql_head):
    session_local = sessionmaker(
        bind=postgresql_head,
        class_=TrackingSession,
        expire_on_commit=False,
        future=True,
    )
    statements: list[str] = []

    @event.listens_for(postgresql_head, "before_cursor_execute")
    def capture(_conn, _cursor, statement, _parameters, _context, _executemany):
        statements.append(statement)

    try:
        with session_local() as db:
            _, contact, job = create_pg_claimed_job(db, suffix="sql-contract")
            service, eligibility, guard, resolver, builder = pg_service(db, contact.id)
            result = prepare(service, job)

            assert result.disposition is DeliveryPreparationDecision.PREPARED
            assert result.evaluated_at.tzinfo is not None
            assert db.commit_calls == 0
            assert db.rollback_calls == 0
            assert eligibility.contexts[0].evaluated_at is resolver.calls[0][1]
            assert guard.contexts[0].evaluated_at is eligibility.contexts[0].evaluated_at
            assert builder.contexts[0].evaluated_at is eligibility.contexts[0].evaluated_at
            db.commit()
    finally:
        event.remove(postgresql_head, "before_cursor_execute", capture)

    normalized = [" ".join(statement.lower().split()) for statement in statements]
    job_selects = [statement for statement in normalized if "from reminder_jobs" in statement]
    assert any("for update" in statement for statement in job_selects)
    assert sum("clock_timestamp" in statement for statement in normalized) >= 2
    assert any(
        "insert into outbound_messages" in statement
        and "on conflict (reminder_job_id) do nothing" in statement
        and "returning outbound_messages.id" in statement
        for statement in normalized
    )


def test_postgresql_row_lock_is_held_until_caller_finishes_transaction(postgresql_head):
    session_local = sessionmaker(bind=postgresql_head, expire_on_commit=False, future=True)
    with session_local() as first, session_local() as second:
        _, contact, job = create_pg_claimed_job(first, suffix="row-lock")
        job_id = job.id
        result = prepare(pg_service(first, contact.id)[0], job)
        assert result.disposition is DeliveryPreparationDecision.PREPARED

        second.execute(text("SET LOCAL lock_timeout = '200ms'"))
        with pytest.raises(OperationalError):
            second.execute(
                update(ReminderJob)
                    .where(ReminderJob.id == job_id)
                .values(failure_reason="must-not-win")
            )
        second.rollback()
        first.rollback()

    with session_local() as verification:
        assert verification.scalar(
            select(func.count()).select_from(OutboundMessage).where(OutboundMessage.reminder_job_id == job_id)
        ) == 0
        restored = verification.get(ReminderJob, job_id)
        assert restored.status == "locked"
        assert restored.failure_reason is None


def test_postgresql_success_snapshot_binding_and_external_rollback(postgresql_head):
    session_local = sessionmaker(bind=postgresql_head, expire_on_commit=False, future=True)
    with session_local() as db:
        _, contact, job = create_pg_claimed_job(db, suffix="rollback")
        job_id = job.id
        service, *_ = pg_service(db, contact.id)
        result = prepare(service, job)
        outbound = db.get(OutboundMessage, result.outbound_message_id)

        assert outbound.workspace_id == job.workspace_id
        assert outbound.reminder_job_id == job.id
        assert outbound.environment == job.environment
        assert outbound.destination == DESTINATION
        assert outbound.provider == "meta"
        assert outbound.provider_route_key == "meta-staging-primary"
        assert outbound.idempotency_key == service.build_idempotency_key(job.idempotency_key)
        assert outbound.raw_payload is None
        assert job.idempotency_key not in outbound.idempotency_key
        db.rollback()

    with session_local() as verification:
        assert verification.scalar(
            select(func.count()).select_from(OutboundMessage).where(OutboundMessage.reminder_job_id == job_id)
        ) == 0
        restored = verification.get(ReminderJob, job_id)
        assert restored.status == "locked"
        assert restored.lock_token == TOKEN
        assert restored.attempt_count == 1


def test_postgresql_final_clock_expiry_returns_ownership_lost_and_rolls_back_insert(
    postgresql_head,
    monkeypatch: pytest.MonkeyPatch,
):
    session_local = sessionmaker(bind=postgresql_head, expire_on_commit=False, future=True)
    with session_local() as db:
        _, contact, job = create_pg_claimed_job(db, suffix="final-expiry")
        job_id = job.id
        lease_expires_at = to_utc(job.lock_expires_at)
        database_times = iter(
            (
                lease_expires_at - timedelta(seconds=10),
                lease_expires_at + timedelta(microseconds=1),
            )
        )
        builder = StubSnapshotBuilder()
        service, *_ = pg_service(
            db,
            contact.id,
            builder=builder,
            minimum_remaining_lease=timedelta(milliseconds=5),
        )
        monkeypatch.setattr(service, "_database_now", lambda: next(database_times))

        with pytest.raises(DeliveryPreparationRollbackRequired) as error:
            prepare(service, job)
        assert error.value.result.disposition is DeliveryPreparationDecision.OWNERSHIP_LOST
        assert error.value.result.primary_reason is DeliveryPreparationReason.OWNERSHIP_LOST
        assert db.scalar(
            select(func.count()).select_from(OutboundMessage).where(OutboundMessage.reminder_job_id == job.id)
        ) == 0
        db.rollback()

    with session_local() as verification:
        restored = verification.get(ReminderJob, job_id)
        assert restored.status == "locked"
        assert restored.lock_token == TOKEN
        assert verification.scalar(
            select(func.count()).select_from(OutboundMessage).where(OutboundMessage.reminder_job_id == job_id)
        ) == 0


def test_postgresql_stale_token_cannot_mutate_current_owner_state(postgresql_head):
    session_local = sessionmaker(bind=postgresql_head, expire_on_commit=False, future=True)
    with session_local() as db:
        _, contact, job = create_pg_claimed_job(db, suffix="stale-token", token=OTHER_TOKEN)
        job_id = job.id
        service, eligibility, guard, resolver, builder = pg_service(db, contact.id)

        with pytest.raises(DeliveryPreparationRollbackRequired) as error:
            prepare(service, job, lock_token=TOKEN)
        assert error.value.result.disposition is DeliveryPreparationDecision.OWNERSHIP_LOST
        assert error.value.result.primary_reason is DeliveryPreparationReason.OWNERSHIP_MISMATCH
        assert eligibility.contexts == guard.contexts == resolver.calls == builder.contexts == []
        db.rollback()

    with session_local() as verification:
        restored = verification.get(ReminderJob, job_id)
        assert restored.lock_token == OTHER_TOKEN
        assert restored.status == "locked"
        assert verification.scalar(
            select(func.count()).select_from(OutboundMessage).where(OutboundMessage.reminder_job_id == job_id)
        ) == 0


def test_postgresql_already_prepared_is_idempotent_and_read_only(postgresql_head):
    session_local = sessionmaker(
        bind=postgresql_head,
        class_=TrackingSession,
        expire_on_commit=False,
        future=True,
    )
    with session_local() as db:
        _, contact, job = create_pg_claimed_job(db, suffix="already")
        first = prepare(pg_service(db, contact.id)[0], job)
        db.commit()
        db.commit_calls = 0
        service, eligibility, guard, resolver, builder = pg_service(db, contact.id)

        second = prepare(service, job)

        assert second.disposition is DeliveryPreparationDecision.ALREADY_PREPARED
        assert second.outbound_message_id == first.outbound_message_id
        assert not second.reconciled_existing_outbox
        assert db.scalar(
            select(func.count()).select_from(OutboundMessage).where(OutboundMessage.reminder_job_id == job.id)
        ) == 1
        assert eligibility.contexts == guard.contexts == builder.contexts == []
        assert len(resolver.calls) == 1
        assert resolver.calls[0][0] == job.id
        assert db.commit_calls == 0


def test_postgresql_consistent_conflict_reconciles_and_inconsistent_conflict_fails_closed(postgresql_head):
    session_local = sessionmaker(bind=postgresql_head, expire_on_commit=False, future=True)
    with session_local() as db:
        _, contact, first_job = create_pg_claimed_job(db, suffix="conflict-consistent")
        holder = {}

        def insert_consistent(context):
            snapshot = StubSnapshotBuilder().build(context=context)
            db.execute(
                insert(OutboundMessage).values(
                    **inserted_outbox_values(holder["service"], snapshot, first_job)
                )
            )

        service, *_ = pg_service(db, contact.id, builder=StubSnapshotBuilder(callback=insert_consistent))
        holder["service"] = service
        result = prepare(service, first_job)
        assert result.disposition is DeliveryPreparationDecision.ALREADY_PREPARED
        assert result.reconciled_existing_outbox
        assert db.scalar(
            select(func.count()).select_from(OutboundMessage).where(OutboundMessage.reminder_job_id == first_job.id)
        ) == 1
        db.commit()

        _, second_contact, second_job = create_pg_claimed_job(db, suffix="conflict-inconsistent")
        holder = {}

        def insert_inconsistent(context):
            snapshot = StubSnapshotBuilder(overrides={"body": "Different"}).build(context=context)
            db.execute(
                insert(OutboundMessage).values(
                    **inserted_outbox_values(holder["service"], snapshot, second_job)
                )
            )

        service, *_ = pg_service(
            db,
            second_contact.id,
            builder=StubSnapshotBuilder(callback=insert_inconsistent),
        )
        holder["service"] = service
        with pytest.raises(DeliveryPreparationRollbackRequired) as error:
            prepare(service, second_job)
        assert error.value.result.disposition is DeliveryPreparationDecision.INVALID_STATE
        assert error.value.result.primary_reason is DeliveryPreparationReason.OUTBOX_CONFLICT
        assert db.scalar(
            select(func.count()).select_from(OutboundMessage).where(OutboundMessage.reminder_job_id == second_job.id)
        ) == 1
        db.rollback()


def test_postgresql_blocked_and_indeterminate_preserve_canonical_transaction_semantics(postgresql_head):
    session_local = sessionmaker(bind=postgresql_head, expire_on_commit=False, future=True)
    with session_local() as db:
        _, contact, blocked_job = create_pg_claimed_job(db, suffix="blocked")
        blocked_job_id = blocked_job.id
        blocked_service, *_ = pg_service(
            db,
            contact.id,
            eligibility=StubEligibilityService(DeliveryEligibilityDecision.NOT_ELIGIBLE),
        )
        blocked = prepare(blocked_service, blocked_job)
        assert blocked.disposition is DeliveryPreparationDecision.BLOCKED
        db.commit()

        _, contact, indeterminate_job = create_pg_claimed_job(db, suffix="indeterminate")
        indeterminate_job_id = indeterminate_job.id
        indeterminate_service, *_ = pg_service(
            db,
            contact.id,
            guard=StubDeliveryGuard(DeliveryGuardDecision.INDETERMINATE),
        )
        with pytest.raises(DeliveryPreparationRollbackRequired) as error:
            prepare(indeterminate_service, indeterminate_job)
        assert error.value.result.disposition is DeliveryPreparationDecision.INDETERMINATE
        db.rollback()

    with session_local() as verification:
        saved_blocked = verification.get(ReminderJob, blocked_job_id)
        saved_indeterminate = verification.get(ReminderJob, indeterminate_job_id)
        assert saved_blocked.status == "skipped"
        assert saved_blocked.lock_token is None
        assert saved_blocked.attempt_count == 1
        assert saved_indeterminate.status == "locked"
        assert saved_indeterminate.lock_token == TOKEN
        assert verification.scalar(
            select(func.count()).select_from(OutboundMessage).where(
                OutboundMessage.reminder_job_id.in_([blocked_job_id, indeterminate_job_id])
            )
        ) == 0


def test_postgresql_workspace_and_environment_scope_never_runs_dependencies(postgresql_head):
    session_local = sessionmaker(bind=postgresql_head, expire_on_commit=False, future=True)
    with session_local() as db:
        other_workspace, _, _ = create_pg_claimed_job(db, suffix="scope-other")
        _, contact, job = create_pg_claimed_job(db, suffix="scope-target")
        service, eligibility, guard, resolver, builder = pg_service(db, contact.id)

        cross_workspace = prepare(service, job, workspace_id=other_workspace.id)
        wrong_environment = prepare(service, job, environment="development")

        assert cross_workspace.primary_reason is DeliveryPreparationReason.JOB_NOT_FOUND_OR_NOT_VISIBLE
        assert wrong_environment.primary_reason is DeliveryPreparationReason.JOB_NOT_FOUND_OR_NOT_VISIBLE
        assert eligibility.contexts == guard.contexts == resolver.calls == builder.contexts == []
        assert db.scalar(
            select(func.count()).select_from(OutboundMessage).where(OutboundMessage.reminder_job_id == job.id)
        ) == 0
