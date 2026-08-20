"""Read-only preparation evidence loaders for delivery guards."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
from typing import Generic, Protocol, TypeVar

from sqlalchemy.orm import Session

from app.services.delivery_preparation_service import (
    DeliveryPreparationContext,
    DeliveryPreparationGuardEvidence,
)
from app.services.destination_guard import (
    DESTINATION_POLICY_VERSION,
    PREPARATION_POLICY_MAX_AGE,
    DestinationNumberKind,
    DestinationPolicyEvidence,
    DestinationPolicyState,
)
from app.services.provider_capability_guard import (
    PREPARATION_CAPABILITY_MAX_AGE,
    PREPARATION_RATE_MAX_AGE,
    PREPARATION_SWITCH_MAX_AGE,
    PROVIDER_CAPABILITY_VERSION,
    PROVIDER_FEATURE_FLAG_VERSION,
    PROVIDER_KILL_SWITCH_VERSION,
    PROVIDER_RATE_STATE_VERSION,
    PROVIDER_READINESS_SOURCE_VERSION,
    ProviderCapabilityEvidence,
    ProviderFeatureState,
    ProviderKillSwitchState,
    ProviderRateState,
    ProviderReadinessState,
)


class PreparationEvidenceLoadDecision(str, Enum):
    PASSED = "passed"
    BLOCKED = "blocked"
    INDETERMINATE = "indeterminate"


class PreparationEvidenceLoadReason(str, Enum):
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
class DestinationPolicyLoadContext:
    workspace_id: int
    notification_recipient_id: int
    environment: str
    channel: str
    destination: str = field(repr=False)
    normalization_version: str


@dataclass(frozen=True)
class ProviderCapabilityLoadContext:
    workspace_id: int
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
class DestinationPolicyEvidenceRecord:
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
class ProviderCapabilityEvidenceRecord:
    workspace_id: int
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


class DestinationPolicyEvidenceSource(Protocol):
    def load(
        self,
        *,
        db: Session,
        context: DestinationPolicyLoadContext,
        evaluated_at: datetime,
    ) -> DestinationPolicyEvidenceRecord | None: ...


class ProviderCapabilityEvidenceSource(Protocol):
    def load(
        self,
        *,
        db: Session,
        context: ProviderCapabilityLoadContext,
        evaluated_at: datetime,
    ) -> ProviderCapabilityEvidenceRecord | None: ...


EvidenceT = TypeVar("EvidenceT")


@dataclass(frozen=True)
class PreparationEvidenceLoadResult(Generic[EvidenceT]):
    decision: PreparationEvidenceLoadDecision
    primary_reason: PreparationEvidenceLoadReason
    reason_codes: tuple[PreparationEvidenceLoadReason, ...]
    evaluated_at: datetime
    retryable: bool
    evidence: EvidenceT | None = field(default=None, repr=False)


class DestinationPolicyEvidenceLoader:
    def __init__(self, db: Session, *, source: DestinationPolicyEvidenceSource) -> None:
        if not isinstance(db, Session):
            raise ValueError("A SQLAlchemy Session is required.")
        if not callable(getattr(source, "load", None)):
            raise ValueError("A destination policy evidence source is required.")
        self.db = db
        self._source = source

    def load(
        self,
        context: DestinationPolicyLoadContext,
        evaluated_at: datetime,
    ) -> PreparationEvidenceLoadResult[DestinationPolicyEvidence]:
        if not self._valid_destination_context(context) or not _is_utc(evaluated_at):
            return self._result(
                PreparationEvidenceLoadDecision.INDETERMINATE,
                PreparationEvidenceLoadReason.DESTINATION_POLICY_SOURCE_INVALID,
                evaluated_at,
                retryable=False,
            )
        before = _unit_of_work_state(self.db)
        try:
            with self.db.no_autoflush:
                record = self._source.load(db=self.db, context=context, evaluated_at=evaluated_at)
        except Exception:
            reason = (
                PreparationEvidenceLoadReason.DESTINATION_POLICY_SOURCE_INVALID
                if _unit_of_work_state(self.db) != before
                else PreparationEvidenceLoadReason.DESTINATION_POLICY_UNAVAILABLE
            )
            return self._result(
                PreparationEvidenceLoadDecision.INDETERMINATE,
                reason,
                evaluated_at,
                retryable=reason is PreparationEvidenceLoadReason.DESTINATION_POLICY_UNAVAILABLE,
            )
        if _unit_of_work_state(self.db) != before:
            return self._result(
                PreparationEvidenceLoadDecision.INDETERMINATE,
                PreparationEvidenceLoadReason.DESTINATION_POLICY_SOURCE_INVALID,
                evaluated_at,
                retryable=False,
            )
        if record is None:
            return self._result(
                PreparationEvidenceLoadDecision.INDETERMINATE,
                PreparationEvidenceLoadReason.DESTINATION_POLICY_MISSING,
                evaluated_at,
                retryable=True,
            )
        if not isinstance(record, DestinationPolicyEvidenceRecord):
            return self._result(
                PreparationEvidenceLoadDecision.INDETERMINATE,
                PreparationEvidenceLoadReason.DESTINATION_POLICY_SOURCE_INVALID,
                evaluated_at,
                retryable=False,
            )
        if (
            record.workspace_id != context.workspace_id
            or record.environment != context.environment
            or record.channel != context.channel
        ):
            return self._result(
                PreparationEvidenceLoadDecision.INDETERMINATE,
                PreparationEvidenceLoadReason.DESTINATION_POLICY_SCOPE_MISMATCH,
                evaluated_at,
                retryable=False,
            )
        if (
            record.destination != context.destination
            or record.normalization_version != context.normalization_version
        ):
            return self._result(
                PreparationEvidenceLoadDecision.INDETERMINATE,
                PreparationEvidenceLoadReason.DESTINATION_POLICY_SOURCE_CONFLICT,
                evaluated_at,
                retryable=False,
            )
        evidence = DestinationPolicyEvidence(
            workspace_id=record.workspace_id,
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
        )
        if not self._valid_record_shape(record):
            return self._result(
                PreparationEvidenceLoadDecision.INDETERMINATE,
                PreparationEvidenceLoadReason.DESTINATION_POLICY_SOURCE_INVALID,
                evaluated_at,
                retryable=False,
                evidence=evidence,
            )
        if record.policy_version != DESTINATION_POLICY_VERSION:
            return self._result(
                PreparationEvidenceLoadDecision.INDETERMINATE,
                PreparationEvidenceLoadReason.DESTINATION_POLICY_VERSION_UNKNOWN,
                evaluated_at,
                retryable=False,
                evidence=evidence,
            )
        if not record.available:
            return self._result(
                PreparationEvidenceLoadDecision.INDETERMINATE,
                PreparationEvidenceLoadReason.DESTINATION_POLICY_UNAVAILABLE,
                evaluated_at,
                retryable=True,
                evidence=evidence,
            )
        if not _fresh(record.evaluated_at, record.valid_until, evaluated_at, PREPARATION_POLICY_MAX_AGE):
            return self._result(
                PreparationEvidenceLoadDecision.INDETERMINATE,
                PreparationEvidenceLoadReason.DESTINATION_POLICY_STALE,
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
        if DestinationPolicyState.BLOCKED in states:
            return self._result(
                PreparationEvidenceLoadDecision.BLOCKED,
                PreparationEvidenceLoadReason.DESTINATION_POLICY_BLOCKED,
                evaluated_at,
                retryable=False,
                evidence=evidence,
            )
        if DestinationPolicyState.UNKNOWN in states or record.number_kind is DestinationNumberKind.UNKNOWN:
            return self._result(
                PreparationEvidenceLoadDecision.INDETERMINATE,
                PreparationEvidenceLoadReason.DESTINATION_POLICY_UNAVAILABLE,
                evaluated_at,
                retryable=True,
                evidence=evidence,
            )
        return self._result(
            PreparationEvidenceLoadDecision.PASSED,
            PreparationEvidenceLoadReason.DESTINATION_EVIDENCE_LOADED,
            evaluated_at,
            retryable=False,
            evidence=evidence,
        )

    @staticmethod
    def _valid_destination_context(context: object) -> bool:
        return (
            isinstance(context, DestinationPolicyLoadContext)
            and _positive_integer(context.workspace_id)
            and _positive_integer(context.notification_recipient_id)
            and _exact_string(context.environment)
            and _exact_string(context.channel)
            and _exact_string(context.destination)
            and _exact_string(context.normalization_version)
        )

    @staticmethod
    def _valid_record_shape(record: DestinationPolicyEvidenceRecord) -> bool:
        return (
            _exact_string(record.policy_version)
            and isinstance(record.available, bool)
            and isinstance(record.environment_state, DestinationPolicyState)
            and isinstance(record.region_state, DestinationPolicyState)
            and isinstance(record.number_kind, DestinationNumberKind)
            and isinstance(record.test_number_state, DestinationPolicyState)
            and isinstance(record.real_destination_state, DestinationPolicyState)
            and _is_utc(record.evaluated_at)
            and _is_utc(record.valid_until)
        )

    @staticmethod
    def _result(
        decision: PreparationEvidenceLoadDecision,
        reason: PreparationEvidenceLoadReason,
        evaluated_at: datetime,
        *,
        retryable: bool,
        evidence: DestinationPolicyEvidence | None = None,
    ) -> PreparationEvidenceLoadResult[DestinationPolicyEvidence]:
        return PreparationEvidenceLoadResult(
            decision=decision,
            primary_reason=reason,
            reason_codes=(reason,),
            evaluated_at=evaluated_at,
            retryable=retryable,
            evidence=evidence,
        )


class ProviderCapabilityEvidenceLoader:
    def __init__(self, db: Session, *, source: ProviderCapabilityEvidenceSource) -> None:
        if not isinstance(db, Session):
            raise ValueError("A SQLAlchemy Session is required.")
        if not callable(getattr(source, "load", None)):
            raise ValueError("A provider capability evidence source is required.")
        self.db = db
        self._source = source

    def load(
        self,
        context: ProviderCapabilityLoadContext,
        evaluated_at: datetime,
    ) -> PreparationEvidenceLoadResult[ProviderCapabilityEvidence]:
        if not self._valid_provider_context(context) or not _is_utc(evaluated_at):
            return self._result(
                PreparationEvidenceLoadDecision.INDETERMINATE,
                PreparationEvidenceLoadReason.PROVIDER_CAPABILITY_SOURCE_INVALID,
                evaluated_at,
                retryable=False,
            )
        before = _unit_of_work_state(self.db)
        try:
            with self.db.no_autoflush:
                record = self._source.load(db=self.db, context=context, evaluated_at=evaluated_at)
        except Exception:
            reason = (
                PreparationEvidenceLoadReason.PROVIDER_CAPABILITY_SOURCE_INVALID
                if _unit_of_work_state(self.db) != before
                else PreparationEvidenceLoadReason.PROVIDER_CAPABILITY_UNAVAILABLE
            )
            return self._result(
                PreparationEvidenceLoadDecision.INDETERMINATE,
                reason,
                evaluated_at,
                retryable=reason is PreparationEvidenceLoadReason.PROVIDER_CAPABILITY_UNAVAILABLE,
            )
        if _unit_of_work_state(self.db) != before:
            return self._result(
                PreparationEvidenceLoadDecision.INDETERMINATE,
                PreparationEvidenceLoadReason.PROVIDER_CAPABILITY_SOURCE_INVALID,
                evaluated_at,
                retryable=False,
            )
        if record is None:
            return self._result(
                PreparationEvidenceLoadDecision.INDETERMINATE,
                PreparationEvidenceLoadReason.PROVIDER_CAPABILITY_MISSING,
                evaluated_at,
                retryable=True,
            )
        if not isinstance(record, ProviderCapabilityEvidenceRecord):
            return self._result(
                PreparationEvidenceLoadDecision.INDETERMINATE,
                PreparationEvidenceLoadReason.PROVIDER_CAPABILITY_SOURCE_INVALID,
                evaluated_at,
                retryable=False,
            )
        if (
            record.workspace_id != context.workspace_id
            or record.environment != context.environment
            or record.channel != context.channel
            or record.message_type != context.message_type
            or record.provider != context.provider
        ):
            return self._result(
                PreparationEvidenceLoadDecision.INDETERMINATE,
                PreparationEvidenceLoadReason.PROVIDER_CAPABILITY_SCOPE_MISMATCH,
                evaluated_at,
                retryable=False,
            )
        if not self._binding_matches(record, context):
            return self._result(
                PreparationEvidenceLoadDecision.INDETERMINATE,
                PreparationEvidenceLoadReason.PROVIDER_CAPABILITY_SOURCE_CONFLICT,
                evaluated_at,
                retryable=False,
            )
        evidence = self._build_evidence(record)
        if not self._valid_record_shape(record):
            return self._result(
                PreparationEvidenceLoadDecision.INDETERMINATE,
                PreparationEvidenceLoadReason.PROVIDER_CAPABILITY_SOURCE_INVALID,
                evaluated_at,
                retryable=False,
                evidence=evidence,
            )
        if not self._versions_supported(record):
            return self._result(
                PreparationEvidenceLoadDecision.INDETERMINATE,
                PreparationEvidenceLoadReason.PROVIDER_CAPABILITY_VERSION_UNKNOWN,
                evaluated_at,
                retryable=False,
                evidence=evidence,
            )
        if not record.available:
            return self._result(
                PreparationEvidenceLoadDecision.INDETERMINATE,
                PreparationEvidenceLoadReason.PROVIDER_CAPABILITY_UNAVAILABLE,
                evaluated_at,
                retryable=True,
                evidence=evidence,
            )
        if not self._fresh(record, evaluated_at):
            return self._result(
                PreparationEvidenceLoadDecision.INDETERMINATE,
                PreparationEvidenceLoadReason.PROVIDER_CAPABILITY_STALE,
                evaluated_at,
                retryable=True,
                evidence=evidence,
            )
        if self._blocked(record):
            return self._result(
                PreparationEvidenceLoadDecision.BLOCKED,
                PreparationEvidenceLoadReason.PROVIDER_CAPABILITY_BLOCKED,
                evaluated_at,
                retryable=self._rate_only_block(record),
                evidence=evidence,
            )
        if self._unknown(record):
            return self._result(
                PreparationEvidenceLoadDecision.INDETERMINATE,
                PreparationEvidenceLoadReason.PROVIDER_CAPABILITY_UNAVAILABLE,
                evaluated_at,
                retryable=True,
                evidence=evidence,
            )
        return self._result(
            PreparationEvidenceLoadDecision.PASSED,
            PreparationEvidenceLoadReason.PROVIDER_EVIDENCE_LOADED,
            evaluated_at,
            retryable=False,
            evidence=evidence,
        )

    @staticmethod
    def _valid_provider_context(context: object) -> bool:
        return (
            isinstance(context, ProviderCapabilityLoadContext)
            and _positive_integer(context.workspace_id)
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
            and isinstance(context.component_types, tuple)
            and bool(context.component_types)
            and len(set(context.component_types)) == len(context.component_types)
            and all(_exact_string(value) for value in context.component_types)
        )

    @staticmethod
    def _binding_matches(
        record: ProviderCapabilityEvidenceRecord,
        context: ProviderCapabilityLoadContext,
    ) -> bool:
        return (
            record.provider_account_reference == context.provider_account_reference
            and record.provider_route_key == context.provider_route_key
            and record.provider_template_id == context.provider_template_id
            and record.provider_template_name == context.provider_template_name
        )

    @staticmethod
    def _build_evidence(record: ProviderCapabilityEvidenceRecord) -> ProviderCapabilityEvidence:
        return ProviderCapabilityEvidence(
            workspace_id=record.workspace_id,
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

    @staticmethod
    def _valid_record_shape(record: ProviderCapabilityEvidenceRecord) -> bool:
        return (
            all(
                _exact_string(value)
                for value in (
                    record.capability_version,
                    record.source_version,
                    record.kill_switch_version,
                    record.feature_flag_version,
                    record.rate_state_version,
                )
            )
            and isinstance(record.available, bool)
            and all(
                isinstance(value, tuple) and all(_exact_string(item) for item in value)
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

    @staticmethod
    def _versions_supported(record: ProviderCapabilityEvidenceRecord) -> bool:
        return (
            record.capability_version == PROVIDER_CAPABILITY_VERSION
            and record.source_version == PROVIDER_READINESS_SOURCE_VERSION
            and record.kill_switch_version == PROVIDER_KILL_SWITCH_VERSION
            and record.feature_flag_version == PROVIDER_FEATURE_FLAG_VERSION
            and record.rate_state_version == PROVIDER_RATE_STATE_VERSION
        )

    @staticmethod
    def _fresh(record: ProviderCapabilityEvidenceRecord, evaluated_at: datetime) -> bool:
        return (
            _fresh(
                record.capability_evaluated_at,
                record.capability_valid_until,
                evaluated_at,
                PREPARATION_CAPABILITY_MAX_AGE,
            )
            and _fresh(
                record.kill_switch_evaluated_at,
                record.kill_switch_valid_until,
                evaluated_at,
                PREPARATION_SWITCH_MAX_AGE,
            )
            and _fresh(
                record.feature_evaluated_at,
                record.feature_valid_until,
                evaluated_at,
                PREPARATION_SWITCH_MAX_AGE,
            )
            and _fresh(
                record.rate_evaluated_at,
                record.rate_valid_until,
                evaluated_at,
                PREPARATION_RATE_MAX_AGE,
            )
        )

    @staticmethod
    def _blocked(record: ProviderCapabilityEvidenceRecord) -> bool:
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

    @staticmethod
    def _unknown(record: ProviderCapabilityEvidenceRecord) -> bool:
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

    @staticmethod
    def _rate_only_block(record: ProviderCapabilityEvidenceRecord) -> bool:
        return (
            record.rate_state is ProviderRateState.LIMITED
            and record.environment_state is ProviderReadinessState.READY
            and record.capability_state is ProviderReadinessState.READY
            and record.account_state is ProviderReadinessState.READY
            and record.route_state is ProviderReadinessState.READY
            and record.template_state is ProviderReadinessState.READY
            and record.kill_switch_state is ProviderKillSwitchState.INACTIVE
            and record.feature_state is ProviderFeatureState.ENABLED
        )

    @staticmethod
    def _result(
        decision: PreparationEvidenceLoadDecision,
        reason: PreparationEvidenceLoadReason,
        evaluated_at: datetime,
        *,
        retryable: bool,
        evidence: ProviderCapabilityEvidence | None = None,
    ) -> PreparationEvidenceLoadResult[ProviderCapabilityEvidence]:
        return PreparationEvidenceLoadResult(
            decision=decision,
            primary_reason=reason,
            reason_codes=(reason,),
            evaluated_at=evaluated_at,
            retryable=retryable,
            evidence=evidence,
        )


class DeliveryPreparationGuardEvidenceLoader:
    def __init__(
        self,
        *,
        destination_loader: DestinationPolicyEvidenceLoader,
        provider_loader: ProviderCapabilityEvidenceLoader,
    ) -> None:
        if not callable(getattr(destination_loader, "load", None)):
            raise ValueError("A destination policy evidence loader is required.")
        if not callable(getattr(provider_loader, "load", None)):
            raise ValueError("A provider capability evidence loader is required.")
        self._destination_loader = destination_loader
        self._provider_loader = provider_loader

    def resolve(
        self,
        *,
        context: DeliveryPreparationContext,
        evaluated_at: datetime,
    ) -> DeliveryPreparationGuardEvidence | None:
        if (
            not isinstance(context, DeliveryPreparationContext)
            or not _is_utc(evaluated_at)
            or context.evaluated_at != evaluated_at
        ):
            return None
        destination_result = self._destination_loader.load(
            DestinationPolicyLoadContext(
                workspace_id=context.workspace_id,
                notification_recipient_id=context.notification_recipient_id,
                environment=context.environment,
                channel=context.channel,
                destination=context.destination,
                normalization_version=context.destination_normalization_version,
            ),
            evaluated_at,
        )
        provider_result = self._provider_loader.load(
            ProviderCapabilityLoadContext(
                workspace_id=context.workspace_id,
                job_id=context.job_id,
                environment=context.environment,
                channel=context.channel,
                message_type="template",
                provider=context.template_provider,
                provider_account_reference=context.provider_account_reference,
                provider_route_key=context.provider_route_key,
                provider_template_id=context.provider_template_id,
                provider_template_name=context.provider_template_name,
                template_language=context.template_language,
                rendering_version=context.rendering_version,
                component_types=_component_types(context),
            ),
            evaluated_at,
        )
        if destination_result.evidence is None or provider_result.evidence is None:
            return None
        return DeliveryPreparationGuardEvidence(
            evaluated_at=evaluated_at,
            destination_policy_evidence=destination_result.evidence,
            provider_capability_evidence=provider_result.evidence,
        )


def _component_types(context: DeliveryPreparationContext) -> tuple[str, ...]:
    definitions = context.template_component_definitions
    if not isinstance(definitions, tuple) or not definitions:
        return ()
    component_types: list[str] = []
    for definition in definitions:
        if not hasattr(definition, "get"):
            return ()
        component_type = definition.get("type")
        if not _exact_string(component_type) or component_type in component_types:
            return ()
        component_types.append(component_type)
    return tuple(component_types)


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
