"""Fenced local reservation immediately before a future provider invocation."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timedelta
from enum import Enum
from uuid import UUID

from sqlalchemy import exists, func, select, update
from sqlalchemy.orm import Session

from app.models.outbound_dispatch_attempt import OutboundDispatchAttempt
from app.models.outbound_message import OutboundMessage
from app.services.operational_dispatch_claim_service import DispatchClaimIdentity
from app.utils.datetime_utils import now_utc, to_utc


ALLOWED_DISPATCH_ENVIRONMENTS = frozenset({"development", "staging", "production"})
TERMINAL_OUTBOX_STATUSES = frozenset({"sent", "cancelled"})
PASSED_DECISION_REASON = "send_time_revalidation_passed"
DEFAULT_LOCK_TIMEOUT = timedelta(seconds=2)
MIN_LOCK_TIMEOUT = timedelta(seconds=1)
MAX_LOCK_TIMEOUT = timedelta(seconds=5)


class ProviderInvocationBoundaryDisposition(str, Enum):
    RESERVED = "reserved"
    NOT_RESERVABLE = "not_reservable"
    INDETERMINATE = "indeterminate"


class ProviderInvocationBoundaryReason(str, Enum):
    RESERVED = "reserved"
    INVALID_REQUEST = "invalid_request"
    NOT_FOUND_OR_NOT_VISIBLE = "not_found_or_not_visible"
    ENVIRONMENT_MISMATCH = "environment_mismatch"
    OWNERSHIP_LOST = "ownership_lost"
    CLAIM_INACTIVE = "claim_inactive"
    LEASE_EXPIRED = "lease_expired"
    OUTBOUND_NOT_DISPATCHABLE = "outbound_not_dispatchable"
    DECISION_MISSING = "decision_missing"
    DECISION_NOT_PASSED = "decision_not_passed"
    DECISION_INVALID = "decision_invalid"
    DECISION_EXPIRED = "decision_expired"
    PROVIDER_ALREADY_RESERVED = "provider_already_reserved"
    FENCE_LOST = "fence_lost"


@dataclass(frozen=True)
class ProviderInvocationReservation:
    workspace_id: int
    outbound_message_id: int
    dispatch_attempt_id: int
    attempt_id: str
    provider_request_id: str
    reserved_at: datetime
    decision_valid_until: datetime


@dataclass(frozen=True)
class ProviderInvocationBoundaryResult:
    disposition: ProviderInvocationBoundaryDisposition
    reason: ProviderInvocationBoundaryReason
    workspace_id: int
    outbound_message_id: int
    dispatch_attempt_id: int
    attempt_id: str
    operation_at: datetime
    reservation: ProviderInvocationReservation | None = None

    @property
    def reserved(self) -> bool:
        return self.disposition is ProviderInvocationBoundaryDisposition.RESERVED


class ProviderInvocationBoundaryService:
    """Reserve a fenced attempt locally without invoking a provider."""

    def __init__(
        self,
        db: Session,
        *,
        sqlite_clock: Callable[[], datetime] | None = None,
        lock_timeout: timedelta = DEFAULT_LOCK_TIMEOUT,
    ) -> None:
        if not isinstance(db, Session):
            raise ValueError("A SQLAlchemy Session is required.")
        if (
            not isinstance(lock_timeout, timedelta)
            or lock_timeout < MIN_LOCK_TIMEOUT
            or lock_timeout > MAX_LOCK_TIMEOUT
        ):
            raise ValueError("Lock timeout must be between 1 and 5 seconds.")
        self.db = db
        self._sqlite_clock = sqlite_clock or now_utc
        self._lock_timeout = lock_timeout

    def reserve_for_invocation(
        self,
        claim: DispatchClaimIdentity,
        reserved_at: datetime,
    ) -> ProviderInvocationBoundaryResult:
        if not self._valid_claim(claim):
            return self._result(
                ProviderInvocationBoundaryReason.INVALID_REQUEST,
                claim,
                self._safe_now(),
            )
        try:
            reserved_at = self._utc_datetime(reserved_at, "Reserved at")
        except ValueError:
            return self._result(
                ProviderInvocationBoundaryReason.INVALID_REQUEST,
                claim,
                self._safe_now(),
            )

        self.db.flush()
        self._apply_postgresql_lock_timeout()
        operation_now = self._operation_now()
        if reserved_at > operation_now:
            return self._result(
                ProviderInvocationBoundaryReason.INVALID_REQUEST,
                claim,
                operation_now,
            )

        row = self._load_locked_attempt(claim)
        if row is None:
            return self._result(
                ProviderInvocationBoundaryReason.NOT_FOUND_OR_NOT_VISIBLE,
                claim,
                operation_now,
            )
        attempt, outbound = row
        reason, decision_valid_until = self._classify(
            claim,
            attempt,
            outbound,
            operation_now,
        )
        if reason is not None:
            return self._result(reason, claim, operation_now)
        if not self._write_reservation(
            claim,
            attempt,
            operation_now,
            decision_valid_until,
        ):
            return self._result(
                ProviderInvocationBoundaryReason.FENCE_LOST,
                claim,
                operation_now,
            )

        self.db.expire(attempt)
        reservation = ProviderInvocationReservation(
            workspace_id=claim.workspace_id,
            outbound_message_id=claim.outbound_message_id,
            dispatch_attempt_id=claim.dispatch_attempt_id,
            attempt_id=claim.attempt_id,
            provider_request_id=claim.provider_request_id,
            reserved_at=operation_now,
            decision_valid_until=decision_valid_until,
        )
        return self._result(
            ProviderInvocationBoundaryReason.RESERVED,
            claim,
            operation_now,
            reservation,
        )

    def _load_locked_attempt(
        self,
        claim: DispatchClaimIdentity,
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
        if self._dialect_name() == "postgresql":
            statement = statement.with_for_update(
                of=(OutboundDispatchAttempt, OutboundMessage),
            )
        return self.db.execute(
            statement.execution_options(populate_existing=True)
        ).one_or_none()

    def _classify(
        self,
        claim: DispatchClaimIdentity,
        attempt: OutboundDispatchAttempt,
        outbound: OutboundMessage,
        operation_now: datetime,
    ) -> tuple[ProviderInvocationBoundaryReason | None, datetime | None]:
        if outbound.environment != claim.environment:
            return ProviderInvocationBoundaryReason.ENVIRONMENT_MISMATCH, None
        if (
            attempt.attempt_id != claim.attempt_id
            or attempt.provider_request_id != claim.provider_request_id
            or attempt.dispatch_owner != claim.owner
            or attempt.dispatch_token != claim.dispatch_token
        ):
            return ProviderInvocationBoundaryReason.OWNERSHIP_LOST, None
        if attempt.claim_status != "active":
            return ProviderInvocationBoundaryReason.CLAIM_INACTIVE, None
        try:
            locked_at = self._utc_datetime(attempt.dispatch_locked_at, "Dispatch locked at")
            lock_expires_at = self._utc_datetime(
                attempt.dispatch_lock_expires_at,
                "Dispatch lock expiration",
            )
        except ValueError:
            return ProviderInvocationBoundaryReason.INVALID_REQUEST, None
        if lock_expires_at <= locked_at:
            return ProviderInvocationBoundaryReason.INVALID_REQUEST, None
        if locked_at != to_utc(claim.locked_at) or lock_expires_at != to_utc(
            claim.lock_expires_at
        ):
            return ProviderInvocationBoundaryReason.OWNERSHIP_LOST, None
        if lock_expires_at <= operation_now:
            return ProviderInvocationBoundaryReason.LEASE_EXPIRED, None
        if outbound.status in TERMINAL_OUTBOX_STATUSES:
            return ProviderInvocationBoundaryReason.OUTBOUND_NOT_DISPATCHABLE, None
        if attempt.provider_outcome != "not_started":
            return ProviderInvocationBoundaryReason.PROVIDER_ALREADY_RESERVED, None
        if any(
            value is not None
            for value in (
                attempt.provider_invoked_at,
                attempt.provider_outcome_recorded_at,
                attempt.provider_message_id,
                attempt.provider_reason_code,
            )
        ):
            return ProviderInvocationBoundaryReason.INVALID_REQUEST, None
        return self._classify_decision(attempt, operation_now, lock_expires_at)

    def _classify_decision(
        self,
        attempt: OutboundDispatchAttempt,
        operation_now: datetime,
        lock_expires_at: datetime,
    ) -> tuple[ProviderInvocationBoundaryReason | None, datetime | None]:
        bundle = (
            attempt.revalidation_decision,
            attempt.revalidation_primary_reason,
            attempt.revalidation_reason_codes,
            attempt.revalidation_evaluated_at,
            attempt.revalidation_valid_until,
            attempt.revalidation_retryable,
        )
        if all(value is None for value in bundle):
            return ProviderInvocationBoundaryReason.DECISION_MISSING, None
        if any(value is None for value in bundle):
            return ProviderInvocationBoundaryReason.DECISION_INVALID, None
        if attempt.revalidation_decision != "passed":
            if attempt.revalidation_decision in {"blocked", "indeterminate"}:
                return ProviderInvocationBoundaryReason.DECISION_NOT_PASSED, None
            return ProviderInvocationBoundaryReason.DECISION_INVALID, None
        try:
            evaluated_at = self._utc_datetime(
                attempt.revalidation_evaluated_at,
                "Revalidation evaluated at",
            )
            valid_until = self._utc_datetime(
                attempt.revalidation_valid_until,
                "Revalidation valid until",
            )
        except ValueError:
            return ProviderInvocationBoundaryReason.DECISION_INVALID, None
        if (
            attempt.revalidation_primary_reason != PASSED_DECISION_REASON
            or attempt.revalidation_reason_codes != [PASSED_DECISION_REASON]
            or attempt.revalidation_retryable is not False
            or evaluated_at > operation_now
            or valid_until <= evaluated_at
            or valid_until > lock_expires_at
        ):
            return ProviderInvocationBoundaryReason.DECISION_INVALID, valid_until
        if valid_until <= operation_now:
            return ProviderInvocationBoundaryReason.DECISION_EXPIRED, valid_until
        return None, valid_until

    def _write_reservation(
        self,
        claim: DispatchClaimIdentity,
        attempt: OutboundDispatchAttempt,
        operation_now: datetime,
        decision_valid_until: datetime,
    ) -> bool:
        statement_now = self._statement_now()
        outbound_visible = exists(
            select(OutboundMessage.id).where(
                OutboundMessage.id == claim.outbound_message_id,
                OutboundMessage.workspace_id == claim.workspace_id,
                OutboundMessage.environment == claim.environment,
                OutboundMessage.status.not_in(TERMINAL_OUTBOX_STATUSES),
            )
        )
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
                OutboundDispatchAttempt.dispatch_locked_at == claim.locked_at,
                OutboundDispatchAttempt.dispatch_lock_expires_at == claim.lock_expires_at,
                OutboundDispatchAttempt.claim_status == "active",
                OutboundDispatchAttempt.dispatch_lock_expires_at > statement_now,
                OutboundDispatchAttempt.provider_outcome == "not_started",
                OutboundDispatchAttempt.provider_invoked_at.is_(None),
                OutboundDispatchAttempt.provider_outcome_recorded_at.is_(None),
                OutboundDispatchAttempt.provider_message_id.is_(None),
                OutboundDispatchAttempt.provider_reason_code.is_(None),
                OutboundDispatchAttempt.revalidation_decision == "passed",
                OutboundDispatchAttempt.revalidation_primary_reason
                == PASSED_DECISION_REASON,
                OutboundDispatchAttempt.revalidation_evaluated_at
                == attempt.revalidation_evaluated_at,
                OutboundDispatchAttempt.revalidation_valid_until
                == decision_valid_until,
                OutboundDispatchAttempt.revalidation_valid_until > statement_now,
                OutboundDispatchAttempt.revalidation_valid_until
                <= OutboundDispatchAttempt.dispatch_lock_expires_at,
                OutboundDispatchAttempt.revalidation_retryable.is_(False),
                outbound_visible,
            )
            .values(
                provider_outcome="in_flight",
                provider_invoked_at=operation_now,
                updated_at=statement_now,
            )
            .returning(OutboundDispatchAttempt.id)
            .execution_options(synchronize_session=False)
        )
        return self.db.execute(statement).scalar_one_or_none() is not None

    def _result(
        self,
        reason: ProviderInvocationBoundaryReason,
        source: object,
        operation_at: datetime,
        reservation: ProviderInvocationReservation | None = None,
    ) -> ProviderInvocationBoundaryResult:
        return ProviderInvocationBoundaryResult(
            disposition=self._disposition(reason),
            reason=reason,
            workspace_id=self._safe_positive_id(source, "workspace_id"),
            outbound_message_id=self._safe_positive_id(source, "outbound_message_id"),
            dispatch_attempt_id=self._safe_positive_id(source, "dispatch_attempt_id"),
            attempt_id=self._safe_exact_string(source, "attempt_id"),
            operation_at=operation_at,
            reservation=reservation,
        )

    def _disposition(
        self,
        reason: ProviderInvocationBoundaryReason,
    ) -> ProviderInvocationBoundaryDisposition:
        if reason is ProviderInvocationBoundaryReason.RESERVED:
            return ProviderInvocationBoundaryDisposition.RESERVED
        if reason in {
            ProviderInvocationBoundaryReason.INVALID_REQUEST,
            ProviderInvocationBoundaryReason.DECISION_INVALID,
            ProviderInvocationBoundaryReason.FENCE_LOST,
        }:
            return ProviderInvocationBoundaryDisposition.INDETERMINATE
        return ProviderInvocationBoundaryDisposition.NOT_RESERVABLE

    def _valid_claim(self, claim: object) -> bool:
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
            and self._exact_string(claim.provider_request_id)
            and claim.environment in ALLOWED_DISPATCH_ENVIRONMENTS
            and self._exact_string(claim.owner)
            and self._canonical_uuid(claim.dispatch_token)
            and lock_expires_at > locked_at
        )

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

    def _canonical_uuid(self, value: object) -> bool:
        if not self._exact_string(value):
            return False
        try:
            parsed = UUID(value)
        except (TypeError, ValueError, AttributeError):
            return False
        return parsed.version == 4 and str(parsed) == value

    def _positive_id(self, value: object) -> bool:
        return isinstance(value, int) and not isinstance(value, bool) and value > 0

    def _safe_positive_id(self, source: object, attribute: str) -> int:
        value = getattr(source, attribute, 0)
        return value if self._positive_id(value) else 0

    def _safe_exact_string(self, source: object, attribute: str) -> str:
        value = getattr(source, attribute, "")
        return value if self._exact_string(value) else ""

    def _exact_string(self, value: object) -> bool:
        return isinstance(value, str) and bool(value) and value == value.strip()
