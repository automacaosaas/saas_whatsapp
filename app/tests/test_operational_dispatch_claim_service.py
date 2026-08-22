from dataclasses import FrozenInstanceError, replace
from datetime import datetime, timedelta, timezone
from uuid import UUID, uuid4

import pytest
from sqlalchemy import create_engine, event, func, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import app.models  # noqa: F401
from app.core.database import Base
from app.models.outbound_dispatch_attempt import OutboundDispatchAttempt
from app.models.outbound_message import OutboundMessage
from app.services.operational_dispatch_claim_service import (
    DispatchClaimContext,
    DispatchClaimDisposition,
    DispatchClaimReason,
    DispatchClaimReleaseReason,
    OperationalDispatchClaimService,
)
from app.tests.test_delivery_preparation_schema_foundation import (
    canonical_outbound_values,
    create_graph,
    create_job,
)
from app.utils.datetime_utils import to_utc


NOW = datetime(2026, 8, 22, 12, 0, tzinfo=timezone.utc)


class MutableClock:
    def __init__(self, current: datetime = NOW) -> None:
        self.current = current

    def __call__(self) -> datetime:
        return self.current


@pytest.fixture
def database():
    engine = create_engine(
        "sqlite:///:memory:",
        future=True,
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    @event.listens_for(engine, "connect")
    def enable_foreign_keys(dbapi_connection, _connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    session_local = sessionmaker(
        bind=engine,
        autoflush=False,
        expire_on_commit=False,
        future=True,
    )
    Base.metadata.create_all(bind=engine)
    try:
        with session_local() as db:
            yield engine, db
    finally:
        engine.dispose()


def create_outbound(db, suffix="301", **overrides):
    workspace, event_model, recipient, rule = create_graph(db, suffix)
    job = create_job(
        db,
        workspace,
        event_model,
        recipient,
        rule,
        status="sent_to_outbox",
        environment="staging",
    )
    values = canonical_outbound_values(
        job,
        f"dispatch-claim:{suffix}",
        destination_normalization_version="whatsapp-e164-v1",
        eligibility_evaluated_at=NOW - timedelta(minutes=1),
        next_attempt_at=NOW - timedelta(seconds=1),
        status="pending",
    )
    values.update(overrides)
    outbound = OutboundMessage(**values)
    db.add(outbound)
    db.commit()
    return outbound


def claim_context(outbound, **overrides):
    values = {
        "workspace_id": outbound.workspace_id,
        "outbound_message_id": outbound.id,
        "environment": outbound.environment,
        "owner": "dispatch-worker-1",
        "lease_duration": timedelta(seconds=20),
    }
    values.update(overrides)
    return DispatchClaimContext(**values)


def acquire_claim(db, outbound, clock=None, **context_overrides):
    clock = clock or MutableClock()
    service = OperationalDispatchClaimService(db, sqlite_clock=clock)
    result = service.acquire(claim_context(outbound, **context_overrides), clock.current)
    assert result.disposition is DispatchClaimDisposition.CLAIMED
    assert result.identity is not None
    return service, result.identity, clock


def mark_provider_in_flight(attempt, *, outcome="in_flight", lost=False):
    evaluated_at = to_utc(attempt.dispatch_locked_at) + timedelta(seconds=1)
    attempt.revalidation_decision = "passed"
    attempt.revalidation_primary_reason = "send_time_revalidation_passed"
    attempt.revalidation_reason_codes = ["send_time_revalidation_passed"]
    attempt.revalidation_evaluated_at = evaluated_at
    attempt.revalidation_valid_until = evaluated_at + timedelta(seconds=5)
    attempt.revalidation_retryable = False
    attempt.provider_outcome = outcome
    attempt.provider_invoked_at = evaluated_at + timedelta(seconds=1)
    if outcome == "unknown":
        attempt.provider_outcome_recorded_at = evaluated_at + timedelta(seconds=2)
        attempt.provider_reason_code = "provider_response_unknown"
    if lost:
        attempt.claim_status = "lost"
        attempt.claim_ended_at = evaluated_at + timedelta(seconds=3)
        attempt.claim_end_reason = "lease_recovery"


def test_acquire_creates_frozen_sanitized_claim_without_committing(database):
    _engine, db = database
    outbound = create_outbound(db)
    service, identity, _clock = acquire_claim(db, outbound)

    attempt = db.get(OutboundDispatchAttempt, identity.dispatch_attempt_id)
    assert attempt.claim_status == "active"
    assert attempt.provider_outcome == "not_started"
    assert attempt.revalidation_decision is None
    assert UUID(identity.attempt_id).version == 4
    assert UUID(identity.provider_request_id).version == 4
    assert UUID(identity.dispatch_token).version == 4
    assert identity.dispatch_token not in repr(identity)
    assert outbound.destination not in repr(identity)
    with pytest.raises(FrozenInstanceError):
        identity.owner = "changed"

    db.rollback()
    assert db.scalar(select(func.count()).select_from(OutboundDispatchAttempt)) == 0
    assert service.validate(identity, NOW).reason is DispatchClaimReason.NOT_FOUND_OR_NOT_VISIBLE


def test_caller_commit_persists_claim_and_validate_is_read_only(database):
    _engine, db = database
    outbound = create_outbound(db, "302")
    service, identity, _clock = acquire_claim(db, outbound)
    db.commit()

    result = service.validate(identity, NOW)

    assert result.disposition is DispatchClaimDisposition.VALID
    assert result.reason is DispatchClaimReason.VALID
    assert result.identity == identity
    assert not db.dirty
    assert not db.new


@pytest.mark.parametrize(
    ("context_overrides", "reason"),
    [
        ({"workspace_id": 999999}, DispatchClaimReason.NOT_FOUND_OR_NOT_VISIBLE),
        ({"environment": "production"}, DispatchClaimReason.ENVIRONMENT_MISMATCH),
        ({"owner": ""}, DispatchClaimReason.INVALID_REQUEST),
        ({"lease_duration": timedelta(seconds=1)}, DispatchClaimReason.INVALID_REQUEST),
    ],
)
def test_acquire_fails_closed_for_invalid_scope_and_input(
    database,
    context_overrides,
    reason,
):
    _engine, db = database
    outbound = create_outbound(db, f"scope-{uuid4().hex[:6]}")
    result = OperationalDispatchClaimService(
        db,
        sqlite_clock=MutableClock(),
    ).acquire(claim_context(outbound, **context_overrides), NOW)

    assert result.reason is reason
    assert not result.succeeded
    assert db.scalar(select(func.count()).select_from(OutboundDispatchAttempt)) == 0


@pytest.mark.parametrize(
    "overrides",
    [
        {"status": "sent"},
        {"destination": None, "destination_normalization_version": None},
        {"provider_account_reference": None},
        {"attempt_count": 3, "max_attempts": 3},
        {"next_attempt_at": NOW + timedelta(minutes=1)},
    ],
)
def test_acquire_rejects_terminal_incomplete_exhausted_or_not_due_outbox(
    database,
    overrides,
):
    _engine, db = database
    outbound = create_outbound(db, f"blocked-{uuid4().hex[:6]}", **overrides)

    result = OperationalDispatchClaimService(
        db,
        sqlite_clock=MutableClock(),
    ).acquire(claim_context(outbound), NOW)

    assert result.reason is DispatchClaimReason.OUTBOUND_NOT_DISPATCHABLE
    assert db.scalar(select(func.count()).select_from(OutboundDispatchAttempt)) == 0


def test_active_claim_prevents_second_claim(database):
    _engine, db = database
    outbound = create_outbound(db, "303")
    service, _identity, _clock = acquire_claim(db, outbound)
    db.commit()

    repeated = service.acquire(
        claim_context(outbound, owner="dispatch-worker-2"),
        NOW,
    )

    assert repeated.reason is DispatchClaimReason.ALREADY_CLAIMED
    assert db.scalar(select(func.count()).select_from(OutboundDispatchAttempt)) == 1


def test_expired_not_started_claim_is_reclaimed_with_caller_controlled_transaction(database):
    _engine, db = database
    outbound = create_outbound(db, "expired-reclaim")
    clock = MutableClock()
    service, original_identity, _clock = acquire_claim(db, outbound, clock)
    db.commit()

    clock.current = original_identity.lock_expires_at - timedelta(microseconds=1)
    before_expiry = service.acquire(
        claim_context(outbound, owner="dispatch-worker-2"),
        clock.current,
    )
    assert before_expiry.reason is DispatchClaimReason.ALREADY_CLAIMED

    clock.current = original_identity.lock_expires_at
    reclaimed = service.acquire(
        claim_context(outbound, owner="dispatch-worker-2"),
        clock.current,
    )
    assert reclaimed.reason is DispatchClaimReason.CLAIMED
    assert reclaimed.identity.attempt_id != original_identity.attempt_id
    original = db.get(OutboundDispatchAttempt, original_identity.dispatch_attempt_id)
    assert original.claim_status == "released"
    assert original.claim_end_reason == "lease_expired_reclaimed"
    assert db.scalar(select(func.count()).select_from(OutboundDispatchAttempt)) == 2

    db.rollback()
    original = db.get(OutboundDispatchAttempt, original_identity.dispatch_attempt_id)
    assert original.claim_status == "active"
    assert db.scalar(select(func.count()).select_from(OutboundDispatchAttempt)) == 1

    reclaimed = service.acquire(
        claim_context(outbound, owner="dispatch-worker-2"),
        clock.current,
    )
    assert reclaimed.reason is DispatchClaimReason.CLAIMED
    db.commit()

    assert (
        service.validate(original_identity, clock.current).reason
        is DispatchClaimReason.CLAIM_INACTIVE
    )
    assert (
        service.renew(original_identity, clock.current).reason
        is DispatchClaimReason.CLAIM_INACTIVE
    )
    assert (
        service.release_before_invocation(
            original_identity,
            DispatchClaimReleaseReason.CANCELLED_BEFORE_INVOCATION,
            clock.current,
        ).reason
        is DispatchClaimReason.CLAIM_INACTIVE
    )
    assert (
        db.scalar(
            select(func.count())
            .select_from(OutboundDispatchAttempt)
            .where(OutboundDispatchAttempt.claim_status == "active")
        )
        == 1
    )


def test_same_claim_remains_valid_after_revalidation_decision(database):
    _engine, db = database
    outbound = create_outbound(db, "revalidated")
    service, identity, _clock = acquire_claim(db, outbound)
    attempt = db.get(OutboundDispatchAttempt, identity.dispatch_attempt_id)
    evaluated_at = NOW + timedelta(seconds=1)
    attempt.revalidation_decision = "passed"
    attempt.revalidation_primary_reason = "send_time_revalidation_passed"
    attempt.revalidation_reason_codes = ["send_time_revalidation_passed"]
    attempt.revalidation_evaluated_at = evaluated_at
    attempt.revalidation_valid_until = evaluated_at + timedelta(seconds=5)
    attempt.revalidation_retryable = False
    db.commit()

    result = service.validate(identity, NOW)

    assert result.reason is DispatchClaimReason.VALID
    assert result.identity == identity
    assert db.scalar(select(func.count()).select_from(OutboundDispatchAttempt)) == 1


@pytest.mark.parametrize(
    ("outcome", "lost"),
    [("in_flight", False), ("unknown", True)],
)
def test_in_flight_and_unknown_attempts_are_never_reclaimed(database, outcome, lost):
    _engine, db = database
    outbound = create_outbound(db, f"unresolved-{outcome}")
    service, identity, clock = acquire_claim(db, outbound)
    attempt = db.get(OutboundDispatchAttempt, identity.dispatch_attempt_id)
    mark_provider_in_flight(attempt, outcome=outcome, lost=lost)
    db.commit()
    clock.current = identity.lock_expires_at

    repeated = service.acquire(
        claim_context(outbound, owner="dispatch-worker-2"),
        clock.current,
    )

    assert repeated.reason is DispatchClaimReason.UNRESOLVED_ATTEMPT
    assert db.scalar(select(func.count()).select_from(OutboundDispatchAttempt)) == 1


@pytest.mark.parametrize(
    "mutator",
    [
        lambda identity: replace(identity, owner="stale-owner"),
        lambda identity: replace(identity, dispatch_token=str(uuid4())),
        lambda identity: replace(identity, attempt_id=str(uuid4())),
        lambda identity: replace(identity, provider_request_id=str(uuid4())),
    ],
)
def test_validate_rejects_stale_fence_identity(database, mutator):
    _engine, db = database
    outbound = create_outbound(db, f"fence-{uuid4().hex[:6]}")
    service, identity, _clock = acquire_claim(db, outbound)
    db.commit()

    result = service.validate(mutator(identity), NOW)

    assert result.reason is DispatchClaimReason.OWNERSHIP_LOST


def test_validate_rejects_expired_inactive_and_invoked_claims(database):
    _engine, db = database
    outbound = create_outbound(db, "304")
    clock = MutableClock()
    service, identity, _clock = acquire_claim(db, outbound, clock)
    db.commit()

    clock.current = identity.lock_expires_at
    assert service.validate(identity, clock.current).reason is DispatchClaimReason.LEASE_EXPIRED
    assert (
        service.release_before_invocation(
            identity,
            DispatchClaimReleaseReason.CANCELLED_BEFORE_INVOCATION,
            clock.current,
        ).reason
        is DispatchClaimReason.LEASE_EXPIRED
    )

    clock.current = NOW
    released = service.release_before_invocation(
        identity,
        DispatchClaimReleaseReason.CANCELLED_BEFORE_INVOCATION,
        NOW,
    )
    assert released.reason is DispatchClaimReason.RELEASED
    db.commit()
    assert service.validate(identity, NOW).reason is DispatchClaimReason.CLAIM_INACTIVE

    other = create_outbound(db, "305")
    invoked_service, invoked_identity, _clock = acquire_claim(db, other)
    attempt = db.get(OutboundDispatchAttempt, invoked_identity.dispatch_attempt_id)
    mark_provider_in_flight(attempt)
    db.commit()
    assert (
        invoked_service.validate(invoked_identity, NOW).reason
        is DispatchClaimReason.PROVIDER_ALREADY_INVOKED
    )


def test_renew_uses_fenced_cas_and_caller_rollback(database):
    _engine, db = database
    outbound = create_outbound(db, "306")
    clock = MutableClock()
    service, identity, _clock = acquire_claim(db, outbound, clock)
    db.commit()
    original_expiration = identity.lock_expires_at
    clock.current = NOW + timedelta(seconds=5)

    renewed = service.renew(identity, clock.current)

    assert renewed.reason is DispatchClaimReason.RENEWED
    assert renewed.identity.lock_expires_at == NOW + timedelta(seconds=35)
    db.rollback()
    persisted = db.get(OutboundDispatchAttempt, identity.dispatch_attempt_id)
    assert to_utc(persisted.dispatch_lock_expires_at) == original_expiration

    stale = service.renew(replace(identity, dispatch_token=str(uuid4())), clock.current)
    assert stale.reason is DispatchClaimReason.OWNERSHIP_LOST

    renewed = service.renew(identity, clock.current)
    assert renewed.reason is DispatchClaimReason.RENEWED
    db.commit()
    assert service.validate(identity, clock.current).reason is DispatchClaimReason.OWNERSHIP_LOST
    assert service.validate(renewed.identity, clock.current).reason is DispatchClaimReason.VALID


def test_release_is_fenced_sanitized_and_never_releases_invoked_attempt(database):
    _engine, db = database
    outbound = create_outbound(db, "307")
    service, identity, _clock = acquire_claim(db, outbound)
    db.commit()

    invalid = service.release_before_invocation(identity, "operator note", NOW)
    assert invalid.reason is DispatchClaimReason.INVALID_REQUEST

    released = service.release_before_invocation(
        identity,
        DispatchClaimReleaseReason.REVALIDATION_BLOCKED,
        NOW,
    )
    assert released.reason is DispatchClaimReason.RELEASED
    db.rollback()
    assert db.get(OutboundDispatchAttempt, identity.dispatch_attempt_id).claim_status == "active"

    released = service.release_before_invocation(
        identity,
        DispatchClaimReleaseReason.REVALIDATION_BLOCKED,
        NOW,
    )
    assert released.reason is DispatchClaimReason.RELEASED
    db.commit()
    attempt = db.get(OutboundDispatchAttempt, identity.dispatch_attempt_id)
    assert attempt.claim_status == "released"
    assert attempt.claim_end_reason == "revalidation_blocked"

    invoked_outbound = create_outbound(db, "308")
    invoked_service, invoked_identity, _clock = acquire_claim(db, invoked_outbound)
    invoked_attempt = db.get(OutboundDispatchAttempt, invoked_identity.dispatch_attempt_id)
    mark_provider_in_flight(invoked_attempt)
    db.commit()
    blocked = invoked_service.release_before_invocation(
        invoked_identity,
        DispatchClaimReleaseReason.CANCELLED_BEFORE_INVOCATION,
        NOW,
    )
    assert blocked.reason is DispatchClaimReason.PROVIDER_ALREADY_INVOKED
    assert db.get(OutboundDispatchAttempt, invoked_identity.dispatch_attempt_id).claim_status == "active"


def test_invalid_generated_identity_fails_closed_without_persisting(database):
    _engine, db = database
    outbound = create_outbound(db, "309")
    service = OperationalDispatchClaimService(
        db,
        sqlite_clock=MutableClock(),
        uuid_generator=lambda: "not-a-uuid",
    )

    result = service.acquire(claim_context(outbound), NOW)

    assert result.reason is DispatchClaimReason.INVALID_REQUEST
    assert db.scalar(select(func.count()).select_from(OutboundDispatchAttempt)) == 0
