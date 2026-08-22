"""Fenced operational claim lifecycle for outbound dispatch attempts."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
from uuid import UUID, uuid4

from sqlalchemy import exists, func, or_, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.outbound_dispatch_attempt import OutboundDispatchAttempt
from app.models.outbound_message import OutboundMessage
from app.utils.datetime_utils import now_utc, to_utc


ALLOWED_DISPATCH_ENVIRONMENTS = frozenset({"development", "staging", "production"})
TERMINAL_OUTBOX_STATUSES = frozenset({"sent", "cancelled"})
MIN_LEASE_DURATION = timedelta(seconds=15)
MAX_LEASE_DURATION = timedelta(seconds=120)
MAX_TOTAL_OWNERSHIP_DURATION = timedelta(seconds=300)
DEFAULT_RENEWAL_LEASE_DURATION = timedelta(seconds=30)
DEFAULT_LOCK_TIMEOUT = timedelta(seconds=2)
MIN_LOCK_TIMEOUT = timedelta(seconds=1)
MAX_LOCK_TIMEOUT = timedelta(seconds=5)
MAX_OWNER_LENGTH = 255


class DispatchClaimDisposition(str, Enum):
    CLAIMED = "claimed"
    VALID = "valid"
    RENEWED = "renewed"
    RELEASED = "released"
    NOT_CLAIMABLE = "not_claimable"
    INDETERMINATE = "indeterminate"


class DispatchClaimReason(str, Enum):
    CLAIMED = "claimed"
    VALID = "valid"
    RENEWED = "renewed"
    RELEASED = "released"
    INVALID_REQUEST = "invalid_request"
    NOT_FOUND_OR_NOT_VISIBLE = "not_found_or_not_visible"
    ENVIRONMENT_MISMATCH = "environment_mismatch"
    OUTBOUND_NOT_DISPATCHABLE = "outbound_not_dispatchable"
    ALREADY_CLAIMED = "already_claimed"
    UNRESOLVED_ATTEMPT = "unresolved_attempt"
    OWNERSHIP_LOST = "ownership_lost"
    CLAIM_INACTIVE = "claim_inactive"
    LEASE_EXPIRED = "lease_expired"
    PROVIDER_ALREADY_INVOKED = "provider_already_invoked"
    CONTENTION_LOST = "contention_lost"
    INVALID_ATTEMPT_STATE = "invalid_attempt_state"
    RENEWAL_LIMIT_REACHED = "renewal_limit_reached"


class DispatchClaimReleaseReason(str, Enum):
    REVALIDATION_BLOCKED = "revalidation_blocked"
    REVALIDATION_INDETERMINATE = "revalidation_indeterminate"
    INSUFFICIENT_INVOCATION_MARGIN = "insufficient_invocation_margin"
    CANCELLED_BEFORE_INVOCATION = "cancelled_before_invocation"
    LEASE_EXPIRED_RECLAIMED = "lease_expired_reclaimed"


@dataclass(frozen=True)
class DispatchClaimContext:
    workspace_id: int
    outbound_message_id: int
    environment: str
    owner: str
    lease_duration: timedelta = timedelta(seconds=30)


@dataclass(frozen=True)
class DispatchClaimIdentity:
    workspace_id: int
    outbound_message_id: int
    dispatch_attempt_id: int
    attempt_id: str
    provider_request_id: str
    environment: str
    owner: str
    dispatch_token: str = field(repr=False)
    locked_at: datetime
    lock_expires_at: datetime


@dataclass(frozen=True)
class DispatchClaimResult:
    disposition: DispatchClaimDisposition
    reason: DispatchClaimReason
    workspace_id: int
    outbound_message_id: int
    operation_at: datetime
    identity: DispatchClaimIdentity | None = None

    @property
    def succeeded(self) -> bool:
        return self.disposition in {
            DispatchClaimDisposition.CLAIMED,
            DispatchClaimDisposition.VALID,
            DispatchClaimDisposition.RENEWED,
            DispatchClaimDisposition.RELEASED,
        }


class OperationalDispatchClaimService:
    """Manage dispatch ownership without committing or invoking a provider."""

    def __init__(
        self,
        db: Session,
        *,
        sqlite_clock: Callable[[], datetime] | None = None,
        uuid_generator: Callable[[], str] | None = None,
        renewal_lease_duration: timedelta = DEFAULT_RENEWAL_LEASE_DURATION,
        max_total_ownership_duration: timedelta = MAX_TOTAL_OWNERSHIP_DURATION,
        lock_timeout: timedelta = DEFAULT_LOCK_TIMEOUT,
    ) -> None:
        if not isinstance(db, Session):
            raise ValueError("A SQLAlchemy Session is required.")
        self.db = db
        self._sqlite_clock = sqlite_clock or now_utc
        self._uuid_generator = uuid_generator or (lambda: str(uuid4()))
        self._renewal_lease_duration = self._validate_lease_duration(
            renewal_lease_duration,
            "Renewal lease duration",
        )
        if (
            not isinstance(max_total_ownership_duration, timedelta)
            or max_total_ownership_duration < self._renewal_lease_duration
            or max_total_ownership_duration > MAX_TOTAL_OWNERSHIP_DURATION
        ):
            raise ValueError("Maximum ownership duration must be between the renewal lease and 300 seconds.")
        if (
            not isinstance(lock_timeout, timedelta)
            or lock_timeout < MIN_LOCK_TIMEOUT
            or lock_timeout > MAX_LOCK_TIMEOUT
        ):
            raise ValueError("Lock timeout must be between 1 and 5 seconds.")
        self._max_total_ownership_duration = max_total_ownership_duration
        self._lock_timeout = lock_timeout

    def acquire(
        self,
        context: DispatchClaimContext,
        claimed_at: datetime,
    ) -> DispatchClaimResult:
        if not self._valid_context(context):
            return self._result(
                DispatchClaimReason.INVALID_REQUEST,
                context,
                self._safe_now(),
            )
        try:
            claimed_at = self._utc_datetime(claimed_at, "Claimed at")
        except ValueError:
            return self._result(
                DispatchClaimReason.INVALID_REQUEST,
                context,
                self._safe_now(),
            )

        self.db.flush()
        self._apply_postgresql_lock_timeout()
        operation_now = self._operation_now()
        if claimed_at > operation_now:
            return self._result(DispatchClaimReason.INVALID_REQUEST, context, operation_now)

        outbound = self._load_outbound_for_acquire(context)
        if outbound is None:
            return self._result(
                DispatchClaimReason.NOT_FOUND_OR_NOT_VISIBLE,
                context,
                operation_now,
            )
        outbound_reason = self._outbound_reason(context.environment, outbound, operation_now)
        if outbound_reason is not None:
            return self._result(outbound_reason, context, operation_now)

        unresolved = self._load_unresolved_attempt(
            context.workspace_id,
            context.outbound_message_id,
        )
        if unresolved is not None:
            reason = self._unresolved_acquire_reason(unresolved, operation_now)
            if reason is not None:
                return self._result(reason, context, operation_now)

        generated = self._generate_unique_identifiers()
        if generated is None:
            return self._result(DispatchClaimReason.INVALID_REQUEST, context, operation_now)
        attempt_id, provider_request_id, dispatch_token = generated
        if not self._identifiers_available(attempt_id, provider_request_id, dispatch_token):
            return self._result(DispatchClaimReason.CONTENTION_LOST, context, operation_now)
        lock_expires_at = operation_now + context.lease_duration
        attempt = OutboundDispatchAttempt(
            workspace_id=context.workspace_id,
            outbound_message_id=context.outbound_message_id,
            attempt_id=attempt_id,
            provider_request_id=provider_request_id,
            dispatch_owner=context.owner,
            dispatch_token=dispatch_token,
            dispatch_locked_at=operation_now,
            dispatch_lock_expires_at=lock_expires_at,
            claim_status="active",
            provider_outcome="not_started",
        )
        if self._dialect_name() == "postgresql":
            try:
                with self.db.begin_nested():
                    if unresolved is not None and not self._write_expired_reclaim(
                        unresolved,
                        operation_now,
                    ):
                        return self._result(
                            DispatchClaimReason.CONTENTION_LOST,
                            context,
                            operation_now,
                        )
                    self.db.add(attempt)
                    self.db.flush()
            except IntegrityError:
                return self._result(
                    DispatchClaimReason.CONTENTION_LOST,
                    context,
                    operation_now,
                )
        else:
            if unresolved is not None and not self._write_expired_reclaim(
                unresolved,
                operation_now,
            ):
                return self._result(
                    DispatchClaimReason.CONTENTION_LOST,
                    context,
                    operation_now,
                )
            self.db.add(attempt)
            self.db.flush()

        if unresolved is not None:
            self.db.expire(unresolved)

        identity = self._identity(attempt, outbound.environment)
        return self._result(
            DispatchClaimReason.CLAIMED,
            context,
            operation_now,
            identity,
        )

    def validate(
        self,
        claim: DispatchClaimIdentity,
        validated_at: datetime,
    ) -> DispatchClaimResult:
        if not self._valid_identity(claim):
            return self._result(
                DispatchClaimReason.INVALID_REQUEST,
                claim,
                self._safe_now(),
            )
        try:
            validated_at = self._utc_datetime(validated_at, "Validated at")
        except ValueError:
            return self._result(
                DispatchClaimReason.INVALID_REQUEST,
                claim,
                self._safe_now(),
            )

        with self.db.no_autoflush:
            operation_now = self._operation_now()
            row = self._load_attempt(claim, lock=False)
        if validated_at > operation_now:
            return self._result(DispatchClaimReason.INVALID_REQUEST, claim, operation_now)
        reason = self._classify_claim(claim, row, operation_now)
        if reason is not None:
            return self._result(reason, claim, operation_now)
        attempt, outbound = row
        return self._result(
            DispatchClaimReason.VALID,
            claim,
            operation_now,
            self._identity(attempt, outbound.environment),
        )

    def renew(
        self,
        claim: DispatchClaimIdentity,
        renewed_at: datetime,
    ) -> DispatchClaimResult:
        if not self._valid_identity(claim):
            return self._result(
                DispatchClaimReason.INVALID_REQUEST,
                claim,
                self._safe_now(),
            )
        try:
            renewed_at = self._utc_datetime(renewed_at, "Renewed at")
        except ValueError:
            return self._result(
                DispatchClaimReason.INVALID_REQUEST,
                claim,
                self._safe_now(),
            )

        self._apply_postgresql_lock_timeout()
        operation_now = self._operation_now()
        if renewed_at > operation_now:
            return self._result(DispatchClaimReason.INVALID_REQUEST, claim, operation_now)
        row = self._load_attempt(claim, lock=True)
        reason = self._classify_claim(claim, row, operation_now)
        if reason is not None:
            return self._result(reason, claim, operation_now)
        attempt, outbound = row
        ownership_deadline = to_utc(attempt.dispatch_locked_at) + self._max_total_ownership_duration
        new_expiration = min(
            operation_now + self._renewal_lease_duration,
            ownership_deadline,
        )
        current_expiration = to_utc(attempt.dispatch_lock_expires_at)
        if new_expiration <= current_expiration:
            return self._result(
                DispatchClaimReason.RENEWAL_LIMIT_REACHED,
                claim,
                operation_now,
            )
        if not self._write_renewal(claim, current_expiration, new_expiration):
            return self._result(DispatchClaimReason.OWNERSHIP_LOST, claim, operation_now)
        identity = DispatchClaimIdentity(
            workspace_id=claim.workspace_id,
            outbound_message_id=claim.outbound_message_id,
            dispatch_attempt_id=claim.dispatch_attempt_id,
            attempt_id=claim.attempt_id,
            provider_request_id=claim.provider_request_id,
            environment=claim.environment,
            owner=claim.owner,
            dispatch_token=claim.dispatch_token,
            locked_at=to_utc(attempt.dispatch_locked_at),
            lock_expires_at=new_expiration,
        )
        return self._result(
            DispatchClaimReason.RENEWED,
            claim,
            operation_now,
            identity,
        )

    def release_before_invocation(
        self,
        claim: DispatchClaimIdentity,
        reason: DispatchClaimReleaseReason,
        released_at: datetime,
    ) -> DispatchClaimResult:
        if not self._valid_identity(claim) or not isinstance(reason, DispatchClaimReleaseReason):
            return self._result(
                DispatchClaimReason.INVALID_REQUEST,
                claim,
                self._safe_now(),
            )
        try:
            released_at = self._utc_datetime(released_at, "Released at")
        except ValueError:
            return self._result(
                DispatchClaimReason.INVALID_REQUEST,
                claim,
                self._safe_now(),
            )

        self._apply_postgresql_lock_timeout()
        operation_now = self._operation_now()
        if released_at > operation_now:
            return self._result(DispatchClaimReason.INVALID_REQUEST, claim, operation_now)
        row = self._load_attempt(claim, lock=True)
        claim_reason = self._classify_claim(claim, row, operation_now)
        if claim_reason is not None:
            return self._result(claim_reason, claim, operation_now)
        attempt, _outbound = row
        if not self._write_release(
            claim,
            to_utc(attempt.dispatch_lock_expires_at),
            reason,
            operation_now,
        ):
            return self._result(DispatchClaimReason.OWNERSHIP_LOST, claim, operation_now)
        return self._result(
            DispatchClaimReason.RELEASED,
            claim,
            operation_now,
            claim,
        )

    def _load_outbound_for_acquire(
        self,
        context: DispatchClaimContext,
    ) -> OutboundMessage | None:
        statement = select(OutboundMessage).where(
            OutboundMessage.id == context.outbound_message_id,
            OutboundMessage.workspace_id == context.workspace_id,
        )
        if self._dialect_name() == "postgresql":
            statement = statement.with_for_update(
                of=OutboundMessage,
                skip_locked=True,
            )
        return self.db.scalar(statement.execution_options(populate_existing=True))

    def _load_unresolved_attempt(
        self,
        workspace_id: int,
        outbound_message_id: int,
    ) -> OutboundDispatchAttempt | None:
        statement = (
            select(OutboundDispatchAttempt)
            .where(
                OutboundDispatchAttempt.workspace_id == workspace_id,
                OutboundDispatchAttempt.outbound_message_id == outbound_message_id,
                OutboundDispatchAttempt.claim_status.in_(("active", "lost")),
            )
            .order_by(OutboundDispatchAttempt.id)
        )
        if self._dialect_name() == "postgresql":
            statement = statement.with_for_update(of=OutboundDispatchAttempt)
        return self.db.scalars(statement.execution_options(populate_existing=True)).first()

    def _identifiers_available(
        self,
        attempt_id: str,
        provider_request_id: str,
        dispatch_token: str,
    ) -> bool:
        conflict = exists(
            select(OutboundDispatchAttempt.id).where(
                or_(
                    OutboundDispatchAttempt.attempt_id == attempt_id,
                    OutboundDispatchAttempt.provider_request_id == provider_request_id,
                    OutboundDispatchAttempt.dispatch_token == dispatch_token,
                )
            )
        )
        return not bool(self.db.scalar(select(conflict)))

    def _unresolved_acquire_reason(
        self,
        attempt: OutboundDispatchAttempt,
        operation_now: datetime,
    ) -> DispatchClaimReason | None:
        if attempt.claim_status != "active" or attempt.provider_outcome != "not_started":
            return DispatchClaimReason.UNRESOLVED_ATTEMPT
        try:
            locked_at = self._utc_datetime(attempt.dispatch_locked_at, "Dispatch locked at")
            lock_expires_at = self._utc_datetime(
                attempt.dispatch_lock_expires_at,
                "Dispatch lock expiration",
            )
        except ValueError:
            return DispatchClaimReason.INVALID_ATTEMPT_STATE
        if lock_expires_at <= locked_at:
            return DispatchClaimReason.INVALID_ATTEMPT_STATE
        if lock_expires_at > operation_now:
            return DispatchClaimReason.ALREADY_CLAIMED
        return None

    def _write_expired_reclaim(
        self,
        attempt: OutboundDispatchAttempt,
        operation_now: datetime,
    ) -> bool:
        statement_now = self._statement_now()
        statement = (
            update(OutboundDispatchAttempt)
            .where(
                OutboundDispatchAttempt.id == attempt.id,
                OutboundDispatchAttempt.workspace_id == attempt.workspace_id,
                OutboundDispatchAttempt.outbound_message_id == attempt.outbound_message_id,
                OutboundDispatchAttempt.claim_status == "active",
                OutboundDispatchAttempt.provider_outcome == "not_started",
                OutboundDispatchAttempt.dispatch_lock_expires_at
                == attempt.dispatch_lock_expires_at,
                OutboundDispatchAttempt.dispatch_lock_expires_at <= statement_now,
                OutboundDispatchAttempt.claim_ended_at.is_(None),
                OutboundDispatchAttempt.claim_end_reason.is_(None),
            )
            .values(
                claim_status="released",
                claim_ended_at=operation_now,
                claim_end_reason=DispatchClaimReleaseReason.LEASE_EXPIRED_RECLAIMED.value,
                updated_at=statement_now,
            )
            .returning(OutboundDispatchAttempt.id)
            .execution_options(synchronize_session=False)
        )
        return self.db.execute(statement).scalar_one_or_none() is not None

    def _load_attempt(
        self,
        claim: DispatchClaimIdentity,
        *,
        lock: bool,
    ) -> tuple[OutboundDispatchAttempt, OutboundMessage] | None:
        statement = (
            select(OutboundDispatchAttempt, OutboundMessage)
            .join(
                OutboundMessage,
                (OutboundMessage.id == OutboundDispatchAttempt.outbound_message_id)
                & (OutboundMessage.workspace_id == OutboundDispatchAttempt.workspace_id),
            )
            .where(
                OutboundDispatchAttempt.id == claim.dispatch_attempt_id,
                OutboundDispatchAttempt.workspace_id == claim.workspace_id,
                OutboundDispatchAttempt.outbound_message_id == claim.outbound_message_id,
            )
        )
        if lock and self._dialect_name() == "postgresql":
            statement = statement.with_for_update(
                of=(OutboundDispatchAttempt, OutboundMessage),
            )
        return self.db.execute(
            statement.execution_options(populate_existing=True)
        ).one_or_none()

    def _classify_claim(
        self,
        claim: DispatchClaimIdentity,
        row: tuple[OutboundDispatchAttempt, OutboundMessage] | None,
        operation_now: datetime,
    ) -> DispatchClaimReason | None:
        if row is None:
            return DispatchClaimReason.NOT_FOUND_OR_NOT_VISIBLE
        attempt, outbound = row
        if outbound.environment != claim.environment:
            return DispatchClaimReason.ENVIRONMENT_MISMATCH
        if (
            attempt.attempt_id != claim.attempt_id
            or attempt.provider_request_id != claim.provider_request_id
            or attempt.dispatch_owner != claim.owner
            or attempt.dispatch_token != claim.dispatch_token
        ):
            return DispatchClaimReason.OWNERSHIP_LOST
        if attempt.claim_status != "active":
            return DispatchClaimReason.CLAIM_INACTIVE
        try:
            locked_at = self._utc_datetime(attempt.dispatch_locked_at, "Dispatch locked at")
            lock_expires_at = self._utc_datetime(
                attempt.dispatch_lock_expires_at,
                "Dispatch lock expiration",
            )
        except ValueError:
            return DispatchClaimReason.INVALID_ATTEMPT_STATE
        if lock_expires_at <= locked_at:
            return DispatchClaimReason.INVALID_ATTEMPT_STATE
        if locked_at != to_utc(claim.locked_at) or lock_expires_at != to_utc(
            claim.lock_expires_at
        ):
            return DispatchClaimReason.OWNERSHIP_LOST
        if lock_expires_at <= operation_now:
            return DispatchClaimReason.LEASE_EXPIRED
        if attempt.provider_outcome != "not_started":
            return DispatchClaimReason.PROVIDER_ALREADY_INVOKED
        outbound_reason = self._outbound_reason(claim.environment, outbound, operation_now)
        if outbound_reason is not None:
            return outbound_reason
        return None

    def _outbound_reason(
        self,
        environment: str,
        outbound: OutboundMessage,
        operation_now: datetime,
    ) -> DispatchClaimReason | None:
        if outbound.environment != environment:
            return DispatchClaimReason.ENVIRONMENT_MISMATCH
        if not self._outbound_complete(outbound, operation_now):
            return DispatchClaimReason.OUTBOUND_NOT_DISPATCHABLE
        return None

    def _outbound_complete(
        self,
        outbound: OutboundMessage,
        operation_now: datetime,
    ) -> bool:
        if outbound.status in TERMINAL_OUTBOX_STATUSES:
            return False
        if not self._exact_string(outbound.status):
            return False
        if (
            not self._positive_id(outbound.workspace_id)
            or not self._positive_id(outbound.reminder_job_id)
            or outbound.attempt_count < 0
            or outbound.max_attempts < 1
            or outbound.attempt_count >= outbound.max_attempts
        ):
            return False
        try:
            next_attempt_at = self._utc_datetime(outbound.next_attempt_at, "Next attempt at")
            eligibility_evaluated_at = self._utc_datetime(
                outbound.eligibility_evaluated_at,
                "Eligibility evaluated at",
            )
        except ValueError:
            return False
        if next_attempt_at > operation_now or eligibility_evaluated_at > operation_now:
            return False
        if not all(
            self._exact_string(value)
            for value in (
                outbound.environment,
                outbound.destination,
                outbound.destination_normalization_version,
                outbound.channel,
                outbound.purpose,
                outbound.provider,
                outbound.provider_account_reference,
                outbound.provider_route_key,
                outbound.message_type,
                outbound.idempotency_key,
            )
        ):
            return False
        if outbound.message_type == "text":
            return self._exact_string(outbound.body)
        if outbound.message_type != "template":
            return False
        return (
            all(
                self._exact_string(value)
                for value in (
                    outbound.template_name,
                    outbound.template_language,
                    outbound.provider_template_id,
                    outbound.rendering_version,
                    outbound.rendered_components_fingerprint,
                )
            )
            and isinstance(outbound.template_components, list)
            and bool(outbound.template_components)
        )

    def _write_renewal(
        self,
        claim: DispatchClaimIdentity,
        current_expiration: datetime,
        new_expiration: datetime,
    ) -> bool:
        statement_now = self._statement_now()
        outbound_visible = self._outbound_exists(claim)
        statement = (
            update(OutboundDispatchAttempt)
            .where(
                OutboundDispatchAttempt.id == claim.dispatch_attempt_id,
                OutboundDispatchAttempt.workspace_id == claim.workspace_id,
                OutboundDispatchAttempt.outbound_message_id == claim.outbound_message_id,
                OutboundDispatchAttempt.attempt_id == claim.attempt_id,
                OutboundDispatchAttempt.provider_request_id == claim.provider_request_id,
                OutboundDispatchAttempt.dispatch_owner == claim.owner,
                OutboundDispatchAttempt.dispatch_token == claim.dispatch_token,
                OutboundDispatchAttempt.claim_status == "active",
                OutboundDispatchAttempt.dispatch_lock_expires_at == current_expiration,
                OutboundDispatchAttempt.dispatch_lock_expires_at > statement_now,
                OutboundDispatchAttempt.provider_outcome == "not_started",
                outbound_visible,
            )
            .values(
                dispatch_lock_expires_at=new_expiration,
                updated_at=statement_now,
            )
            .returning(OutboundDispatchAttempt.id)
            .execution_options(synchronize_session=False)
        )
        return self.db.execute(statement).scalar_one_or_none() is not None

    def _write_release(
        self,
        claim: DispatchClaimIdentity,
        current_expiration: datetime,
        reason: DispatchClaimReleaseReason,
        operation_now: datetime,
    ) -> bool:
        statement_now = self._statement_now()
        outbound_visible = self._outbound_exists(claim)
        statement = (
            update(OutboundDispatchAttempt)
            .where(
                OutboundDispatchAttempt.id == claim.dispatch_attempt_id,
                OutboundDispatchAttempt.workspace_id == claim.workspace_id,
                OutboundDispatchAttempt.outbound_message_id == claim.outbound_message_id,
                OutboundDispatchAttempt.attempt_id == claim.attempt_id,
                OutboundDispatchAttempt.provider_request_id == claim.provider_request_id,
                OutboundDispatchAttempt.dispatch_owner == claim.owner,
                OutboundDispatchAttempt.dispatch_token == claim.dispatch_token,
                OutboundDispatchAttempt.claim_status == "active",
                OutboundDispatchAttempt.dispatch_lock_expires_at == current_expiration,
                OutboundDispatchAttempt.dispatch_lock_expires_at > statement_now,
                OutboundDispatchAttempt.provider_outcome == "not_started",
                outbound_visible,
            )
            .values(
                claim_status="released",
                claim_ended_at=operation_now,
                claim_end_reason=reason.value,
                updated_at=statement_now,
            )
            .returning(OutboundDispatchAttempt.id)
            .execution_options(synchronize_session=False)
        )
        return self.db.execute(statement).scalar_one_or_none() is not None

    def _outbound_exists(self, claim: DispatchClaimIdentity):
        return exists(
            select(OutboundMessage.id).where(
                OutboundMessage.id == claim.outbound_message_id,
                OutboundMessage.workspace_id == claim.workspace_id,
                OutboundMessage.environment == claim.environment,
                OutboundMessage.status.not_in(TERMINAL_OUTBOX_STATUSES),
            )
        )

    def _identity(
        self,
        attempt: OutboundDispatchAttempt,
        environment: str | None,
    ) -> DispatchClaimIdentity:
        if not self._exact_string(environment):
            raise RuntimeError("Persisted outbound environment is invalid.")
        return DispatchClaimIdentity(
            workspace_id=attempt.workspace_id,
            outbound_message_id=attempt.outbound_message_id,
            dispatch_attempt_id=attempt.id,
            attempt_id=attempt.attempt_id,
            provider_request_id=attempt.provider_request_id,
            environment=environment,
            owner=attempt.dispatch_owner,
            dispatch_token=attempt.dispatch_token,
            locked_at=to_utc(attempt.dispatch_locked_at),
            lock_expires_at=to_utc(attempt.dispatch_lock_expires_at),
        )

    def _result(
        self,
        reason: DispatchClaimReason,
        source: object,
        operation_at: datetime,
        identity: DispatchClaimIdentity | None = None,
    ) -> DispatchClaimResult:
        return DispatchClaimResult(
            disposition=self._disposition(reason),
            reason=reason,
            workspace_id=self._safe_positive_id(source, "workspace_id"),
            outbound_message_id=self._safe_positive_id(source, "outbound_message_id"),
            operation_at=operation_at,
            identity=identity,
        )

    def _disposition(self, reason: DispatchClaimReason) -> DispatchClaimDisposition:
        successes = {
            DispatchClaimReason.CLAIMED: DispatchClaimDisposition.CLAIMED,
            DispatchClaimReason.VALID: DispatchClaimDisposition.VALID,
            DispatchClaimReason.RENEWED: DispatchClaimDisposition.RENEWED,
            DispatchClaimReason.RELEASED: DispatchClaimDisposition.RELEASED,
        }
        if reason in successes:
            return successes[reason]
        if reason in {
            DispatchClaimReason.INVALID_REQUEST,
            DispatchClaimReason.INVALID_ATTEMPT_STATE,
        }:
            return DispatchClaimDisposition.INDETERMINATE
        return DispatchClaimDisposition.NOT_CLAIMABLE

    def _valid_context(self, context: object) -> bool:
        if not isinstance(context, DispatchClaimContext):
            return False
        return (
            self._positive_id(context.workspace_id)
            and self._positive_id(context.outbound_message_id)
            and self._valid_environment(context.environment)
            and self._valid_owner(context.owner)
            and self._valid_lease_duration(context.lease_duration)
        )

    def _valid_identity(self, claim: object) -> bool:
        if not isinstance(claim, DispatchClaimIdentity):
            return False
        try:
            locked_at = self._utc_datetime(claim.locked_at, "Locked at")
            lock_expires_at = self._utc_datetime(claim.lock_expires_at, "Lock expires at")
        except ValueError:
            return False
        return (
            self._positive_id(claim.workspace_id)
            and self._positive_id(claim.outbound_message_id)
            and self._positive_id(claim.dispatch_attempt_id)
            and self._canonical_uuid(claim.attempt_id)
            and self._canonical_uuid(claim.provider_request_id)
            and self._valid_environment(claim.environment)
            and self._valid_owner(claim.owner)
            and self._canonical_uuid(claim.dispatch_token)
            and lock_expires_at > locked_at
        )

    def _generate_unique_identifiers(self) -> tuple[str, str, str] | None:
        try:
            values = tuple(self._generated_uuid() for _ in range(3))
        except ValueError:
            return None
        if len(set(values)) != len(values):
            return None
        return values

    def _generated_uuid(self) -> str:
        value = self._uuid_generator()
        if not self._canonical_uuid(value):
            raise ValueError("Generated dispatch identity must be a canonical UUID v4 string.")
        return value

    def _valid_environment(self, value: object) -> bool:
        return (
            isinstance(value, str)
            and value == value.strip()
            and value in ALLOWED_DISPATCH_ENVIRONMENTS
        )

    def _valid_owner(self, value: object) -> bool:
        return (
            isinstance(value, str)
            and value == value.strip()
            and 0 < len(value) <= MAX_OWNER_LENGTH
        )

    def _valid_lease_duration(self, value: object) -> bool:
        return (
            isinstance(value, timedelta)
            and MIN_LEASE_DURATION <= value <= MAX_LEASE_DURATION
        )

    def _validate_lease_duration(self, value: object, label: str) -> timedelta:
        if not self._valid_lease_duration(value):
            raise ValueError(f"{label} must be between 15 and 120 seconds.")
        return value

    def _canonical_uuid(self, value: object) -> bool:
        if not isinstance(value, str) or value != value.strip():
            return False
        try:
            parsed = UUID(value)
        except (TypeError, ValueError, AttributeError):
            return False
        return parsed.version == 4 and str(parsed) == value

    def _operation_now(self) -> datetime:
        if self._dialect_name() == "postgresql":
            value = self.db.scalar(select(func.clock_timestamp()))
            if not isinstance(value, datetime):
                raise RuntimeError("PostgreSQL did not return a database timestamp.")
            return to_utc(value)
        return self._utc_datetime(self._sqlite_clock(), "SQLite clock")

    def _statement_now(self):
        if self._dialect_name() == "postgresql":
            return func.clock_timestamp()
        return self._utc_datetime(self._sqlite_clock(), "SQLite clock")

    def _safe_now(self) -> datetime:
        try:
            return self._operation_now()
        except (RuntimeError, ValueError):
            return now_utc()

    def _apply_postgresql_lock_timeout(self) -> None:
        if self._dialect_name() != "postgresql":
            return
        milliseconds = int(self._lock_timeout.total_seconds() * 1000)
        self.db.execute(
            select(func.set_config("lock_timeout", f"{milliseconds}ms", True))
        ).scalar_one()

    def _dialect_name(self) -> str:
        return self.db.get_bind().dialect.name

    def _utc_datetime(self, value: object, label: str) -> datetime:
        if not isinstance(value, datetime) or value.tzinfo is None or value.utcoffset() is None:
            raise ValueError(f"{label} must be timezone-aware.")
        return to_utc(value)

    def _positive_id(self, value: object) -> bool:
        return isinstance(value, int) and not isinstance(value, bool) and value > 0

    def _safe_positive_id(self, source: object, attribute: str) -> int:
        value = getattr(source, attribute, 0)
        return value if self._positive_id(value) else 0

    def _exact_string(self, value: object) -> bool:
        return isinstance(value, str) and bool(value) and value == value.strip()
