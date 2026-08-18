"""Pure construction of immutable delivery preparation snapshots."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime
from enum import Enum

from app.services.delivery_eligibility_service import (
    DeliveryEligibilityDecision,
    DeliveryEligibilityReason,
    DeliveryEligibilityResult,
)
from app.services.delivery_guard import (
    DeliveryGuardDecision,
    DeliveryGuardReason,
    DeliveryGuardResult,
)
from app.services.delivery_preparation_service import (
    DeliveryPreparationContext,
    PreparedOutboundSnapshot,
    build_delivery_idempotency_key,
)
from app.services.provider_template_component_builder import ProviderTemplateComponents


class DeliveryPreparationSnapshotReason(str, Enum):
    CONTEXT_INVALID = "context_invalid"
    CONTEXT_INCOMPLETE = "context_incomplete"
    ELIGIBILITY_NOT_POSITIVE = "eligibility_not_positive"
    ELIGIBILITY_INDETERMINATE = "eligibility_indeterminate"
    ELIGIBILITY_RESULT_INVALID = "eligibility_result_invalid"
    GUARD_NOT_PASSED = "guard_not_passed"
    GUARD_INDETERMINATE = "guard_indeterminate"
    GUARD_RESULT_INVALID = "guard_result_invalid"
    EVALUATED_AT_MISMATCH = "evaluated_at_mismatch"
    WORKSPACE_BINDING_INVALID = "workspace_binding_invalid"
    JOB_BINDING_INVALID = "job_binding_invalid"
    DESTINATION_MISSING = "destination_missing"
    PURPOSE_MISSING = "purpose_missing"
    TEMPLATE_IDENTITY_MISSING = "template_identity_missing"
    TEMPLATE_VERSION_INVALID = "template_version_invalid"
    TEMPLATE_FINGERPRINT_MISSING = "template_fingerprint_missing"
    PROVIDER_BINDING_MISSING = "provider_binding_missing"
    IDEMPOTENCY_SEED_INVALID = "idempotency_seed_invalid"
    UNSUPPORTED_SNAPSHOT_FIELD = "unsupported_snapshot_field"
    PROVIDER_COMPONENTS_INVALID = "provider_components_invalid"


class DeliveryPreparationSnapshotError(ValueError):
    """Expected fail-closed snapshot error without operational values."""

    def __init__(self, reason: DeliveryPreparationSnapshotReason):
        self.reason = reason
        self.retryable = False
        super().__init__(f"Delivery preparation snapshot rejected: {reason.value}.")


@dataclass(frozen=True)
class DeliveryPreparationSnapshotBuilder:
    """Build one deterministic outbox snapshot without external effects."""

    max_attempts: int

    def __post_init__(self) -> None:
        if not self._positive_integer(self.max_attempts):
            raise ValueError("Snapshot max attempts must be a positive integer.")

    def build(
        self,
        *,
        context: DeliveryPreparationContext,
        eligibility_result: DeliveryEligibilityResult,
        guard_result: DeliveryGuardResult,
        provider_template_components: ProviderTemplateComponents,
        evaluated_at: datetime,
    ) -> PreparedOutboundSnapshot:
        self._validate_evaluated_at(evaluated_at)
        self._validate_context(context, evaluated_at)
        self._validate_eligibility(eligibility_result, context, evaluated_at)
        self._validate_guard(guard_result, context, evaluated_at)
        self._validate_provider_components(provider_template_components, context)

        if context.template_variables:
            self._fail(DeliveryPreparationSnapshotReason.UNSUPPORTED_SNAPSHOT_FIELD)

        serialized_components = tuple(
            {
                "type": component.component_type.value,
                "parameters": [
                    {
                        "position": parameter.position,
                        "value_type": parameter.parameter_type,
                        "value": parameter.value,
                    }
                    for parameter in component.parameters
                ],
            }
            for component in provider_template_components.components
        )

        return PreparedOutboundSnapshot(
            workspace_id=context.workspace_id,
            reminder_job_id=context.job_id,
            destination=context.destination,
            channel=context.channel,
            environment=context.environment,
            purpose=context.purpose,
            provider=context.template_provider,
            provider_account_reference=context.provider_account_reference,
            provider_route_key=context.provider_route_key,
            eligibility_evaluated_at=evaluated_at,
            message_type="template",
            body=None,
            template_name=context.provider_template_name,
            template_language=context.template_language,
            template_components=serialized_components,
            max_attempts=self.max_attempts,
            message_template_id=context.message_template_id,
            template_version=context.template_version,
            template_content_fingerprint=context.template_content_fingerprint,
            idempotency_key=build_delivery_idempotency_key(context.job_idempotency_key),
            recipient_role=context.recipient_role,
            destination_normalization_version=context.destination_normalization_version,
            provider_template_id=context.provider_template_id,
            rendering_version=context.rendering_version,
            rendered_components_fingerprint=(
                provider_template_components.rendered_components_fingerprint
            ),
        )

    def _validate_context(self, context: object, evaluated_at: datetime) -> None:
        if not isinstance(context, DeliveryPreparationContext):
            self._fail(DeliveryPreparationSnapshotReason.CONTEXT_INVALID)
        if not self._positive_integer(context.workspace_id):
            self._fail(DeliveryPreparationSnapshotReason.WORKSPACE_BINDING_INVALID)
        if not all(
            self._positive_integer(value)
            for value in (
                context.job_id,
                context.event_id,
                context.notification_recipient_id,
                context.reminder_rule_id,
                context.contact_id,
            )
        ):
            self._fail(DeliveryPreparationSnapshotReason.JOB_BINDING_INVALID)
        if context.evaluated_at != evaluated_at or not self._aware_datetime(context.evaluated_at):
            self._fail(DeliveryPreparationSnapshotReason.EVALUATED_AT_MISMATCH)
        if not self._exact_string(context.destination):
            self._fail(DeliveryPreparationSnapshotReason.DESTINATION_MISSING)
        if not self._exact_string(context.purpose):
            self._fail(DeliveryPreparationSnapshotReason.PURPOSE_MISSING)
        if not all(
            self._exact_string(value)
            for value in (
                context.channel,
                context.environment,
                context.recipient_role,
                context.template_key,
                context.template_language,
                context.template_category,
                context.destination_normalization_version,
                context.provider_template_id,
                context.rendering_version,
            )
        ):
            self._fail(DeliveryPreparationSnapshotReason.CONTEXT_INCOMPLETE)
        if not self._positive_integer(context.message_template_id) or not self._exact_string(
            context.provider_template_name
        ):
            self._fail(DeliveryPreparationSnapshotReason.TEMPLATE_IDENTITY_MISSING)
        if not self._positive_integer(context.template_version):
            self._fail(DeliveryPreparationSnapshotReason.TEMPLATE_VERSION_INVALID)
        if not self._exact_string(context.template_content_fingerprint):
            self._fail(DeliveryPreparationSnapshotReason.TEMPLATE_FINGERPRINT_MISSING)
        if not all(
            self._exact_string(value)
            for value in (
                context.template_provider,
                context.provider_account_reference,
                context.provider_route_key,
            )
        ):
            self._fail(DeliveryPreparationSnapshotReason.PROVIDER_BINDING_MISSING)
        if not self._exact_string(context.job_idempotency_key):
            self._fail(DeliveryPreparationSnapshotReason.IDEMPOTENCY_SEED_INVALID)
        if not isinstance(context.template_variables, Mapping):
            self._fail(DeliveryPreparationSnapshotReason.CONTEXT_INVALID)
        if not isinstance(context.template_variable_schema, Mapping) or not isinstance(
            context.template_component_definitions,
            tuple,
        ):
            self._fail(DeliveryPreparationSnapshotReason.CONTEXT_INCOMPLETE)

    def _validate_provider_components(
        self,
        result: object,
        context: DeliveryPreparationContext,
    ) -> None:
        if not isinstance(result, ProviderTemplateComponents):
            self._fail(DeliveryPreparationSnapshotReason.PROVIDER_COMPONENTS_INVALID)
        expected = (
            (result.internal_message_template_id, context.message_template_id),
            (result.provider, context.template_provider),
            (result.provider_template_name, context.provider_template_name),
            (result.provider_template_id, context.provider_template_id),
            (result.language, context.template_language),
            (result.template_version, context.template_version),
            (result.template_content_fingerprint, context.template_content_fingerprint),
            (result.rendering_version, context.rendering_version),
        )
        if any(actual != required for actual, required in expected) or not result.components:
            self._fail(DeliveryPreparationSnapshotReason.PROVIDER_COMPONENTS_INVALID)
        fingerprint = result.rendered_components_fingerprint
        if (
            not isinstance(fingerprint, str)
            or len(fingerprint) != 64
            or any(character not in "0123456789abcdef" for character in fingerprint)
        ):
            self._fail(DeliveryPreparationSnapshotReason.PROVIDER_COMPONENTS_INVALID)

    def _validate_eligibility(
        self,
        result: object,
        context: DeliveryPreparationContext,
        evaluated_at: datetime,
    ) -> None:
        if not isinstance(result, DeliveryEligibilityResult):
            self._fail(DeliveryPreparationSnapshotReason.ELIGIBILITY_RESULT_INVALID)
        if result.decision is DeliveryEligibilityDecision.INDETERMINATE:
            self._fail(DeliveryPreparationSnapshotReason.ELIGIBILITY_INDETERMINATE)
        if result.decision is not DeliveryEligibilityDecision.ELIGIBLE:
            self._fail(DeliveryPreparationSnapshotReason.ELIGIBILITY_NOT_POSITIVE)
        if (
            result.primary_reason is not DeliveryEligibilityReason.ALL_REQUIRED_GUARDRAILS_SATISFIED
            or not result.reason_codes
            or result.reason_codes[0] is not result.primary_reason
            or result.workspace_id != context.workspace_id
            or result.channel != context.channel
            or result.purpose != context.purpose
            or result.recipient_role != context.recipient_role
            or result.environment != context.environment
        ):
            self._fail(DeliveryPreparationSnapshotReason.ELIGIBILITY_RESULT_INVALID)
        if result.evaluated_at != evaluated_at or not self._aware_datetime(result.evaluated_at):
            self._fail(DeliveryPreparationSnapshotReason.EVALUATED_AT_MISMATCH)

    def _validate_guard(
        self,
        result: object,
        context: DeliveryPreparationContext,
        evaluated_at: datetime,
    ) -> None:
        if not isinstance(result, DeliveryGuardResult):
            self._fail(DeliveryPreparationSnapshotReason.GUARD_RESULT_INVALID)
        if result.decision is DeliveryGuardDecision.INDETERMINATE:
            self._fail(DeliveryPreparationSnapshotReason.GUARD_INDETERMINATE)
        if result.decision is not DeliveryGuardDecision.PASSED:
            self._fail(DeliveryPreparationSnapshotReason.GUARD_NOT_PASSED)
        if (
            result.primary_reason is not DeliveryGuardReason.ALL_OPERATIONAL_CHECKS_PASSED
            or not result.reason_codes
            or result.reason_codes[0] is not result.primary_reason
            or result.workspace_id != context.workspace_id
            or result.reminder_job_id != context.job_id
            or result.channel != context.channel
            or result.environment != context.environment
        ):
            self._fail(DeliveryPreparationSnapshotReason.GUARD_RESULT_INVALID)
        if result.evaluated_at != evaluated_at or not self._aware_datetime(result.evaluated_at):
            self._fail(DeliveryPreparationSnapshotReason.EVALUATED_AT_MISMATCH)

    def _validate_evaluated_at(self, evaluated_at: object) -> None:
        if not self._aware_datetime(evaluated_at):
            self._fail(DeliveryPreparationSnapshotReason.EVALUATED_AT_MISMATCH)

    @staticmethod
    def _positive_integer(value: object) -> bool:
        return isinstance(value, int) and not isinstance(value, bool) and value > 0

    @staticmethod
    def _exact_string(value: object) -> bool:
        return isinstance(value, str) and bool(value) and value == value.strip()

    @staticmethod
    def _aware_datetime(value: object) -> bool:
        return isinstance(value, datetime) and value.tzinfo is not None and value.utcoffset() is not None

    @staticmethod
    def _fail(reason: DeliveryPreparationSnapshotReason) -> None:
        raise DeliveryPreparationSnapshotError(reason)
