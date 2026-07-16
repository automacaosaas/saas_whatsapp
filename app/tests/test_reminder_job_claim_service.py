from datetime import datetime, timedelta, timezone
from uuid import UUID

import pytest
from sqlalchemy import create_engine, event, func, select, text
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

import app.models  # noqa: F401
from app.core.database import Base
from app.models.outbound_message import OutboundMessage
from app.models.reminder_job import ReminderJob
from app.services.reminder_job_claim_service import (
    ClaimDisposition,
    ClaimFailureReason,
    ReminderJobClaimService,
)
from app.tests.test_delivery_preparation_schema_foundation import (
    canonical_outbound_values,
    create_graph,
    create_job,
    outbound_values,
)


NOW = datetime(2026, 7, 16, 12, 0, tzinfo=timezone.utc)
LEASE_DURATION = timedelta(seconds=60)


class MutableClock:
    def __init__(self, value: datetime = NOW):
        self.value = value

    def __call__(self) -> datetime:
        return self.value


class TokenSequence:
    def __init__(self, start: int = 1):
        self._next = start

    def __call__(self) -> str:
        token = str(UUID(int=self._next, version=4))
        self._next += 1
        return token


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

    testing_session_local = sessionmaker(
        bind=engine,
        autoflush=False,
        autocommit=False,
        expire_on_commit=False,
        future=True,
    )
    Base.metadata.create_all(bind=engine)
    try:
        with testing_session_local() as db:
            yield engine, db
    finally:
        engine.dispose()


def create_due_job(
    db: Session,
    suffix: str,
    *,
    scheduled_for: datetime = NOW - timedelta(minutes=5),
    **overrides,
) -> tuple:
    workspace, event_model, recipient, rule = create_graph(db, suffix)
    job = create_job(
        db,
        workspace,
        event_model,
        recipient,
        rule,
        scheduled_for=scheduled_for,
        environment=overrides.pop("environment", "staging"),
        attempt_count=overrides.pop("attempt_count", 0),
        max_attempts=overrides.pop("max_attempts", 3),
        idempotency_key=overrides.pop("idempotency_key", f"claim:{suffix}"),
        **overrides,
    )
    return workspace, event_model, recipient, rule, job


def build_service(
    db: Session,
    *,
    clock: MutableClock | None = None,
    tokens: TokenSequence | None = None,
    max_batch_size: int = 25,
) -> ReminderJobClaimService:
    return ReminderJobClaimService(
        db,
        sqlite_clock=clock or MutableClock(),
        token_generator=tokens or TokenSequence(),
        max_batch_size=max_batch_size,
    )


def claim(service: ReminderJobClaimService, workspace_id: int, job_id: int, **overrides):
    return service.claim_job(
        workspace_id=workspace_id,
        job_id=job_id,
        environment=overrides.pop("environment", "staging"),
        owner=overrides.pop("owner", "worker-a"),
        lease_duration=overrides.pop("lease_duration", LEASE_DURATION),
        **overrides,
    )


def test_claim_job_sets_complete_lease_attempt_metadata_and_no_outbox(database):
    _engine, db = database
    workspace, _event, _recipient, _rule, job = create_due_job(db, "claim-success")
    result = claim(build_service(db), workspace.id, job.id)
    db.refresh(job)

    assert result.claimed
    assert result.disposition is ClaimDisposition.CLAIMED
    assert result.reason is ClaimFailureReason.CLAIMED
    assert result.claimed_job.job_id == job.id
    assert result.claimed_job.workspace_id == workspace.id
    assert result.claimed_job.owner == "worker-a"
    assert UUID(result.claimed_job.lock_token).version == 4
    assert result.claimed_job.locked_at == NOW
    assert result.claimed_job.lock_expires_at == NOW + LEASE_DURATION
    assert result.claimed_job.attempt_count == 1
    assert job.status == "locked"
    assert job.locked_at == NOW
    assert job.locked_by == "worker-a"
    assert job.lock_token == result.claimed_job.lock_token
    assert job.lock_expires_at == NOW + LEASE_DURATION
    assert job.attempt_count == 1
    assert job.last_attempt_at == NOW
    assert job.next_attempt_at is None
    assert db.scalar(select(func.count()).select_from(OutboundMessage)) == 0


def test_claim_service_never_commits_and_external_rollback_reverts_claim(database, monkeypatch):
    _engine, db = database
    workspace, _event, _recipient, _rule, job = create_due_job(db, "rollback")

    def unexpected_commit():
        raise AssertionError("Claim service must not commit.")

    monkeypatch.setattr(db, "commit", unexpected_commit)
    result = claim(build_service(db), workspace.id, job.id)
    assert result.claimed
    db.rollback()
    saved = db.get(ReminderJob, job.id)
    assert saved.status == "pending"
    assert saved.attempt_count == 0
    assert (saved.locked_at, saved.locked_by, saved.lock_token, saved.lock_expires_at) == (
        None,
        None,
        None,
        None,
    )


def test_external_commit_persists_claim(database):
    _engine, db = database
    workspace, _event, _recipient, _rule, job = create_due_job(db, "commit")
    result = claim(build_service(db), workspace.id, job.id)
    db.commit()
    db.expire_all()

    saved = db.get(ReminderJob, job.id)
    assert saved.status == "locked"
    assert saved.lock_token == result.claimed_job.lock_token
    assert saved.attempt_count == 1


def test_losing_claim_returns_active_lease_without_incrementing_attempt(database):
    _engine, db = database
    workspace, _event, _recipient, _rule, job = create_due_job(db, "loser")
    service = build_service(db)
    first = claim(service, workspace.id, job.id)
    second = claim(service, workspace.id, job.id, owner="worker-b")
    db.refresh(job)

    assert first.claimed
    assert not second.claimed
    assert second.reason is ClaimFailureReason.ACTIVE_LEASE
    assert job.attempt_count == 1
    assert job.lock_token == first.claimed_job.lock_token


@pytest.mark.parametrize(
    ("scheduled_for", "next_attempt_at", "expected"),
    [
        (NOW, None, True),
        (NOW - timedelta(seconds=1), NOW, True),
        (NOW + timedelta(microseconds=1), None, False),
        (NOW - timedelta(minutes=1), NOW + timedelta(microseconds=1), False),
    ],
)
def test_due_boundary_uses_scheduled_and_next_attempt(database, scheduled_for, next_attempt_at, expected):
    _engine, db = database
    workspace, _event, _recipient, _rule, job = create_due_job(
        db,
        f"due-{scheduled_for.timestamp()}-{next_attempt_at}",
        scheduled_for=scheduled_for,
        next_attempt_at=next_attempt_at,
    )
    result = claim(build_service(db), workspace.id, job.id)
    assert result.claimed is expected
    if not expected:
        assert result.reason is ClaimFailureReason.NOT_DUE


@pytest.mark.parametrize(
    "status",
    ["ready", "sent_to_outbox", "sent", "skipped", "cancelled", "failed", "expired"],
)
def test_non_claimable_real_statuses_fail_closed(database, status):
    _engine, db = database
    workspace, _event, _recipient, _rule, job = create_due_job(db, f"status-{status}", status=status)
    result = claim(build_service(db), workspace.id, job.id)
    assert result.disposition is ClaimDisposition.NOT_CLAIMABLE
    assert result.reason is ClaimFailureReason.TERMINAL_STATUS
    assert job.attempt_count == 0


@pytest.mark.parametrize(
    ("attempt_count", "max_attempts", "expected_reason"),
    [
        (None, 3, ClaimFailureReason.INVALID_ATTEMPT_STATE),
        (0, None, ClaimFailureReason.INVALID_ATTEMPT_STATE),
        (3, 3, ClaimFailureReason.ATTEMPTS_EXHAUSTED),
        (4, 3, ClaimFailureReason.INVALID_ATTEMPT_STATE),
    ],
)
def test_invalid_or_exhausted_attempt_states_do_not_mutate(
    database,
    attempt_count,
    max_attempts,
    expected_reason,
):
    _engine, db = database
    workspace, _event, _recipient, _rule, job = create_due_job(
        db,
        f"attempt-{attempt_count}-{max_attempts}",
        attempt_count=attempt_count,
        max_attempts=max_attempts,
    )
    result = claim(build_service(db), workspace.id, job.id)
    assert result.reason is expected_reason
    assert job.attempt_count == attempt_count
    assert job.lock_token is None


def test_final_available_attempt_can_be_claimed_exactly_once(database):
    _engine, db = database
    workspace, _event, _recipient, _rule, job = create_due_job(
        db,
        "attempt-final",
        attempt_count=2,
        max_attempts=3,
    )
    service = build_service(db)
    result = claim(service, workspace.id, job.id)
    db.refresh(job)

    assert result.claimed
    assert job.attempt_count == 3
    service.release_claim(
        workspace_id=workspace.id,
        job_id=job.id,
        environment="staging",
        owner="worker-a",
        lock_token=result.claimed_job.lock_token,
    )
    blocked = claim(service, workspace.id, job.id)
    assert blocked.reason is ClaimFailureReason.ATTEMPTS_EXHAUSTED
    assert job.attempt_count == 3


def test_cross_workspace_and_missing_job_are_indistinguishable(database):
    _engine, db = database
    workspace, _event, _recipient, _rule, job = create_due_job(db, "tenant-a")
    other_workspace, _event_b, _recipient_b, _rule_b = create_graph(db, "tenant-b")
    service = build_service(db)

    cross_tenant = claim(service, other_workspace.id, job.id)
    missing = claim(service, workspace.id, job.id + 9999)
    assert cross_tenant.reason is ClaimFailureReason.NOT_FOUND_OR_NOT_VISIBLE
    assert missing.reason is ClaimFailureReason.NOT_FOUND_OR_NOT_VISIBLE
    assert job.attempt_count == 0


def test_environment_is_exact_and_required_on_every_operation(database):
    _engine, db = database
    workspace, _event, _recipient, _rule, job = create_due_job(db, "env")
    service = build_service(db)
    mismatch = claim(service, workspace.id, job.id, environment="production")
    assert mismatch.reason is ClaimFailureReason.INVALID_ENVIRONMENT
    assert job.attempt_count == 0

    with pytest.raises(ValueError, match="Invalid environment"):
        claim(service, workspace.id, job.id, environment="Staging")
    with pytest.raises(ValueError, match="Invalid environment"):
        claim(service, workspace.id, job.id, environment="")


def test_job_with_null_environment_is_not_claimable(database):
    _engine, db = database
    workspace, _event, _recipient, _rule, job = create_due_job(db, "env-null", environment=None)
    result = claim(build_service(db), workspace.id, job.id)
    assert result.reason is ClaimFailureReason.INVALID_ENVIRONMENT
    assert job.attempt_count == 0


def test_legacy_outbox_link_blocks_claim_without_creating_or_changing_outbox(database):
    _engine, db = database
    workspace, _event, _recipient, _rule, job = create_due_job(db, "legacy-outbox")
    outbound = OutboundMessage(**outbound_values("legacy:claim-block"))
    db.add(outbound)
    db.commit()
    job.outbound_message_id = outbound.id
    db.commit()

    result = claim(build_service(db), workspace.id, job.id)
    assert result.reason is ClaimFailureReason.ALREADY_PREPARED
    assert job.attempt_count == 0
    assert db.scalar(select(func.count()).select_from(OutboundMessage)) == 1


def test_canonical_outbox_link_blocks_claim(database):
    _engine, db = database
    workspace, _event, _recipient, _rule, job = create_due_job(db, "canonical-outbox")
    outbound = OutboundMessage(**canonical_outbound_values(job, "canonical:claim-block"))
    db.add(outbound)
    db.commit()

    result = claim(build_service(db), workspace.id, job.id)
    assert result.reason is ClaimFailureReason.ALREADY_PREPARED
    assert job.attempt_count == 0
    assert db.scalar(select(func.count()).select_from(OutboundMessage)) == 1


def test_divergent_dual_foreign_keys_are_indeterminate(database):
    _engine, db = database
    workspace, _event, _recipient, _rule, job = create_due_job(db, "dual-divergent")
    legacy = OutboundMessage(**outbound_values("legacy:dual-divergent"))
    db.add(legacy)
    db.commit()
    job.outbound_message_id = legacy.id
    db.commit()
    canonical = OutboundMessage(**canonical_outbound_values(job, "canonical:dual-divergent"))
    db.add(canonical)
    db.commit()

    result = claim(build_service(db), workspace.id, job.id)
    assert result.disposition is ClaimDisposition.INDETERMINATE
    assert result.reason is ClaimFailureReason.INVALID_LEGACY_STATE
    assert job.attempt_count == 0


def test_legacy_lock_pair_is_indeterminate_and_not_normalized(database):
    _engine, db = database
    workspace, _event, _recipient, _rule, job = create_due_job(
        db,
        "legacy-lease",
        status="locked",
        locked_at=NOW - timedelta(minutes=5),
        locked_by="legacy-worker",
    )
    result = claim(build_service(db), workspace.id, job.id)
    db.refresh(job)
    assert result.reason is ClaimFailureReason.INVALID_LEGACY_STATE
    assert job.locked_by == "legacy-worker"
    assert job.lock_token is None
    assert job.attempt_count == 0


def test_partial_lease_state_is_rejected_without_normalization(database):
    _engine, db = database
    workspace, _event, _recipient, _rule, job = create_due_job(db, "partial-lease")
    db.execute(text("PRAGMA ignore_check_constraints=ON"))
    db.execute(
        text("UPDATE reminder_jobs SET lock_token = :token WHERE id = :job_id"),
        {"token": str(UUID(int=99, version=4)), "job_id": job.id},
    )
    db.commit()
    db.execute(text("PRAGMA ignore_check_constraints=OFF"))

    result = claim(build_service(db), workspace.id, job.id)
    db.refresh(job)
    assert result.reason is ClaimFailureReason.PARTIAL_LEASE_STATE
    assert job.lock_token is not None
    assert job.attempt_count == 0


@pytest.mark.parametrize(
    ("column", "value", "expected_reason"),
    [
        ("attempt_count", -1, ClaimFailureReason.INVALID_ATTEMPT_STATE),
        ("max_attempts", 0, ClaimFailureReason.INVALID_ATTEMPT_STATE),
        ("max_attempts", -1, ClaimFailureReason.INVALID_ATTEMPT_STATE),
        ("idempotency_key", "", ClaimFailureReason.INVALID_LEGACY_STATE),
    ],
)
def test_corrupted_claim_metadata_fails_closed_without_normalization(
    database,
    column,
    value,
    expected_reason,
):
    _engine, db = database
    workspace, _event, _recipient, _rule, job = create_due_job(
        db,
        f"corrupt-{column}-{value}",
    )
    db.execute(text("PRAGMA ignore_check_constraints=ON"))
    db.execute(
        text(f"UPDATE reminder_jobs SET {column} = :value WHERE id = :job_id"),
        {"value": value, "job_id": job.id},
    )
    db.commit()
    db.execute(text("PRAGMA ignore_check_constraints=OFF"))

    result = claim(build_service(db), workspace.id, job.id)
    db.refresh(job)
    assert result.reason is expected_reason
    assert getattr(job, column) == value
    assert job.lock_token is None


def test_expired_complete_lease_is_reclaimed_with_new_token_and_increment(database):
    _engine, db = database
    old_token = str(UUID(int=50, version=4))
    workspace, _event, _recipient, _rule, job = create_due_job(
        db,
        "reclaim",
        status="locked",
        locked_at=NOW - timedelta(minutes=2),
        locked_by="worker-old",
        lock_token=old_token,
        lock_expires_at=NOW - timedelta(minutes=1),
        attempt_count=1,
    )
    result = claim(build_service(db, tokens=TokenSequence(100)), workspace.id, job.id, owner="worker-new")
    db.refresh(job)

    assert result.claimed
    assert result.claimed_job.lock_token != old_token
    assert job.locked_by == "worker-new"
    assert job.locked_at == NOW
    assert job.lock_expires_at == NOW + LEASE_DURATION
    assert job.attempt_count == 2


def test_old_token_cannot_renew_or_release_after_reclaim(database):
    _engine, db = database
    clock = MutableClock()
    tokens = TokenSequence(200)
    workspace, _event, _recipient, _rule, job = create_due_job(db, "stale-worker")
    service = build_service(db, clock=clock, tokens=tokens)
    first = claim(service, workspace.id, job.id, owner="worker-a")
    clock.value = NOW + timedelta(seconds=61)
    second = claim(service, workspace.id, job.id, owner="worker-b")

    stale_renew = service.renew_claim(
        workspace_id=workspace.id,
        job_id=job.id,
        environment="staging",
        owner="worker-a",
        lock_token=first.claimed_job.lock_token,
        lease_duration=LEASE_DURATION,
    )
    stale_release = service.release_claim(
        workspace_id=workspace.id,
        job_id=job.id,
        environment="staging",
        owner="worker-a",
        lock_token=first.claimed_job.lock_token,
    )
    db.refresh(job)

    assert second.claimed
    assert not stale_renew.applied
    assert stale_renew.reason is ClaimFailureReason.OWNERSHIP_LOST
    assert not stale_release.applied
    assert stale_release.reason is ClaimFailureReason.OWNERSHIP_LOST
    assert job.lock_token == second.claimed_job.lock_token
    assert job.locked_by == "worker-b"
    assert job.attempt_count == 2
    assert db.scalar(select(func.count()).select_from(OutboundMessage)) == 0


def test_renew_extends_active_lease_without_changing_token_owner_status_or_attempt(database):
    _engine, db = database
    clock = MutableClock()
    workspace, _event, _recipient, _rule, job = create_due_job(db, "renew")
    service = build_service(db, clock=clock)
    acquired = claim(service, workspace.id, job.id)
    clock.value = NOW + timedelta(seconds=30)
    renewed = service.renew_claim(
        workspace_id=workspace.id,
        job_id=job.id,
        environment="staging",
        owner="worker-a",
        lock_token=acquired.claimed_job.lock_token,
        lease_duration=LEASE_DURATION,
    )
    db.refresh(job)

    assert renewed.applied
    assert renewed.claimed_job.lock_expires_at == NOW + timedelta(seconds=90)
    assert renewed.claimed_job.lock_token == acquired.claimed_job.lock_token
    assert job.status == "locked"
    assert job.locked_at == NOW
    assert job.locked_by == "worker-a"
    assert job.attempt_count == 1


def test_renew_fails_for_expired_lease_wrong_token_and_non_extending_expiry(database):
    _engine, db = database
    clock = MutableClock()
    workspace, _event, _recipient, _rule, job = create_due_job(db, "renew-fail")
    service = build_service(db, clock=clock)
    acquired = claim(service, workspace.id, job.id)

    same_expiry = service.renew_claim(
        workspace_id=workspace.id,
        job_id=job.id,
        environment="staging",
        owner="worker-a",
        lock_token=acquired.claimed_job.lock_token,
        lease_duration=LEASE_DURATION,
    )
    wrong_token = service.renew_claim(
        workspace_id=workspace.id,
        job_id=job.id,
        environment="staging",
        owner="worker-a",
        lock_token=str(UUID(int=999, version=4)),
        lease_duration=LEASE_DURATION,
    )
    clock.value = NOW + timedelta(seconds=61)
    expired = service.renew_claim(
        workspace_id=workspace.id,
        job_id=job.id,
        environment="staging",
        owner="worker-a",
        lock_token=acquired.claimed_job.lock_token,
        lease_duration=LEASE_DURATION,
    )

    assert same_expiry.reason is ClaimFailureReason.RENEWAL_LIMIT_REACHED
    assert wrong_token.reason is ClaimFailureReason.OWNERSHIP_LOST
    assert expired.reason is ClaimFailureReason.OWNERSHIP_LOST
    assert job.attempt_count == 1


def test_renew_respects_maximum_total_ownership(database):
    _engine, db = database
    clock = MutableClock()
    workspace, _event, _recipient, _rule, job = create_due_job(db, "renew-total")
    service = build_service(db, clock=clock)
    acquired = claim(
        service,
        workspace.id,
        job.id,
        lease_duration=timedelta(seconds=120),
    )
    clock.value = NOW + timedelta(seconds=110)
    first_renew = service.renew_claim(
        workspace_id=workspace.id,
        job_id=job.id,
        environment="staging",
        owner="worker-a",
        lock_token=acquired.claimed_job.lock_token,
        lease_duration=timedelta(seconds=120),
    )
    clock.value = NOW + timedelta(seconds=220)
    beyond_limit = service.renew_claim(
        workspace_id=workspace.id,
        job_id=job.id,
        environment="staging",
        owner="worker-a",
        lock_token=acquired.claimed_job.lock_token,
        lease_duration=timedelta(seconds=120),
    )

    assert first_renew.applied
    assert first_renew.claimed_job.lock_expires_at == NOW + timedelta(seconds=230)
    assert not beyond_limit.applied
    assert beyond_limit.reason is ClaimFailureReason.RENEWAL_LIMIT_REACHED
    assert job.attempt_count == 1


def test_release_clears_complete_lease_returns_pending_and_preserves_attempt_metadata(database):
    _engine, db = database
    workspace, _event, _recipient, _rule, job = create_due_job(db, "release")
    service = build_service(db)
    acquired = claim(service, workspace.id, job.id)
    last_attempt_at = acquired.claimed_job.locked_at
    released = service.release_claim(
        workspace_id=workspace.id,
        job_id=job.id,
        environment="staging",
        owner="worker-a",
        lock_token=acquired.claimed_job.lock_token,
    )
    db.refresh(job)

    assert released.applied
    assert job.status == "pending"
    assert (job.locked_at, job.locked_by, job.lock_token, job.lock_expires_at) == (
        None,
        None,
        None,
        None,
    )
    assert job.attempt_count == 1
    assert job.last_attempt_at == last_attempt_at
    assert job.next_attempt_at is None


def test_release_requires_active_matching_ownership(database):
    _engine, db = database
    clock = MutableClock()
    workspace, _event, _recipient, _rule, job = create_due_job(db, "release-fail")
    service = build_service(db, clock=clock)
    acquired = claim(service, workspace.id, job.id)
    wrong_workspace = service.release_claim(
        workspace_id=workspace.id + 999,
        job_id=job.id,
        environment="staging",
        owner="worker-a",
        lock_token=acquired.claimed_job.lock_token,
    )
    wrong_token = service.release_claim(
        workspace_id=workspace.id,
        job_id=job.id,
        environment="staging",
        owner="worker-a",
        lock_token=str(UUID(int=500, version=4)),
    )
    clock.value = NOW + timedelta(seconds=61)
    expired = service.release_claim(
        workspace_id=workspace.id,
        job_id=job.id,
        environment="staging",
        owner="worker-a",
        lock_token=acquired.claimed_job.lock_token,
    )

    assert wrong_workspace.reason is ClaimFailureReason.NOT_FOUND_OR_NOT_VISIBLE
    assert wrong_token.reason is ClaimFailureReason.OWNERSHIP_LOST
    assert expired.reason is ClaimFailureReason.OWNERSHIP_LOST
    assert job.status == "locked"
    assert job.attempt_count == 1


def test_validate_claim_is_read_only_and_diagnostic(database):
    _engine, db = database
    clock = MutableClock()
    workspace, _event, _recipient, _rule, job = create_due_job(db, "validate")
    service = build_service(db, clock=clock)
    acquired = claim(service, workspace.id, job.id)
    before = (
        job.status,
        job.locked_at,
        job.locked_by,
        job.lock_token,
        job.lock_expires_at,
        job.attempt_count,
        job.last_attempt_at,
        job.next_attempt_at,
    )

    valid = service.validate_claim(
        workspace_id=workspace.id,
        job_id=job.id,
        environment="staging",
        owner="worker-a",
        lock_token=acquired.claimed_job.lock_token,
    )
    wrong = service.validate_claim(
        workspace_id=workspace.id,
        job_id=job.id,
        environment="staging",
        owner="worker-a",
        lock_token=str(UUID(int=700, version=4)),
    )
    clock.value = NOW + timedelta(seconds=61)
    expired = service.validate_claim(
        workspace_id=workspace.id,
        job_id=job.id,
        environment="staging",
        owner="worker-a",
        lock_token=acquired.claimed_job.lock_token,
    )
    db.refresh(job)

    assert valid.valid
    assert valid.claimed_job.lock_token == acquired.claimed_job.lock_token
    assert not wrong.valid
    assert wrong.reason is ClaimFailureReason.OWNERSHIP_LOST
    assert not expired.valid
    assert expired.reason is ClaimFailureReason.OWNERSHIP_LOST
    assert before == (
        job.status,
        job.locked_at,
        job.locked_by,
        job.lock_token,
        job.lock_expires_at,
        job.attempt_count,
        job.last_attempt_at,
        job.next_attempt_at,
    )


def test_sqlite_batch_claims_one_ordered_job_per_call_with_individual_tokens(database):
    _engine, db = database
    workspace, event_model, recipient, rule = create_graph(db, "batch-order")
    jobs = [
        create_job(
            db,
            workspace,
            event_model,
            recipient,
            rule,
            status="pending",
            channel="whatsapp",
            scheduled_for=scheduled_for,
            next_attempt_at=next_attempt_at,
            environment="staging",
            attempt_count=0,
            max_attempts=3,
            idempotency_key=f"batch:{index}",
        )
        for index, (scheduled_for, next_attempt_at) in enumerate(
            (
                (NOW - timedelta(minutes=20), NOW - timedelta(minutes=2)),
                (NOW - timedelta(minutes=10), NOW - timedelta(minutes=5)),
                (NOW - timedelta(minutes=10), NOW - timedelta(minutes=5)),
            ),
            start=1,
        )
    ]
    service = build_service(db, tokens=TokenSequence(800))
    results = [
        service.claim_due_jobs(
            workspace_id=workspace.id,
            environment="staging",
            owner="worker-batch",
            lease_duration=LEASE_DURATION,
            limit=1,
        )
        for _ in jobs
    ]

    claimed = [result.claims[0] for result in results]
    assert [item.job_id for item in claimed] == [jobs[1].id, jobs[2].id, jobs[0].id]
    assert len({item.lock_token for item in claimed}) == len(jobs)
    assert all(item.owner == "worker-batch" for item in claimed)
    assert all(item.attempt_count == 1 for item in claimed)
    assert db.scalar(select(func.count()).select_from(OutboundMessage)) == 0


def test_sqlite_batch_filters_workspace_environment_future_status_and_outbox(database):
    _engine, db = database
    workspace, event_model, recipient, rule = create_graph(db, "batch-filter-a")
    other_workspace, other_event, other_recipient, other_rule = create_graph(db, "batch-filter-b")
    future = create_job(
        db,
        workspace,
        event_model,
        recipient,
        rule,
        status="pending",
        channel="whatsapp",
        scheduled_for=NOW + timedelta(minutes=1),
        environment="staging",
        attempt_count=0,
        max_attempts=3,
        idempotency_key="batch:future",
    )
    wrong_environment = create_job(
        db,
        workspace,
        event_model,
        recipient,
        rule,
        status="pending",
        channel="whatsapp",
        scheduled_for=NOW - timedelta(minutes=1),
        environment="production",
        attempt_count=0,
        max_attempts=3,
        idempotency_key="batch:environment",
    )
    terminal = create_job(
        db,
        workspace,
        event_model,
        recipient,
        rule,
        status="cancelled",
        channel="whatsapp",
        scheduled_for=NOW - timedelta(minutes=1),
        environment="staging",
        attempt_count=0,
        max_attempts=3,
        idempotency_key="batch:terminal",
    )
    prepared = create_job(
        db,
        workspace,
        event_model,
        recipient,
        rule,
        status="pending",
        channel="whatsapp",
        scheduled_for=NOW - timedelta(minutes=1),
        environment="staging",
        attempt_count=0,
        max_attempts=3,
        idempotency_key="batch:prepared",
    )
    db.add(OutboundMessage(**canonical_outbound_values(prepared, "batch:outbox")))
    create_job(
        db,
        other_workspace,
        other_event,
        other_recipient,
        other_rule,
        status="pending",
        channel="whatsapp",
        scheduled_for=NOW - timedelta(minutes=1),
        environment="staging",
        attempt_count=0,
        max_attempts=3,
        idempotency_key="batch:other-workspace",
    )
    db.commit()

    result = build_service(db).claim_due_jobs(
        workspace_id=workspace.id,
        environment="staging",
        owner="worker-batch",
        lease_duration=LEASE_DURATION,
        limit=1,
    )
    assert result.claims == ()
    assert all(job.attempt_count == 0 for job in (future, wrong_environment, terminal, prepared))


def test_batch_rejects_limit_above_sqlite_capability_and_configured_max(database):
    _engine, db = database
    workspace, _event, _recipient, _rule, _job = create_due_job(db, "batch-limit")
    service = build_service(db, max_batch_size=3)
    with pytest.raises(ValueError, match="SQLite claim batches require limit=1"):
        service.claim_due_jobs(
            workspace_id=workspace.id,
            environment="staging",
            owner="worker",
            lease_duration=LEASE_DURATION,
            limit=2,
        )
    with pytest.raises(ValueError, match="configured maximum"):
        service.claim_due_jobs(
            workspace_id=workspace.id,
            environment="staging",
            owner="worker",
            lease_duration=LEASE_DURATION,
            limit=4,
        )


def test_sqlite_batch_persists_injected_token_for_single_supported_claim(database):
    _engine, db = database
    workspace, _event, _recipient, _rule, job = create_due_job(db, "batch-duplicate-token")
    duplicate = str(UUID(int=900, version=4))
    service = build_service(db, tokens=lambda: duplicate)
    result = service.claim_due_jobs(
        workspace_id=workspace.id,
        environment="staging",
        owner="worker",
        lease_duration=LEASE_DURATION,
        limit=1,
    )
    assert result.claims[0].lock_token == duplicate
    assert job.attempt_count == 1


@pytest.mark.parametrize("limit", [0, -1, 26])
def test_batch_rejects_invalid_limits_before_mutation(database, limit):
    _engine, db = database
    workspace, _event, _recipient, _rule, job = create_due_job(db, f"batch-invalid-{limit}")
    with pytest.raises(ValueError, match="positive integer|configured maximum"):
        build_service(db).claim_due_jobs(
            workspace_id=workspace.id,
            environment="staging",
            owner="worker",
            lease_duration=LEASE_DURATION,
            limit=limit,
        )
    assert job.attempt_count == 0
    assert job.lock_token is None


@pytest.mark.parametrize(
    ("field", "value", "message"),
    [
        ("workspace_id", 0, "Workspace id"),
        ("workspace_id", True, "Workspace id"),
        ("job_id", 0, "Job id"),
        ("environment", "", "Invalid environment"),
        ("environment", "sandbox", "Invalid environment"),
        ("owner", "", "Owner is required"),
        ("owner", "   ", "Owner is required"),
        ("owner", "x" * 256, "at most 255"),
        ("lease_duration", timedelta(0), "between 15 and 120"),
        ("lease_duration", timedelta(seconds=-1), "between 15 and 120"),
        ("lease_duration", timedelta(seconds=14), "between 15 and 120"),
        ("lease_duration", timedelta(seconds=121), "between 15 and 120"),
        ("lease_duration", 60, "must be a timedelta"),
    ],
)
def test_claim_input_validation_happens_before_mutation(database, field, value, message):
    _engine, db = database
    workspace, _event, _recipient, _rule, job = create_due_job(db, f"input-{field}-{len(str(value))}")
    arguments = {
        "workspace_id": workspace.id,
        "job_id": job.id,
        "environment": "staging",
        "owner": "worker-a",
        "lease_duration": LEASE_DURATION,
    }
    arguments[field] = value
    with pytest.raises(ValueError, match=message):
        build_service(db).claim_job(**arguments)
    db.refresh(job)
    assert job.attempt_count == 0
    assert job.lock_token is None


@pytest.mark.parametrize("method_name", ["renew_claim", "release_claim", "validate_claim"])
def test_ownership_apis_reject_noncanonical_tokens_before_mutation(database, method_name):
    _engine, db = database
    workspace, _event, _recipient, _rule, job = create_due_job(db, f"bad-token-{method_name}")
    service = build_service(db)
    acquired = claim(service, workspace.id, job.id)
    before = (job.lock_token, job.lock_expires_at, job.attempt_count)
    arguments = {
        "workspace_id": workspace.id,
        "job_id": job.id,
        "environment": "staging",
        "owner": "worker-a",
        "lock_token": "not-a-uuid",
    }
    if method_name == "renew_claim":
        arguments["lease_duration"] = LEASE_DURATION
    with pytest.raises(ValueError, match="canonical UUID v4"):
        getattr(service, method_name)(**arguments)
    assert before == (job.lock_token, job.lock_expires_at, job.attempt_count)
    assert job.lock_token == acquired.claimed_job.lock_token


def test_owner_is_trimmed_and_sqlite_clock_must_be_aware(database):
    _engine, db = database
    workspace, _event, _recipient, _rule, job = create_due_job(db, "owner-trim")
    result = claim(build_service(db), workspace.id, job.id, owner="  worker-a  ")
    assert result.claimed_job.owner == "worker-a"

    other_workspace, _event, _recipient, _rule, other_job = create_due_job(db, "clock-naive")
    naive_service = ReminderJobClaimService(
        db,
        sqlite_clock=lambda: NOW.replace(tzinfo=None),
        token_generator=TokenSequence(950),
    )
    with pytest.raises(ValueError, match="timezone-aware"):
        claim(naive_service, other_workspace.id, other_job.id)
    assert other_job.attempt_count == 0


def test_constructor_validates_batch_and_lock_configuration(database):
    _engine, db = database
    with pytest.raises(ValueError, match="Max batch size"):
        ReminderJobClaimService(db, max_batch_size=0)
    with pytest.raises(ValueError, match="Max batch size"):
        ReminderJobClaimService(db, max_batch_size=101)
    with pytest.raises(ValueError, match="Lock timeout"):
        ReminderJobClaimService(db, lock_timeout=timedelta(milliseconds=999))
    with pytest.raises(ValueError, match="Lock timeout"):
        ReminderJobClaimService(db, lock_timeout=timedelta(seconds=6))
