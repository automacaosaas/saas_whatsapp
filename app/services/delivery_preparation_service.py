"""Transactional foundation for preparing one claimed reminder job."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
from hashlib import sha256
import json
from types import MappingProxyType
from typing import Protocol
from uuid import UUID

from sqlalchemy import func, insert, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.outbound_message import OutboundMessage
from app.models.reminder_job import ReminderJob
from app.services.delivery_eligibility_service import (
    DeliveryEligibilityContext,
    DeliveryEligibilityDecision,
    DeliveryEligibilityResult,
    DeliveryEligibilityService,
)
from app.services.delivery_guard import (
    DeliveryEligibilityEvidence,
    DeliveryGuard,
    DeliveryGuardContext,
    DeliveryGuardDecision,
    DeliveryGuardResult,
)
from app.services.destination_guard import (
    DestinationGuard,
    DestinationGuardContext,
    DestinationGuardDecision,
    DestinationGuardPhase,
    DestinationGuardResult,
)
from app.services.provider_capability_guard import (
    ProviderCapabilityGuard,
    ProviderCapabilityGuardContext,
    ProviderCapabilityGuardDecision,
    ProviderCapabilityGuardPhase,
    ProviderCapabilityGuardResult,
)
from app.utils.datetime_utils import now_utc, to_utc


ALLOWED_PREPARATION_ENVIRONMENTS = frozenset({"development", "staging", "production"})
MAX_OWNER_LENGTH = 255


def build_delivery_idempotency_key(job_idempotency_key: str) -> str:
    if not isinstance(job_idempotency_key, str) or not job_idempotency_key:
        raise ValueError("Job idempotency key is required.")
    digest = sha256(job_idempotency_key.encode("utf-8")).hexdigest()
    return f"reminder-job:{digest}:delivery:v1"


class DeliveryPreparationDecision(str, Enum):
    PREPARED = "prepared"
    ALREADY_PREPARED = "already_prepared"
    BLOCKED = "blocked"
    INDETERMINATE = "indeterminate"
    OWNERSHIP_LOST = "ownership_lost"
    NOT_PREPARABLE = "not_preparable"
    INVALID_STATE = "invalid_state"


class DeliveryPreparationReason(str, Enum):
    PREPARED = "prepared"
    ALREADY_PREPARED = "already_prepared"
    JOB_NOT_FOUND_OR_NOT_VISIBLE = "job_not_found_or_not_visible"
    CLAIM_REQUIRED = "claim_required"
    JOB_TERMINAL = "job_terminal"
    JOB_RECOVERY_NOT_DEFINED = "job_recovery_not_defined"
    READY_STATE_INVALID = "ready_state_invalid"
    OWNERSHIP_MISMATCH = "ownership_mismatch"
    LEASE_EXPIRED = "lease_expired"
    OWNERSHIP_LOST = "ownership_lost"
    LEASE_STRUCTURE_INVALID = "lease_structure_invalid"
    ATTEMPT_STATE_INVALID = "attempt_state_invalid"
    OUTBOX_CONFLICT = "outbox_conflict"
    CONTEXT_UNAVAILABLE = "context_unavailable"
    CONTEXT_INVALID = "context_invalid"
    SNAPSHOT_UNAVAILABLE = "snapshot_unavailable"
    SNAPSHOT_INVALID = "snapshot_invalid"
    TEMPLATE_RENDERING_UNAVAILABLE = "template_rendering_unavailable"
    DEPENDENCY_RESULT_INVALID = "dependency_result_invalid"
    INSUFFICIENT_REMAINING_LEASE = "insufficient_remaining_lease"
    ELIGIBILITY_NOT_ELIGIBLE = "eligibility_not_eligible"
    ELIGIBILITY_INDETERMINATE = "eligibility_indeterminate"
    DELIVERY_GUARD_BLOCKED = "delivery_guard_blocked"
    DELIVERY_GUARD_INDETERMINATE = "delivery_guard_indeterminate"
    GUARD_EVIDENCE_UNAVAILABLE = "guard_evidence_unavailable"
    GUARD_EVIDENCE_INVALID = "guard_evidence_invalid"
    DESTINATION_GUARD_BLOCKED = "destination_guard_blocked"
    DESTINATION_GUARD_INDETERMINATE = "destination_guard_indeterminate"
    PROVIDER_CAPABILITY_GUARD_BLOCKED = "provider_capability_guard_blocked"
    PROVIDER_CAPABILITY_GUARD_INDETERMINATE = "provider_capability_guard_indeterminate"


def _empty_mapping() -> Mapping[str, object]:
    return MappingProxyType({})


def _freeze_json(value: object) -> object:
    if isinstance(value, Mapping):
        return MappingProxyType({str(key): _freeze_json(item) for key, item in value.items()})
    if isinstance(value, (list, tuple)):
        return tuple(_freeze_json(item) for item in value)
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    raise ValueError("Snapshot JSON values must be JSON-compatible.")


def _thaw_json(value: object) -> object:
    if isinstance(value, Mapping):
        return {str(key): _thaw_json(item) for key, item in value.items()}
    if isinstance(value, tuple):
        return [_thaw_json(item) for item in value]
    return value


@dataclass(frozen=True)
class DeliveryPreparationContext:
    workspace_id: int
    job_id: int
    event_id: int
    notification_recipient_id: int
    reminder_rule_id: int
    contact_id: int
    channel: str
    destination: str = field(repr=False)
    purpose: str
    recipient_role: str
    environment: str
    template_provider: str
    template_key: str
    template_language: str
    template_version: int
    template_category: str
    provider_account_reference: str = field(repr=False)
    provider_route_key: str = field(repr=False)
    template_variables: Mapping[str, object] = field(default_factory=_empty_mapping, repr=False)
    evaluated_at: datetime | None = None
    message_template_id: int | None = None
    template_content_fingerprint: str | None = field(default=None, repr=False)
    provider_template_id: str | None = field(default=None, repr=False)
    provider_template_name: str | None = field(default=None, repr=False)
    job_idempotency_key: str | None = field(default=None, repr=False)
    destination_normalization_version: str | None = None
    template_variable_schema: Mapping[str, object] | None = field(default=None, repr=False)
    template_component_definitions: tuple[Mapping[str, object], ...] | None = field(
        default=None,
        repr=False,
    )
    rendering_version: str | None = None
    recipient_active: bool | None = None
    recipient_updated_at: datetime | None = None

    def __post_init__(self) -> None:
        if isinstance(self.template_variables, Mapping):
            frozen = _freeze_json(self.template_variables)
            if isinstance(frozen, Mapping):
                object.__setattr__(self, "template_variables", frozen)
        if isinstance(self.template_variable_schema, Mapping):
            frozen_schema = _freeze_json(self.template_variable_schema)
            if isinstance(frozen_schema, Mapping):
                object.__setattr__(self, "template_variable_schema", frozen_schema)
        if self.template_component_definitions is not None:
            frozen_components = _freeze_json(self.template_component_definitions)
            if isinstance(frozen_components, tuple):
                object.__setattr__(self, "template_component_definitions", frozen_components)


@dataclass(frozen=True)
class PreparedOutboundSnapshot:
    workspace_id: int
    reminder_job_id: int
    destination: str = field(repr=False)
    channel: str
    environment: str
    purpose: str
    provider: str
    provider_account_reference: str = field(repr=False)
    provider_route_key: str = field(repr=False)
    eligibility_evaluated_at: datetime
    message_type: str
    body: str | None = field(default=None, repr=False)
    template_name: str | None = None
    template_language: str | None = None
    template_components: tuple[Mapping[str, object], ...] | None = field(default=None, repr=False)
    max_attempts: int = 3
    message_template_id: int | None = None
    template_version: int | None = None
    template_content_fingerprint: str | None = field(default=None, repr=False)
    idempotency_key: str | None = field(default=None, repr=False)
    recipient_role: str | None = None
    destination_normalization_version: str | None = None
    provider_template_id: str | None = field(default=None, repr=False)
    rendering_version: str | None = None
    rendered_components_fingerprint: str | None = field(default=None, repr=False)

    def __post_init__(self) -> None:
        if self.template_components is not None:
            frozen = _freeze_json(self.template_components)
            if not isinstance(frozen, tuple) or not all(isinstance(item, Mapping) for item in frozen):
                raise ValueError("Template components must be a tuple of JSON objects.")
            object.__setattr__(self, "template_components", frozen)


@dataclass(frozen=True)
class DeliveryPreparationResult:
    disposition: DeliveryPreparationDecision
    primary_reason: DeliveryPreparationReason
    reason_codes: tuple[DeliveryPreparationReason, ...]
    workspace_id: int
    job_id: int
    outbound_message_id: int | None = None
    evaluated_at: datetime | None = None
    retryable: bool = False
    reconciled_existing_outbox: bool = False


@dataclass(frozen=True)
class DeliveryPreparationGuardEvidence:
    evaluated_at: datetime
    destination_policy_evidence: object = field(repr=False)
    provider_capability_evidence: object = field(repr=False)


class DeliveryPreparationRollbackRequired(RuntimeError):
    """Require the caller to roll back Transaction B without exposing PII."""

    def __init__(self, result: DeliveryPreparationResult):
        self.result = result
        super().__init__(f"Delivery preparation requires rollback: {result.disposition.value}.")


class DeliveryPreparationContextResolver(Protocol):
    def resolve(
        self,
        *,
        job: ReminderJob,
        workspace_id: int,
        environment: str,
        evaluated_at: datetime,
    ) -> DeliveryPreparationContext | None: ...


class DeliveryPreparationGuardEvidenceResolver(Protocol):
    def resolve(
        self,
        *,
        context: DeliveryPreparationContext,
        evaluated_at: datetime,
    ) -> DeliveryPreparationGuardEvidence | None: ...


class DeliverySnapshotBuilder(Protocol):
    def build(
        self,
        *,
        context: DeliveryPreparationContext,
        eligibility_result: DeliveryEligibilityResult,
        guard_result: DeliveryGuardResult,
        provider_template_components: object,
        evaluated_at: datetime,
    ) -> PreparedOutboundSnapshot | None: ...


class DeliveryTemplateRenderingPipeline(Protocol):
    def build(
        self,
        *,
        context: DeliveryPreparationContext,
        evaluated_at: datetime,
    ) -> object | None: ...


class DeliveryPreparationService:
    """Prepare one claimed job inside a caller-owned transaction."""

    def __init__(
        self,
        db: Session,
        *,
        eligibility_service: DeliveryEligibilityService,
        delivery_guard: DeliveryGuard,
        destination_guard: DestinationGuard,
        provider_capability_guard: ProviderCapabilityGuard,
        guard_evidence_resolver: DeliveryPreparationGuardEvidenceResolver,
        context_resolver: DeliveryPreparationContextResolver,
        template_rendering_pipeline: DeliveryTemplateRenderingPipeline,
        snapshot_builder: DeliverySnapshotBuilder,
        eligibility_max_age: timedelta,
        minimum_remaining_lease: timedelta,
        dispatch_max_attempts: int,
        sqlite_clock: Callable[[], datetime] | None = None,
    ) -> None:
        if not isinstance(db, Session):
            raise ValueError("A SQLAlchemy Session is required.")
        if not callable(getattr(eligibility_service, "evaluate", None)):
            raise ValueError("A DeliveryEligibilityService is required.")
        if not callable(getattr(delivery_guard, "evaluate", None)):
            raise ValueError("A DeliveryGuard is required.")
        if not callable(getattr(destination_guard, "evaluate", None)):
            raise ValueError("A DestinationGuard is required.")
        if not callable(getattr(provider_capability_guard, "evaluate", None)):
            raise ValueError("A ProviderCapabilityGuard is required.")
        if not callable(getattr(guard_evidence_resolver, "resolve", None)):
            raise ValueError("A delivery preparation guard evidence resolver is required.")
        if not callable(getattr(context_resolver, "resolve", None)):
            raise ValueError("A delivery preparation context resolver is required.")
        if not callable(getattr(template_rendering_pipeline, "build", None)):
            raise ValueError("A delivery template rendering pipeline is required.")
        if not callable(getattr(snapshot_builder, "build", None)):
            raise ValueError("A delivery snapshot builder is required.")
        if not isinstance(eligibility_max_age, timedelta) or eligibility_max_age <= timedelta(0):
            raise ValueError("Eligibility max age must be a positive timedelta.")
        if not isinstance(minimum_remaining_lease, timedelta) or minimum_remaining_lease <= timedelta(0):
            raise ValueError("Minimum remaining lease must be a positive timedelta.")
        if (
            not isinstance(dispatch_max_attempts, int)
            or isinstance(dispatch_max_attempts, bool)
            or dispatch_max_attempts < 1
        ):
            raise ValueError("Dispatch max attempts must be a positive integer.")
        self.db = db
        self._eligibility_service = eligibility_service
        self._delivery_guard = delivery_guard
        self._destination_guard = destination_guard
        self._provider_capability_guard = provider_capability_guard
        self._guard_evidence_resolver = guard_evidence_resolver
        self._context_resolver = context_resolver
        self._template_rendering_pipeline = template_rendering_pipeline
        self._snapshot_builder = snapshot_builder
        self._eligibility_max_age = eligibility_max_age
        self._minimum_remaining_lease = minimum_remaining_lease
        self._dispatch_max_attempts = dispatch_max_attempts
        self._sqlite_clock = sqlite_clock or now_utc

    def prepare_claimed_job(
        self,
        *,
        workspace_id: int,
        job_id: int,
        environment: str,
        owner: str,
        lock_token: str,
    ) -> DeliveryPreparationResult:
        workspace_id = self._validate_positive_id(workspace_id, "Workspace id")
        job_id = self._validate_positive_id(job_id, "Job id")
        environment = self._validate_environment(environment)
        owner = self._validate_owner(owner)
        lock_token = self._validate_token(lock_token)

        with self.db.no_autoflush:
            job = self._load_job_for_update(workspace_id, job_id, environment)
            if job is None:
                return self._result(
                    DeliveryPreparationDecision.NOT_PREPARABLE,
                    DeliveryPreparationReason.JOB_NOT_FOUND_OR_NOT_VISIBLE,
                    workspace_id,
                    job_id,
                )

            existing = self._load_canonical_outbox(workspace_id, job_id)
            legacy = self._load_legacy_outbox(job, workspace_id)
            preexisting = self._resolve_preexisting(job, existing, legacy)
            if preexisting is not None:
                return preexisting

            status_result = self._validate_preparable_status(job)
            if status_result is not None:
                return status_result

            evaluated_at = self._database_now()
            self._validate_initial_ownership(job, owner, lock_token, evaluated_at)
            self._validate_attempt_state(job)
            if to_utc(job.lock_expires_at) - evaluated_at < self._minimum_remaining_lease:
                self._raise_rollback(
                    DeliveryPreparationDecision.INDETERMINATE,
                    DeliveryPreparationReason.INSUFFICIENT_REMAINING_LEASE,
                    workspace_id,
                    job_id,
                    evaluated_at=evaluated_at,
                    retryable=True,
                )

            context = self._resolve_context(job, evaluated_at)

            eligibility = self._eligibility_service.evaluate(self._eligibility_context(context))
            self._validate_eligibility_result(eligibility, context, evaluated_at)
            if eligibility.decision is DeliveryEligibilityDecision.NOT_ELIGIBLE:
                return self._finalize_blocked(
                    job,
                    owner,
                    lock_token,
                    evaluated_at,
                    DeliveryPreparationReason.ELIGIBILITY_NOT_ELIGIBLE,
                )
            if eligibility.decision is DeliveryEligibilityDecision.INDETERMINATE:
                self._raise_rollback(
                    DeliveryPreparationDecision.INDETERMINATE,
                    DeliveryPreparationReason.ELIGIBILITY_INDETERMINATE,
                    workspace_id,
                    job_id,
                    evaluated_at=evaluated_at,
                    retryable=True,
                )

            evidence = DeliveryEligibilityEvidence(
                result=eligibility,
                destination=context.destination,
                produced_at=evaluated_at,
            )
            guard_result = self._delivery_guard.evaluate(
                DeliveryGuardContext(
                    workspace_id=workspace_id,
                    reminder_job_id=job_id,
                    evaluated_at=evaluated_at,
                    environment=environment,
                    channel=context.channel,
                    destination=context.destination,
                    purpose=context.purpose,
                    recipient_role=context.recipient_role,
                    provider_route=context.provider_route_key,
                    eligibility_evidence=evidence,
                )
            )
            self._validate_guard_result(guard_result, context, evaluated_at)
            if guard_result.decision is DeliveryGuardDecision.BLOCKED:
                return self._finalize_blocked(
                    job,
                    owner,
                    lock_token,
                    evaluated_at,
                    DeliveryPreparationReason.DELIVERY_GUARD_BLOCKED,
                )
            if guard_result.decision is DeliveryGuardDecision.INDETERMINATE:
                self._raise_rollback(
                    DeliveryPreparationDecision.INDETERMINATE,
                    DeliveryPreparationReason.DELIVERY_GUARD_INDETERMINATE,
                    workspace_id,
                    job_id,
                    evaluated_at=evaluated_at,
                    retryable=True,
                )

            guard_evidence = self._resolve_guard_evidence(context, evaluated_at)
            try:
                destination_result = self._destination_guard.evaluate(
                    DestinationGuardContext(
                        phase=DestinationGuardPhase.PREPARATION,
                        workspace_id=context.workspace_id,
                        job_id=context.job_id,
                        notification_recipient_id=context.notification_recipient_id,
                        channel=context.channel,
                        environment=context.environment,
                        recipient_destination=context.destination,
                        recipient_normalization_version=context.destination_normalization_version,
                        recipient_active=context.recipient_active,
                        recipient_updated_at=context.recipient_updated_at,
                        policy_evidence=guard_evidence.destination_policy_evidence,
                    ),
                    evaluated_at,
                )
            except Exception:
                self._invalid_state_from_context(
                    context,
                    DeliveryPreparationReason.DEPENDENCY_RESULT_INVALID,
                    suppress_context=True,
                )
            self._validate_destination_guard_result(destination_result, context, evaluated_at)
            if destination_result.decision is DestinationGuardDecision.BLOCKED:
                return self._finalize_blocked(
                    job,
                    owner,
                    lock_token,
                    evaluated_at,
                    DeliveryPreparationReason.DESTINATION_GUARD_BLOCKED,
                )
            if destination_result.decision is DestinationGuardDecision.INDETERMINATE:
                self._raise_rollback(
                    DeliveryPreparationDecision.INDETERMINATE,
                    DeliveryPreparationReason.DESTINATION_GUARD_INDETERMINATE,
                    workspace_id,
                    job_id,
                    evaluated_at=evaluated_at,
                    retryable=True,
                )

            try:
                provider_result = self._provider_capability_guard.evaluate(
                    ProviderCapabilityGuardContext(
                        phase=ProviderCapabilityGuardPhase.PREPARATION,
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
                        component_types=self._provider_component_types(context),
                        capability_evidence=guard_evidence.provider_capability_evidence,
                    ),
                    evaluated_at,
                )
            except Exception:
                self._invalid_state_from_context(
                    context,
                    DeliveryPreparationReason.DEPENDENCY_RESULT_INVALID,
                    suppress_context=True,
                )
            self._validate_provider_capability_guard_result(
                provider_result,
                context,
                evaluated_at,
            )
            if provider_result.decision is ProviderCapabilityGuardDecision.BLOCKED:
                return self._finalize_blocked(
                    job,
                    owner,
                    lock_token,
                    evaluated_at,
                    DeliveryPreparationReason.PROVIDER_CAPABILITY_GUARD_BLOCKED,
                )
            if provider_result.decision is ProviderCapabilityGuardDecision.INDETERMINATE:
                self._raise_rollback(
                    DeliveryPreparationDecision.INDETERMINATE,
                    DeliveryPreparationReason.PROVIDER_CAPABILITY_GUARD_INDETERMINATE,
                    workspace_id,
                    job_id,
                    evaluated_at=evaluated_at,
                    retryable=True,
                )

            provider_template_components = self._template_rendering_pipeline.build(
                context=context,
                evaluated_at=evaluated_at,
            )
            if provider_template_components is None:
                self._raise_rollback(
                    DeliveryPreparationDecision.INDETERMINATE,
                    DeliveryPreparationReason.TEMPLATE_RENDERING_UNAVAILABLE,
                    workspace_id,
                    job_id,
                    evaluated_at=evaluated_at,
                    retryable=True,
                )

            snapshot = self._snapshot_builder.build(
                context=context,
                eligibility_result=eligibility,
                guard_result=guard_result,
                provider_template_components=provider_template_components,
                evaluated_at=evaluated_at,
            )
            if snapshot is None:
                self._raise_rollback(
                    DeliveryPreparationDecision.INDETERMINATE,
                    DeliveryPreparationReason.SNAPSHOT_UNAVAILABLE,
                    workspace_id,
                    job_id,
                    evaluated_at=evaluated_at,
                    retryable=True,
                )
            self._validate_snapshot(snapshot, context)
            return self._persist_preparation(job, snapshot, owner, lock_token)

    def _load_job_for_update(
        self,
        workspace_id: int,
        job_id: int,
        environment: str,
    ) -> ReminderJob | None:
        statement = (
            select(ReminderJob)
            .where(
                ReminderJob.workspace_id == workspace_id,
                ReminderJob.id == job_id,
                ReminderJob.environment == environment,
            )
            .execution_options(populate_existing=True)
        )
        if self._dialect_name() == "postgresql":
            statement = statement.with_for_update()
        return self.db.scalar(statement)

    def _load_canonical_outbox(self, workspace_id: int, job_id: int) -> OutboundMessage | None:
        return self.db.scalar(
            select(OutboundMessage)
            .where(
                OutboundMessage.workspace_id == workspace_id,
                OutboundMessage.reminder_job_id == job_id,
            )
            .execution_options(populate_existing=True)
        )

    def _load_legacy_outbox(self, job: ReminderJob, workspace_id: int) -> OutboundMessage | None:
        if job.outbound_message_id is None:
            return None
        return self.db.scalar(
            select(OutboundMessage)
            .where(
                OutboundMessage.id == job.outbound_message_id,
                OutboundMessage.workspace_id == workspace_id,
            )
            .execution_options(populate_existing=True)
        )

    def _resolve_preexisting(
        self,
        job: ReminderJob,
        canonical: OutboundMessage | None,
        legacy: OutboundMessage | None,
    ) -> DeliveryPreparationResult | None:
        if job.outbound_message_id is not None and legacy is None:
            self._invalid_state(job, DeliveryPreparationReason.OUTBOX_CONFLICT)
        if canonical is not None and legacy is not None and canonical.id != legacy.id:
            self._invalid_state(job, DeliveryPreparationReason.OUTBOX_CONFLICT)
        if canonical is None and legacy is not None:
            self._invalid_state(job, DeliveryPreparationReason.OUTBOX_CONFLICT)
        if canonical is None:
            if job.status == "sent_to_outbox":
                self._invalid_state(job, DeliveryPreparationReason.OUTBOX_CONFLICT)
            return None
        if job.status != "sent_to_outbox" or not self._lease_is_empty(job):
            self._invalid_state(job, DeliveryPreparationReason.OUTBOX_CONFLICT)
        evaluated_at = self._database_now()
        context = self._resolve_context(job, evaluated_at)
        if not self._minimum_existing_outbox_consistent(job, canonical, context):
            self._invalid_state(job, DeliveryPreparationReason.OUTBOX_CONFLICT)
        return self._result(
            DeliveryPreparationDecision.ALREADY_PREPARED,
            DeliveryPreparationReason.ALREADY_PREPARED,
            job.workspace_id,
            job.id,
            outbound_message_id=canonical.id,
            evaluated_at=to_utc(canonical.eligibility_evaluated_at),
        )

    def _resolve_context(
        self,
        job: ReminderJob,
        evaluated_at: datetime,
    ) -> DeliveryPreparationContext:
        context = self._context_resolver.resolve(
            job=job,
            workspace_id=job.workspace_id,
            environment=job.environment,
            evaluated_at=evaluated_at,
        )
        if context is None:
            self._raise_rollback(
                DeliveryPreparationDecision.INDETERMINATE,
                DeliveryPreparationReason.CONTEXT_UNAVAILABLE,
                job.workspace_id,
                job.id,
                evaluated_at=evaluated_at,
                retryable=True,
            )
        self._validate_context(context, job, evaluated_at)
        return context

    def _validate_preparable_status(self, job: ReminderJob) -> DeliveryPreparationResult | None:
        if job.status == "locked":
            return None
        if job.status == "pending":
            return self._result(
                DeliveryPreparationDecision.NOT_PREPARABLE,
                DeliveryPreparationReason.CLAIM_REQUIRED,
                job.workspace_id,
                job.id,
            )
        if job.status == "ready":
            self._invalid_state(job, DeliveryPreparationReason.READY_STATE_INVALID)
        if job.status == "failed":
            return self._result(
                DeliveryPreparationDecision.NOT_PREPARABLE,
                DeliveryPreparationReason.JOB_RECOVERY_NOT_DEFINED,
                job.workspace_id,
                job.id,
            )
        return self._result(
            DeliveryPreparationDecision.NOT_PREPARABLE,
            DeliveryPreparationReason.JOB_TERMINAL,
            job.workspace_id,
            job.id,
        )

    def _validate_initial_ownership(
        self,
        job: ReminderJob,
        owner: str,
        lock_token: str,
        evaluated_at: datetime,
    ) -> None:
        values = (job.locked_at, job.locked_by, job.lock_token, job.lock_expires_at)
        if not all(value is not None for value in values):
            self._invalid_state(job, DeliveryPreparationReason.LEASE_STRUCTURE_INVALID, evaluated_at)
        if (
            not self._valid_datetime(job.locked_at)
            or not self._valid_datetime(job.lock_expires_at)
            or not self._valid_exact_string(job.locked_by)
            or not self._valid_exact_string(job.lock_token)
            or to_utc(job.lock_expires_at) <= to_utc(job.locked_at)
        ):
            self._invalid_state(job, DeliveryPreparationReason.LEASE_STRUCTURE_INVALID, evaluated_at)
        if job.locked_by != owner or job.lock_token != lock_token:
            self._raise_rollback(
                DeliveryPreparationDecision.OWNERSHIP_LOST,
                DeliveryPreparationReason.OWNERSHIP_MISMATCH,
                job.workspace_id,
                job.id,
                evaluated_at=evaluated_at,
                retryable=True,
            )
        if to_utc(job.lock_expires_at) <= evaluated_at:
            self._raise_rollback(
                DeliveryPreparationDecision.OWNERSHIP_LOST,
                DeliveryPreparationReason.LEASE_EXPIRED,
                job.workspace_id,
                job.id,
                evaluated_at=evaluated_at,
                retryable=True,
            )

    def _validate_attempt_state(self, job: ReminderJob) -> None:
        if (
            not self._valid_non_negative_integer(job.attempt_count)
            or not self._valid_positive_integer(job.max_attempts)
            or job.attempt_count > job.max_attempts
            or (job.last_attempt_at is not None and not self._valid_datetime(job.last_attempt_at))
            or (job.next_attempt_at is not None and not self._valid_datetime(job.next_attempt_at))
        ):
            self._invalid_state(job, DeliveryPreparationReason.ATTEMPT_STATE_INVALID)

    def _validate_context(
        self,
        context: object,
        job: ReminderJob,
        evaluated_at: datetime,
    ) -> None:
        if not isinstance(context, DeliveryPreparationContext):
            self._invalid_state(job, DeliveryPreparationReason.CONTEXT_INVALID, evaluated_at)
        expected_ids = (
            (context.workspace_id, job.workspace_id),
            (context.job_id, job.id),
            (context.event_id, job.event_id),
            (context.notification_recipient_id, job.notification_recipient_id),
            (context.reminder_rule_id, job.reminder_rule_id),
        )
        if any(actual != expected for actual, expected in expected_ids):
            self._invalid_state(job, DeliveryPreparationReason.CONTEXT_INVALID, evaluated_at)
        if (
            not self._valid_positive_integer(context.contact_id)
            or context.channel != job.channel
            or context.environment != job.environment
            or context.evaluated_at != evaluated_at
            or not self._is_utc_aware(context.evaluated_at)
            or not isinstance(context.recipient_active, bool)
            or not self._is_utc_aware(context.recipient_updated_at)
            or context.recipient_updated_at > evaluated_at
        ):
            self._invalid_state(job, DeliveryPreparationReason.CONTEXT_INVALID, evaluated_at)
        required_strings = (
            context.destination,
            context.purpose,
            context.recipient_role,
            context.template_provider,
            context.template_key,
            context.template_language,
            context.template_category,
            context.provider_account_reference,
            context.provider_route_key,
        )
        if not all(self._valid_exact_string(value) for value in required_strings):
            self._invalid_state(job, DeliveryPreparationReason.CONTEXT_INVALID, evaluated_at)
        if not self._valid_positive_integer(context.template_version):
            self._invalid_state(job, DeliveryPreparationReason.CONTEXT_INVALID, evaluated_at)
        optional_job_pairs = (
            (context.purpose, job.purpose),
            (context.message_template_id, job.message_template_id),
            (context.template_provider, job.provider),
            (context.provider_account_reference, job.provider_account_reference),
            (context.provider_route_key, job.provider_route_key),
            (context.template_key, job.template_key),
            (context.job_idempotency_key, job.idempotency_key),
        )
        if any(
            actual is not None and expected is not None and actual != expected
            for actual, expected in optional_job_pairs
        ):
            self._invalid_state(job, DeliveryPreparationReason.CONTEXT_INVALID, evaluated_at)
        concrete_bindings = (
            context.message_template_id,
            context.template_content_fingerprint,
            context.provider_template_name,
            context.job_idempotency_key,
            context.destination_normalization_version,
            context.provider_template_id,
            context.rendering_version,
            context.template_variable_schema,
            context.template_component_definitions,
        )
        if any(value is not None for value in concrete_bindings) and (
            not self._valid_positive_integer(context.message_template_id)
            or not self._valid_exact_string(context.template_content_fingerprint)
            or not self._valid_exact_string(context.provider_template_name)
            or not self._valid_exact_string(context.job_idempotency_key)
            or not self._valid_exact_string(context.destination_normalization_version)
            or not self._valid_exact_string(context.provider_template_id)
            or not self._valid_exact_string(context.rendering_version)
            or not isinstance(context.template_variable_schema, Mapping)
            or not isinstance(context.template_component_definitions, tuple)
        ):
            self._invalid_state(job, DeliveryPreparationReason.CONTEXT_INVALID, evaluated_at)

    def _eligibility_context(self, context: DeliveryPreparationContext) -> DeliveryEligibilityContext:
        return DeliveryEligibilityContext(
            workspace_id=context.workspace_id,
            contact_id=context.contact_id,
            channel=context.channel,
            destination=context.destination,
            purpose=context.purpose,
            recipient_role=context.recipient_role,
            environment=context.environment,
            template_provider=context.template_provider,
            template_key=context.template_key,
            template_language=context.template_language,
            template_version=context.template_version,
            template_category=context.template_category,
            provider_account_reference=context.provider_account_reference,
            template_variables=self._declared_template_variables(
                context.template_variable_schema,
                context.template_variables,
            ),
            evaluated_at=context.evaluated_at,
        )

    @staticmethod
    def _declared_template_variables(
        variable_schema: object,
        legacy_variables: Mapping[str, object],
    ) -> Mapping[str, object]:
        if legacy_variables:
            return legacy_variables
        if variable_schema == {}:
            return MappingProxyType({})
        if not isinstance(variable_schema, Mapping) or set(variable_schema) != {
            "header",
            "body",
            "buttons",
        }:
            return MappingProxyType({})

        names: dict[str, object] = {}
        for component_name in ("header", "body", "buttons"):
            declarations = variable_schema[component_name]
            if not isinstance(declarations, tuple):
                return MappingProxyType({})
            expected_position = 1
            for declaration in declarations:
                if (
                    not isinstance(declaration, Mapping)
                    or set(declaration) != {"name", "type", "required", "position"}
                    or not isinstance(declaration["name"], str)
                    or not declaration["name"]
                    or declaration["required"] is not True
                    or declaration["position"] != expected_position
                    or declaration["name"] in names
                ):
                    return MappingProxyType({})
                names[declaration["name"]] = None
                expected_position += 1
        return MappingProxyType(names)

    def _validate_eligibility_result(
        self,
        result: object,
        context: DeliveryPreparationContext,
        evaluated_at: datetime,
    ) -> None:
        if not isinstance(result, DeliveryEligibilityResult):
            self._invalid_state_from_context(context, DeliveryPreparationReason.DEPENDENCY_RESULT_INVALID)
        if (
            not isinstance(result.decision, DeliveryEligibilityDecision)
            or result.workspace_id != context.workspace_id
            or result.channel != context.channel
            or result.purpose != context.purpose
            or result.recipient_role != context.recipient_role
            or result.environment != context.environment
            or result.evaluated_at != evaluated_at
            or not result.reason_codes
            or result.reason_codes[0] is not result.primary_reason
            or evaluated_at - result.evaluated_at > self._eligibility_max_age
        ):
            self._invalid_state_from_context(context, DeliveryPreparationReason.DEPENDENCY_RESULT_INVALID)

    def _validate_guard_result(
        self,
        result: object,
        context: DeliveryPreparationContext,
        evaluated_at: datetime,
    ) -> None:
        if not isinstance(result, DeliveryGuardResult):
            self._invalid_state_from_context(context, DeliveryPreparationReason.DEPENDENCY_RESULT_INVALID)
        if (
            not isinstance(result.decision, DeliveryGuardDecision)
            or result.workspace_id != context.workspace_id
            or result.reminder_job_id != context.job_id
            or result.channel != context.channel
            or result.environment != context.environment
            or result.evaluated_at != evaluated_at
            or not result.reason_codes
            or result.reason_codes[0] is not result.primary_reason
        ):
            self._invalid_state_from_context(context, DeliveryPreparationReason.DEPENDENCY_RESULT_INVALID)

    def _resolve_guard_evidence(
        self,
        context: DeliveryPreparationContext,
        evaluated_at: datetime,
    ) -> DeliveryPreparationGuardEvidence:
        try:
            evidence = self._guard_evidence_resolver.resolve(
                context=context,
                evaluated_at=evaluated_at,
            )
        except Exception:
            self._raise_rollback(
                DeliveryPreparationDecision.INDETERMINATE,
                DeliveryPreparationReason.GUARD_EVIDENCE_UNAVAILABLE,
                context.workspace_id,
                context.job_id,
                evaluated_at=evaluated_at,
                retryable=True,
                suppress_context=True,
            )
        if evidence is None:
            self._raise_rollback(
                DeliveryPreparationDecision.INDETERMINATE,
                DeliveryPreparationReason.GUARD_EVIDENCE_UNAVAILABLE,
                context.workspace_id,
                context.job_id,
                evaluated_at=evaluated_at,
                retryable=True,
            )
        if (
            not isinstance(evidence, DeliveryPreparationGuardEvidence)
            or not self._is_utc_aware(evidence.evaluated_at)
            or evidence.evaluated_at != evaluated_at
        ):
            self._raise_rollback(
                DeliveryPreparationDecision.INDETERMINATE,
                DeliveryPreparationReason.GUARD_EVIDENCE_INVALID,
                context.workspace_id,
                context.job_id,
                evaluated_at=evaluated_at,
                retryable=True,
            )
        return evidence

    def _validate_destination_guard_result(
        self,
        result: object,
        context: DeliveryPreparationContext,
        evaluated_at: datetime,
    ) -> None:
        if not isinstance(result, DestinationGuardResult):
            self._invalid_state_from_context(context, DeliveryPreparationReason.DEPENDENCY_RESULT_INVALID)
        if (
            not isinstance(result.decision, DestinationGuardDecision)
            or result.phase is not DestinationGuardPhase.PREPARATION
            or result.workspace_id != context.workspace_id
            or result.job_id != context.job_id
            or result.notification_recipient_id != context.notification_recipient_id
            or result.outbound_message_id is not None
            or result.channel != context.channel
            or result.environment != context.environment
            or result.evaluated_at != evaluated_at
            or not result.reason_codes
            or result.reason_codes[0] is not result.primary_reason
        ):
            self._invalid_state_from_context(context, DeliveryPreparationReason.DEPENDENCY_RESULT_INVALID)

    def _validate_provider_capability_guard_result(
        self,
        result: object,
        context: DeliveryPreparationContext,
        evaluated_at: datetime,
    ) -> None:
        if not isinstance(result, ProviderCapabilityGuardResult):
            self._invalid_state_from_context(context, DeliveryPreparationReason.DEPENDENCY_RESULT_INVALID)
        if (
            not isinstance(result.decision, ProviderCapabilityGuardDecision)
            or result.phase is not ProviderCapabilityGuardPhase.PREPARATION
            or result.workspace_id != context.workspace_id
            or result.job_id != context.job_id
            or result.outbound_message_id is not None
            or result.channel != context.channel
            or result.environment != context.environment
            or result.provider != context.template_provider
            or result.evaluated_at != evaluated_at
            or not result.reason_codes
            or result.reason_codes[0] is not result.primary_reason
        ):
            self._invalid_state_from_context(context, DeliveryPreparationReason.DEPENDENCY_RESULT_INVALID)

    def _provider_component_types(
        self,
        context: DeliveryPreparationContext,
    ) -> tuple[str, ...]:
        definitions = context.template_component_definitions
        if not isinstance(definitions, tuple) or not definitions:
            return ()
        component_types: list[str] = []
        for definition in definitions:
            if not isinstance(definition, Mapping):
                return ()
            component_type = definition.get("type")
            if (
                not self._valid_exact_string(component_type)
                or component_type in component_types
            ):
                return ()
            component_types.append(component_type)
        return tuple(component_types)

    def _validate_snapshot(
        self,
        snapshot: object,
        context: DeliveryPreparationContext,
    ) -> None:
        if not isinstance(snapshot, PreparedOutboundSnapshot):
            self._invalid_state_from_context(context, DeliveryPreparationReason.SNAPSHOT_INVALID)
        exact_pairs = (
            (snapshot.workspace_id, context.workspace_id),
            (snapshot.reminder_job_id, context.job_id),
            (snapshot.destination, context.destination),
            (snapshot.channel, context.channel),
            (snapshot.environment, context.environment),
            (snapshot.purpose, context.purpose),
            (snapshot.provider, context.template_provider),
            (snapshot.provider_account_reference, context.provider_account_reference),
            (snapshot.provider_route_key, context.provider_route_key),
            (snapshot.eligibility_evaluated_at, context.evaluated_at),
            (snapshot.message_template_id, context.message_template_id),
            (snapshot.template_version, context.template_version if context.message_template_id is not None else None),
            (snapshot.template_content_fingerprint, context.template_content_fingerprint),
            (
                snapshot.idempotency_key,
                self.build_idempotency_key(context.job_idempotency_key)
                if context.job_idempotency_key is not None
                else None,
            ),
        )
        if any(actual != expected for actual, expected in exact_pairs):
            self._invalid_state_from_context(context, DeliveryPreparationReason.SNAPSHOT_INVALID)
        if snapshot.max_attempts != self._dispatch_max_attempts:
            self._invalid_state_from_context(context, DeliveryPreparationReason.SNAPSHOT_INVALID)
        if snapshot.message_type == "text":
            if (
                not self._valid_exact_string(snapshot.body)
                or snapshot.template_name is not None
                or snapshot.template_language is not None
                or snapshot.template_components is not None
                or snapshot.recipient_role is not None
                or snapshot.destination_normalization_version is not None
                or snapshot.provider_template_id is not None
                or snapshot.rendering_version is not None
                or snapshot.rendered_components_fingerprint is not None
            ):
                self._invalid_state_from_context(context, DeliveryPreparationReason.SNAPSHOT_INVALID)
        elif snapshot.message_type == "template":
            if (
                not self._valid_exact_string(snapshot.template_name)
                or (
                    context.provider_template_name is not None
                    and snapshot.template_name != context.provider_template_name
                )
                or snapshot.template_language != context.template_language
                or snapshot.template_components is None
                or snapshot.body is not None
                or snapshot.recipient_role != context.recipient_role
                or snapshot.destination_normalization_version
                != context.destination_normalization_version
                or snapshot.provider_template_id != context.provider_template_id
                or snapshot.rendering_version != context.rendering_version
                or not self._valid_rendered_fingerprint(snapshot.rendered_components_fingerprint)
            ):
                self._invalid_state_from_context(context, DeliveryPreparationReason.SNAPSHOT_INVALID)
        else:
            self._invalid_state_from_context(context, DeliveryPreparationReason.SNAPSHOT_INVALID)

    def _finalize_blocked(
        self,
        job: ReminderJob,
        owner: str,
        lock_token: str,
        evaluated_at: datetime,
        reason: DeliveryPreparationReason,
    ) -> DeliveryPreparationResult:
        self._ensure_outer_transaction_materialized()
        nested = self.db.connection().begin_nested()
        try:
            final_now = self._database_now()
            if not self._conditional_finalize(
                job,
                owner,
                lock_token,
                final_now,
                status="skipped",
                failure_reason=f"delivery_preparation:{reason.value}",
            ):
                nested.rollback()
                self._raise_rollback(
                    DeliveryPreparationDecision.OWNERSHIP_LOST,
                    DeliveryPreparationReason.OWNERSHIP_LOST,
                    job.workspace_id,
                    job.id,
                    evaluated_at=evaluated_at,
                    retryable=True,
                )
            nested.commit()
        except Exception:
            if nested.is_active:
                nested.rollback()
            raise
        return self._result(
            DeliveryPreparationDecision.BLOCKED,
            reason,
            job.workspace_id,
            job.id,
            evaluated_at=evaluated_at,
        )

    def _persist_preparation(
        self,
        job: ReminderJob,
        snapshot: PreparedOutboundSnapshot,
        owner: str,
        lock_token: str,
    ) -> DeliveryPreparationResult:
        idempotency_key = self.build_idempotency_key(job.idempotency_key)
        self._ensure_outer_transaction_materialized()
        nested = self.db.connection().begin_nested()
        try:
            try:
                outbound_message_id = self._insert_outbox(snapshot, idempotency_key)
            except IntegrityError as error:
                nested.rollback()
                if not self._recognized_outbox_unique(error):
                    raise
                return self._reconcile_after_conflict(job, snapshot, idempotency_key, owner, lock_token)

            if outbound_message_id is None:
                nested.rollback()
                return self._reconcile_after_conflict(job, snapshot, idempotency_key, owner, lock_token)

            final_now = self._database_now()
            if not self._conditional_finalize(
                job,
                owner,
                lock_token,
                final_now,
                status="sent_to_outbox",
                failure_reason=None,
            ):
                nested.rollback()
                self._raise_rollback(
                    DeliveryPreparationDecision.OWNERSHIP_LOST,
                    DeliveryPreparationReason.OWNERSHIP_LOST,
                    job.workspace_id,
                    job.id,
                    evaluated_at=snapshot.eligibility_evaluated_at,
                    retryable=True,
                )
            nested.commit()
        except Exception:
            if nested.is_active:
                nested.rollback()
            raise
        return self._result(
            DeliveryPreparationDecision.PREPARED,
            DeliveryPreparationReason.PREPARED,
            job.workspace_id,
            job.id,
            outbound_message_id=outbound_message_id,
            evaluated_at=snapshot.eligibility_evaluated_at,
        )

    def _insert_outbox(
        self,
        snapshot: PreparedOutboundSnapshot,
        idempotency_key: str,
    ) -> int | None:
        values = self._outbox_values(snapshot, idempotency_key)
        dialect = self._dialect_name()
        if dialect == "postgresql":
            from sqlalchemy.dialects.postgresql import insert as dialect_insert
        elif dialect == "sqlite":
            from sqlalchemy.dialects.sqlite import insert as dialect_insert
        else:
            statement = insert(OutboundMessage).values(**values).returning(OutboundMessage.id)
            return self.db.scalar(statement)
        statement = (
            dialect_insert(OutboundMessage)
            .values(**values)
            .on_conflict_do_nothing(index_elements=[OutboundMessage.reminder_job_id])
            .returning(OutboundMessage.id)
        )
        return self.db.scalar(statement)

    def _reconcile_after_conflict(
        self,
        job: ReminderJob,
        snapshot: PreparedOutboundSnapshot,
        idempotency_key: str,
        owner: str,
        lock_token: str,
    ) -> DeliveryPreparationResult:
        existing = self._load_canonical_outbox(job.workspace_id, job.id)
        if existing is None or not self._outbox_matches(existing, snapshot, idempotency_key):
            self._invalid_state(job, DeliveryPreparationReason.OUTBOX_CONFLICT, snapshot.eligibility_evaluated_at)
        self._ensure_outer_transaction_materialized()
        nested = self.db.connection().begin_nested()
        try:
            final_now = self._database_now()
            if not self._conditional_finalize(
                job,
                owner,
                lock_token,
                final_now,
                status="sent_to_outbox",
                failure_reason=None,
            ):
                nested.rollback()
                self._raise_rollback(
                    DeliveryPreparationDecision.OWNERSHIP_LOST,
                    DeliveryPreparationReason.OWNERSHIP_LOST,
                    job.workspace_id,
                    job.id,
                    evaluated_at=snapshot.eligibility_evaluated_at,
                    retryable=True,
                )
            nested.commit()
        except Exception:
            if nested.is_active:
                nested.rollback()
            raise
        return self._result(
            DeliveryPreparationDecision.ALREADY_PREPARED,
            DeliveryPreparationReason.ALREADY_PREPARED,
            job.workspace_id,
            job.id,
            outbound_message_id=existing.id,
            evaluated_at=snapshot.eligibility_evaluated_at,
            reconciled_existing_outbox=True,
        )

    def _conditional_finalize(
        self,
        job: ReminderJob,
        owner: str,
        lock_token: str,
        final_now: datetime,
        *,
        status: str,
        failure_reason: str | None,
    ) -> bool:
        statement = (
            update(ReminderJob)
            .where(
                ReminderJob.workspace_id == job.workspace_id,
                ReminderJob.id == job.id,
                ReminderJob.environment == job.environment,
                ReminderJob.status == "locked",
                ReminderJob.locked_at.is_not(None),
                ReminderJob.locked_by == owner,
                ReminderJob.lock_token == lock_token,
                ReminderJob.lock_expires_at.is_not(None),
                ReminderJob.lock_expires_at > ReminderJob.locked_at,
                ReminderJob.lock_expires_at > final_now,
            )
            .values(
                status=status,
                locked_at=None,
                locked_by=None,
                lock_token=None,
                lock_expires_at=None,
                failure_reason=failure_reason,
            )
            .returning(ReminderJob.id)
            .execution_options(synchronize_session=False)
        )
        return self.db.scalar(statement) == job.id

    def _minimum_existing_outbox_consistent(
        self,
        job: ReminderJob,
        outbound: OutboundMessage,
        context: DeliveryPreparationContext,
    ) -> bool:
        base_consistent = (
            outbound.workspace_id == job.workspace_id
            and outbound.reminder_job_id == job.id
            and outbound.workspace_id == context.workspace_id
            and outbound.reminder_job_id == context.job_id
            and outbound.environment == context.environment
            and outbound.channel == context.channel
            and outbound.idempotency_key == self.build_idempotency_key(job.idempotency_key)
            and outbound.destination == context.destination
            and outbound.purpose == context.purpose
            and outbound.provider == context.template_provider
            and outbound.provider_account_reference == context.provider_account_reference
            and outbound.provider_route_key == context.provider_route_key
            and self._valid_datetime(outbound.eligibility_evaluated_at)
            and outbound.user_id is None
            and outbound.reminder_id is None
            and outbound.phone_number is None
            and outbound.raw_payload is None
            and outbound.max_attempts == self._dispatch_max_attempts
            and self._valid_non_negative_integer(outbound.attempt_count)
        )
        if not base_consistent:
            return False
        if context.message_template_id is None:
            return (
                outbound.message_template_id is None
                and outbound.template_version is None
                and outbound.template_content_fingerprint is None
                and self._valid_outbox_message_snapshot(outbound)
            )
        return (
            outbound.message_template_id == context.message_template_id
            and outbound.template_version == context.template_version
            and outbound.template_content_fingerprint == context.template_content_fingerprint
            and outbound.message_type == "template"
            and outbound.body is None
            and outbound.template_name == context.provider_template_name
            and outbound.template_language == context.template_language
            and outbound.recipient_role == context.recipient_role
            and outbound.destination_normalization_version == context.destination_normalization_version
            and outbound.provider_template_id == context.provider_template_id
            and outbound.rendering_version == context.rendering_version
            and isinstance(outbound.template_components, list)
            and bool(outbound.template_components)
            and self._valid_rendered_fingerprint(outbound.rendered_components_fingerprint)
            and outbound.rendered_components_fingerprint
            == self._persisted_components_fingerprint(outbound, context)
        )

    @staticmethod
    def _persisted_components_fingerprint(
        outbound: OutboundMessage,
        context: DeliveryPreparationContext,
    ) -> str | None:
        if not isinstance(outbound.template_components, list):
            return None
        canonical_components = []
        try:
            for component in outbound.template_components:
                if not isinstance(component, dict) or set(component) != {"type", "parameters"}:
                    return None
                parameters = component["parameters"]
                if not isinstance(parameters, list) or not parameters:
                    return None
                canonical_parameters = []
                for parameter in parameters:
                    if not isinstance(parameter, dict) or set(parameter) != {
                        "position",
                        "value_type",
                        "value",
                    }:
                        return None
                    canonical_parameters.append(
                        {
                            "parameter_type": parameter["value_type"],
                            "position": parameter["position"],
                            "value": parameter["value"],
                        }
                    )
                canonical_components.append(
                    {
                        "component_type": component["type"],
                        "parameters": canonical_parameters,
                    }
                )
            material = {
                "components": canonical_components,
                "components_contract_version": "restricted-components-v1",
                "language": context.template_language,
                "provider": context.template_provider,
                "provider_template_id": context.provider_template_id,
                "provider_template_name": context.provider_template_name,
                "rendering_version": context.rendering_version,
                "template_content_fingerprint": context.template_content_fingerprint,
                "template_version": context.template_version,
            }
            canonical_json = json.dumps(
                material,
                ensure_ascii=False,
                sort_keys=True,
                separators=(",", ":"),
                allow_nan=False,
            )
            return sha256(canonical_json.encode("utf-8")).hexdigest()
        except (TypeError, ValueError, UnicodeEncodeError):
            return None

    def _outbox_matches(
        self,
        outbound: OutboundMessage,
        snapshot: PreparedOutboundSnapshot,
        idempotency_key: str,
    ) -> bool:
        expected = self._outbox_values(snapshot, idempotency_key)
        return all(
            getattr(outbound, key) == value
            for key, value in expected.items()
            if key not in {"next_attempt_at"}
        ) and to_utc(outbound.next_attempt_at) == snapshot.eligibility_evaluated_at

    def _outbox_values(
        self,
        snapshot: PreparedOutboundSnapshot,
        idempotency_key: str,
    ) -> dict[str, object]:
        components = None
        if snapshot.template_components is not None:
            thawed = _thaw_json(snapshot.template_components)
            if not isinstance(thawed, list):
                raise ValueError("Template components must thaw to a JSON array.")
            components = thawed
        return {
            "user_id": None,
            "reminder_id": None,
            "workspace_id": snapshot.workspace_id,
            "reminder_job_id": snapshot.reminder_job_id,
            "phone_number": None,
            "destination": snapshot.destination,
            "channel": snapshot.channel,
            "environment": snapshot.environment,
            "purpose": snapshot.purpose,
            "provider": snapshot.provider,
            "provider_account_reference": snapshot.provider_account_reference,
            "provider_route_key": snapshot.provider_route_key,
            "recipient_role": snapshot.recipient_role,
            "destination_normalization_version": snapshot.destination_normalization_version,
            "eligibility_evaluated_at": snapshot.eligibility_evaluated_at,
            "message_type": snapshot.message_type,
            "body": snapshot.body,
            "template_name": snapshot.template_name,
            "template_language": snapshot.template_language,
            "message_template_id": snapshot.message_template_id,
            "template_version": snapshot.template_version,
            "template_content_fingerprint": snapshot.template_content_fingerprint,
            "provider_template_id": snapshot.provider_template_id,
            "rendering_version": snapshot.rendering_version,
            "rendered_components_fingerprint": snapshot.rendered_components_fingerprint,
            "template_components": components,
            "status": "pending",
            "attempt_count": 0,
            "max_attempts": snapshot.max_attempts,
            "next_attempt_at": snapshot.eligibility_evaluated_at,
            "last_error": None,
            "provider_message_id": None,
            "idempotency_key": idempotency_key,
            "raw_payload": None,
        }

    def _valid_outbox_message_snapshot(self, outbound: OutboundMessage) -> bool:
        if outbound.message_type == "text":
            return (
                self._valid_exact_string(outbound.body)
                and outbound.template_name is None
                and outbound.template_language is None
                and outbound.template_components is None
            )
        if outbound.message_type == "template":
            return (
                self._valid_exact_string(outbound.template_name)
                and self._valid_exact_string(outbound.template_language)
                and isinstance(outbound.template_components, list)
            )
        return False

    @staticmethod
    def _valid_rendered_fingerprint(value: object) -> bool:
        return (
            isinstance(value, str)
            and len(value) == 64
            and all(character in "0123456789abcdef" for character in value)
        )

    def _database_now(self) -> datetime:
        if self._dialect_name() == "postgresql":
            value = self.db.scalar(select(func.clock_timestamp()))
            if not isinstance(value, datetime):
                raise RuntimeError("PostgreSQL did not return a database timestamp.")
            return to_utc(value)
        value = self._sqlite_clock()
        if not self._is_aware(value):
            raise ValueError("SQLite clock must return a timezone-aware datetime.")
        return to_utc(value)

    def _ensure_outer_transaction_materialized(self) -> None:
        if self._dialect_name() != "sqlite":
            return
        connection = self.db.connection()
        driver_connection = connection.connection.driver_connection
        if not driver_connection.in_transaction:
            connection.exec_driver_sql("BEGIN")

    def _dialect_name(self) -> str:
        return self.db.get_bind().dialect.name

    @staticmethod
    def build_idempotency_key(job_idempotency_key: str) -> str:
        return build_delivery_idempotency_key(job_idempotency_key)

    def _recognized_outbox_unique(self, error: IntegrityError) -> bool:
        constraint = getattr(getattr(error.orig, "diag", None), "constraint_name", None)
        if constraint in {
            "uq_outbound_messages_reminder_job_id",
            "uq_outbound_messages_idempotency_key",
        }:
            return True
        message = str(error.orig).lower()
        return "unique" in message and (
            "outbound_messages.reminder_job_id" in message
            or "outbound_messages.idempotency_key" in message
        )

    def _invalid_state(
        self,
        job: ReminderJob,
        reason: DeliveryPreparationReason,
        evaluated_at: datetime | None = None,
    ) -> None:
        self._raise_rollback(
            DeliveryPreparationDecision.INVALID_STATE,
            reason,
            job.workspace_id,
            job.id,
            evaluated_at=evaluated_at,
        )

    def _invalid_state_from_context(
        self,
        context: DeliveryPreparationContext,
        reason: DeliveryPreparationReason,
        *,
        suppress_context: bool = False,
    ) -> None:
        self._raise_rollback(
            DeliveryPreparationDecision.INVALID_STATE,
            reason,
            context.workspace_id,
            context.job_id,
            evaluated_at=context.evaluated_at,
            suppress_context=suppress_context,
        )

    def _raise_rollback(
        self,
        disposition: DeliveryPreparationDecision,
        reason: DeliveryPreparationReason,
        workspace_id: int,
        job_id: int,
        *,
        evaluated_at: datetime | None = None,
        retryable: bool = False,
        suppress_context: bool = False,
    ) -> None:
        error = DeliveryPreparationRollbackRequired(
            self._result(
                disposition,
                reason,
                workspace_id,
                job_id,
                evaluated_at=evaluated_at,
                retryable=retryable,
            )
        )
        if suppress_context:
            raise error from None
        raise error

    def _result(
        self,
        disposition: DeliveryPreparationDecision,
        reason: DeliveryPreparationReason,
        workspace_id: int,
        job_id: int,
        *,
        outbound_message_id: int | None = None,
        evaluated_at: datetime | None = None,
        retryable: bool = False,
        reconciled_existing_outbox: bool = False,
    ) -> DeliveryPreparationResult:
        return DeliveryPreparationResult(
            disposition=disposition,
            primary_reason=reason,
            reason_codes=(reason,),
            workspace_id=workspace_id,
            job_id=job_id,
            outbound_message_id=outbound_message_id,
            evaluated_at=evaluated_at,
            retryable=retryable,
            reconciled_existing_outbox=reconciled_existing_outbox,
        )

    def _validate_positive_id(self, value: object, label: str) -> int:
        if not self._valid_positive_integer(value):
            raise ValueError(f"{label} must be a positive integer.")
        return value

    def _validate_environment(self, value: object) -> str:
        if not isinstance(value, str) or value != value.strip() or value not in ALLOWED_PREPARATION_ENVIRONMENTS:
            raise ValueError("Invalid environment.")
        return value

    def _validate_owner(self, value: object) -> str:
        if not isinstance(value, str):
            raise ValueError("Owner must be a string.")
        normalized = value.strip()
        if not normalized:
            raise ValueError("Owner is required.")
        if normalized != value or len(normalized) > MAX_OWNER_LENGTH:
            raise ValueError("Owner must be an exact string of at most 255 characters.")
        return normalized

    def _validate_token(self, value: object) -> str:
        if not isinstance(value, str) or not value or value != value.strip():
            raise ValueError("Lock token must be a canonical UUID v4 string.")
        try:
            parsed = UUID(value)
        except (TypeError, ValueError, AttributeError) as error:
            raise ValueError("Lock token must be a canonical UUID v4 string.") from error
        if parsed.version != 4 or str(parsed) != value:
            raise ValueError("Lock token must be a canonical UUID v4 string.")
        return value

    def _lease_is_empty(self, job: ReminderJob) -> bool:
        return all(
            value is None
            for value in (job.locked_at, job.locked_by, job.lock_token, job.lock_expires_at)
        )

    def _is_utc_aware(self, value: object) -> bool:
        return self._is_aware(value) and value.utcoffset() == timedelta(0)

    def _is_aware(self, value: object) -> bool:
        return isinstance(value, datetime) and value.tzinfo is not None and value.utcoffset() is not None

    def _valid_datetime(self, value: object) -> bool:
        return self._is_aware(value)

    def _valid_exact_string(self, value: object) -> bool:
        return isinstance(value, str) and bool(value) and value == value.strip()

    def _valid_positive_integer(self, value: object) -> bool:
        return isinstance(value, int) and not isinstance(value, bool) and value > 0

    def _valid_non_negative_integer(self, value: object) -> bool:
        return isinstance(value, int) and not isinstance(value, bool) and value >= 0
