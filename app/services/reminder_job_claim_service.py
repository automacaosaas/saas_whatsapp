"""Transactional claim and lease operations for reminder jobs."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timedelta
from enum import Enum
from uuid import UUID, uuid4

from sqlalchemy import Interval, and_, exists, func, literal, or_, select, update
from sqlalchemy.engine import RowMapping
from sqlalchemy.orm import Session
from sqlalchemy.sql.elements import ColumnElement

from app.models.outbound_message import OutboundMessage
from app.models.reminder_job import ReminderJob
from app.utils.datetime_utils import now_utc, to_utc


ALLOWED_CLAIM_ENVIRONMENTS = frozenset({"development", "staging", "production"})
CLAIMABLE_REMINDER_JOB_STATUSES = frozenset({"pending", "locked"})
MIN_LEASE_DURATION = timedelta(seconds=15)
MAX_LEASE_DURATION = timedelta(seconds=120)
MAX_TOTAL_OWNERSHIP_DURATION = timedelta(seconds=300)
DEFAULT_MAX_BATCH_SIZE = 25
ABSOLUTE_MAX_BATCH_SIZE = 100
DEFAULT_LOCK_TIMEOUT = timedelta(seconds=2)
MIN_LOCK_TIMEOUT = timedelta(seconds=1)
MAX_LOCK_TIMEOUT = timedelta(seconds=5)
MAX_OWNER_LENGTH = 255


class ClaimDisposition(str, Enum):
    CLAIMED = "claimed"
    NOT_CLAIMABLE = "not_claimable"
    INDETERMINATE = "indeterminate"


class ClaimFailureReason(str, Enum):
    CLAIMED = "claimed"
    NOT_FOUND_OR_NOT_VISIBLE = "not_found_or_not_visible"
    NOT_DUE = "not_due"
    ACTIVE_LEASE = "active_lease"
    CONTENTION_LOST = "contention_lost"
    ATTEMPTS_EXHAUSTED = "attempts_exhausted"
    TERMINAL_STATUS = "terminal_status"
    ALREADY_PREPARED = "already_prepared"
    INVALID_ENVIRONMENT = "invalid_environment"
    INVALID_ATTEMPT_STATE = "invalid_attempt_state"
    INVALID_LEGACY_STATE = "invalid_legacy_state"
    PARTIAL_LEASE_STATE = "partial_lease_state"
    INVALID_SCHEDULE_STATE = "invalid_schedule_state"
    OWNERSHIP_LOST = "ownership_lost"
    RENEWAL_LIMIT_REACHED = "renewal_limit_reached"


@dataclass(frozen=True)
class ClaimedJob:
    workspace_id: int
    job_id: int
    environment: str
    owner: str
    lock_token: str
    locked_at: datetime
    lock_expires_at: datetime
    attempt_count: int


@dataclass(frozen=True)
class ClaimResult:
    disposition: ClaimDisposition
    reason: ClaimFailureReason
    claimed_job: ClaimedJob | None = None

    @property
    def claimed(self) -> bool:
        return self.disposition is ClaimDisposition.CLAIMED


@dataclass(frozen=True)
class ClaimBatchResult:
    claims: tuple[ClaimedJob, ...]

    @property
    def claimed_count(self) -> int:
        return len(self.claims)


@dataclass(frozen=True)
class LeaseMutationResult:
    applied: bool
    reason: ClaimFailureReason | None = None
    claimed_job: ClaimedJob | None = None


@dataclass(frozen=True)
class ClaimValidationResult:
    valid: bool
    reason: ClaimFailureReason | None = None
    claimed_job: ClaimedJob | None = None


class ReminderJobClaimService:
    """Manage temporary ownership without committing or causing external effects."""

    def __init__(
        self,
        db: Session,
        *,
        token_generator: Callable[[], str] | None = None,
        sqlite_clock: Callable[[], datetime] | None = None,
        max_batch_size: int = DEFAULT_MAX_BATCH_SIZE,
        lock_timeout: timedelta = DEFAULT_LOCK_TIMEOUT,
    ) -> None:
        if not isinstance(db, Session):
            raise ValueError("A SQLAlchemy Session is required.")
        self.db = db
        self._token_generator = token_generator or (lambda: str(uuid4()))
        self._sqlite_clock = sqlite_clock or now_utc
        self._max_batch_size = self._validate_max_batch_size(max_batch_size)
        self._lock_timeout = self._validate_lock_timeout(lock_timeout)

    def claim_job(
        self,
        *,
        workspace_id: int,
        job_id: int,
        environment: str,
        owner: str,
        lease_duration: timedelta,
    ) -> ClaimResult:
        """Atomically acquire one due job or return a structured domain result."""
        workspace_id = self._validate_positive_id(workspace_id, "Workspace id")
        job_id = self._validate_positive_id(job_id, "Job id")
        environment = self._validate_environment(environment)
        owner = self._validate_owner(owner)
        lease_duration = self._validate_lease_duration(lease_duration)
        lock_token = self._generate_token()
        self.db.flush()
        self._apply_postgresql_lock_timeout()

        database_now = self._statement_now()
        statement = (
            update(ReminderJob)
            .where(
                *self._claim_predicates(
                    workspace_id=workspace_id,
                    environment=environment,
                    database_now=database_now,
                ),
                ReminderJob.id == job_id,
            )
            .values(
                status="locked",
                locked_at=database_now,
                locked_by=owner,
                lock_token=lock_token,
                lock_expires_at=database_now + lease_duration,
                attempt_count=ReminderJob.attempt_count + 1,
                last_attempt_at=database_now,
                next_attempt_at=None,
            )
            .returning(*self._claim_returning_columns())
        )
        row = self.db.execute(statement).mappings().one_or_none()
        if row is None:
            reason = self._diagnose_claim_failure(
                workspace_id=workspace_id,
                job_id=job_id,
                environment=environment,
                database_now=self._diagnostic_now(database_now),
            )
            return ClaimResult(self._disposition_for(reason), reason)

        self.db.flush()
        return ClaimResult(
            ClaimDisposition.CLAIMED,
            ClaimFailureReason.CLAIMED,
            self._claimed_job_from_row(row),
        )

    def claim_due_jobs(
        self,
        *,
        workspace_id: int,
        environment: str,
        owner: str,
        lease_duration: timedelta,
        limit: int,
    ) -> ClaimBatchResult:
        """Acquire an ordered tenant-scoped batch; SQLite supports limit one."""
        workspace_id = self._validate_positive_id(workspace_id, "Workspace id")
        environment = self._validate_environment(environment)
        owner = self._validate_owner(owner)
        lease_duration = self._validate_lease_duration(lease_duration)
        limit = self._validate_batch_limit(limit)
        dialect_name = self._dialect_name()
        if dialect_name == "sqlite" and limit != 1:
            raise ValueError("SQLite claim batches require limit=1.")

        self.db.flush()
        self._apply_postgresql_lock_timeout()
        database_now = self._operation_now()
        effective_due_at = func.coalesce(ReminderJob.next_attempt_at, ReminderJob.scheduled_for)
        candidates = (
            select(ReminderJob.id)
            .where(
                *self._claim_predicates(
                    workspace_id=workspace_id,
                    environment=environment,
                    database_now=database_now,
                )
            )
            .order_by(
                effective_due_at.asc(),
                ReminderJob.scheduled_for.asc(),
                ReminderJob.created_at.asc(),
                ReminderJob.id.asc(),
            )
            .limit(limit)
        )
        if dialect_name == "postgresql":
            candidates = candidates.with_for_update(skip_locked=True)

        candidate_ids = tuple(self.db.execute(candidates).scalars().all())
        if not candidate_ids:
            return ClaimBatchResult(())

        tokens = self._generate_unique_tokens(len(candidate_ids))
        claims: list[ClaimedJob] = []
        for job_id, lock_token in zip(candidate_ids, tokens, strict=True):
            statement = (
                update(ReminderJob)
                .where(
                    *self._claim_predicates(
                        workspace_id=workspace_id,
                        environment=environment,
                        database_now=database_now,
                    ),
                    ReminderJob.id == job_id,
                )
                .values(
                    status="locked",
                    locked_at=database_now,
                    locked_by=owner,
                    lock_token=lock_token,
                    lock_expires_at=database_now + lease_duration,
                    attempt_count=ReminderJob.attempt_count + 1,
                    last_attempt_at=database_now,
                    next_attempt_at=None,
                )
                .returning(*self._claim_returning_columns())
            )
            row = self.db.execute(statement).mappings().one_or_none()
            if row is not None:
                claims.append(self._claimed_job_from_row(row))

        self.db.flush()
        return ClaimBatchResult(tuple(claims))

    def renew_claim(
        self,
        *,
        workspace_id: int,
        job_id: int,
        environment: str,
        owner: str,
        lock_token: str,
        lease_duration: timedelta,
    ) -> LeaseMutationResult:
        """Extend an active matching lease without changing ownership or attempts."""
        workspace_id = self._validate_positive_id(workspace_id, "Workspace id")
        job_id = self._validate_positive_id(job_id, "Job id")
        environment = self._validate_environment(environment)
        owner = self._validate_owner(owner)
        lock_token = self._validate_token(lock_token, "Lock token")
        lease_duration = self._validate_lease_duration(lease_duration)
        self.db.flush()
        self._apply_postgresql_lock_timeout()

        database_now = self._statement_now()
        proposed_expiry = database_now + lease_duration
        statement = (
            update(ReminderJob)
            .where(
                ReminderJob.workspace_id == workspace_id,
                ReminderJob.id == job_id,
                ReminderJob.environment == environment,
                ReminderJob.status == "locked",
                ReminderJob.locked_at.is_not(None),
                ReminderJob.locked_by == owner,
                ReminderJob.lock_token == lock_token,
                ReminderJob.lock_expires_at.is_not(None),
                ReminderJob.lock_expires_at > ReminderJob.locked_at,
                ReminderJob.lock_expires_at > database_now,
                proposed_expiry > ReminderJob.lock_expires_at,
                self._within_total_ownership_limit(proposed_expiry),
                ReminderJob.outbound_message_id.is_(None),
                self._no_canonical_outbox(),
            )
            .values(lock_expires_at=proposed_expiry)
            .returning(*self._claim_returning_columns())
        )
        row = self.db.execute(statement).mappings().one_or_none()
        if row is None:
            reason = self._diagnose_ownership_failure(
                workspace_id=workspace_id,
                job_id=job_id,
                environment=environment,
                owner=owner,
                lock_token=lock_token,
                database_now=self._diagnostic_now(database_now),
                proposed_expiry=self._diagnostic_expiry(database_now, lease_duration),
                renewal=True,
            )
            return LeaseMutationResult(False, reason)

        self.db.flush()
        return LeaseMutationResult(True, claimed_job=self._claimed_job_from_row(row))

    def release_claim(
        self,
        *,
        workspace_id: int,
        job_id: int,
        environment: str,
        owner: str,
        lock_token: str,
    ) -> LeaseMutationResult:
        """Release an active matching lease and return the job to pending."""
        workspace_id = self._validate_positive_id(workspace_id, "Workspace id")
        job_id = self._validate_positive_id(job_id, "Job id")
        environment = self._validate_environment(environment)
        owner = self._validate_owner(owner)
        lock_token = self._validate_token(lock_token, "Lock token")
        self.db.flush()
        self._apply_postgresql_lock_timeout()

        database_now = self._statement_now()
        statement = (
            update(ReminderJob)
            .where(
                ReminderJob.workspace_id == workspace_id,
                ReminderJob.id == job_id,
                ReminderJob.environment == environment,
                ReminderJob.status == "locked",
                ReminderJob.locked_at.is_not(None),
                ReminderJob.locked_by == owner,
                ReminderJob.lock_token == lock_token,
                ReminderJob.lock_expires_at.is_not(None),
                ReminderJob.lock_expires_at > ReminderJob.locked_at,
                ReminderJob.lock_expires_at > database_now,
                ReminderJob.outbound_message_id.is_(None),
                self._no_canonical_outbox(),
            )
            .values(
                status="pending",
                locked_at=None,
                locked_by=None,
                lock_token=None,
                lock_expires_at=None,
            )
            .returning(ReminderJob.id)
        )
        released_job_id = self.db.execute(statement).scalar_one_or_none()
        if released_job_id is None:
            reason = self._diagnose_ownership_failure(
                workspace_id=workspace_id,
                job_id=job_id,
                environment=environment,
                owner=owner,
                lock_token=lock_token,
                database_now=self._diagnostic_now(database_now),
            )
            return LeaseMutationResult(False, reason)

        self.db.flush()
        return LeaseMutationResult(True)

    def validate_claim(
        self,
        *,
        workspace_id: int,
        job_id: int,
        environment: str,
        owner: str,
        lock_token: str,
    ) -> ClaimValidationResult:
        """Read active ownership for diagnostics; mutations must revalidate atomically."""
        workspace_id = self._validate_positive_id(workspace_id, "Workspace id")
        job_id = self._validate_positive_id(job_id, "Job id")
        environment = self._validate_environment(environment)
        owner = self._validate_owner(owner)
        lock_token = self._validate_token(lock_token, "Lock token")
        database_now = self._operation_now()

        row = self.db.execute(
            select(
                ReminderJob.workspace_id,
                ReminderJob.id.label("job_id"),
                ReminderJob.environment,
                ReminderJob.locked_by,
                ReminderJob.lock_token,
                ReminderJob.locked_at,
                ReminderJob.lock_expires_at,
                ReminderJob.attempt_count,
            ).where(
                ReminderJob.workspace_id == workspace_id,
                ReminderJob.id == job_id,
                ReminderJob.environment == environment,
                ReminderJob.status == "locked",
                ReminderJob.locked_at.is_not(None),
                ReminderJob.locked_by == owner,
                ReminderJob.lock_token == lock_token,
                ReminderJob.lock_expires_at.is_not(None),
                ReminderJob.lock_expires_at > ReminderJob.locked_at,
                ReminderJob.lock_expires_at > database_now,
                ReminderJob.attempt_count.is_not(None),
                ReminderJob.max_attempts.is_not(None),
                ReminderJob.attempt_count >= 0,
                ReminderJob.max_attempts > 0,
                ReminderJob.attempt_count <= ReminderJob.max_attempts,
                ReminderJob.outbound_message_id.is_(None),
                self._no_canonical_outbox(),
                ReminderJob.idempotency_key.is_not(None),
                func.length(func.trim(ReminderJob.idempotency_key)) > 0,
            )
        ).mappings().one_or_none()
        if row is None:
            reason = self._diagnose_ownership_failure(
                workspace_id=workspace_id,
                job_id=job_id,
                environment=environment,
                owner=owner,
                lock_token=lock_token,
                database_now=database_now,
                validate_attempts=True,
            )
            return ClaimValidationResult(False, reason)

        return ClaimValidationResult(True, claimed_job=self._claimed_job_from_row(row))

    def _claim_predicates(
        self,
        *,
        workspace_id: int,
        environment: str,
        database_now: datetime | ColumnElement[datetime],
    ) -> tuple[ColumnElement[bool], ...]:
        lease_absent = and_(
            ReminderJob.locked_at.is_(None),
            ReminderJob.locked_by.is_(None),
            ReminderJob.lock_token.is_(None),
            ReminderJob.lock_expires_at.is_(None),
        )
        complete_expired_lease = and_(
            ReminderJob.locked_at.is_not(None),
            ReminderJob.locked_by.is_not(None),
            func.length(func.trim(ReminderJob.locked_by)) > 0,
            ReminderJob.lock_token.is_not(None),
            func.length(func.trim(ReminderJob.lock_token)) > 0,
            ReminderJob.lock_expires_at.is_not(None),
            ReminderJob.lock_expires_at > ReminderJob.locked_at,
            ReminderJob.lock_expires_at <= database_now,
        )
        return (
            ReminderJob.workspace_id == workspace_id,
            ReminderJob.environment == environment,
            ReminderJob.scheduled_for.is_not(None),
            ReminderJob.scheduled_for <= database_now,
            or_(ReminderJob.next_attempt_at.is_(None), ReminderJob.next_attempt_at <= database_now),
            ReminderJob.attempt_count.is_not(None),
            ReminderJob.max_attempts.is_not(None),
            ReminderJob.attempt_count >= 0,
            ReminderJob.max_attempts > 0,
            ReminderJob.attempt_count < ReminderJob.max_attempts,
            or_(
                and_(ReminderJob.status == "pending", lease_absent),
                and_(ReminderJob.status == "locked", complete_expired_lease),
            ),
            ReminderJob.outbound_message_id.is_(None),
            self._no_canonical_outbox(),
            ReminderJob.idempotency_key.is_not(None),
            func.length(func.trim(ReminderJob.idempotency_key)) > 0,
            ReminderJob.event_id.is_not(None),
            ReminderJob.notification_recipient_id.is_not(None),
            ReminderJob.reminder_rule_id.is_not(None),
        )

    def _no_canonical_outbox(self) -> ColumnElement[bool]:
        return ~exists(
            select(OutboundMessage.id).where(
                OutboundMessage.reminder_job_id == ReminderJob.id,
            )
        )

    def _within_total_ownership_limit(
        self,
        proposed_expiry: datetime | ColumnElement[datetime],
    ) -> ColumnElement[bool]:
        if self._dialect_name() == "postgresql":
            ownership_interval = literal(MAX_TOTAL_OWNERSHIP_DURATION, type_=Interval())
            return proposed_expiry <= ReminderJob.locked_at + ownership_interval
        total_days = MAX_TOTAL_OWNERSHIP_DURATION.total_seconds() / 86400
        return func.julianday(proposed_expiry) <= func.julianday(ReminderJob.locked_at) + total_days

    def _diagnose_claim_failure(
        self,
        *,
        workspace_id: int,
        job_id: int,
        environment: str,
        database_now: datetime,
    ) -> ClaimFailureReason:
        job = self.db.scalar(
            select(ReminderJob).where(
                ReminderJob.workspace_id == workspace_id,
                ReminderJob.id == job_id,
            ).execution_options(populate_existing=True)
        )
        if job is None:
            return ClaimFailureReason.NOT_FOUND_OR_NOT_VISIBLE
        if job.environment != environment:
            return ClaimFailureReason.INVALID_ENVIRONMENT

        link_reason = self._outbox_reason(job)
        if link_reason is not None:
            return link_reason
        if not job.idempotency_key or not job.idempotency_key.strip():
            return ClaimFailureReason.INVALID_LEGACY_STATE
        if job.scheduled_for is None:
            return ClaimFailureReason.INVALID_SCHEDULE_STATE
        if job.scheduled_for > database_now:
            return ClaimFailureReason.NOT_DUE
        if job.next_attempt_at is not None and job.next_attempt_at > database_now:
            return ClaimFailureReason.NOT_DUE

        attempt_reason = self._attempt_reason(job)
        if attempt_reason is not None:
            return attempt_reason
        if job.status not in CLAIMABLE_REMINDER_JOB_STATUSES:
            return ClaimFailureReason.TERMINAL_STATUS

        lease_state = self._lease_state(job, database_now)
        if job.status == "pending":
            if lease_state == "absent":
                return ClaimFailureReason.CONTENTION_LOST
            if lease_state == "partial":
                return ClaimFailureReason.PARTIAL_LEASE_STATE
            return ClaimFailureReason.INVALID_LEGACY_STATE
        if lease_state == "active":
            return ClaimFailureReason.ACTIVE_LEASE
        if lease_state == "expired":
            return ClaimFailureReason.CONTENTION_LOST
        if lease_state == "partial":
            return ClaimFailureReason.PARTIAL_LEASE_STATE
        return ClaimFailureReason.INVALID_LEGACY_STATE

    def _diagnose_ownership_failure(
        self,
        *,
        workspace_id: int,
        job_id: int,
        environment: str,
        owner: str,
        lock_token: str,
        database_now: datetime,
        proposed_expiry: datetime | None = None,
        renewal: bool = False,
        validate_attempts: bool = False,
    ) -> ClaimFailureReason:
        job = self.db.scalar(
            select(ReminderJob).where(
                ReminderJob.workspace_id == workspace_id,
                ReminderJob.id == job_id,
            ).execution_options(populate_existing=True)
        )
        if job is None:
            return ClaimFailureReason.NOT_FOUND_OR_NOT_VISIBLE
        if job.environment != environment:
            return ClaimFailureReason.INVALID_ENVIRONMENT
        link_reason = self._outbox_reason(job)
        if link_reason is not None:
            return link_reason
        if not job.idempotency_key or not job.idempotency_key.strip():
            return ClaimFailureReason.INVALID_LEGACY_STATE
        if validate_attempts:
            attempt_reason = self._attempt_reason(job)
            if attempt_reason is not None:
                return attempt_reason
        lease_state = self._lease_state(job, database_now)
        if lease_state == "partial":
            return ClaimFailureReason.PARTIAL_LEASE_STATE
        if lease_state in {"absent", "legacy", "expired"}:
            return ClaimFailureReason.OWNERSHIP_LOST
        if job.status != "locked" or job.locked_by != owner or job.lock_token != lock_token:
            return ClaimFailureReason.OWNERSHIP_LOST
        if renewal and proposed_expiry is not None:
            if proposed_expiry <= job.lock_expires_at:
                return ClaimFailureReason.RENEWAL_LIMIT_REACHED
            if proposed_expiry > job.locked_at + MAX_TOTAL_OWNERSHIP_DURATION:
                return ClaimFailureReason.RENEWAL_LIMIT_REACHED
        return ClaimFailureReason.OWNERSHIP_LOST

    def _outbox_reason(self, job: ReminderJob) -> ClaimFailureReason | None:
        canonical_id = self.db.scalar(
            select(OutboundMessage.id)
            .where(OutboundMessage.reminder_job_id == job.id)
            .limit(1)
        )
        if job.outbound_message_id is not None and canonical_id is not None:
            if job.outbound_message_id != canonical_id:
                return ClaimFailureReason.INVALID_LEGACY_STATE
            return ClaimFailureReason.ALREADY_PREPARED
        if job.outbound_message_id is not None or canonical_id is not None:
            return ClaimFailureReason.ALREADY_PREPARED
        return None

    def _attempt_reason(self, job: ReminderJob) -> ClaimFailureReason | None:
        if (
            job.attempt_count is None
            or job.max_attempts is None
            or job.attempt_count < 0
            or job.max_attempts <= 0
            or job.attempt_count > job.max_attempts
        ):
            return ClaimFailureReason.INVALID_ATTEMPT_STATE
        if job.attempt_count >= job.max_attempts:
            return ClaimFailureReason.ATTEMPTS_EXHAUSTED
        return None

    def _lease_state(self, job: ReminderJob, database_now: datetime) -> str:
        values = (job.locked_at, job.locked_by, job.lock_token, job.lock_expires_at)
        if values == (None, None, None, None):
            return "absent"
        if (
            job.locked_at is not None
            and isinstance(job.locked_by, str)
            and job.locked_by.strip()
            and job.lock_token is None
            and job.lock_expires_at is None
        ):
            return "legacy"
        if (
            job.locked_at is not None
            and isinstance(job.locked_by, str)
            and job.locked_by.strip()
            and isinstance(job.lock_token, str)
            and job.lock_token.strip()
            and job.lock_expires_at is not None
            and job.lock_expires_at > job.locked_at
        ):
            return "active" if job.lock_expires_at > database_now else "expired"
        return "partial"

    def _claim_returning_columns(self) -> tuple[object, ...]:
        return (
            ReminderJob.workspace_id,
            ReminderJob.id.label("job_id"),
            ReminderJob.environment,
            ReminderJob.locked_by,
            ReminderJob.lock_token,
            ReminderJob.locked_at,
            ReminderJob.lock_expires_at,
            ReminderJob.attempt_count,
        )

    def _claimed_job_from_row(self, row: RowMapping) -> ClaimedJob:
        if (
            row["environment"] is None
            or row["locked_by"] is None
            or row["lock_token"] is None
            or row["locked_at"] is None
            or row["lock_expires_at"] is None
            or row["attempt_count"] is None
        ):
            raise RuntimeError("Claim statement returned an incomplete lease.")
        return ClaimedJob(
            workspace_id=row["workspace_id"],
            job_id=row["job_id"],
            environment=row["environment"],
            owner=row["locked_by"],
            lock_token=row["lock_token"],
            locked_at=to_utc(row["locked_at"]),
            lock_expires_at=to_utc(row["lock_expires_at"]),
            attempt_count=row["attempt_count"],
        )

    def _statement_now(self) -> datetime | ColumnElement[datetime]:
        if self._dialect_name() == "postgresql":
            return func.transaction_timestamp()
        return self._sqlite_now()

    def _operation_now(self) -> datetime:
        if self._dialect_name() == "postgresql":
            value = self.db.scalar(select(func.transaction_timestamp()))
            if not isinstance(value, datetime):
                raise RuntimeError("PostgreSQL did not return a database timestamp.")
            return to_utc(value)
        return self._sqlite_now()

    def _diagnostic_now(
        self,
        statement_now: datetime | ColumnElement[datetime],
    ) -> datetime:
        if isinstance(statement_now, datetime):
            return statement_now
        return self._operation_now()

    def _diagnostic_expiry(
        self,
        statement_now: datetime | ColumnElement[datetime],
        lease_duration: timedelta,
    ) -> datetime:
        return self._diagnostic_now(statement_now) + lease_duration

    def _sqlite_now(self) -> datetime:
        value = self._sqlite_clock()
        if not isinstance(value, datetime) or value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("SQLite clock must return a timezone-aware datetime.")
        return to_utc(value)

    def _apply_postgresql_lock_timeout(self) -> None:
        if self._dialect_name() != "postgresql":
            return
        milliseconds = int(self._lock_timeout.total_seconds() * 1000)
        self.db.execute(
            select(func.set_config("lock_timeout", f"{milliseconds}ms", True))
        ).scalar_one()

    def _dialect_name(self) -> str:
        return self.db.get_bind().dialect.name

    def _generate_token(self) -> str:
        return self._validate_token(self._token_generator(), "Generated lock token")

    def _generate_unique_tokens(self, count: int) -> tuple[str, ...]:
        tokens = tuple(self._generate_token() for _ in range(count))
        if len(set(tokens)) != len(tokens):
            raise RuntimeError("Token generator returned duplicate lock tokens.")
        return tokens

    def _validate_positive_id(self, value: object, label: str) -> int:
        if not isinstance(value, int) or isinstance(value, bool) or value < 1:
            raise ValueError(f"{label} must be a positive integer.")
        return value

    def _validate_environment(self, value: object) -> str:
        if not isinstance(value, str) or value != value.strip() or value not in ALLOWED_CLAIM_ENVIRONMENTS:
            raise ValueError("Invalid environment.")
        return value

    def _validate_owner(self, value: object) -> str:
        if not isinstance(value, str):
            raise ValueError("Owner must be a string.")
        normalized = value.strip()
        if not normalized:
            raise ValueError("Owner is required.")
        if len(normalized) > MAX_OWNER_LENGTH:
            raise ValueError("Owner must be at most 255 characters.")
        return normalized

    def _validate_token(self, value: object, label: str) -> str:
        if not isinstance(value, str) or not value or value != value.strip():
            raise ValueError(f"{label} must be a canonical UUID v4 string.")
        try:
            parsed = UUID(value)
        except (TypeError, ValueError, AttributeError) as error:
            raise ValueError(f"{label} must be a canonical UUID v4 string.") from error
        if parsed.version != 4 or str(parsed) != value:
            raise ValueError(f"{label} must be a canonical UUID v4 string.")
        return value

    def _validate_lease_duration(self, value: object) -> timedelta:
        if not isinstance(value, timedelta):
            raise ValueError("Lease duration must be a timedelta.")
        if value < MIN_LEASE_DURATION or value > MAX_LEASE_DURATION:
            raise ValueError("Lease duration must be between 15 and 120 seconds.")
        return value

    def _validate_max_batch_size(self, value: object) -> int:
        if not isinstance(value, int) or isinstance(value, bool) or not 1 <= value <= ABSOLUTE_MAX_BATCH_SIZE:
            raise ValueError("Max batch size must be between 1 and 100.")
        return value

    def _validate_batch_limit(self, value: object) -> int:
        if not isinstance(value, int) or isinstance(value, bool) or value < 1:
            raise ValueError("Batch limit must be a positive integer.")
        if value > self._max_batch_size:
            raise ValueError("Batch limit exceeds the configured maximum.")
        return value

    def _validate_lock_timeout(self, value: object) -> timedelta:
        if not isinstance(value, timedelta):
            raise ValueError("Lock timeout must be a timedelta.")
        if value < MIN_LOCK_TIMEOUT or value > MAX_LOCK_TIMEOUT:
            raise ValueError("Lock timeout must be between 1 and 5 seconds.")
        return value

    def _disposition_for(self, reason: ClaimFailureReason) -> ClaimDisposition:
        if reason in {
            ClaimFailureReason.INVALID_ATTEMPT_STATE,
            ClaimFailureReason.INVALID_LEGACY_STATE,
            ClaimFailureReason.PARTIAL_LEASE_STATE,
            ClaimFailureReason.INVALID_SCHEDULE_STATE,
        }:
            return ClaimDisposition.INDETERMINATE
        return ClaimDisposition.NOT_CLAIMABLE
