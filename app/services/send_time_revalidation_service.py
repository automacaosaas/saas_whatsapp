"""Fenced send-time revalidation without provider or network side effects."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timedelta
from enum import Enum

from sqlalchemy import and_, exists, func, select, update
from sqlalchemy.orm import Session

from app.models.notification_recipient import NotificationRecipient
from app.models.outbound_dispatch_attempt import OutboundDispatchAttempt
from app.models.outbound_message import OutboundMessage
from app.models.reminder_job import ReminderJob
from app.services.destination_guard import (
    DestinationGuard,
    DestinationGuardContext,
    DestinationGuardDecision,
    DestinationGuardInputError,
    DestinationGuardPhase,
)
from app.services.provider_capability_guard import (
    ProviderBindingIdentity,
    ProviderCapabilityGuard,
    ProviderCapabilityGuardContext,
    ProviderCapabilityGuardDecision,
    ProviderCapabilityGuardInputError,
    ProviderCapabilityGuardPhase,
)
from app.services.send_time_guard_evidence_loader import (
    SendTimeComplianceEvidence,
    SendTimeComplianceState,
    SendTimeEvidenceBundleResult,
    SendTimeEvidenceContext,
    SendTimeEvidenceLoadDecision,
)
from app.utils.datetime_utils import now_utc, to_utc


SEND_TIME_DECISION_MAX_AGE = timedelta(seconds=5)
DEFAULT_LOCK_TIMEOUT = timedelta(seconds=2)
TERMINAL_OUTBOX_STATUSES = frozenset({"sent", "cancelled"})
MAX_REASON_CODES = 32
MAX_REASON_LENGTH = 100


class SendTimeRevalidationDecision(str, Enum):
    PASSED = "passed"
    BLOCKED = "blocked"
    INDETERMINATE = "indeterminate"


class SendTimeRevalidationCheck(str, Enum):
    CONTEXT = "context"
    EVIDENCE = "evidence"
    COMPLIANCE = "compliance"
    DESTINATION = "destination"
    PROVIDER_CAPABILITY = "provider_capability"


class SendTimeRevalidationReason(str, Enum):
    PASSED = "send_time_revalidation_passed"
    CONTEXT_INVALID = "send_context_invalid"
    EVIDENCE_MISSING = "send_time_evidence_missing"
    EVIDENCE_STALE = "send_time_evidence_stale"
    EVIDENCE_CONFLICT = "send_time_evidence_conflict"
    OPT_OUT_ACTIVE = "opt_out_active"
    CONSENT_REVOKED = "consent_revoked"
    CHANNEL_POLICY_DENIED = "channel_policy_denied"
    COMPLIANCE_EVIDENCE_MISSING = "compliance_evidence_missing"
    COMPLIANCE_EVIDENCE_STALE = "compliance_evidence_stale"
    COMPLIANCE_STATE_CONFLICT = "compliance_state_conflict"
    DESTINATION_CONTEXT_INVALID = "destination_context_invalid"
    PROVIDER_CONTEXT_INVALID = "provider_context_invalid"


class SendTimeRevalidationDisposition(str, Enum):
    RECORDED = "recorded"
    INVALID_REQUEST = "invalid_request"
    ATTEMPT_NOT_FOUND = "attempt_not_found"
    OWNERSHIP_LOST = "ownership_lost"
    CLAIM_INACTIVE = "claim_inactive"
    LEASE_EXPIRED = "lease_expired"
    OUTBOX_NOT_DISPATCHABLE = "outbox_not_dispatchable"
    OUTBOX_BINDING_MISMATCH = "outbox_binding_mismatch"
    PROVIDER_ALREADY_INVOKED = "provider_already_invoked"
    DECISION_ALREADY_RECORDED = "decision_already_recorded"
    EVIDENCE_EXPIRED = "evidence_expired"
    FENCE_LOST = "fence_lost"
    DECISION_MISSING = "decision_missing"
    DECISION_NOT_PASSED = "decision_not_passed"
    DECISION_INVALID = "decision_invalid"
    DECISION_EXPIRED = "decision_expired"
    CONTINUATION_ELIGIBLE = "continuation_eligible"


@dataclass(frozen=True)
class SendTimeRevalidationCheckSummary:
    check: SendTimeRevalidationCheck
    decision: SendTimeRevalidationDecision
    primary_reason: str
    retryable: bool


@dataclass(frozen=True)
class SendTimeRevalidationResult:
    decision: SendTimeRevalidationDecision
    primary_reason: str
    reason_codes: tuple[str, ...]
    evaluated_at: datetime
    valid_until: datetime
    retryable: bool
    workspace_id: int
    outbound_message_id: int
    dispatch_attempt_id: int
    attempt_id: str
    checks: tuple[SendTimeRevalidationCheckSummary, ...]


@dataclass(frozen=True)
class FencedSendTimeRevalidationResult:
    disposition: SendTimeRevalidationDisposition
    workspace_id: int
    outbound_message_id: int
    dispatch_attempt_id: int
    attempt_id: str
    decision: SendTimeRevalidationResult | None = None

    @property
    def recorded(self) -> bool:
        return self.disposition is SendTimeRevalidationDisposition.RECORDED


@dataclass(frozen=True)
class FencedSendTimeContinuationResult:
    disposition: SendTimeRevalidationDisposition
    workspace_id: int
    outbound_message_id: int
    dispatch_attempt_id: int
    attempt_id: str
    validated_at: datetime
    decision_valid_until: datetime | None = None

    @property
    def eligible(self) -> bool:
        return self.disposition is SendTimeRevalidationDisposition.CONTINUATION_ELIGIBLE


@dataclass(frozen=True)
class _Check:
    check: SendTimeRevalidationCheck
    decision: SendTimeRevalidationDecision
    reasons: tuple[str, ...]
    retryable: bool


class SendTimeRevalidationService:
    """Evaluate current evidence deterministically without database I/O."""

    def __init__(
        self,
        *,
        destination_guard: DestinationGuard | None = None,
        provider_capability_guard: ProviderCapabilityGuard | None = None,
        decision_max_age: timedelta = SEND_TIME_DECISION_MAX_AGE,
    ) -> None:
        if not isinstance(decision_max_age, timedelta) or decision_max_age <= timedelta(0):
            raise ValueError("Decision max age must be positive.")
        self._destination_guard = destination_guard or DestinationGuard()
        self._provider_capability_guard = provider_capability_guard or ProviderCapabilityGuard()
        self._decision_max_age = decision_max_age

    def evaluate(
        self,
        context: SendTimeEvidenceContext,
        evidence_result: SendTimeEvidenceBundleResult,
        evaluated_at: datetime,
    ) -> SendTimeRevalidationResult:
        evaluated_at = _utc_datetime(evaluated_at, "Evaluated at")
        if not _valid_context(context):
            return self._context_failure(context, evaluated_at)

        context_check = _passed_check(SendTimeRevalidationCheck.CONTEXT)
        evidence_check = self._evidence_check(evidence_result, evaluated_at)
        if (
            not isinstance(evidence_result, SendTimeEvidenceBundleResult)
            or evidence_result.bundle is None
            or evidence_check.decision is SendTimeRevalidationDecision.INDETERMINATE
        ):
            return self._result(context, evaluated_at, (context_check, evidence_check), None)

        bundle = evidence_result.bundle
        compliance_check = self._compliance_check(context, bundle.compliance_evidence, evaluated_at)
        destination_check = self._destination_check(context, bundle.destination_evidence, evaluated_at)
        provider_check = self._provider_check(
            context,
            bundle.provider_capability_evidence,
            evaluated_at,
        )
        detailed_decision = _combined_decision(
            (compliance_check, destination_check, provider_check)
        )
        if _load_decision(evidence_result.decision) is not detailed_decision:
            evidence_check = _indeterminate_check(
                SendTimeRevalidationCheck.EVIDENCE,
                SendTimeRevalidationReason.EVIDENCE_CONFLICT.value,
                retryable=False,
            )
        checks = (
            context_check,
            evidence_check,
            compliance_check,
            destination_check,
            provider_check,
        )
        return self._result(context, evaluated_at, checks, bundle.valid_until)

    def _evidence_check(
        self,
        evidence_result: object,
        evaluated_at: datetime,
    ) -> _Check:
        if not isinstance(evidence_result, SendTimeEvidenceBundleResult):
            return _indeterminate_check(
                SendTimeRevalidationCheck.EVIDENCE,
                SendTimeRevalidationReason.EVIDENCE_MISSING.value,
                retryable=False,
            )
        if not _same_utc(evidence_result.evaluated_at, evaluated_at):
            return _indeterminate_check(
                SendTimeRevalidationCheck.EVIDENCE,
                SendTimeRevalidationReason.EVIDENCE_CONFLICT.value,
                retryable=False,
            )
        bundle = evidence_result.bundle
        if bundle is None:
            reason = _safe_reason(evidence_result.primary_reason)
            return _Check(
                SendTimeRevalidationCheck.EVIDENCE,
                _load_decision(evidence_result.decision),
                (reason,),
                evidence_result.retryable,
            )
        if (
            not _same_utc(bundle.evaluated_at, evaluated_at)
            or evidence_result.valid_until is None
            or not _same_utc(bundle.valid_until, evidence_result.valid_until)
        ):
            return _indeterminate_check(
                SendTimeRevalidationCheck.EVIDENCE,
                SendTimeRevalidationReason.EVIDENCE_CONFLICT.value,
                retryable=False,
            )
        try:
            valid_until = _utc_datetime(bundle.valid_until, "Evidence valid until")
        except ValueError:
            return _indeterminate_check(
                SendTimeRevalidationCheck.EVIDENCE,
                SendTimeRevalidationReason.EVIDENCE_CONFLICT.value,
                retryable=False,
            )
        if valid_until <= evaluated_at:
            return _indeterminate_check(
                SendTimeRevalidationCheck.EVIDENCE,
                SendTimeRevalidationReason.EVIDENCE_STALE.value,
                retryable=True,
            )
        return _passed_check(SendTimeRevalidationCheck.EVIDENCE)

    def _compliance_check(
        self,
        context: SendTimeEvidenceContext,
        evidence: object,
        evaluated_at: datetime,
    ) -> _Check:
        if not isinstance(evidence, SendTimeComplianceEvidence):
            return _indeterminate_check(
                SendTimeRevalidationCheck.COMPLIANCE,
                SendTimeRevalidationReason.COMPLIANCE_EVIDENCE_MISSING.value,
                retryable=True,
            )
        if (
            evidence.workspace_id != context.workspace_id
            or evidence.environment != context.environment
            or evidence.channel != context.channel
            or evidence.purpose != context.purpose
            or evidence.recipient_role != context.recipient_role
        ):
            return _indeterminate_check(
                SendTimeRevalidationCheck.COMPLIANCE,
                SendTimeRevalidationReason.COMPLIANCE_STATE_CONFLICT.value,
                retryable=False,
            )
        try:
            evidence_evaluated_at = _utc_datetime(
                evidence.evaluated_at,
                "Compliance evaluated at",
            )
            evidence_valid_until = _utc_datetime(
                evidence.valid_until,
                "Compliance valid until",
            )
        except ValueError:
            return _indeterminate_check(
                SendTimeRevalidationCheck.COMPLIANCE,
                SendTimeRevalidationReason.COMPLIANCE_STATE_CONFLICT.value,
                retryable=False,
            )
        if evidence_evaluated_at > evaluated_at or evidence_valid_until <= evaluated_at:
            return _indeterminate_check(
                SendTimeRevalidationCheck.COMPLIANCE,
                SendTimeRevalidationReason.COMPLIANCE_EVIDENCE_STALE.value,
                retryable=True,
            )
        states = (
            (
                evidence.opt_out_state,
                SendTimeRevalidationReason.OPT_OUT_ACTIVE.value,
            ),
            (
                evidence.consent_state,
                SendTimeRevalidationReason.CONSENT_REVOKED.value,
            ),
            (
                evidence.channel_policy_state,
                SendTimeRevalidationReason.CHANNEL_POLICY_DENIED.value,
            ),
        )
        blocked = tuple(reason for state, reason in states if state is SendTimeComplianceState.BLOCKED)
        if blocked:
            return _Check(
                SendTimeRevalidationCheck.COMPLIANCE,
                SendTimeRevalidationDecision.BLOCKED,
                blocked,
                False,
            )
        if any(state is SendTimeComplianceState.UNKNOWN for state, _reason in states):
            return _indeterminate_check(
                SendTimeRevalidationCheck.COMPLIANCE,
                SendTimeRevalidationReason.COMPLIANCE_STATE_CONFLICT.value,
                retryable=True,
            )
        if not all(state is SendTimeComplianceState.ALLOWED for state, _reason in states):
            return _indeterminate_check(
                SendTimeRevalidationCheck.COMPLIANCE,
                SendTimeRevalidationReason.COMPLIANCE_STATE_CONFLICT.value,
                retryable=False,
            )
        return _passed_check(SendTimeRevalidationCheck.COMPLIANCE)

    def _destination_check(
        self,
        context: SendTimeEvidenceContext,
        evidence: object,
        evaluated_at: datetime,
    ) -> _Check:
        try:
            result = self._destination_guard.evaluate(
                DestinationGuardContext(
                    phase=DestinationGuardPhase.SEND,
                    workspace_id=context.workspace_id,
                    job_id=context.job_id,
                    notification_recipient_id=context.notification_recipient_id,
                    channel=context.channel,
                    environment=context.environment,
                    recipient_destination=context.destination,
                    recipient_normalization_version=context.destination_normalization_version,
                    recipient_active=evidence.recipient_active,
                    recipient_updated_at=evidence.recipient_updated_at,
                    policy_evidence=evidence.policy_evidence,
                    snapshot_destination=context.destination,
                    snapshot_normalization_version=context.destination_normalization_version,
                    outbound_message_id=context.outbound_message_id,
                    outbox_destination=context.destination,
                    outbox_normalization_version=context.destination_normalization_version,
                ),
                evaluated_at,
            )
        except (AttributeError, DestinationGuardInputError, TypeError, ValueError):
            return _indeterminate_check(
                SendTimeRevalidationCheck.DESTINATION,
                SendTimeRevalidationReason.DESTINATION_CONTEXT_INVALID.value,
                retryable=False,
            )
        return _Check(
            SendTimeRevalidationCheck.DESTINATION,
            SendTimeRevalidationDecision(result.decision.value),
            tuple(reason.value for reason in result.reason_codes),
            result.retryable,
        )

    def _provider_check(
        self,
        context: SendTimeEvidenceContext,
        evidence: object,
        evaluated_at: datetime,
    ) -> _Check:
        identity = ProviderBindingIdentity(
            workspace_id=context.workspace_id,
            environment=context.environment,
            channel=context.channel,
            message_type=context.message_type,
            provider=context.provider,
            provider_account_reference=context.provider_account_reference,
            provider_route_key=context.provider_route_key,
            provider_template_id=context.provider_template_id,
            provider_template_name=context.provider_template_name,
            template_language=context.template_language,
            rendering_version=context.rendering_version,
            component_types=context.component_types,
        )
        try:
            result = self._provider_capability_guard.evaluate(
                ProviderCapabilityGuardContext(
                    phase=ProviderCapabilityGuardPhase.SEND,
                    workspace_id=context.workspace_id,
                    job_id=context.job_id,
                    environment=context.environment,
                    channel=context.channel,
                    message_type=context.message_type,
                    provider=context.provider,
                    provider_account_reference=context.provider_account_reference,
                    provider_route_key=context.provider_route_key,
                    provider_template_id=context.provider_template_id,
                    provider_template_name=context.provider_template_name,
                    template_language=context.template_language,
                    rendering_version=context.rendering_version,
                    component_types=context.component_types,
                    capability_evidence=evidence,
                    snapshot_identity=identity,
                    outbound_message_id=context.outbound_message_id,
                    outbox_identity=identity,
                ),
                evaluated_at,
            )
        except (ProviderCapabilityGuardInputError, TypeError, ValueError):
            return _indeterminate_check(
                SendTimeRevalidationCheck.PROVIDER_CAPABILITY,
                SendTimeRevalidationReason.PROVIDER_CONTEXT_INVALID.value,
                retryable=False,
            )
        return _Check(
            SendTimeRevalidationCheck.PROVIDER_CAPABILITY,
            SendTimeRevalidationDecision(result.decision.value),
            tuple(reason.value for reason in result.reason_codes),
            result.retryable,
        )

    def _result(
        self,
        context: SendTimeEvidenceContext,
        evaluated_at: datetime,
        checks: tuple[_Check, ...],
        evidence_valid_until: datetime | None,
    ) -> SendTimeRevalidationResult:
        decision = _combined_decision(checks)
        relevant = tuple(check for check in checks if check.decision is decision)
        reasons = _deduplicate_reasons(
            reason
            for check in relevant
            for reason in check.reasons
        )
        if decision is SendTimeRevalidationDecision.PASSED:
            reasons = (SendTimeRevalidationReason.PASSED.value,)
        valid_until = evaluated_at + self._decision_max_age
        if evidence_valid_until is not None:
            try:
                valid_until = min(valid_until, _utc_datetime(evidence_valid_until, "Valid until"))
            except ValueError:
                decision = SendTimeRevalidationDecision.INDETERMINATE
                reasons = (SendTimeRevalidationReason.EVIDENCE_CONFLICT.value,)
        if valid_until <= evaluated_at:
            decision = SendTimeRevalidationDecision.INDETERMINATE
            reasons = (SendTimeRevalidationReason.EVIDENCE_STALE.value,)
            valid_until = evaluated_at + self._decision_max_age
        retryable = decision is not SendTimeRevalidationDecision.PASSED and all(
            check.retryable for check in checks if check.decision is decision
        )
        summaries = tuple(
            SendTimeRevalidationCheckSummary(
                check=check.check,
                decision=check.decision,
                primary_reason=check.reasons[0],
                retryable=check.retryable,
            )
            for check in checks
        )
        return SendTimeRevalidationResult(
            decision=decision,
            primary_reason=reasons[0],
            reason_codes=reasons,
            evaluated_at=evaluated_at,
            valid_until=valid_until,
            retryable=retryable,
            workspace_id=_safe_positive_id(context, "workspace_id"),
            outbound_message_id=_safe_positive_id(context, "outbound_message_id"),
            dispatch_attempt_id=_safe_positive_id(context, "dispatch_attempt_id"),
            attempt_id=_safe_exact_string(context, "attempt_id"),
            checks=summaries,
        )

    def _context_failure(
        self,
        context: object,
        evaluated_at: datetime,
    ) -> SendTimeRevalidationResult:
        check = _indeterminate_check(
            SendTimeRevalidationCheck.CONTEXT,
            SendTimeRevalidationReason.CONTEXT_INVALID.value,
            retryable=False,
        )
        return self._result(context, evaluated_at, (check,), None)


class FencedSendTimeRevalidationService:
    """Persist one decision only while the originating dispatch fence is valid."""

    def __init__(
        self,
        db: Session,
        *,
        evaluator: SendTimeRevalidationService | None = None,
        sqlite_clock: Callable[[], datetime] | None = None,
        lock_timeout: timedelta = DEFAULT_LOCK_TIMEOUT,
    ) -> None:
        if not isinstance(db, Session):
            raise ValueError("A SQLAlchemy Session is required.")
        if not isinstance(lock_timeout, timedelta) or lock_timeout <= timedelta(0):
            raise ValueError("Lock timeout must be positive.")
        self.db = db
        self._evaluator = evaluator or SendTimeRevalidationService()
        self._sqlite_clock = sqlite_clock or now_utc
        self._lock_timeout = lock_timeout

    def evaluate_and_record(
        self,
        *,
        context: SendTimeEvidenceContext,
        evidence_result: SendTimeEvidenceBundleResult,
        evaluated_at: datetime,
        dispatch_owner: str,
    ) -> FencedSendTimeRevalidationResult:
        if not _valid_context(context) or not _exact_string(dispatch_owner):
            return self._fenced_result(
                SendTimeRevalidationDisposition.INVALID_REQUEST,
                context,
            )
        try:
            evaluated_at = _utc_datetime(evaluated_at, "Evaluated at")
        except ValueError:
            return self._fenced_result(
                SendTimeRevalidationDisposition.INVALID_REQUEST,
                context,
            )

        self.db.flush()
        self._apply_postgresql_lock_timeout()
        operation_now = self._operation_now()
        row = self._load_locked_attempt(context)
        if row is None:
            return self._fenced_result(
                SendTimeRevalidationDisposition.ATTEMPT_NOT_FOUND,
                context,
            )
        attempt, outbound, job, recipient = row
        disposition = self._validate_fence(
            context=context,
            dispatch_owner=dispatch_owner,
            operation_now=operation_now,
            attempt=attempt,
            outbound=outbound,
            job=job,
            recipient=recipient,
        )
        if disposition is not None:
            return self._fenced_result(disposition, context)
        if evaluated_at > operation_now:
            return self._fenced_result(
                SendTimeRevalidationDisposition.INVALID_REQUEST,
                context,
            )

        decision = self._evaluator.evaluate(context, evidence_result, evaluated_at)
        valid_until = min(decision.valid_until, to_utc(attempt.dispatch_lock_expires_at))
        if valid_until <= operation_now or valid_until <= evaluated_at:
            return self._fenced_result(
                SendTimeRevalidationDisposition.EVIDENCE_EXPIRED,
                context,
            )
        decision = _replace_valid_until(decision, valid_until)
        if not self._write_fenced_decision(
            context=context,
            dispatch_owner=dispatch_owner,
            decision=decision,
        ):
            return self._fenced_result(
                SendTimeRevalidationDisposition.FENCE_LOST,
                context,
            )
        return self._fenced_result(
            SendTimeRevalidationDisposition.RECORDED,
            context,
            decision,
        )

    def validate_continuation(
        self,
        *,
        context: SendTimeEvidenceContext,
        dispatch_owner: str,
    ) -> FencedSendTimeContinuationResult:
        if not _valid_context(context) or not _exact_string(dispatch_owner):
            return self._continuation_result(
                SendTimeRevalidationDisposition.INVALID_REQUEST,
                context,
                now_utc(),
            )

        with self.db.no_autoflush:
            self._apply_postgresql_lock_timeout()
            operation_now = self._operation_now()
            row = self._load_locked_attempt(context)
        if row is None:
            return self._continuation_result(
                SendTimeRevalidationDisposition.ATTEMPT_NOT_FOUND,
                context,
                operation_now,
            )
        attempt, outbound, job, recipient = row
        disposition = self._validate_active_fence(
            context=context,
            dispatch_owner=dispatch_owner,
            operation_now=operation_now,
            attempt=attempt,
            outbound=outbound,
            job=job,
            recipient=recipient,
        )
        if disposition is not None:
            return self._continuation_result(disposition, context, operation_now)

        disposition, decision_valid_until = self._validate_passed_decision(
            attempt,
            operation_now,
        )
        return self._continuation_result(
            disposition,
            context,
            operation_now,
            decision_valid_until,
        )

    def _load_locked_attempt(
        self,
        context: SendTimeEvidenceContext,
    ) -> tuple[
        OutboundDispatchAttempt,
        OutboundMessage,
        ReminderJob,
        NotificationRecipient,
    ] | None:
        statement = (
            select(
                OutboundDispatchAttempt,
                OutboundMessage,
                ReminderJob,
                NotificationRecipient,
            )
            .join(
                OutboundMessage,
                and_(
                    OutboundMessage.id == OutboundDispatchAttempt.outbound_message_id,
                    OutboundMessage.workspace_id == OutboundDispatchAttempt.workspace_id,
                ),
            )
            .join(
                ReminderJob,
                and_(
                    ReminderJob.id == OutboundMessage.reminder_job_id,
                    ReminderJob.workspace_id == OutboundMessage.workspace_id,
                ),
            )
            .join(
                NotificationRecipient,
                NotificationRecipient.id == ReminderJob.notification_recipient_id,
            )
            .where(
                OutboundDispatchAttempt.id == context.dispatch_attempt_id,
                OutboundDispatchAttempt.workspace_id == context.workspace_id,
                OutboundDispatchAttempt.outbound_message_id == context.outbound_message_id,
            )
        )
        if self._dialect_name() == "postgresql":
            statement = statement.with_for_update(of=OutboundDispatchAttempt)
        return self.db.execute(
            statement.execution_options(populate_existing=True)
        ).one_or_none()

    def _validate_fence(
        self,
        *,
        context: SendTimeEvidenceContext,
        dispatch_owner: str,
        operation_now: datetime,
        attempt: OutboundDispatchAttempt,
        outbound: OutboundMessage,
        job: ReminderJob,
        recipient: NotificationRecipient,
    ) -> SendTimeRevalidationDisposition | None:
        disposition = self._validate_active_fence(
            context=context,
            dispatch_owner=dispatch_owner,
            operation_now=operation_now,
            attempt=attempt,
            outbound=outbound,
            job=job,
            recipient=recipient,
        )
        if disposition is not None:
            return disposition
        if attempt.revalidation_decision is not None:
            return SendTimeRevalidationDisposition.DECISION_ALREADY_RECORDED
        return None

    def _validate_active_fence(
        self,
        *,
        context: SendTimeEvidenceContext,
        dispatch_owner: str,
        operation_now: datetime,
        attempt: OutboundDispatchAttempt,
        outbound: OutboundMessage,
        job: ReminderJob,
        recipient: NotificationRecipient,
    ) -> SendTimeRevalidationDisposition | None:
        if (
            attempt.attempt_id != context.attempt_id
            or attempt.dispatch_owner != dispatch_owner
            or attempt.dispatch_token != context.dispatch_token
        ):
            return SendTimeRevalidationDisposition.OWNERSHIP_LOST
        if attempt.claim_status != "active":
            return SendTimeRevalidationDisposition.CLAIM_INACTIVE
        if to_utc(attempt.dispatch_lock_expires_at) <= operation_now:
            return SendTimeRevalidationDisposition.LEASE_EXPIRED
        if attempt.provider_outcome != "not_started":
            return SendTimeRevalidationDisposition.PROVIDER_ALREADY_INVOKED
        if outbound.status in TERMINAL_OUTBOX_STATUSES:
            return SendTimeRevalidationDisposition.OUTBOX_NOT_DISPATCHABLE
        if not _outbox_matches_context(context, outbound, job, recipient):
            return SendTimeRevalidationDisposition.OUTBOX_BINDING_MISMATCH
        return None

    def _validate_passed_decision(
        self,
        attempt: OutboundDispatchAttempt,
        operation_now: datetime,
    ) -> tuple[SendTimeRevalidationDisposition, datetime | None]:
        if attempt.revalidation_decision is None:
            return SendTimeRevalidationDisposition.DECISION_MISSING, None
        if attempt.revalidation_decision != SendTimeRevalidationDecision.PASSED.value:
            return SendTimeRevalidationDisposition.DECISION_NOT_PASSED, None
        try:
            evaluated_at = _utc_datetime(
                attempt.revalidation_evaluated_at,
                "Revalidation evaluated at",
            )
            valid_until = _utc_datetime(
                attempt.revalidation_valid_until,
                "Revalidation valid until",
            )
            lease_expires_at = _utc_datetime(
                attempt.dispatch_lock_expires_at,
                "Dispatch lease expiration",
            )
        except ValueError:
            return SendTimeRevalidationDisposition.DECISION_INVALID, None
        if (
            evaluated_at > operation_now
            or valid_until <= evaluated_at
            or valid_until > lease_expires_at
            or attempt.revalidation_retryable is not False
        ):
            return SendTimeRevalidationDisposition.DECISION_INVALID, valid_until
        if valid_until <= operation_now:
            return SendTimeRevalidationDisposition.DECISION_EXPIRED, valid_until
        return SendTimeRevalidationDisposition.CONTINUATION_ELIGIBLE, valid_until

    def _write_fenced_decision(
        self,
        *,
        context: SendTimeEvidenceContext,
        dispatch_owner: str,
        decision: SendTimeRevalidationResult,
    ) -> bool:
        statement_now = self._statement_now()
        outbox_nonterminal = exists(
            select(OutboundMessage.id).where(
                OutboundMessage.id == context.outbound_message_id,
                OutboundMessage.workspace_id == context.workspace_id,
                OutboundMessage.status.not_in(TERMINAL_OUTBOX_STATUSES),
            )
        )
        statement = (
            update(OutboundDispatchAttempt)
            .where(
                OutboundDispatchAttempt.id == context.dispatch_attempt_id,
                OutboundDispatchAttempt.workspace_id == context.workspace_id,
                OutboundDispatchAttempt.outbound_message_id == context.outbound_message_id,
                OutboundDispatchAttempt.attempt_id == context.attempt_id,
                OutboundDispatchAttempt.dispatch_owner == dispatch_owner,
                OutboundDispatchAttempt.dispatch_token == context.dispatch_token,
                OutboundDispatchAttempt.claim_status == "active",
                OutboundDispatchAttempt.dispatch_lock_expires_at > statement_now,
                OutboundDispatchAttempt.provider_outcome == "not_started",
                OutboundDispatchAttempt.revalidation_decision.is_(None),
                outbox_nonterminal,
            )
            .values(
                revalidation_decision=decision.decision.value,
                revalidation_primary_reason=decision.primary_reason,
                revalidation_reason_codes=list(decision.reason_codes),
                revalidation_evaluated_at=decision.evaluated_at,
                revalidation_valid_until=decision.valid_until,
                revalidation_retryable=decision.retryable,
                updated_at=statement_now,
            )
            .returning(OutboundDispatchAttempt.id)
            .execution_options(synchronize_session=False)
        )
        return self.db.execute(statement).scalar_one_or_none() is not None

    def _fenced_result(
        self,
        disposition: SendTimeRevalidationDisposition,
        context: object,
        decision: SendTimeRevalidationResult | None = None,
    ) -> FencedSendTimeRevalidationResult:
        return FencedSendTimeRevalidationResult(
            disposition=disposition,
            workspace_id=_safe_positive_id(context, "workspace_id"),
            outbound_message_id=_safe_positive_id(context, "outbound_message_id"),
            dispatch_attempt_id=_safe_positive_id(context, "dispatch_attempt_id"),
            attempt_id=_safe_exact_string(context, "attempt_id"),
            decision=decision,
        )

    def _continuation_result(
        self,
        disposition: SendTimeRevalidationDisposition,
        context: object,
        validated_at: datetime,
        decision_valid_until: datetime | None = None,
    ) -> FencedSendTimeContinuationResult:
        return FencedSendTimeContinuationResult(
            disposition=disposition,
            workspace_id=_safe_positive_id(context, "workspace_id"),
            outbound_message_id=_safe_positive_id(context, "outbound_message_id"),
            dispatch_attempt_id=_safe_positive_id(context, "dispatch_attempt_id"),
            attempt_id=_safe_exact_string(context, "attempt_id"),
            validated_at=validated_at,
            decision_valid_until=decision_valid_until,
        )

    def _operation_now(self) -> datetime:
        if self._dialect_name() == "postgresql":
            value = self.db.scalar(select(func.clock_timestamp()))
            if not isinstance(value, datetime):
                raise RuntimeError("PostgreSQL did not return a database timestamp.")
            return to_utc(value)
        return _utc_datetime(self._sqlite_clock(), "SQLite clock")

    def _statement_now(self):
        if self._dialect_name() == "postgresql":
            return func.clock_timestamp()
        return _utc_datetime(self._sqlite_clock(), "SQLite clock")

    def _apply_postgresql_lock_timeout(self) -> None:
        if self._dialect_name() != "postgresql":
            return
        milliseconds = int(self._lock_timeout.total_seconds() * 1000)
        self.db.execute(
            select(func.set_config("lock_timeout", f"{milliseconds}ms", True))
        ).scalar_one()

    def _dialect_name(self) -> str:
        return self.db.get_bind().dialect.name


def _combined_decision(checks: tuple[_Check, ...]) -> SendTimeRevalidationDecision:
    if any(check.decision is SendTimeRevalidationDecision.BLOCKED for check in checks):
        return SendTimeRevalidationDecision.BLOCKED
    if any(check.decision is SendTimeRevalidationDecision.INDETERMINATE for check in checks):
        return SendTimeRevalidationDecision.INDETERMINATE
    return SendTimeRevalidationDecision.PASSED


def _passed_check(check: SendTimeRevalidationCheck) -> _Check:
    return _Check(
        check,
        SendTimeRevalidationDecision.PASSED,
        (SendTimeRevalidationReason.PASSED.value,),
        False,
    )


def _indeterminate_check(
    check: SendTimeRevalidationCheck,
    reason: str,
    *,
    retryable: bool,
) -> _Check:
    return _Check(
        check,
        SendTimeRevalidationDecision.INDETERMINATE,
        (_safe_reason(reason),),
        retryable,
    )


def _load_decision(value: object) -> SendTimeRevalidationDecision:
    if isinstance(value, SendTimeEvidenceLoadDecision):
        return SendTimeRevalidationDecision(value.value)
    return SendTimeRevalidationDecision.INDETERMINATE


def _deduplicate_reasons(reasons) -> tuple[str, ...]:
    result: list[str] = []
    for reason in reasons:
        sanitized = _safe_reason(reason)
        if sanitized not in result:
            result.append(sanitized)
        if len(result) == MAX_REASON_CODES:
            break
    return tuple(result) or (SendTimeRevalidationReason.EVIDENCE_CONFLICT.value,)


def _safe_reason(value: object) -> str:
    raw = value.value if isinstance(value, Enum) else value
    if not isinstance(raw, str):
        return SendTimeRevalidationReason.EVIDENCE_CONFLICT.value
    normalized = raw.strip()
    if not normalized or len(normalized) > MAX_REASON_LENGTH:
        return SendTimeRevalidationReason.EVIDENCE_CONFLICT.value
    if not all(character.islower() or character.isdigit() or character == "_" for character in normalized):
        return SendTimeRevalidationReason.EVIDENCE_CONFLICT.value
    return normalized


def _valid_context(context: object) -> bool:
    if not isinstance(context, SendTimeEvidenceContext):
        return False
    return (
        all(
            _positive_id(value)
            for value in (
                context.workspace_id,
                context.job_id,
                context.outbound_message_id,
                context.dispatch_attempt_id,
                context.notification_recipient_id,
                context.contact_id,
            )
        )
        and all(
            _exact_string(value)
            for value in (
                context.attempt_id,
                context.dispatch_token,
                context.environment,
                context.channel,
                context.purpose,
                context.recipient_role,
                context.destination,
                context.destination_normalization_version,
                context.message_type,
                context.provider,
                context.provider_account_reference,
                context.provider_route_key,
                context.provider_template_id,
                context.provider_template_name,
                context.template_language,
                context.rendering_version,
            )
        )
        and isinstance(context.component_types, tuple)
        and bool(context.component_types)
        and all(_exact_string(value) for value in context.component_types)
    )


def _outbox_matches_context(
    context: SendTimeEvidenceContext,
    outbound: OutboundMessage,
    job: ReminderJob,
    recipient: NotificationRecipient,
) -> bool:
    return (
        outbound.workspace_id == context.workspace_id
        and outbound.reminder_job_id == context.job_id
        and outbound.environment == context.environment
        and outbound.channel == context.channel
        and outbound.purpose == context.purpose
        and outbound.recipient_role == context.recipient_role
        and outbound.destination == context.destination
        and outbound.destination_normalization_version == context.destination_normalization_version
        and outbound.message_type == context.message_type
        and outbound.provider == context.provider
        and outbound.provider_account_reference == context.provider_account_reference
        and outbound.provider_route_key == context.provider_route_key
        and outbound.provider_template_id == context.provider_template_id
        and outbound.template_name == context.provider_template_name
        and outbound.template_language == context.template_language
        and outbound.rendering_version == context.rendering_version
        and _component_types(outbound.template_components) == context.component_types
        and job.id == context.job_id
        and job.workspace_id == context.workspace_id
        and job.notification_recipient_id == context.notification_recipient_id
        and recipient.id == context.notification_recipient_id
        and recipient.workspace_id == context.workspace_id
        and recipient.contact_id == context.contact_id
        and recipient.role == context.recipient_role
        and recipient.channel == context.channel
    )


def _component_types(components: object) -> tuple[str, ...]:
    if not isinstance(components, list) or not components:
        return ()
    result: list[str] = []
    for component in components:
        if not isinstance(component, dict) or not _exact_string(component.get("type")):
            return ()
        component_type = component["type"]
        if component_type not in result:
            result.append(component_type)
    return tuple(result)


def _replace_valid_until(
    result: SendTimeRevalidationResult,
    valid_until: datetime,
) -> SendTimeRevalidationResult:
    return SendTimeRevalidationResult(
        decision=result.decision,
        primary_reason=result.primary_reason,
        reason_codes=result.reason_codes,
        evaluated_at=result.evaluated_at,
        valid_until=valid_until,
        retryable=result.retryable,
        workspace_id=result.workspace_id,
        outbound_message_id=result.outbound_message_id,
        dispatch_attempt_id=result.dispatch_attempt_id,
        attempt_id=result.attempt_id,
        checks=result.checks,
    )


def _positive_id(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and value > 0


def _exact_string(value: object) -> bool:
    return isinstance(value, str) and bool(value) and value == value.strip()


def _safe_positive_id(value: object, attribute: str) -> int:
    candidate = getattr(value, attribute, 0)
    return candidate if _positive_id(candidate) else 0


def _safe_exact_string(value: object, attribute: str) -> str:
    candidate = getattr(value, attribute, "")
    return candidate if _exact_string(candidate) else ""


def _utc_datetime(value: object, label: str) -> datetime:
    if not isinstance(value, datetime) or value.tzinfo is None or value.utcoffset() is None:
        raise ValueError(f"{label} must be timezone-aware.")
    return to_utc(value)


def _same_utc(left: object, right: object) -> bool:
    try:
        return _utc_datetime(left, "Timestamp") == _utc_datetime(right, "Timestamp")
    except ValueError:
        return False
