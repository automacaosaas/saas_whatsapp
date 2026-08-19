"""Pure destination validation for preparation-time and send-time decisions."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from enum import Enum
import re


DESTINATION_POLICY_VERSION = "destination-policy-v1"
WHATSAPP_CHANNEL = "whatsapp"
WHATSAPP_NORMALIZATION_VERSION = "whatsapp-e164-v1"
PREPARATION_POLICY_MAX_AGE = timedelta(minutes=5)
SEND_POLICY_MAX_AGE = timedelta(seconds=30)

_KNOWN_ENVIRONMENTS = frozenset({"development", "staging", "production"})
_E164_PATTERN = re.compile(r"^\+[1-9][0-9]{7,14}$")


class DestinationGuardPhase(str, Enum):
    PREPARATION = "preparation"
    SEND = "send"


class DestinationGuardDecision(str, Enum):
    PASSED = "passed"
    BLOCKED = "blocked"
    INDETERMINATE = "indeterminate"


class DestinationGuardReason(str, Enum):
    DESTINATION_ALLOWED = "destination_allowed"
    DESTINATION_MISSING = "destination_missing"
    DESTINATION_CHANNEL_UNSUPPORTED = "destination_channel_unsupported"
    DESTINATION_FORMAT_INVALID = "destination_format_invalid"
    DESTINATION_NORMALIZATION_VERSION_UNSUPPORTED = (
        "destination_normalization_version_unsupported"
    )
    DESTINATION_ENVIRONMENT_NOT_ALLOWED = "destination_environment_not_allowed"
    DESTINATION_REGION_NOT_ALLOWED = "destination_region_not_allowed"
    DESTINATION_TEST_NUMBER_REQUIRED = "destination_test_number_required"
    DESTINATION_TEST_NUMBER_NOT_ALLOWED = "destination_test_number_not_allowed"
    DESTINATION_CROSS_WORKSPACE = "destination_cross_workspace"
    DESTINATION_RECIPIENT_SNAPSHOT_MISMATCH = "destination_recipient_snapshot_mismatch"
    DESTINATION_SNAPSHOT_OUTBOX_MISMATCH = "destination_snapshot_outbox_mismatch"
    DESTINATION_CHANGED_SINCE_PREPARATION = "destination_changed_since_preparation"
    DESTINATION_RECIPIENT_INACTIVE = "destination_recipient_inactive"
    DESTINATION_POLICY_BLOCKED = "destination_policy_blocked"
    DESTINATION_CONTEXT_INCOMPLETE = "destination_context_incomplete"
    DESTINATION_POLICY_EVIDENCE_MISSING = "destination_policy_evidence_missing"
    DESTINATION_POLICY_EVIDENCE_STALE = "destination_policy_evidence_stale"
    DESTINATION_POLICY_EVIDENCE_INVALID = "destination_policy_evidence_invalid"
    DESTINATION_POLICY_UNAVAILABLE = "destination_policy_unavailable"


class DestinationGuardCheck(str, Enum):
    CONTEXT = "context"
    CHANNEL = "channel"
    DESTINATION = "destination"
    NORMALIZATION = "normalization"
    BINDINGS = "bindings"
    RECIPIENT_STATE = "recipient_state"
    TENANT_SCOPE = "tenant_scope"
    POLICY_BINDING = "policy_binding"
    FRESHNESS = "freshness"
    ENVIRONMENT = "environment"
    REGION = "region"
    NUMBER_POLICY = "number_policy"


class DestinationGuardCheckDecision(str, Enum):
    PASSED = "passed"
    BLOCKED = "blocked"
    INDETERMINATE = "indeterminate"


class DestinationPolicyState(str, Enum):
    ALLOWED = "allowed"
    BLOCKED = "blocked"
    UNKNOWN = "unknown"


class DestinationNumberKind(str, Enum):
    TEST = "test"
    REAL = "real"
    UNKNOWN = "unknown"


class DestinationGuardInputError(ValueError):
    """Sanitized error for invalid API shape, never destination data."""

    def __init__(self, reason: DestinationGuardReason) -> None:
        self.reason = reason
        super().__init__(f"Destination guard input invalid: {reason.value}.")


@dataclass(frozen=True)
class DestinationPolicyEvidence:
    workspace_id: int
    environment: str
    channel: str
    destination: str = field(repr=False)
    normalization_version: str
    policy_version: str
    available: bool
    environment_state: DestinationPolicyState
    region_state: DestinationPolicyState
    number_kind: DestinationNumberKind
    test_number_state: DestinationPolicyState
    real_destination_state: DestinationPolicyState
    evaluated_at: datetime
    valid_until: datetime


@dataclass(frozen=True)
class DestinationGuardContext:
    phase: DestinationGuardPhase
    workspace_id: int
    job_id: int
    notification_recipient_id: int
    channel: str
    environment: str
    recipient_destination: str = field(repr=False)
    recipient_normalization_version: str
    recipient_active: bool
    recipient_updated_at: datetime
    policy_evidence: object = field(repr=False)
    snapshot_destination: str | None = field(default=None, repr=False)
    snapshot_normalization_version: str | None = None
    outbound_message_id: int | None = None
    outbox_destination: str | None = field(default=None, repr=False)
    outbox_normalization_version: str | None = None


@dataclass(frozen=True)
class DestinationGuardCheckSummary:
    check: DestinationGuardCheck
    decision: DestinationGuardCheckDecision


@dataclass(frozen=True)
class DestinationGuardResult:
    decision: DestinationGuardDecision
    primary_reason: DestinationGuardReason
    reason_codes: tuple[DestinationGuardReason, ...]
    phase: DestinationGuardPhase
    evaluated_at: datetime
    workspace_id: int
    job_id: int
    notification_recipient_id: int
    outbound_message_id: int | None
    channel: str
    environment: str
    retryable: bool
    policy_version: str | None
    policy_evaluated_at: datetime | None
    policy_valid_until: datetime | None
    checks: tuple[DestinationGuardCheckSummary, ...]


@dataclass(frozen=True)
class _CheckResult:
    check: DestinationGuardCheck
    decision: DestinationGuardCheckDecision
    reasons: tuple[DestinationGuardReason, ...] = ()


_BLOCKED_REASONS = frozenset(
    {
        DestinationGuardReason.DESTINATION_MISSING,
        DestinationGuardReason.DESTINATION_CHANNEL_UNSUPPORTED,
        DestinationGuardReason.DESTINATION_FORMAT_INVALID,
        DestinationGuardReason.DESTINATION_NORMALIZATION_VERSION_UNSUPPORTED,
        DestinationGuardReason.DESTINATION_ENVIRONMENT_NOT_ALLOWED,
        DestinationGuardReason.DESTINATION_REGION_NOT_ALLOWED,
        DestinationGuardReason.DESTINATION_TEST_NUMBER_REQUIRED,
        DestinationGuardReason.DESTINATION_TEST_NUMBER_NOT_ALLOWED,
        DestinationGuardReason.DESTINATION_CROSS_WORKSPACE,
        DestinationGuardReason.DESTINATION_RECIPIENT_SNAPSHOT_MISMATCH,
        DestinationGuardReason.DESTINATION_SNAPSHOT_OUTBOX_MISMATCH,
        DestinationGuardReason.DESTINATION_CHANGED_SINCE_PREPARATION,
        DestinationGuardReason.DESTINATION_RECIPIENT_INACTIVE,
        DestinationGuardReason.DESTINATION_POLICY_BLOCKED,
    }
)
_REASON_ORDER = tuple(
    reason
    for reason in DestinationGuardReason
    if reason is not DestinationGuardReason.DESTINATION_ALLOWED
)


class DestinationGuard:
    """Evaluate destination rules without database, clock, network or writes."""

    def evaluate(
        self,
        context: DestinationGuardContext,
        evaluated_at: datetime,
    ) -> DestinationGuardResult:
        evaluated_at = self._validate_input(context, evaluated_at)
        evidence = (
            context.policy_evidence
            if isinstance(context.policy_evidence, DestinationPolicyEvidence)
            else None
        )
        checks = (
            self._context_check(context),
            self._channel_check(context),
            self._destination_check(context),
            self._normalization_check(context),
            self._bindings_check(context),
            self._recipient_state_check(context),
            self._tenant_scope_check(context, evidence),
            self._policy_binding_check(context, evidence),
            self._freshness_check(context, evidence, evaluated_at),
            self._environment_check(context, evidence),
            self._region_check(context, evidence),
            self._number_policy_check(context, evidence),
        )
        return self._aggregate(context, evidence, evaluated_at, checks)

    def _validate_input(
        self,
        context: object,
        evaluated_at: object,
    ) -> datetime:
        if not isinstance(context, DestinationGuardContext):
            self._invalid_input()
        if not isinstance(context.phase, DestinationGuardPhase):
            self._invalid_input()
        for value in (
            context.workspace_id,
            context.job_id,
            context.notification_recipient_id,
        ):
            if not self._positive_integer(value):
                self._invalid_input()
        if not isinstance(context.channel, str) or not isinstance(context.environment, str):
            self._invalid_input()
        if not isinstance(context.recipient_active, bool):
            self._invalid_input()
        if not self._is_utc_datetime(context.recipient_updated_at):
            self._invalid_input()
        if not self._is_utc_datetime(evaluated_at):
            self._invalid_input()
        normalized = evaluated_at.astimezone(timezone.utc)
        if context.recipient_updated_at.astimezone(timezone.utc) > normalized:
            self._invalid_input()
        return normalized

    def _context_check(self, context: DestinationGuardContext) -> _CheckResult:
        snapshot_values = (
            context.snapshot_destination,
            context.snapshot_normalization_version,
        )
        outbox_values = (
            context.outbound_message_id,
            context.outbox_destination,
            context.outbox_normalization_version,
        )
        snapshot_complete = all(value is not None for value in snapshot_values)
        snapshot_empty = all(value is None for value in snapshot_values)
        outbox_complete = all(value is not None for value in outbox_values)
        outbox_empty = all(value is None for value in outbox_values)
        if not snapshot_complete and not snapshot_empty:
            return self._indeterminate(
                DestinationGuardCheck.CONTEXT,
                DestinationGuardReason.DESTINATION_CONTEXT_INCOMPLETE,
            )
        if not outbox_complete and not outbox_empty:
            return self._indeterminate(
                DestinationGuardCheck.CONTEXT,
                DestinationGuardReason.DESTINATION_CONTEXT_INCOMPLETE,
            )
        if context.outbound_message_id is not None and not self._positive_integer(
            context.outbound_message_id
        ):
            return self._indeterminate(
                DestinationGuardCheck.CONTEXT,
                DestinationGuardReason.DESTINATION_CONTEXT_INCOMPLETE,
            )
        if outbox_complete and not snapshot_complete:
            return self._indeterminate(
                DestinationGuardCheck.CONTEXT,
                DestinationGuardReason.DESTINATION_CONTEXT_INCOMPLETE,
            )
        if context.phase is DestinationGuardPhase.SEND and not (
            snapshot_complete
            and outbox_complete
            and self._positive_integer(context.outbound_message_id)
        ):
            return self._indeterminate(
                DestinationGuardCheck.CONTEXT,
                DestinationGuardReason.DESTINATION_CONTEXT_INCOMPLETE,
            )
        return self._passed(DestinationGuardCheck.CONTEXT)

    def _channel_check(self, context: DestinationGuardContext) -> _CheckResult:
        if context.channel != WHATSAPP_CHANNEL:
            return self._blocked(
                DestinationGuardCheck.CHANNEL,
                DestinationGuardReason.DESTINATION_CHANNEL_UNSUPPORTED,
            )
        return self._passed(DestinationGuardCheck.CHANNEL)

    def _destination_check(self, context: DestinationGuardContext) -> _CheckResult:
        destination = context.recipient_destination
        if not isinstance(destination, str) or not destination.strip():
            return self._blocked(
                DestinationGuardCheck.DESTINATION,
                DestinationGuardReason.DESTINATION_MISSING,
            )
        if _E164_PATTERN.fullmatch(destination) is None:
            return self._blocked(
                DestinationGuardCheck.DESTINATION,
                DestinationGuardReason.DESTINATION_FORMAT_INVALID,
            )
        return self._passed(DestinationGuardCheck.DESTINATION)

    def _normalization_check(self, context: DestinationGuardContext) -> _CheckResult:
        if context.recipient_normalization_version != WHATSAPP_NORMALIZATION_VERSION:
            return self._blocked(
                DestinationGuardCheck.NORMALIZATION,
                DestinationGuardReason.DESTINATION_NORMALIZATION_VERSION_UNSUPPORTED,
            )
        return self._passed(DestinationGuardCheck.NORMALIZATION)

    def _bindings_check(self, context: DestinationGuardContext) -> _CheckResult:
        reasons: list[DestinationGuardReason] = []
        snapshot_complete = (
            context.snapshot_destination is not None
            and context.snapshot_normalization_version is not None
        )
        outbox_complete = (
            context.outbox_destination is not None
            and context.outbox_normalization_version is not None
            and context.outbound_message_id is not None
        )
        if snapshot_complete and (
            context.recipient_destination != context.snapshot_destination
            or context.recipient_normalization_version
            != context.snapshot_normalization_version
        ):
            reasons.append(
                DestinationGuardReason.DESTINATION_CHANGED_SINCE_PREPARATION
                if context.phase is DestinationGuardPhase.SEND
                else DestinationGuardReason.DESTINATION_RECIPIENT_SNAPSHOT_MISMATCH
            )
        if snapshot_complete and outbox_complete and (
            context.snapshot_destination != context.outbox_destination
            or context.snapshot_normalization_version != context.outbox_normalization_version
        ):
            reasons.append(DestinationGuardReason.DESTINATION_SNAPSHOT_OUTBOX_MISMATCH)
        if reasons:
            return self._blocked(DestinationGuardCheck.BINDINGS, *reasons)
        return self._passed(DestinationGuardCheck.BINDINGS)

    def _recipient_state_check(self, context: DestinationGuardContext) -> _CheckResult:
        if not context.recipient_active:
            return self._blocked(
                DestinationGuardCheck.RECIPIENT_STATE,
                DestinationGuardReason.DESTINATION_RECIPIENT_INACTIVE,
            )
        return self._passed(DestinationGuardCheck.RECIPIENT_STATE)

    def _tenant_scope_check(
        self,
        context: DestinationGuardContext,
        evidence: DestinationPolicyEvidence | None,
    ) -> _CheckResult:
        if evidence is None:
            return self._absent_evidence(context, DestinationGuardCheck.TENANT_SCOPE)
        if self._positive_integer(evidence.workspace_id) and (
            evidence.workspace_id != context.workspace_id
        ):
            return self._blocked(
                DestinationGuardCheck.TENANT_SCOPE,
                DestinationGuardReason.DESTINATION_CROSS_WORKSPACE,
            )
        if not self._positive_integer(evidence.workspace_id):
            return self._indeterminate(
                DestinationGuardCheck.TENANT_SCOPE,
                DestinationGuardReason.DESTINATION_POLICY_EVIDENCE_INVALID,
            )
        return self._passed(DestinationGuardCheck.TENANT_SCOPE)

    def _policy_binding_check(
        self,
        context: DestinationGuardContext,
        evidence: DestinationPolicyEvidence | None,
    ) -> _CheckResult:
        if evidence is None:
            return self._absent_evidence(context, DestinationGuardCheck.POLICY_BINDING)
        if not isinstance(evidence.available, bool):
            return self._invalid_evidence(DestinationGuardCheck.POLICY_BINDING)
        if not evidence.available:
            return self._indeterminate(
                DestinationGuardCheck.POLICY_BINDING,
                DestinationGuardReason.DESTINATION_POLICY_UNAVAILABLE,
            )
        if (
            not isinstance(evidence.environment_state, DestinationPolicyState)
            or not isinstance(evidence.region_state, DestinationPolicyState)
            or not isinstance(evidence.number_kind, DestinationNumberKind)
            or not isinstance(evidence.test_number_state, DestinationPolicyState)
            or not isinstance(evidence.real_destination_state, DestinationPolicyState)
        ):
            return self._invalid_evidence(DestinationGuardCheck.POLICY_BINDING)
        if (
            evidence.policy_version != DESTINATION_POLICY_VERSION
            or evidence.channel != context.channel
            or evidence.destination != context.recipient_destination
            or evidence.normalization_version != context.recipient_normalization_version
        ):
            return self._invalid_evidence(DestinationGuardCheck.POLICY_BINDING)
        return self._passed(DestinationGuardCheck.POLICY_BINDING)

    def _freshness_check(
        self,
        context: DestinationGuardContext,
        evidence: DestinationPolicyEvidence | None,
        evaluated_at: datetime,
    ) -> _CheckResult:
        if evidence is None:
            return self._absent_evidence(context, DestinationGuardCheck.FRESHNESS)
        if not self._is_utc_datetime(evidence.evaluated_at) or not self._is_utc_datetime(
            evidence.valid_until
        ):
            return self._invalid_evidence(DestinationGuardCheck.FRESHNESS)
        evidence_time = evidence.evaluated_at.astimezone(timezone.utc)
        valid_until = evidence.valid_until.astimezone(timezone.utc)
        if evidence_time > evaluated_at or valid_until < evidence_time:
            return self._invalid_evidence(DestinationGuardCheck.FRESHNESS)
        max_age = (
            PREPARATION_POLICY_MAX_AGE
            if context.phase is DestinationGuardPhase.PREPARATION
            else SEND_POLICY_MAX_AGE
        )
        if evaluated_at - evidence_time > max_age or evaluated_at > valid_until:
            return self._indeterminate(
                DestinationGuardCheck.FRESHNESS,
                DestinationGuardReason.DESTINATION_POLICY_EVIDENCE_STALE,
            )
        return self._passed(DestinationGuardCheck.FRESHNESS)

    def _environment_check(
        self,
        context: DestinationGuardContext,
        evidence: DestinationPolicyEvidence | None,
    ) -> _CheckResult:
        if context.environment not in _KNOWN_ENVIRONMENTS or context.environment == "production":
            return self._blocked(
                DestinationGuardCheck.ENVIRONMENT,
                DestinationGuardReason.DESTINATION_ENVIRONMENT_NOT_ALLOWED,
            )
        if evidence is None:
            return self._absent_evidence(context, DestinationGuardCheck.ENVIRONMENT)
        if evidence.environment != context.environment:
            return self._blocked(
                DestinationGuardCheck.ENVIRONMENT,
                DestinationGuardReason.DESTINATION_ENVIRONMENT_NOT_ALLOWED,
            )
        if not isinstance(evidence.environment_state, DestinationPolicyState):
            return self._invalid_evidence(DestinationGuardCheck.ENVIRONMENT)
        if evidence.environment_state is DestinationPolicyState.BLOCKED:
            return self._blocked(
                DestinationGuardCheck.ENVIRONMENT,
                DestinationGuardReason.DESTINATION_ENVIRONMENT_NOT_ALLOWED,
            )
        if evidence.environment_state is DestinationPolicyState.UNKNOWN:
            return self._invalid_evidence(DestinationGuardCheck.ENVIRONMENT)
        return self._passed(DestinationGuardCheck.ENVIRONMENT)

    def _region_check(
        self,
        context: DestinationGuardContext,
        evidence: DestinationPolicyEvidence | None,
    ) -> _CheckResult:
        if evidence is None:
            return self._absent_evidence(context, DestinationGuardCheck.REGION)
        if not isinstance(evidence.region_state, DestinationPolicyState):
            return self._invalid_evidence(DestinationGuardCheck.REGION)
        if evidence.region_state is DestinationPolicyState.BLOCKED:
            return self._blocked(
                DestinationGuardCheck.REGION,
                DestinationGuardReason.DESTINATION_REGION_NOT_ALLOWED,
            )
        if evidence.region_state is DestinationPolicyState.UNKNOWN:
            return self._invalid_evidence(DestinationGuardCheck.REGION)
        return self._passed(DestinationGuardCheck.REGION)

    def _number_policy_check(
        self,
        context: DestinationGuardContext,
        evidence: DestinationPolicyEvidence | None,
    ) -> _CheckResult:
        if evidence is None:
            return self._absent_evidence(context, DestinationGuardCheck.NUMBER_POLICY)
        if not isinstance(evidence.number_kind, DestinationNumberKind):
            return self._invalid_evidence(DestinationGuardCheck.NUMBER_POLICY)
        if evidence.number_kind is DestinationNumberKind.UNKNOWN:
            return self._invalid_evidence(DestinationGuardCheck.NUMBER_POLICY)
        if evidence.number_kind is DestinationNumberKind.TEST:
            if not isinstance(evidence.test_number_state, DestinationPolicyState):
                return self._invalid_evidence(DestinationGuardCheck.NUMBER_POLICY)
            if evidence.test_number_state is DestinationPolicyState.BLOCKED:
                return self._blocked(
                    DestinationGuardCheck.NUMBER_POLICY,
                    DestinationGuardReason.DESTINATION_TEST_NUMBER_NOT_ALLOWED,
                )
            if evidence.test_number_state is DestinationPolicyState.UNKNOWN:
                return self._invalid_evidence(DestinationGuardCheck.NUMBER_POLICY)
            return self._passed(DestinationGuardCheck.NUMBER_POLICY)
        if not isinstance(evidence.real_destination_state, DestinationPolicyState):
            return self._invalid_evidence(DestinationGuardCheck.NUMBER_POLICY)
        if evidence.real_destination_state is DestinationPolicyState.BLOCKED:
            reason = (
                DestinationGuardReason.DESTINATION_TEST_NUMBER_REQUIRED
                if context.environment in {"development", "staging"}
                else DestinationGuardReason.DESTINATION_POLICY_BLOCKED
            )
            return self._blocked(DestinationGuardCheck.NUMBER_POLICY, reason)
        if evidence.real_destination_state is DestinationPolicyState.UNKNOWN:
            return self._invalid_evidence(DestinationGuardCheck.NUMBER_POLICY)
        return self._passed(DestinationGuardCheck.NUMBER_POLICY)

    def _aggregate(
        self,
        context: DestinationGuardContext,
        evidence: DestinationPolicyEvidence | None,
        evaluated_at: datetime,
        checks: tuple[_CheckResult, ...],
    ) -> DestinationGuardResult:
        reasons = tuple(
            sorted(
                {reason for check in checks for reason in check.reasons},
                key=_REASON_ORDER.index,
            )
        )
        if any(reason in _BLOCKED_REASONS for reason in reasons):
            decision = DestinationGuardDecision.BLOCKED
        elif reasons:
            decision = DestinationGuardDecision.INDETERMINATE
        else:
            decision = DestinationGuardDecision.PASSED
            reasons = (DestinationGuardReason.DESTINATION_ALLOWED,)
        policy_metadata = self._policy_metadata(evidence)
        return DestinationGuardResult(
            decision=decision,
            primary_reason=reasons[0],
            reason_codes=reasons,
            phase=context.phase,
            evaluated_at=evaluated_at,
            workspace_id=context.workspace_id,
            job_id=context.job_id,
            notification_recipient_id=context.notification_recipient_id,
            outbound_message_id=context.outbound_message_id,
            channel=context.channel,
            environment=context.environment,
            retryable=decision is DestinationGuardDecision.INDETERMINATE,
            policy_version=policy_metadata[0],
            policy_evaluated_at=policy_metadata[1],
            policy_valid_until=policy_metadata[2],
            checks=tuple(
                DestinationGuardCheckSummary(check=check.check, decision=check.decision)
                for check in checks
            ),
        )

    def _policy_metadata(
        self,
        evidence: DestinationPolicyEvidence | None,
    ) -> tuple[str | None, datetime | None, datetime | None]:
        if evidence is None:
            return None, None, None
        policy_version = (
            evidence.policy_version
            if evidence.policy_version == DESTINATION_POLICY_VERSION
            else None
        )
        evidence_time = (
            evidence.evaluated_at.astimezone(timezone.utc)
            if self._is_utc_datetime(evidence.evaluated_at)
            else None
        )
        valid_until = (
            evidence.valid_until.astimezone(timezone.utc)
            if self._is_utc_datetime(evidence.valid_until)
            else None
        )
        return policy_version, evidence_time, valid_until

    def _passed(self, check: DestinationGuardCheck) -> _CheckResult:
        return _CheckResult(check=check, decision=DestinationGuardCheckDecision.PASSED)

    def _blocked(
        self,
        check: DestinationGuardCheck,
        *reasons: DestinationGuardReason,
    ) -> _CheckResult:
        return _CheckResult(
            check=check,
            decision=DestinationGuardCheckDecision.BLOCKED,
            reasons=reasons,
        )

    def _indeterminate(
        self,
        check: DestinationGuardCheck,
        *reasons: DestinationGuardReason,
    ) -> _CheckResult:
        return _CheckResult(
            check=check,
            decision=DestinationGuardCheckDecision.INDETERMINATE,
            reasons=reasons,
        )

    def _invalid_evidence(self, check: DestinationGuardCheck) -> _CheckResult:
        return self._indeterminate(
            check,
            DestinationGuardReason.DESTINATION_POLICY_EVIDENCE_INVALID,
        )

    def _absent_evidence(
        self,
        context: DestinationGuardContext,
        check: DestinationGuardCheck,
    ) -> _CheckResult:
        reason = (
            DestinationGuardReason.DESTINATION_POLICY_EVIDENCE_MISSING
            if context.policy_evidence is None
            else DestinationGuardReason.DESTINATION_POLICY_EVIDENCE_INVALID
        )
        return self._indeterminate(check, reason)

    def _invalid_input(self) -> None:
        raise DestinationGuardInputError(
            DestinationGuardReason.DESTINATION_CONTEXT_INCOMPLETE
        )

    def _is_utc_datetime(self, value: object) -> bool:
        return (
            isinstance(value, datetime)
            and value.tzinfo is not None
            and value.utcoffset() is not None
            and value.utcoffset() == timedelta(0)
        )

    def _positive_integer(self, value: object) -> bool:
        return isinstance(value, int) and not isinstance(value, bool) and value > 0
