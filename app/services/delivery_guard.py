"""Read-only operational checks before a future delivery preparation."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from enum import Enum

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.models.event import Event
from app.models.notification_recipient import NotificationRecipient
from app.models.outbound_message import OutboundMessage
from app.models.reminder_job import ReminderJob
from app.models.reminder_rule import ReminderRule
from app.services.channel_policy_service import (
    ALLOWED_CHANNELS,
    ALLOWED_ENVIRONMENTS,
    ALLOWED_RECIPIENT_ROLES,
)
from app.services.delivery_eligibility_service import (
    DeliveryEligibilityDecision,
    DeliveryEligibilityReason,
    DeliveryEligibilityResult,
)
from app.utils.datetime_utils import to_utc


class DeliveryGuardDecision(str, Enum):
    """An operational preparation decision, never a send authorization."""

    PASSED = "passed"
    BLOCKED = "blocked"
    INDETERMINATE = "indeterminate"


class DeliveryGuardReason(str, Enum):
    """Stable and non-sensitive reasons in canonical precedence order."""

    ALL_OPERATIONAL_CHECKS_PASSED = "all_operational_checks_passed"
    ELIGIBILITY_NOT_ELIGIBLE = "eligibility_not_eligible"
    JOB_NOT_DUE = "job_not_due"
    JOB_STATUS_NOT_PROCESSABLE = "job_status_not_processable"
    JOB_TERMINAL = "job_terminal"
    JOB_CANCELLED = "job_cancelled"
    ATTEMPT_LIMIT_REACHED = "attempt_limit_reached"
    RETRY_NOT_DUE = "retry_not_due"
    OUTBOX_ALREADY_LINKED = "outbox_already_linked"
    OUTBOX_CONFLICT = "outbox_conflict"
    PRODUCTION_NOT_AUTHORIZED = "production_not_authorized"
    ENVIRONMENT_MISMATCH = "environment_mismatch"
    CHANNEL_MISMATCH = "channel_mismatch"
    DESTINATION_MISMATCH = "destination_mismatch"
    ELIGIBILITY_INDETERMINATE = "eligibility_indeterminate"
    ELIGIBILITY_STALE = "eligibility_stale"
    EVALUATED_AT_MISMATCH = "evaluated_at_mismatch"
    ELIGIBILITY_CONTEXT_MISMATCH = "eligibility_context_mismatch"
    ELIGIBILITY_RESULT_INVALID = "eligibility_result_invalid"
    JOB_NOT_FOUND_OR_OUT_OF_SCOPE = "job_not_found_or_out_of_scope"
    JOB_STATE_INDETERMINATE = "job_state_indeterminate"
    ATTEMPT_STATE_INDETERMINATE = "attempt_state_indeterminate"
    LOCK_STATE_INDETERMINATE = "lock_state_indeterminate"
    OUTBOX_STATE_INDETERMINATE = "outbox_state_indeterminate"
    ENVIRONMENT_INDETERMINATE = "environment_indeterminate"
    DESTINATION_VALIDATION_UNAVAILABLE = "destination_validation_unavailable"


class DeliveryGuardCheck(str, Enum):
    """Safe names for the checks represented in a result."""

    ELIGIBILITY = "eligibility"
    JOB_VISIBILITY = "job_visibility"
    JOB_STATE = "job_state"
    SCHEDULE = "schedule"
    ATTEMPTS = "attempts"
    OUTBOX = "outbox"
    LEASE = "lease"
    ENVIRONMENT = "environment"
    CHANNEL = "channel"
    DESTINATION = "destination"
    PROVIDER_ROUTE = "provider_route"
    PRODUCTION_GATE = "production_gate"


class DeliveryGuardCheckDecision(str, Enum):
    """A minimized per-check outcome used only for deterministic evidence."""

    PASSED = "passed"
    BLOCKED = "blocked"
    INDETERMINATE = "indeterminate"


@dataclass(frozen=True)
class DeliveryEligibilityEvidence:
    """Eligibility result and its non-persisted destination binding."""

    result: object
    destination: str
    produced_at: datetime


@dataclass(frozen=True)
class DeliveryGuardContext:
    """One immutable operational context for a claimed reminder job."""

    workspace_id: int
    reminder_job_id: int
    evaluated_at: datetime
    environment: str
    channel: str
    destination: str
    purpose: str
    recipient_role: str
    provider_route: str
    eligibility_evidence: object


@dataclass(frozen=True)
class DeliveryGuardCheckSummary:
    """One sanitized check outcome without destination or persisted state."""

    check: DeliveryGuardCheck
    decision: DeliveryGuardCheckDecision


@dataclass(frozen=True)
class DeliveryGuardResult:
    """A minimized read-only result that cannot authorize external delivery."""

    decision: DeliveryGuardDecision
    primary_reason: DeliveryGuardReason
    reason_codes: tuple[DeliveryGuardReason, ...]
    evaluated_at: datetime
    workspace_id: int
    reminder_job_id: int
    channel: str
    environment: str
    checks: tuple[DeliveryGuardCheckSummary, ...]


@dataclass(frozen=True)
class _CheckResult:
    check: DeliveryGuardCheck
    decision: DeliveryGuardCheckDecision
    reasons: tuple[DeliveryGuardReason, ...] = ()


_BLOCKED_REASONS = frozenset(
    {
        DeliveryGuardReason.ELIGIBILITY_NOT_ELIGIBLE,
        DeliveryGuardReason.JOB_NOT_DUE,
        DeliveryGuardReason.JOB_STATUS_NOT_PROCESSABLE,
        DeliveryGuardReason.JOB_TERMINAL,
        DeliveryGuardReason.JOB_CANCELLED,
        DeliveryGuardReason.ATTEMPT_LIMIT_REACHED,
        DeliveryGuardReason.RETRY_NOT_DUE,
        DeliveryGuardReason.OUTBOX_ALREADY_LINKED,
        DeliveryGuardReason.OUTBOX_CONFLICT,
        DeliveryGuardReason.PRODUCTION_NOT_AUTHORIZED,
        DeliveryGuardReason.ENVIRONMENT_MISMATCH,
        DeliveryGuardReason.CHANNEL_MISMATCH,
        DeliveryGuardReason.DESTINATION_MISMATCH,
    }
)

_REASON_ORDER = {
    reason: index
    for index, reason in enumerate(
        reason
        for reason in DeliveryGuardReason
        if reason is not DeliveryGuardReason.ALL_OPERATIONAL_CHECKS_PASSED
    )
}

_TERMINAL_JOB_STATUSES = frozenset({"sent_to_outbox", "sent", "skipped", "expired"})
_APPROVED_PURPOSES = frozenset(
    {
        "appointment_reminder",
        "appointment_confirmation",
        "reschedule",
        "follow_up",
        "marketing_campaign",
    }
)


class DeliveryGuard:
    """Evaluate operational preparation checks without writes or external calls."""

    def __init__(self, db: Session, *, eligibility_max_age: timedelta):
        if db is None or not callable(getattr(db, "execute", None)):
            raise ValueError("A SQLAlchemy session is required.")
        if not isinstance(eligibility_max_age, timedelta) or eligibility_max_age <= timedelta(0):
            raise ValueError("Eligibility max age must be a positive timedelta.")
        self._db = db
        self._eligibility_max_age = eligibility_max_age

    def evaluate(self, context: DeliveryGuardContext) -> DeliveryGuardResult:
        """Collect every supported normal check and aggregate fail-closed."""
        evaluated_at, destination = self._validate_context(context)
        checks: list[_CheckResult] = [
            self._evaluate_eligibility(context, evaluated_at, destination),
        ]

        with self._db.no_autoflush:
            job = self._load_job(context.workspace_id, context.reminder_job_id)
            checks.append(self._job_visibility_check(job))
            if job is not None:
                recipient = self._load_recipient(job)
                rule = self._load_rule(job)
                event = self._load_event(job)
                canonical_outbox = self._load_canonical_outbox(job)
                legacy_outbox = self._load_legacy_outbox(job)
                checks.extend(
                    (
                        self._job_state_check(job, recipient, rule, event, context.recipient_role),
                        self._schedule_check(job, evaluated_at),
                        self._attempt_check(job, evaluated_at),
                        self._outbox_check(job, canonical_outbox, legacy_outbox),
                        self._lease_check(job, evaluated_at),
                        self._environment_check(job, context.environment),
                        self._channel_check(job, recipient, rule, context.channel),
                        self._destination_check(recipient, destination),
                    )
                )

        checks.append(self._passed_check(DeliveryGuardCheck.PROVIDER_ROUTE))
        checks.append(self._production_check(context.environment))
        return self._aggregate(context, evaluated_at, tuple(checks))

    def _validate_context(self, context: DeliveryGuardContext) -> tuple[datetime, str]:
        if not isinstance(context, DeliveryGuardContext):
            raise ValueError("Context must be a DeliveryGuardContext.")
        self._validate_positive_id(context.workspace_id, "Workspace id")
        self._validate_positive_id(context.reminder_job_id, "Reminder job id")
        if context.environment not in ALLOWED_ENVIRONMENTS:
            raise ValueError("Invalid environment.")
        if context.channel not in ALLOWED_CHANNELS or context.channel == "all":
            raise ValueError("Invalid channel.")
        if context.purpose not in _APPROVED_PURPOSES:
            raise ValueError("Invalid purpose.")
        if context.recipient_role not in ALLOWED_RECIPIENT_ROLES or context.recipient_role == "all":
            raise ValueError("Invalid recipient role.")
        destination = self._validate_exact_string(context.destination, "Destination")
        self._validate_exact_string(context.provider_route, "Provider route")
        if (
            not isinstance(context.evaluated_at, datetime)
            or context.evaluated_at.tzinfo is None
            or context.evaluated_at.utcoffset() is None
        ):
            raise ValueError("Evaluated at must be timezone-aware.")
        evaluated_at = to_utc(context.evaluated_at)
        if context.evaluated_at.utcoffset() != timedelta(0):
            raise ValueError("Evaluated at must be UTC.")
        return evaluated_at, destination

    def _evaluate_eligibility(
        self,
        context: DeliveryGuardContext,
        evaluated_at: datetime,
        destination: str,
    ) -> _CheckResult:
        evidence = context.eligibility_evidence
        if not isinstance(evidence, DeliveryEligibilityEvidence):
            return self._indeterminate(
                DeliveryGuardCheck.ELIGIBILITY,
                DeliveryGuardReason.ELIGIBILITY_RESULT_INVALID,
            )
        if (
            not isinstance(evidence.produced_at, datetime)
            or evidence.produced_at.tzinfo is None
            or evidence.produced_at.utcoffset() is None
            or evidence.produced_at.utcoffset() != timedelta(0)
        ):
            return self._indeterminate(
                DeliveryGuardCheck.ELIGIBILITY,
                DeliveryGuardReason.ELIGIBILITY_RESULT_INVALID,
            )
        result = evidence.result
        if not self._valid_eligibility_result(result):
            return self._indeterminate(
                DeliveryGuardCheck.ELIGIBILITY,
                DeliveryGuardReason.ELIGIBILITY_RESULT_INVALID,
            )

        result_time = to_utc(result.evaluated_at)
        produced_at = to_utc(evidence.produced_at)
        age = evaluated_at - result_time
        if age < timedelta(0):
            return self._indeterminate(
                DeliveryGuardCheck.ELIGIBILITY,
                DeliveryGuardReason.EVALUATED_AT_MISMATCH,
            )
        if age > self._eligibility_max_age:
            return self._indeterminate(
                DeliveryGuardCheck.ELIGIBILITY,
                DeliveryGuardReason.ELIGIBILITY_STALE,
            )
        if result_time != evaluated_at or produced_at != evaluated_at:
            return self._indeterminate(
                DeliveryGuardCheck.ELIGIBILITY,
                DeliveryGuardReason.EVALUATED_AT_MISMATCH,
            )

        dimensions = (
            result.workspace_id,
            result.channel,
            result.purpose,
            result.recipient_role,
            result.environment,
            evidence.destination.strip() if isinstance(evidence.destination, str) else None,
        )
        expected = (
            context.workspace_id,
            context.channel,
            context.purpose,
            context.recipient_role,
            context.environment,
            destination,
        )
        if dimensions != expected:
            return self._indeterminate(
                DeliveryGuardCheck.ELIGIBILITY,
                DeliveryGuardReason.ELIGIBILITY_CONTEXT_MISMATCH,
            )
        if result.decision is DeliveryEligibilityDecision.NOT_ELIGIBLE:
            return self._blocked(
                DeliveryGuardCheck.ELIGIBILITY,
                DeliveryGuardReason.ELIGIBILITY_NOT_ELIGIBLE,
            )
        if result.decision is DeliveryEligibilityDecision.INDETERMINATE:
            return self._indeterminate(
                DeliveryGuardCheck.ELIGIBILITY,
                DeliveryGuardReason.ELIGIBILITY_INDETERMINATE,
            )
        return self._passed_check(DeliveryGuardCheck.ELIGIBILITY)

    def _valid_eligibility_result(self, result: object) -> bool:
        if not isinstance(result, DeliveryEligibilityResult):
            return False
        if (
            not isinstance(result.decision, DeliveryEligibilityDecision)
            or not isinstance(result.primary_reason, DeliveryEligibilityReason)
            or not isinstance(result.reason_codes, tuple)
            or not result.reason_codes
            or result.primary_reason is not result.reason_codes[0]
            or any(not isinstance(reason, DeliveryEligibilityReason) for reason in result.reason_codes)
            or len(set(result.reason_codes)) != len(result.reason_codes)
            or not isinstance(result.evaluated_at, datetime)
            or result.evaluated_at.tzinfo is None
            or result.evaluated_at.utcoffset() is None
            or not self._valid_positive_integer(result.workspace_id)
            or not isinstance(result.channel, str)
            or not isinstance(result.purpose, str)
            or not isinstance(result.recipient_role, str)
            or not isinstance(result.environment, str)
        ):
            return False
        reasons = set(result.reason_codes)
        negative = {
            DeliveryEligibilityReason.OPT_OUT_BLOCKED,
            DeliveryEligibilityReason.CONSENT_NOT_SATISFIED,
            DeliveryEligibilityReason.CHANNEL_POLICY_NOT_ALLOWED,
            DeliveryEligibilityReason.TEMPLATE_INELIGIBLE,
        }
        success = DeliveryEligibilityReason.ALL_REQUIRED_GUARDRAILS_SATISFIED
        if result.decision is DeliveryEligibilityDecision.ELIGIBLE:
            return result.reason_codes == (success,)
        if success in reasons:
            return False
        if result.decision is DeliveryEligibilityDecision.NOT_ELIGIBLE:
            return bool(reasons.intersection(negative))
        return not reasons.intersection(negative)

    def _load_job(self, workspace_id: int, job_id: int) -> ReminderJob | None:
        return self._db.execute(
            select(ReminderJob).where(
                ReminderJob.workspace_id == workspace_id,
                ReminderJob.id == job_id,
            )
        ).scalar_one_or_none()

    def _load_recipient(self, job: ReminderJob) -> NotificationRecipient | None:
        return self._db.execute(
            select(NotificationRecipient).where(
                NotificationRecipient.workspace_id == job.workspace_id,
                NotificationRecipient.id == job.notification_recipient_id,
            )
        ).scalar_one_or_none()

    def _load_rule(self, job: ReminderJob) -> ReminderRule | None:
        return self._db.execute(
            select(ReminderRule).where(
                ReminderRule.workspace_id == job.workspace_id,
                ReminderRule.id == job.reminder_rule_id,
            )
        ).scalar_one_or_none()

    def _load_event(self, job: ReminderJob) -> Event | None:
        return self._db.execute(
            select(Event).where(
                Event.workspace_id == job.workspace_id,
                Event.id == job.event_id,
            )
        ).scalar_one_or_none()

    def _load_canonical_outbox(self, job: ReminderJob) -> OutboundMessage | None:
        return self._db.execute(
            select(OutboundMessage).where(
                OutboundMessage.workspace_id == job.workspace_id,
                OutboundMessage.reminder_job_id == job.id,
            )
        ).scalar_one_or_none()

    def _load_legacy_outbox(self, job: ReminderJob) -> OutboundMessage | None:
        if job.outbound_message_id is None:
            return None
        return self._db.execute(
            select(OutboundMessage).where(
                OutboundMessage.id == job.outbound_message_id,
                or_(
                    OutboundMessage.workspace_id == job.workspace_id,
                    OutboundMessage.workspace_id.is_(None),
                ),
            )
        ).scalar_one_or_none()

    def _job_visibility_check(self, job: ReminderJob | None) -> _CheckResult:
        if job is None:
            return self._indeterminate(
                DeliveryGuardCheck.JOB_VISIBILITY,
                DeliveryGuardReason.JOB_NOT_FOUND_OR_OUT_OF_SCOPE,
            )
        return self._passed_check(DeliveryGuardCheck.JOB_VISIBILITY)

    def _job_state_check(
        self,
        job: ReminderJob,
        recipient: NotificationRecipient | None,
        rule: ReminderRule | None,
        event: Event | None,
        recipient_role: str,
    ) -> _CheckResult:
        if job.status == "cancelled":
            return self._blocked(DeliveryGuardCheck.JOB_STATE, DeliveryGuardReason.JOB_CANCELLED)
        if job.status in _TERMINAL_JOB_STATUSES:
            return self._blocked(DeliveryGuardCheck.JOB_STATE, DeliveryGuardReason.JOB_TERMINAL)
        if job.status == "pending":
            return self._blocked(
                DeliveryGuardCheck.JOB_STATE,
                DeliveryGuardReason.JOB_STATUS_NOT_PROCESSABLE,
            )
        if job.status in {"ready", "failed"}:
            return self._indeterminate(
                DeliveryGuardCheck.JOB_STATE,
                DeliveryGuardReason.JOB_STATE_INDETERMINATE,
            )
        if job.status != "locked":
            return self._indeterminate(
                DeliveryGuardCheck.JOB_STATE,
                DeliveryGuardReason.JOB_STATE_INDETERMINATE,
            )
        if recipient is None or rule is None or event is None:
            return self._indeterminate(
                DeliveryGuardCheck.JOB_STATE,
                DeliveryGuardReason.JOB_STATE_INDETERMINATE,
            )
        if (
            recipient.event_id != job.event_id
            or rule.event_id != job.event_id
            or rule.notification_recipient_id != job.notification_recipient_id
            or recipient.role != recipient_role
        ):
            return self._indeterminate(
                DeliveryGuardCheck.JOB_STATE,
                DeliveryGuardReason.JOB_STATE_INDETERMINATE,
            )
        return self._passed_check(DeliveryGuardCheck.JOB_STATE)

    def _schedule_check(self, job: ReminderJob, evaluated_at: datetime) -> _CheckResult:
        if not self._valid_datetime(job.scheduled_for):
            return self._indeterminate(
                DeliveryGuardCheck.SCHEDULE,
                DeliveryGuardReason.JOB_STATE_INDETERMINATE,
            )
        if to_utc(job.scheduled_for) > evaluated_at:
            return self._blocked(DeliveryGuardCheck.SCHEDULE, DeliveryGuardReason.JOB_NOT_DUE)
        return self._passed_check(DeliveryGuardCheck.SCHEDULE)

    def _attempt_check(self, job: ReminderJob, evaluated_at: datetime) -> _CheckResult:
        if (
            not self._valid_non_negative_integer(job.attempt_count)
            or not self._valid_positive_integer(job.max_attempts)
            or job.attempt_count > job.max_attempts
            or (job.last_attempt_at is not None and not self._valid_datetime(job.last_attempt_at))
            or (job.next_attempt_at is not None and not self._valid_datetime(job.next_attempt_at))
        ):
            return self._indeterminate(
                DeliveryGuardCheck.ATTEMPTS,
                DeliveryGuardReason.ATTEMPT_STATE_INDETERMINATE,
            )
        if job.attempt_count >= job.max_attempts:
            return self._blocked(
                DeliveryGuardCheck.ATTEMPTS,
                DeliveryGuardReason.ATTEMPT_LIMIT_REACHED,
            )
        if job.next_attempt_at is not None and to_utc(job.next_attempt_at) > evaluated_at:
            return self._blocked(DeliveryGuardCheck.ATTEMPTS, DeliveryGuardReason.RETRY_NOT_DUE)
        return self._passed_check(DeliveryGuardCheck.ATTEMPTS)

    def _outbox_check(
        self,
        job: ReminderJob,
        canonical: OutboundMessage | None,
        legacy: OutboundMessage | None,
    ) -> _CheckResult:
        if job.outbound_message_id is not None and legacy is None:
            return self._indeterminate(
                DeliveryGuardCheck.OUTBOX,
                DeliveryGuardReason.OUTBOX_STATE_INDETERMINATE,
            )
        if canonical is not None and legacy is not None and canonical.id != legacy.id:
            return self._blocked(DeliveryGuardCheck.OUTBOX, DeliveryGuardReason.OUTBOX_CONFLICT)
        if canonical is not None or legacy is not None:
            return self._blocked(
                DeliveryGuardCheck.OUTBOX,
                DeliveryGuardReason.OUTBOX_ALREADY_LINKED,
            )
        return self._passed_check(DeliveryGuardCheck.OUTBOX)

    def _lease_check(self, job: ReminderJob, evaluated_at: datetime) -> _CheckResult:
        values = (job.locked_at, job.locked_by, job.lock_token, job.lock_expires_at)
        if all(value is None for value in values):
            return self._indeterminate(
                DeliveryGuardCheck.LEASE,
                DeliveryGuardReason.LOCK_STATE_INDETERMINATE,
            )
        if (
            not self._valid_datetime(job.locked_at)
            or not self._valid_datetime(job.lock_expires_at)
            or not self._valid_non_empty_string(job.locked_by)
            or not self._valid_non_empty_string(job.lock_token)
            or to_utc(job.lock_expires_at) <= to_utc(job.locked_at)
            or to_utc(job.lock_expires_at) <= evaluated_at
        ):
            return self._indeterminate(
                DeliveryGuardCheck.LEASE,
                DeliveryGuardReason.LOCK_STATE_INDETERMINATE,
            )
        return self._passed_check(DeliveryGuardCheck.LEASE)

    def _environment_check(self, job: ReminderJob, environment: str) -> _CheckResult:
        if job.environment is None or job.environment not in ALLOWED_ENVIRONMENTS:
            return self._indeterminate(
                DeliveryGuardCheck.ENVIRONMENT,
                DeliveryGuardReason.ENVIRONMENT_INDETERMINATE,
            )
        if job.environment != environment:
            return self._blocked(
                DeliveryGuardCheck.ENVIRONMENT,
                DeliveryGuardReason.ENVIRONMENT_MISMATCH,
            )
        return self._passed_check(DeliveryGuardCheck.ENVIRONMENT)

    def _channel_check(
        self,
        job: ReminderJob,
        recipient: NotificationRecipient | None,
        rule: ReminderRule | None,
        channel: str,
    ) -> _CheckResult:
        if recipient is None or rule is None:
            return self._indeterminate(
                DeliveryGuardCheck.CHANNEL,
                DeliveryGuardReason.JOB_STATE_INDETERMINATE,
            )
        if job.channel != channel or recipient.channel != channel or rule.channel != channel:
            return self._blocked(DeliveryGuardCheck.CHANNEL, DeliveryGuardReason.CHANNEL_MISMATCH)
        return self._passed_check(DeliveryGuardCheck.CHANNEL)

    def _destination_check(
        self,
        recipient: NotificationRecipient | None,
        destination: str,
    ) -> _CheckResult:
        if (
            recipient is None
            or recipient.contact_id is None
            or not isinstance(recipient.destination, str)
            or not recipient.destination.strip()
        ):
            return self._indeterminate(
                DeliveryGuardCheck.DESTINATION,
                DeliveryGuardReason.DESTINATION_VALIDATION_UNAVAILABLE,
            )
        if recipient.destination.strip() != destination:
            return self._blocked(
                DeliveryGuardCheck.DESTINATION,
                DeliveryGuardReason.DESTINATION_MISMATCH,
            )
        return self._passed_check(DeliveryGuardCheck.DESTINATION)

    def _production_check(self, environment: str) -> _CheckResult:
        if environment == "production":
            return self._blocked(
                DeliveryGuardCheck.PRODUCTION_GATE,
                DeliveryGuardReason.PRODUCTION_NOT_AUTHORIZED,
            )
        return self._passed_check(DeliveryGuardCheck.PRODUCTION_GATE)

    def _aggregate(
        self,
        context: DeliveryGuardContext,
        evaluated_at: datetime,
        checks: tuple[_CheckResult, ...],
    ) -> DeliveryGuardResult:
        reasons = tuple(
            sorted(
                {reason for check in checks for reason in check.reasons},
                key=_REASON_ORDER.__getitem__,
            )
        )
        if not reasons:
            decision = DeliveryGuardDecision.PASSED
            reasons = (DeliveryGuardReason.ALL_OPERATIONAL_CHECKS_PASSED,)
        elif any(reason in _BLOCKED_REASONS for reason in reasons):
            decision = DeliveryGuardDecision.BLOCKED
        else:
            decision = DeliveryGuardDecision.INDETERMINATE
        summaries = tuple(DeliveryGuardCheckSummary(check.check, check.decision) for check in checks)
        return DeliveryGuardResult(
            decision=decision,
            primary_reason=reasons[0],
            reason_codes=reasons,
            evaluated_at=evaluated_at,
            workspace_id=context.workspace_id,
            reminder_job_id=context.reminder_job_id,
            channel=context.channel,
            environment=context.environment,
            checks=summaries,
        )

    def _passed_check(self, check: DeliveryGuardCheck) -> _CheckResult:
        return _CheckResult(check, DeliveryGuardCheckDecision.PASSED)

    def _blocked(self, check: DeliveryGuardCheck, reason: DeliveryGuardReason) -> _CheckResult:
        return _CheckResult(check, DeliveryGuardCheckDecision.BLOCKED, (reason,))

    def _indeterminate(self, check: DeliveryGuardCheck, reason: DeliveryGuardReason) -> _CheckResult:
        return _CheckResult(check, DeliveryGuardCheckDecision.INDETERMINATE, (reason,))

    def _validate_positive_id(self, value: object, label: str) -> None:
        if not self._valid_positive_integer(value):
            raise ValueError(f"{label} must be a positive integer.")

    def _validate_exact_string(self, value: object, label: str) -> str:
        if not isinstance(value, str) or not value or value != value.strip():
            raise ValueError(f"{label} must be a non-empty exact string.")
        return value

    def _valid_positive_integer(self, value: object) -> bool:
        return isinstance(value, int) and not isinstance(value, bool) and value > 0

    def _valid_non_negative_integer(self, value: object) -> bool:
        return isinstance(value, int) and not isinstance(value, bool) and value >= 0

    def _valid_non_empty_string(self, value: object) -> bool:
        return isinstance(value, str) and bool(value.strip()) and value == value.strip()

    def _valid_datetime(self, value: object) -> bool:
        return isinstance(value, datetime) and value.tzinfo is not None and value.utcoffset() is not None
