"""Read-only evidence loaders for send-time guard revalidation."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
from typing import Generic, Protocol, TypeVar

from sqlalchemy.orm import Session

from app.services.destination_guard import (
    DESTINATION_POLICY_VERSION,
    SEND_POLICY_MAX_AGE,
    DestinationNumberKind,
    DestinationPolicyEvidence,
    DestinationPolicyState,
)
from app.services.provider_capability_guard import (
    PROVIDER_CAPABILITY_VERSION,
    PROVIDER_FEATURE_FLAG_VERSION,
    PROVIDER_KILL_SWITCH_VERSION,
    PROVIDER_RATE_STATE_VERSION,
    PROVIDER_READINESS_SOURCE_VERSION,
    SEND_CAPABILITY_MAX_AGE,
    SEND_RATE_MAX_AGE,
    SEND_SWITCH_MAX_AGE,
    ProviderCapabilityEvidence,
    ProviderFeatureState,
    ProviderKillSwitchState,
    ProviderRateState,
    ProviderReadinessState,
)


SEND_TIME_COMPLIANCE_MAX_AGE = timedelta(seconds=5)


class SendTimeEvidenceLoadDecision(str, Enum):
    PASSED = "passed"
    BLOCKED = "blocked"
    INDETERMINATE = "indeterminate"


class SendTimeComplianceState(str, Enum):
    ALLOWED = "allowed"
    BLOCKED = "blocked"
    UNKNOWN = "unknown"


class SendTimeEvidenceLoadReason(str, Enum):
    COMPLIANCE_EVIDENCE_LOADED = "send_time_compliance_evidence_loaded"
    OPT_OUT_BLOCKED = "send_time_opt_out_blocked"
    CONSENT_BLOCKED = "send_time_consent_blocked"
    CHANNEL_POLICY_BLOCKED = "send_time_channel_policy_blocked"
    COMPLIANCE_MISSING = "send_time_compliance_missing"
    COMPLIANCE_UNAVAILABLE = "send_time_compliance_unavailable"
    COMPLIANCE_STALE = "send_time_compliance_stale"
    COMPLIANCE_SCOPE_MISMATCH = "send_time_compliance_scope_mismatch"
    COMPLIANCE_SOURCE_CONFLICT = "send_time_compliance_source_conflict"
    COMPLIANCE_SOURCE_INVALID = "send_time_compliance_source_invalid"
    DESTINATION_EVIDENCE_LOADED = "destination_evidence_loaded"
    DESTINATION_POLICY_BLOCKED = "destination_policy_blocked"
    DESTINATION_POLICY_MISSING = "destination_policy_missing"
    DESTINATION_POLICY_UNAVAILABLE = "destination_policy_unavailable"
    DESTINATION_POLICY_STALE = "destination_policy_stale"
    DESTINATION_POLICY_VERSION_UNKNOWN = "destination_policy_version_unknown"
    DESTINATION_POLICY_SCOPE_MISMATCH = "destination_policy_scope_mismatch"
    DESTINATION_POLICY_SOURCE_CONFLICT = "destination_policy_source_conflict"
    DESTINATION_POLICY_SOURCE_INVALID = "destination_policy_source_invalid"
    PROVIDER_EVIDENCE_LOADED = "provider_evidence_loaded"
    PROVIDER_CAPABILITY_BLOCKED = "provider_capability_blocked"
    PROVIDER_CAPABILITY_MISSING = "provider_capability_missing"
    PROVIDER_CAPABILITY_UNAVAILABLE = "provider_capability_unavailable"
    PROVIDER_CAPABILITY_STALE = "provider_capability_stale"
    PROVIDER_CAPABILITY_VERSION_UNKNOWN = "provider_capability_version_unknown"
    PROVIDER_CAPABILITY_SCOPE_MISMATCH = "provider_capability_scope_mismatch"
    PROVIDER_CAPABILITY_SOURCE_CONFLICT = "provider_capability_source_conflict"
    PROVIDER_CAPABILITY_SOURCE_INVALID = "provider_capability_source_invalid"


@dataclass(frozen=True)
class SendTimeDispatchIdentity:
    workspace_id: int
    outbound_message_id: int
    dispatch_attempt_id: int
    attempt_id: str
    dispatch_token: str = field(repr=False)


@dataclass(frozen=True)
class SendTimeComplianceLoadContext:
    dispatch: SendTimeDispatchIdentity
    job_id: int
    notification_recipient_id: int
    contact_id: int
    environment: str
    channel: str
    purpose: str
    recipient_role: str
    destination: str = field(repr=False)


@dataclass(frozen=True)
class SendTimeDestinationPolicyLoadContext:
    dispatch: SendTimeDispatchIdentity
    job_id: int
    notification_recipient_id: int
    environment: str
    channel: str
    destination: str = field(repr=False)
    normalization_version: str


@dataclass(frozen=True)
class SendTimeProviderCapabilityLoadContext:
    dispatch: SendTimeDispatchIdentity
    job_id: int
    environment: str
    channel: str
    message_type: str
    provider: str
    provider_account_reference: str = field(repr=False)
    provider_route_key: str = field(repr=False)
    provider_template_id: str = field(repr=False)
    provider_template_name: str = field(repr=False)
    template_language: str
    rendering_version: str
    component_types: tuple[str, ...]


@dataclass(frozen=True)
class SendTimeEvidenceContext:
    workspace_id: int
    job_id: int
    outbound_message_id: int
    dispatch_attempt_id: int
    attempt_id: str
    dispatch_token: str = field(repr=False)
    notification_recipient_id: int
    contact_id: int
    environment: str
    channel: str
    purpose: str
    recipient_role: str
    destination: str = field(repr=False)
    destination_normalization_version: str
    message_type: str
    provider: str
    provider_account_reference: str = field(repr=False)
    provider_route_key: str = field(repr=False)
    provider_template_id: str = field(repr=False)
    provider_template_name: str = field(repr=False)
    template_language: str
    rendering_version: str
    component_types: tuple[str, ...]


@dataclass(frozen=True)
class SendTimeComplianceEvidence:
    workspace_id: int
    environment: str
    channel: str
    purpose: str
    recipient_role: str
    opt_out_state: SendTimeComplianceState
    opt_out_version: str
    consent_state: SendTimeComplianceState
    consent_version: str
    channel_policy_state: SendTimeComplianceState
    channel_policy_version: str
    evaluated_at: datetime
    valid_until: datetime


@dataclass(frozen=True)
class SendTimeDestinationEvidence:
    recipient_active: bool
    recipient_updated_at: datetime
    policy_evidence: DestinationPolicyEvidence = field(repr=False)


@dataclass(frozen=True)
class SendTimeComplianceEvidenceRecord:
    dispatch: SendTimeDispatchIdentity
    job_id: int
    notification_recipient_id: int
    contact_id: int
    environment: str
    channel: str
    purpose: str
    recipient_role: str
    destination: str = field(repr=False)
    available: bool
    recipient_active: bool
    contact_active: bool
    opt_out_state: SendTimeComplianceState
    opt_out_version: str
    consent_state: SendTimeComplianceState
    consent_version: str
    channel_policy_state: SendTimeComplianceState
    channel_policy_version: str
    evaluated_at: datetime
    valid_until: datetime


@dataclass(frozen=True)
class SendTimeDestinationPolicyEvidenceRecord:
    dispatch: SendTimeDispatchIdentity
    job_id: int
    notification_recipient_id: int
    environment: str
    channel: str
    destination: str = field(repr=False)
    normalization_version: str
    recipient_active: bool
    recipient_updated_at: datetime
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
class SendTimeProviderCapabilityEvidenceRecord:
    dispatch: SendTimeDispatchIdentity
    job_id: int
    environment: str
    channel: str
    message_type: str
    provider: str
    provider_account_reference: str = field(repr=False)
    provider_route_key: str = field(repr=False)
    provider_template_id: str = field(repr=False)
    provider_template_name: str = field(repr=False)
    capability_version: str
    source_version: str
    available: bool
    supported_message_types: tuple[str, ...]
    supported_languages: tuple[str, ...]
    supported_rendering_versions: tuple[str, ...]
    supported_component_types: tuple[str, ...]
    environment_state: ProviderReadinessState
    capability_state: ProviderReadinessState
    account_state: ProviderReadinessState
    route_state: ProviderReadinessState
    template_state: ProviderReadinessState
    kill_switch_state: ProviderKillSwitchState
    feature_state: ProviderFeatureState
    rate_state: ProviderRateState
    kill_switch_version: str
    feature_flag_version: str
    rate_state_version: str
    capability_evaluated_at: datetime
    capability_valid_until: datetime
    kill_switch_evaluated_at: datetime
    kill_switch_valid_until: datetime
    feature_evaluated_at: datetime
    feature_valid_until: datetime
    rate_evaluated_at: datetime
    rate_valid_until: datetime


class SendTimeComplianceEvidenceSource(Protocol):
    def load(
        self,
        *,
        db: Session,
        context: SendTimeComplianceLoadContext,
        evaluated_at: datetime,
    ) -> SendTimeComplianceEvidenceRecord | None: ...


class SendTimeDestinationPolicyEvidenceSource(Protocol):
    def load(
        self,
        *,
        db: Session,
        context: SendTimeDestinationPolicyLoadContext,
        evaluated_at: datetime,
    ) -> SendTimeDestinationPolicyEvidenceRecord | None: ...


class SendTimeProviderCapabilityEvidenceSource(Protocol):
    def load(
        self,
        *,
        db: Session,
        context: SendTimeProviderCapabilityLoadContext,
        evaluated_at: datetime,
    ) -> SendTimeProviderCapabilityEvidenceRecord | None: ...


EvidenceT = TypeVar("EvidenceT")


@dataclass(frozen=True)
class SendTimeEvidenceLoadResult(Generic[EvidenceT]):
    decision: SendTimeEvidenceLoadDecision
    primary_reason: SendTimeEvidenceLoadReason
    reason_codes: tuple[SendTimeEvidenceLoadReason, ...]
    evaluated_at: datetime
    valid_until: datetime | None
    retryable: bool
    evidence: EvidenceT | None = field(default=None, repr=False)


@dataclass(frozen=True)
class SendTimeEvidenceBundle:
    evaluated_at: datetime
    valid_until: datetime
    compliance_evidence: SendTimeComplianceEvidence = field(repr=False)
    destination_evidence: SendTimeDestinationEvidence = field(repr=False)
    provider_capability_evidence: ProviderCapabilityEvidence = field(repr=False)


@dataclass(frozen=True)
class SendTimeEvidenceBundleResult:
    decision: SendTimeEvidenceLoadDecision
    primary_reason: SendTimeEvidenceLoadReason
    reason_codes: tuple[SendTimeEvidenceLoadReason, ...]
    evaluated_at: datetime
    valid_until: datetime | None
    retryable: bool
    bundle: SendTimeEvidenceBundle | None = field(default=None, repr=False)


class SendTimeComplianceEvidenceLoader:
    def __init__(self, db: Session, *, source: SendTimeComplianceEvidenceSource) -> None:
        _validate_loader(db, source, "compliance")
        self.db = db
        self._source = source

    def load(
        self,
        context: SendTimeComplianceLoadContext,
        evaluated_at: datetime,
    ) -> SendTimeEvidenceLoadResult[SendTimeComplianceEvidence]:
        if not _valid_compliance_context(context) or not _is_utc(evaluated_at):
            return _result(
                SendTimeEvidenceLoadDecision.INDETERMINATE,
                SendTimeEvidenceLoadReason.COMPLIANCE_SOURCE_INVALID,
                evaluated_at,
                retryable=False,
            )
        record, failure = _read_source(self.db, self._source, context, evaluated_at)
        if failure is not None:
            reason = (
                SendTimeEvidenceLoadReason.COMPLIANCE_SOURCE_INVALID
                if failure == "invalid"
                else SendTimeEvidenceLoadReason.COMPLIANCE_UNAVAILABLE
            )
            return _result(
                SendTimeEvidenceLoadDecision.INDETERMINATE,
                reason,
                evaluated_at,
                retryable=failure == "unavailable",
            )
        if record is None:
            return _result(
                SendTimeEvidenceLoadDecision.INDETERMINATE,
                SendTimeEvidenceLoadReason.COMPLIANCE_MISSING,
                evaluated_at,
                retryable=True,
            )
        if not isinstance(record, SendTimeComplianceEvidenceRecord):
            return _result(
                SendTimeEvidenceLoadDecision.INDETERMINATE,
                SendTimeEvidenceLoadReason.COMPLIANCE_SOURCE_INVALID,
                evaluated_at,
                retryable=False,
            )
        if not _same_dispatch(record.dispatch, context.dispatch) or (
            record.environment != context.environment or record.channel != context.channel
        ):
            return _result(
                SendTimeEvidenceLoadDecision.INDETERMINATE,
                SendTimeEvidenceLoadReason.COMPLIANCE_SCOPE_MISMATCH,
                evaluated_at,
                retryable=False,
            )
        if (
            record.job_id != context.job_id
            or record.notification_recipient_id != context.notification_recipient_id
            or record.contact_id != context.contact_id
            or record.purpose != context.purpose
            or record.recipient_role != context.recipient_role
            or record.destination != context.destination
        ):
            return _result(
                SendTimeEvidenceLoadDecision.INDETERMINATE,
                SendTimeEvidenceLoadReason.COMPLIANCE_SOURCE_CONFLICT,
                evaluated_at,
                retryable=False,
            )
        evidence = _build_compliance_evidence(record)
        if not _valid_compliance_record(record):
            return _result(
                SendTimeEvidenceLoadDecision.INDETERMINATE,
                SendTimeEvidenceLoadReason.COMPLIANCE_SOURCE_INVALID,
                evaluated_at,
                retryable=False,
                evidence=evidence,
            )
        if not record.available:
            return _result(
                SendTimeEvidenceLoadDecision.INDETERMINATE,
                SendTimeEvidenceLoadReason.COMPLIANCE_UNAVAILABLE,
                evaluated_at,
                retryable=True,
                evidence=evidence,
            )
        if not _fresh(
            record.evaluated_at,
            record.valid_until,
            evaluated_at,
            SEND_TIME_COMPLIANCE_MAX_AGE,
        ):
            return _result(
                SendTimeEvidenceLoadDecision.INDETERMINATE,
                SendTimeEvidenceLoadReason.COMPLIANCE_STALE,
                evaluated_at,
                retryable=True,
                evidence=evidence,
            )
        blocked_reason = _compliance_blocked_reason(record)
        if blocked_reason is not None:
            return _result(
                SendTimeEvidenceLoadDecision.BLOCKED,
                blocked_reason,
                evaluated_at,
                retryable=False,
                evidence=evidence,
            )
        if (
            not record.recipient_active
            or not record.contact_active
            or SendTimeComplianceState.UNKNOWN
            in (record.opt_out_state, record.consent_state, record.channel_policy_state)
        ):
            return _result(
                SendTimeEvidenceLoadDecision.INDETERMINATE,
                SendTimeEvidenceLoadReason.COMPLIANCE_UNAVAILABLE,
                evaluated_at,
                retryable=record.recipient_active and record.contact_active,
                evidence=evidence,
            )
        return _result(
            SendTimeEvidenceLoadDecision.PASSED,
            SendTimeEvidenceLoadReason.COMPLIANCE_EVIDENCE_LOADED,
            evaluated_at,
            retryable=False,
            evidence=evidence,
        )


class SendTimeDestinationPolicyEvidenceLoader:
    def __init__(self, db: Session, *, source: SendTimeDestinationPolicyEvidenceSource) -> None:
        _validate_loader(db, source, "destination policy")
        self.db = db
        self._source = source

    def load(
        self,
        context: SendTimeDestinationPolicyLoadContext,
        evaluated_at: datetime,
    ) -> SendTimeEvidenceLoadResult[SendTimeDestinationEvidence]:
        if not _valid_destination_context(context) or not _is_utc(evaluated_at):
            return _result(
                SendTimeEvidenceLoadDecision.INDETERMINATE,
                SendTimeEvidenceLoadReason.DESTINATION_POLICY_SOURCE_INVALID,
                evaluated_at,
                retryable=False,
            )
        record, failure = _read_source(self.db, self._source, context, evaluated_at)
        if failure is not None:
            reason = (
                SendTimeEvidenceLoadReason.DESTINATION_POLICY_SOURCE_INVALID
                if failure == "invalid"
                else SendTimeEvidenceLoadReason.DESTINATION_POLICY_UNAVAILABLE
            )
            return _result(
                SendTimeEvidenceLoadDecision.INDETERMINATE,
                reason,
                evaluated_at,
                retryable=failure == "unavailable",
            )
        if record is None:
            return _result(
                SendTimeEvidenceLoadDecision.INDETERMINATE,
                SendTimeEvidenceLoadReason.DESTINATION_POLICY_MISSING,
                evaluated_at,
                retryable=True,
            )
        if not isinstance(record, SendTimeDestinationPolicyEvidenceRecord):
            return _result(
                SendTimeEvidenceLoadDecision.INDETERMINATE,
                SendTimeEvidenceLoadReason.DESTINATION_POLICY_SOURCE_INVALID,
                evaluated_at,
                retryable=False,
            )
        if not _same_dispatch(record.dispatch, context.dispatch) or (
            record.environment != context.environment or record.channel != context.channel
        ):
            return _result(
                SendTimeEvidenceLoadDecision.INDETERMINATE,
                SendTimeEvidenceLoadReason.DESTINATION_POLICY_SCOPE_MISMATCH,
                evaluated_at,
                retryable=False,
            )
        if (
            record.job_id != context.job_id
            or record.notification_recipient_id != context.notification_recipient_id
            or record.destination != context.destination
            or record.normalization_version != context.normalization_version
        ):
            return _result(
                SendTimeEvidenceLoadDecision.INDETERMINATE,
                SendTimeEvidenceLoadReason.DESTINATION_POLICY_SOURCE_CONFLICT,
                evaluated_at,
                retryable=False,
            )
        evidence = _build_destination_evidence(record)
        if not _valid_destination_record(record):
            return _result(
                SendTimeEvidenceLoadDecision.INDETERMINATE,
                SendTimeEvidenceLoadReason.DESTINATION_POLICY_SOURCE_INVALID,
                evaluated_at,
                retryable=False,
                evidence=evidence,
            )
        if record.policy_version != DESTINATION_POLICY_VERSION:
            return _result(
                SendTimeEvidenceLoadDecision.INDETERMINATE,
                SendTimeEvidenceLoadReason.DESTINATION_POLICY_VERSION_UNKNOWN,
                evaluated_at,
                retryable=False,
                evidence=evidence,
            )
        if not record.available:
            return _result(
                SendTimeEvidenceLoadDecision.INDETERMINATE,
                SendTimeEvidenceLoadReason.DESTINATION_POLICY_UNAVAILABLE,
                evaluated_at,
                retryable=True,
                evidence=evidence,
            )
        if not _fresh(record.evaluated_at, record.valid_until, evaluated_at, SEND_POLICY_MAX_AGE):
            return _result(
                SendTimeEvidenceLoadDecision.INDETERMINATE,
                SendTimeEvidenceLoadReason.DESTINATION_POLICY_STALE,
                evaluated_at,
                retryable=True,
                evidence=evidence,
            )
        states = (
            record.environment_state,
            record.region_state,
            record.test_number_state,
            record.real_destination_state,
        )
        if not record.recipient_active or DestinationPolicyState.BLOCKED in states:
            return _result(
                SendTimeEvidenceLoadDecision.BLOCKED,
                SendTimeEvidenceLoadReason.DESTINATION_POLICY_BLOCKED,
                evaluated_at,
                retryable=False,
                evidence=evidence,
            )
        if record.number_kind is DestinationNumberKind.UNKNOWN or DestinationPolicyState.UNKNOWN in states:
            return _result(
                SendTimeEvidenceLoadDecision.INDETERMINATE,
                SendTimeEvidenceLoadReason.DESTINATION_POLICY_UNAVAILABLE,
                evaluated_at,
                retryable=True,
                evidence=evidence,
            )
        return _result(
            SendTimeEvidenceLoadDecision.PASSED,
            SendTimeEvidenceLoadReason.DESTINATION_EVIDENCE_LOADED,
            evaluated_at,
            retryable=False,
            evidence=evidence,
        )


class SendTimeProviderCapabilityEvidenceLoader:
    def __init__(
        self,
        db: Session,
        *,
        source: SendTimeProviderCapabilityEvidenceSource,
    ) -> None:
        _validate_loader(db, source, "provider capability")
        self.db = db
        self._source = source

    def load(
        self,
        context: SendTimeProviderCapabilityLoadContext,
        evaluated_at: datetime,
    ) -> SendTimeEvidenceLoadResult[ProviderCapabilityEvidence]:
        if not _valid_provider_context(context) or not _is_utc(evaluated_at):
            return _result(
                SendTimeEvidenceLoadDecision.INDETERMINATE,
                SendTimeEvidenceLoadReason.PROVIDER_CAPABILITY_SOURCE_INVALID,
                evaluated_at,
                retryable=False,
            )
        record, failure = _read_source(self.db, self._source, context, evaluated_at)
        if failure is not None:
            reason = (
                SendTimeEvidenceLoadReason.PROVIDER_CAPABILITY_SOURCE_INVALID
                if failure == "invalid"
                else SendTimeEvidenceLoadReason.PROVIDER_CAPABILITY_UNAVAILABLE
            )
            return _result(
                SendTimeEvidenceLoadDecision.INDETERMINATE,
                reason,
                evaluated_at,
                retryable=failure == "unavailable",
            )
        if record is None:
            return _result(
                SendTimeEvidenceLoadDecision.INDETERMINATE,
                SendTimeEvidenceLoadReason.PROVIDER_CAPABILITY_MISSING,
                evaluated_at,
                retryable=True,
            )
        if not isinstance(record, SendTimeProviderCapabilityEvidenceRecord):
            return _result(
                SendTimeEvidenceLoadDecision.INDETERMINATE,
                SendTimeEvidenceLoadReason.PROVIDER_CAPABILITY_SOURCE_INVALID,
                evaluated_at,
                retryable=False,
            )
        if not _same_dispatch(record.dispatch, context.dispatch) or (
            record.environment != context.environment
            or record.channel != context.channel
            or record.message_type != context.message_type
            or record.provider != context.provider
        ):
            return _result(
                SendTimeEvidenceLoadDecision.INDETERMINATE,
                SendTimeEvidenceLoadReason.PROVIDER_CAPABILITY_SCOPE_MISMATCH,
                evaluated_at,
                retryable=False,
            )
        if (
            record.job_id != context.job_id
            or record.provider_account_reference != context.provider_account_reference
            or record.provider_route_key != context.provider_route_key
            or record.provider_template_id != context.provider_template_id
            or record.provider_template_name != context.provider_template_name
        ):
            return _result(
                SendTimeEvidenceLoadDecision.INDETERMINATE,
                SendTimeEvidenceLoadReason.PROVIDER_CAPABILITY_SOURCE_CONFLICT,
                evaluated_at,
                retryable=False,
            )
        evidence = _build_provider_evidence(record)
        if not _valid_provider_record(record):
            return _result(
                SendTimeEvidenceLoadDecision.INDETERMINATE,
                SendTimeEvidenceLoadReason.PROVIDER_CAPABILITY_SOURCE_INVALID,
                evaluated_at,
                retryable=False,
                evidence=evidence,
            )
        if not _provider_versions_supported(record):
            return _result(
                SendTimeEvidenceLoadDecision.INDETERMINATE,
                SendTimeEvidenceLoadReason.PROVIDER_CAPABILITY_VERSION_UNKNOWN,
                evaluated_at,
                retryable=False,
                evidence=evidence,
            )
        if not record.available:
            return _result(
                SendTimeEvidenceLoadDecision.INDETERMINATE,
                SendTimeEvidenceLoadReason.PROVIDER_CAPABILITY_UNAVAILABLE,
                evaluated_at,
                retryable=True,
                evidence=evidence,
            )
        if not _provider_fresh(record, evaluated_at):
            return _result(
                SendTimeEvidenceLoadDecision.INDETERMINATE,
                SendTimeEvidenceLoadReason.PROVIDER_CAPABILITY_STALE,
                evaluated_at,
                retryable=True,
                evidence=evidence,
            )
        if _provider_blocked(record):
            return _result(
                SendTimeEvidenceLoadDecision.BLOCKED,
                SendTimeEvidenceLoadReason.PROVIDER_CAPABILITY_BLOCKED,
                evaluated_at,
                retryable=_provider_rate_only_block(record),
                evidence=evidence,
            )
        if _provider_unknown(record):
            return _result(
                SendTimeEvidenceLoadDecision.INDETERMINATE,
                SendTimeEvidenceLoadReason.PROVIDER_CAPABILITY_UNAVAILABLE,
                evaluated_at,
                retryable=True,
                evidence=evidence,
            )
        return _result(
            SendTimeEvidenceLoadDecision.PASSED,
            SendTimeEvidenceLoadReason.PROVIDER_EVIDENCE_LOADED,
            evaluated_at,
            retryable=False,
            evidence=evidence,
        )


class SendTimeGuardEvidenceLoader:
    def __init__(
        self,
        *,
        compliance_loader: SendTimeComplianceEvidenceLoader,
        destination_loader: SendTimeDestinationPolicyEvidenceLoader,
        provider_loader: SendTimeProviderCapabilityEvidenceLoader,
    ) -> None:
        for loader, label in (
            (compliance_loader, "compliance"),
            (destination_loader, "destination policy"),
            (provider_loader, "provider capability"),
        ):
            if not callable(getattr(loader, "load", None)):
                raise ValueError(f"A {label} evidence loader is required.")
        self._compliance_loader = compliance_loader
        self._destination_loader = destination_loader
        self._provider_loader = provider_loader

    def load(
        self,
        context: SendTimeEvidenceContext,
        evaluated_at: datetime,
    ) -> SendTimeEvidenceBundleResult:
        if not _valid_bundle_context(context) or not _is_utc(evaluated_at):
            return SendTimeEvidenceBundleResult(
                decision=SendTimeEvidenceLoadDecision.INDETERMINATE,
                primary_reason=SendTimeEvidenceLoadReason.COMPLIANCE_SOURCE_INVALID,
                reason_codes=(SendTimeEvidenceLoadReason.COMPLIANCE_SOURCE_INVALID,),
                evaluated_at=evaluated_at,
                valid_until=None,
                retryable=False,
            )
        dispatch = SendTimeDispatchIdentity(
            workspace_id=context.workspace_id,
            outbound_message_id=context.outbound_message_id,
            dispatch_attempt_id=context.dispatch_attempt_id,
            attempt_id=context.attempt_id,
            dispatch_token=context.dispatch_token,
        )
        compliance = self._compliance_loader.load(
            SendTimeComplianceLoadContext(
                dispatch=dispatch,
                job_id=context.job_id,
                notification_recipient_id=context.notification_recipient_id,
                contact_id=context.contact_id,
                environment=context.environment,
                channel=context.channel,
                purpose=context.purpose,
                recipient_role=context.recipient_role,
                destination=context.destination,
            ),
            evaluated_at,
        )
        destination = self._destination_loader.load(
            SendTimeDestinationPolicyLoadContext(
                dispatch=dispatch,
                job_id=context.job_id,
                notification_recipient_id=context.notification_recipient_id,
                environment=context.environment,
                channel=context.channel,
                destination=context.destination,
                normalization_version=context.destination_normalization_version,
            ),
            evaluated_at,
        )
        provider = self._provider_loader.load(
            SendTimeProviderCapabilityLoadContext(
                dispatch=dispatch,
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
            ),
            evaluated_at,
        )
        results = (compliance, destination, provider)
        decision = _combined_decision(results)
        reasons = tuple(result.primary_reason for result in results)
        valid_values = tuple(
            result.valid_until for result in results if result.valid_until is not None
        )
        valid_until = min(valid_values) if len(valid_values) == len(results) else None
        bundle = None
        if (
            compliance.evidence is not None
            and destination.evidence is not None
            and provider.evidence is not None
            and valid_until is not None
        ):
            bundle = SendTimeEvidenceBundle(
                evaluated_at=evaluated_at,
                valid_until=valid_until,
                compliance_evidence=compliance.evidence,
                destination_evidence=destination.evidence,
                provider_capability_evidence=provider.evidence,
            )
        return SendTimeEvidenceBundleResult(
            decision=decision,
            primary_reason=_primary_reason(results, decision),
            reason_codes=reasons,
            evaluated_at=evaluated_at,
            valid_until=valid_until,
            retryable=decision is not SendTimeEvidenceLoadDecision.PASSED
            and any(result.retryable for result in results),
            bundle=bundle,
        )


def _validate_loader(db: Session, source: object, label: str) -> None:
    if not isinstance(db, Session):
        raise ValueError("A SQLAlchemy Session is required.")
    if not callable(getattr(source, "load", None)):
        raise ValueError(f"A {label} evidence source is required.")


def _read_source(
    db: Session,
    source: object,
    context: object,
    evaluated_at: datetime,
) -> tuple[object | None, str | None]:
    before = _unit_of_work_state(db)
    try:
        with db.no_autoflush:
            record = source.load(db=db, context=context, evaluated_at=evaluated_at)
    except Exception:
        return None, "invalid" if _unit_of_work_state(db) != before else "unavailable"
    if _unit_of_work_state(db) != before:
        return None, "invalid"
    return record, None


def _build_compliance_evidence(
    record: SendTimeComplianceEvidenceRecord,
) -> SendTimeComplianceEvidence:
    return SendTimeComplianceEvidence(
        workspace_id=record.dispatch.workspace_id,
        environment=record.environment,
        channel=record.channel,
        purpose=record.purpose,
        recipient_role=record.recipient_role,
        opt_out_state=record.opt_out_state,
        opt_out_version=record.opt_out_version,
        consent_state=record.consent_state,
        consent_version=record.consent_version,
        channel_policy_state=record.channel_policy_state,
        channel_policy_version=record.channel_policy_version,
        evaluated_at=record.evaluated_at,
        valid_until=record.valid_until,
    )


def _build_destination_evidence(
    record: SendTimeDestinationPolicyEvidenceRecord,
) -> SendTimeDestinationEvidence:
    return SendTimeDestinationEvidence(
        recipient_active=record.recipient_active,
        recipient_updated_at=record.recipient_updated_at,
        policy_evidence=DestinationPolicyEvidence(
            workspace_id=record.dispatch.workspace_id,
            environment=record.environment,
            channel=record.channel,
            destination=record.destination,
            normalization_version=record.normalization_version,
            policy_version=record.policy_version,
            available=record.available,
            environment_state=record.environment_state,
            region_state=record.region_state,
            number_kind=record.number_kind,
            test_number_state=record.test_number_state,
            real_destination_state=record.real_destination_state,
            evaluated_at=record.evaluated_at,
            valid_until=record.valid_until,
        ),
    )


def _build_provider_evidence(
    record: SendTimeProviderCapabilityEvidenceRecord,
) -> ProviderCapabilityEvidence:
    return ProviderCapabilityEvidence(
        workspace_id=record.dispatch.workspace_id,
        environment=record.environment,
        channel=record.channel,
        message_type=record.message_type,
        provider=record.provider,
        provider_account_reference=record.provider_account_reference,
        provider_route_key=record.provider_route_key,
        provider_template_id=record.provider_template_id,
        provider_template_name=record.provider_template_name,
        capability_version=record.capability_version,
        source_version=record.source_version,
        available=record.available,
        supported_message_types=record.supported_message_types,
        supported_languages=record.supported_languages,
        supported_rendering_versions=record.supported_rendering_versions,
        supported_component_types=record.supported_component_types,
        environment_state=record.environment_state,
        capability_state=record.capability_state,
        account_state=record.account_state,
        route_state=record.route_state,
        template_state=record.template_state,
        kill_switch_state=record.kill_switch_state,
        feature_state=record.feature_state,
        rate_state=record.rate_state,
        kill_switch_version=record.kill_switch_version,
        feature_flag_version=record.feature_flag_version,
        rate_state_version=record.rate_state_version,
        capability_evaluated_at=record.capability_evaluated_at,
        capability_valid_until=record.capability_valid_until,
        kill_switch_evaluated_at=record.kill_switch_evaluated_at,
        kill_switch_valid_until=record.kill_switch_valid_until,
        feature_evaluated_at=record.feature_evaluated_at,
        feature_valid_until=record.feature_valid_until,
        rate_evaluated_at=record.rate_evaluated_at,
        rate_valid_until=record.rate_valid_until,
    )


def _valid_dispatch(value: object) -> bool:
    return (
        isinstance(value, SendTimeDispatchIdentity)
        and _positive_integer(value.workspace_id)
        and _positive_integer(value.outbound_message_id)
        and _positive_integer(value.dispatch_attempt_id)
        and _uuid_text(value.attempt_id)
        and _uuid_text(value.dispatch_token)
    )


def _same_dispatch(left: SendTimeDispatchIdentity, right: SendTimeDispatchIdentity) -> bool:
    return left == right


def _valid_compliance_context(context: object) -> bool:
    return (
        isinstance(context, SendTimeComplianceLoadContext)
        and _valid_dispatch(context.dispatch)
        and all(
            _positive_integer(value)
            for value in (
                context.job_id,
                context.notification_recipient_id,
                context.contact_id,
            )
        )
        and all(
            _exact_string(value)
            for value in (
                context.environment,
                context.channel,
                context.purpose,
                context.recipient_role,
                context.destination,
            )
        )
    )


def _valid_destination_context(context: object) -> bool:
    return (
        isinstance(context, SendTimeDestinationPolicyLoadContext)
        and _valid_dispatch(context.dispatch)
        and _positive_integer(context.job_id)
        and _positive_integer(context.notification_recipient_id)
        and all(
            _exact_string(value)
            for value in (
                context.environment,
                context.channel,
                context.destination,
                context.normalization_version,
            )
        )
    )


def _valid_provider_context(context: object) -> bool:
    return (
        isinstance(context, SendTimeProviderCapabilityLoadContext)
        and _valid_dispatch(context.dispatch)
        and _positive_integer(context.job_id)
        and all(
            _exact_string(value)
            for value in (
                context.environment,
                context.channel,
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
        and _string_tuple(context.component_types)
    )


def _valid_bundle_context(context: object) -> bool:
    if not isinstance(context, SendTimeEvidenceContext):
        return False
    dispatch = SendTimeDispatchIdentity(
        workspace_id=context.workspace_id,
        outbound_message_id=context.outbound_message_id,
        dispatch_attempt_id=context.dispatch_attempt_id,
        attempt_id=context.attempt_id,
        dispatch_token=context.dispatch_token,
    )
    return (
        _valid_compliance_context(
            SendTimeComplianceLoadContext(
                dispatch=dispatch,
                job_id=context.job_id,
                notification_recipient_id=context.notification_recipient_id,
                contact_id=context.contact_id,
                environment=context.environment,
                channel=context.channel,
                purpose=context.purpose,
                recipient_role=context.recipient_role,
                destination=context.destination,
            )
        )
        and _valid_destination_context(
            SendTimeDestinationPolicyLoadContext(
                dispatch=dispatch,
                job_id=context.job_id,
                notification_recipient_id=context.notification_recipient_id,
                environment=context.environment,
                channel=context.channel,
                destination=context.destination,
                normalization_version=context.destination_normalization_version,
            )
        )
        and _valid_provider_context(
            SendTimeProviderCapabilityLoadContext(
                dispatch=dispatch,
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
            )
        )
    )


def _valid_compliance_record(record: SendTimeComplianceEvidenceRecord) -> bool:
    return (
        isinstance(record.available, bool)
        and isinstance(record.recipient_active, bool)
        and isinstance(record.contact_active, bool)
        and all(
            isinstance(value, SendTimeComplianceState)
            for value in (
                record.opt_out_state,
                record.consent_state,
                record.channel_policy_state,
            )
        )
        and all(
            _exact_string(value)
            for value in (
                record.opt_out_version,
                record.consent_version,
                record.channel_policy_version,
            )
        )
        and _is_utc(record.evaluated_at)
        and _is_utc(record.valid_until)
    )


def _valid_destination_record(record: SendTimeDestinationPolicyEvidenceRecord) -> bool:
    return (
        isinstance(record.available, bool)
        and isinstance(record.recipient_active, bool)
        and _is_utc(record.recipient_updated_at)
        and _exact_string(record.policy_version)
        and isinstance(record.environment_state, DestinationPolicyState)
        and isinstance(record.region_state, DestinationPolicyState)
        and isinstance(record.number_kind, DestinationNumberKind)
        and isinstance(record.test_number_state, DestinationPolicyState)
        and isinstance(record.real_destination_state, DestinationPolicyState)
        and _is_utc(record.evaluated_at)
        and _is_utc(record.valid_until)
    )


def _valid_provider_record(record: SendTimeProviderCapabilityEvidenceRecord) -> bool:
    return (
        isinstance(record.available, bool)
        and all(
            _exact_string(value)
            for value in (
                record.capability_version,
                record.source_version,
                record.kill_switch_version,
                record.feature_flag_version,
                record.rate_state_version,
            )
        )
        and all(
            _string_tuple(value)
            for value in (
                record.supported_message_types,
                record.supported_languages,
                record.supported_rendering_versions,
                record.supported_component_types,
            )
        )
        and all(
            isinstance(value, ProviderReadinessState)
            for value in (
                record.environment_state,
                record.capability_state,
                record.account_state,
                record.route_state,
                record.template_state,
            )
        )
        and isinstance(record.kill_switch_state, ProviderKillSwitchState)
        and isinstance(record.feature_state, ProviderFeatureState)
        and isinstance(record.rate_state, ProviderRateState)
        and all(
            _is_utc(value)
            for value in (
                record.capability_evaluated_at,
                record.capability_valid_until,
                record.kill_switch_evaluated_at,
                record.kill_switch_valid_until,
                record.feature_evaluated_at,
                record.feature_valid_until,
                record.rate_evaluated_at,
                record.rate_valid_until,
            )
        )
    )


def _compliance_blocked_reason(
    record: SendTimeComplianceEvidenceRecord,
) -> SendTimeEvidenceLoadReason | None:
    if record.opt_out_state is SendTimeComplianceState.BLOCKED:
        return SendTimeEvidenceLoadReason.OPT_OUT_BLOCKED
    if record.consent_state is SendTimeComplianceState.BLOCKED:
        return SendTimeEvidenceLoadReason.CONSENT_BLOCKED
    if record.channel_policy_state is SendTimeComplianceState.BLOCKED:
        return SendTimeEvidenceLoadReason.CHANNEL_POLICY_BLOCKED
    return None


def _provider_versions_supported(record: SendTimeProviderCapabilityEvidenceRecord) -> bool:
    return (
        record.capability_version == PROVIDER_CAPABILITY_VERSION
        and record.source_version == PROVIDER_READINESS_SOURCE_VERSION
        and record.kill_switch_version == PROVIDER_KILL_SWITCH_VERSION
        and record.feature_flag_version == PROVIDER_FEATURE_FLAG_VERSION
        and record.rate_state_version == PROVIDER_RATE_STATE_VERSION
    )


def _provider_fresh(
    record: SendTimeProviderCapabilityEvidenceRecord,
    evaluated_at: datetime,
) -> bool:
    return (
        _fresh(
            record.capability_evaluated_at,
            record.capability_valid_until,
            evaluated_at,
            SEND_CAPABILITY_MAX_AGE,
        )
        and _fresh(
            record.kill_switch_evaluated_at,
            record.kill_switch_valid_until,
            evaluated_at,
            SEND_SWITCH_MAX_AGE,
        )
        and _fresh(
            record.feature_evaluated_at,
            record.feature_valid_until,
            evaluated_at,
            SEND_SWITCH_MAX_AGE,
        )
        and _fresh(
            record.rate_evaluated_at,
            record.rate_valid_until,
            evaluated_at,
            SEND_RATE_MAX_AGE,
        )
    )


def _provider_blocked(record: SendTimeProviderCapabilityEvidenceRecord) -> bool:
    readiness = (
        record.environment_state,
        record.capability_state,
        record.account_state,
        record.route_state,
        record.template_state,
    )
    return (
        ProviderReadinessState.BLOCKED in readiness
        or record.kill_switch_state is ProviderKillSwitchState.ACTIVE
        or record.feature_state is ProviderFeatureState.DISABLED
        or record.rate_state is ProviderRateState.LIMITED
    )


def _provider_unknown(record: SendTimeProviderCapabilityEvidenceRecord) -> bool:
    readiness = (
        record.environment_state,
        record.capability_state,
        record.account_state,
        record.route_state,
        record.template_state,
    )
    return (
        ProviderReadinessState.UNKNOWN in readiness
        or record.kill_switch_state is ProviderKillSwitchState.UNKNOWN
        or record.feature_state is ProviderFeatureState.UNKNOWN
        or record.rate_state is ProviderRateState.UNKNOWN
    )


def _provider_rate_only_block(record: SendTimeProviderCapabilityEvidenceRecord) -> bool:
    return (
        record.rate_state is ProviderRateState.LIMITED
        and all(
            state is ProviderReadinessState.READY
            for state in (
                record.environment_state,
                record.capability_state,
                record.account_state,
                record.route_state,
                record.template_state,
            )
        )
        and record.kill_switch_state is ProviderKillSwitchState.INACTIVE
        and record.feature_state is ProviderFeatureState.ENABLED
    )


def _combined_decision(
    results: tuple[SendTimeEvidenceLoadResult[object], ...],
) -> SendTimeEvidenceLoadDecision:
    decisions = tuple(result.decision for result in results)
    if SendTimeEvidenceLoadDecision.BLOCKED in decisions:
        return SendTimeEvidenceLoadDecision.BLOCKED
    if SendTimeEvidenceLoadDecision.INDETERMINATE in decisions:
        return SendTimeEvidenceLoadDecision.INDETERMINATE
    return SendTimeEvidenceLoadDecision.PASSED


def _primary_reason(
    results: tuple[SendTimeEvidenceLoadResult[object], ...],
    decision: SendTimeEvidenceLoadDecision,
) -> SendTimeEvidenceLoadReason:
    for result in results:
        if result.decision is decision:
            return result.primary_reason
    return results[0].primary_reason


def _result(
    decision: SendTimeEvidenceLoadDecision,
    reason: SendTimeEvidenceLoadReason,
    evaluated_at: datetime,
    *,
    retryable: bool,
    evidence: EvidenceT | None = None,
) -> SendTimeEvidenceLoadResult[EvidenceT]:
    valid_until = _evidence_valid_until(evidence)
    return SendTimeEvidenceLoadResult(
        decision=decision,
        primary_reason=reason,
        reason_codes=(reason,),
        evaluated_at=evaluated_at,
        valid_until=valid_until,
        retryable=retryable,
        evidence=evidence,
    )


def _evidence_valid_until(evidence: object | None) -> datetime | None:
    if isinstance(evidence, SendTimeComplianceEvidence):
        return evidence.valid_until
    if isinstance(evidence, SendTimeDestinationEvidence):
        return evidence.policy_evidence.valid_until
    if isinstance(evidence, ProviderCapabilityEvidence):
        return min(
            evidence.capability_valid_until,
            evidence.kill_switch_valid_until,
            evidence.feature_valid_until,
            evidence.rate_valid_until,
        )
    return None


def _unit_of_work_state(db: Session) -> tuple[frozenset[int], frozenset[int], frozenset[int]]:
    return (
        frozenset(id(value) for value in db.new),
        frozenset(id(value) for value in db.dirty),
        frozenset(id(value) for value in db.deleted),
    )


def _positive_integer(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and value > 0


def _exact_string(value: object) -> bool:
    return isinstance(value, str) and bool(value) and value == value.strip()


def _uuid_text(value: object) -> bool:
    return _exact_string(value) and len(value) == 36


def _string_tuple(value: object) -> bool:
    return (
        isinstance(value, tuple)
        and bool(value)
        and len(value) == len(set(value))
        and all(_exact_string(item) for item in value)
    )


def _is_utc(value: object) -> bool:
    return (
        isinstance(value, datetime)
        and value.tzinfo is not None
        and value.utcoffset() is not None
        and value.utcoffset() == timedelta(0)
    )


def _fresh(
    source_evaluated_at: datetime,
    valid_until: datetime,
    evaluated_at: datetime,
    max_age: timedelta,
) -> bool:
    return (
        _is_utc(source_evaluated_at)
        and _is_utc(valid_until)
        and source_evaluated_at <= evaluated_at <= valid_until
        and evaluated_at - source_evaluated_at <= max_age
    )
