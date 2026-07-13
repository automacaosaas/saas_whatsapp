"""Read-only compatibility checks for the internal message template catalog."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
from types import MappingProxyType
from typing import Mapping

from app.services.message_template_service import (
    ALLOWED_CATEGORIES,
    ALLOWED_CHANNELS,
    ALLOWED_ENVIRONMENTS,
    ALLOWED_PROVIDERS,
    ALLOWED_PURPOSES,
    MessageTemplateService,
)
from app.utils.datetime_utils import now_utc


class TemplateGuardDecision(str, Enum):
    """A compatibility decision for the template catalog only."""

    ELIGIBLE = "eligible"
    INELIGIBLE = "ineligible"
    INDETERMINATE = "indeterminate"


class TemplateGuardReason(str, Enum):
    """Stable, non-sensitive reasons returned by :class:`TemplateGuard`."""

    TEMPLATE_ELIGIBLE = "template_eligible"
    TEMPLATE_NOT_FOUND = "template_not_found"
    TEMPLATE_DRAFT = "template_draft"
    TEMPLATE_PAUSED = "template_paused"
    TEMPLATE_DISABLED = "template_disabled"
    TEMPLATE_ARCHIVED = "template_archived"
    PROVIDER_STATUS_UNKNOWN = "provider_status_unknown"
    PROVIDER_STATUS_PENDING = "provider_status_pending"
    PROVIDER_STATUS_REJECTED = "provider_status_rejected"
    PROVIDER_STATUS_PAUSED = "provider_status_paused"
    PROVIDER_STATUS_DISABLED = "provider_status_disabled"
    PROVIDER_STATUS_DELETED = "provider_status_deleted"
    PROVIDER_STATUS_NEVER_SYNCED = "provider_status_never_synced"
    PROVIDER_STATUS_STALE = "provider_status_stale"
    TEMPLATE_NOT_YET_VALID = "template_not_yet_valid"
    TEMPLATE_EXPIRED = "template_expired"
    CATEGORY_MISMATCH = "category_mismatch"
    PURPOSE_MISMATCH = "purpose_mismatch"
    VARIABLE_SCHEMA_INVALID = "variable_schema_invalid"
    REQUIRED_VARIABLE_MISSING = "required_variable_missing"
    UNEXPECTED_VARIABLE = "unexpected_variable"
    UNEXPECTED_VARIABLES = "unexpected_variables"


@dataclass(frozen=True)
class TemplateGuardContext:
    """Exact template scope and structural variable names for one evaluation."""

    workspace_id: int
    channel: str
    provider: str
    template_key: str
    language: str
    version: int
    category: str
    purpose: str
    environment: str
    provider_account_reference: str
    variables: Mapping[str, object] = field(default_factory=dict)
    evaluated_at: datetime | None = None


@dataclass(frozen=True)
class TemplateGuardResult:
    """Template-level compatibility result; it never authorizes full delivery."""

    decision: TemplateGuardDecision
    reason: TemplateGuardReason
    evaluated_at: datetime
    template_id: int | None
    template_version: int | None
    details: Mapping[str, object] | None = None


class TemplateGuard:
    """Evaluate only the internal catalog and last known provider template state.

    A favorable decision is template-level compatibility, not complete delivery
    authorization. The guard does not render, write data, call providers, or
    evaluate consent, opt-out, jobs, or outbox records.
    """

    def __init__(self, template_service: MessageTemplateService, *, provider_status_max_age: timedelta):
        if not isinstance(provider_status_max_age, timedelta) or provider_status_max_age <= timedelta(0):
            raise ValueError("Provider status max age must be a positive timedelta.")
        self.template_service = template_service
        self.provider_status_max_age = provider_status_max_age

    def evaluate(self, context: TemplateGuardContext) -> TemplateGuardResult:
        """Return a deterministic, read-only template compatibility decision."""
        evaluated_at = self._validate_context(context)
        try:
            template = self.template_service.get_template_by_identity(
                workspace_id=context.workspace_id,
                channel=context.channel,
                provider=context.provider,
                template_key=context.template_key,
                language=context.language,
                version=context.version,
                environment=context.environment,
                provider_account_reference=context.provider_account_reference,
            )
        except ValueError:
            template = None

        if template is None:
            return self._result(
                TemplateGuardDecision.INELIGIBLE,
                TemplateGuardReason.TEMPLATE_NOT_FOUND,
                evaluated_at,
            )

        internal_result = self._evaluate_internal_status(template.internal_status, template.id, template.version, evaluated_at)
        if internal_result is not None:
            return internal_result

        provider_result = self._evaluate_provider_status(template.provider_status, template.id, template.version, evaluated_at)
        if provider_result is not None:
            return provider_result

        if template.last_synced_at is None:
            return self._result(
                TemplateGuardDecision.INDETERMINATE,
                TemplateGuardReason.PROVIDER_STATUS_NEVER_SYNCED,
                evaluated_at,
                template.id,
                template.version,
            )
        self._validate_aware_datetime(template.last_synced_at, "Template last synced at")
        if evaluated_at - template.last_synced_at > self.provider_status_max_age:
            return self._result(
                TemplateGuardDecision.INDETERMINATE,
                TemplateGuardReason.PROVIDER_STATUS_STALE,
                evaluated_at,
                template.id,
                template.version,
            )

        if template.valid_from is not None:
            self._validate_aware_datetime(template.valid_from, "Template valid from")
            if evaluated_at < template.valid_from:
                return self._result(
                    TemplateGuardDecision.INELIGIBLE,
                    TemplateGuardReason.TEMPLATE_NOT_YET_VALID,
                    evaluated_at,
                    template.id,
                    template.version,
                )
        if template.valid_until is not None:
            self._validate_aware_datetime(template.valid_until, "Template valid until")
            if evaluated_at > template.valid_until:
                return self._result(
                    TemplateGuardDecision.INELIGIBLE,
                    TemplateGuardReason.TEMPLATE_EXPIRED,
                    evaluated_at,
                    template.id,
                    template.version,
                )

        if template.category != context.category:
            return self._result(
                TemplateGuardDecision.INELIGIBLE,
                TemplateGuardReason.CATEGORY_MISMATCH,
                evaluated_at,
                template.id,
                template.version,
            )
        if template.purpose != context.purpose:
            return self._result(
                TemplateGuardDecision.INELIGIBLE,
                TemplateGuardReason.PURPOSE_MISMATCH,
                evaluated_at,
                template.id,
                template.version,
            )

        variables_result = self._evaluate_variables(
            template.variable_schema,
            context.variables,
            template.id,
            template.version,
            evaluated_at,
        )
        if variables_result is not None:
            return variables_result

        return self._result(
            TemplateGuardDecision.ELIGIBLE,
            TemplateGuardReason.TEMPLATE_ELIGIBLE,
            evaluated_at,
            template.id,
            template.version,
            details={"scope": "template"},
        )

    def _validate_context(self, context: TemplateGuardContext) -> datetime:
        if not isinstance(context, TemplateGuardContext):
            raise ValueError("Context must be a TemplateGuardContext.")
        if not isinstance(context.workspace_id, int) or isinstance(context.workspace_id, bool) or context.workspace_id < 1:
            raise ValueError("Workspace id must be a positive integer.")
        self._validate_domain_value(context.channel, ALLOWED_CHANNELS, "channel")
        self._validate_domain_value(context.provider, ALLOWED_PROVIDERS, "provider")
        self._validate_required_string(context.template_key, "Template key")
        self._validate_required_string(context.language, "Language")
        if not isinstance(context.version, int) or isinstance(context.version, bool) or context.version < 1:
            raise ValueError("Version must be a positive integer.")
        self._validate_domain_value(context.category, ALLOWED_CATEGORIES, "category")
        self._validate_domain_value(context.purpose, ALLOWED_PURPOSES, "purpose")
        self._validate_domain_value(context.environment, ALLOWED_ENVIRONMENTS, "environment")
        self._validate_required_string(context.provider_account_reference, "Provider account reference")
        if not isinstance(context.variables, Mapping):
            raise ValueError("Variables must be a mapping.")

        evaluated_at = now_utc() if context.evaluated_at is None else context.evaluated_at
        self._validate_aware_datetime(evaluated_at, "Evaluated at")
        return evaluated_at

    def _evaluate_internal_status(
        self,
        status: str,
        template_id: int,
        template_version: int,
        evaluated_at: datetime,
    ) -> TemplateGuardResult | None:
        reasons = {
            "draft": TemplateGuardReason.TEMPLATE_DRAFT,
            "paused": TemplateGuardReason.TEMPLATE_PAUSED,
            "disabled": TemplateGuardReason.TEMPLATE_DISABLED,
            "archived": TemplateGuardReason.TEMPLATE_ARCHIVED,
        }
        if status == "active":
            return None
        return self._result(
            TemplateGuardDecision.INELIGIBLE,
            reasons.get(status, TemplateGuardReason.TEMPLATE_DRAFT),
            evaluated_at,
            template_id,
            template_version,
        )

    def _evaluate_provider_status(
        self,
        status: str,
        template_id: int,
        template_version: int,
        evaluated_at: datetime,
    ) -> TemplateGuardResult | None:
        indeterminate_reasons = {
            "unknown": TemplateGuardReason.PROVIDER_STATUS_UNKNOWN,
            "pending": TemplateGuardReason.PROVIDER_STATUS_PENDING,
        }
        ineligible_reasons = {
            "rejected": TemplateGuardReason.PROVIDER_STATUS_REJECTED,
            "paused": TemplateGuardReason.PROVIDER_STATUS_PAUSED,
            "disabled": TemplateGuardReason.PROVIDER_STATUS_DISABLED,
            "deleted": TemplateGuardReason.PROVIDER_STATUS_DELETED,
        }
        if status == "approved":
            return None
        if status in indeterminate_reasons:
            decision = TemplateGuardDecision.INDETERMINATE
            reason = indeterminate_reasons[status]
        else:
            decision = TemplateGuardDecision.INELIGIBLE
            reason = ineligible_reasons.get(status, TemplateGuardReason.PROVIDER_STATUS_UNKNOWN)
        return self._result(decision, reason, evaluated_at, template_id, template_version)

    def _evaluate_variables(
        self,
        variable_schema: object,
        variables: Mapping[str, object],
        template_id: int,
        template_version: int,
        evaluated_at: datetime,
    ) -> TemplateGuardResult | None:
        if variable_schema is None or variable_schema == {}:
            if variables:
                return self._result(
                    TemplateGuardDecision.INELIGIBLE,
                    TemplateGuardReason.UNEXPECTED_VARIABLES,
                    evaluated_at,
                    template_id,
                    template_version,
                    details={"unexpected_variable_names": tuple(sorted(map(str, variables.keys())))},
                )
            return None
        if not isinstance(variable_schema, dict):
            return self._result(
                TemplateGuardDecision.INDETERMINATE,
                TemplateGuardReason.VARIABLE_SCHEMA_INVALID,
                evaluated_at,
                template_id,
                template_version,
            )

        required_names: set[str] = set()
        allowed_names: set[str] = set()
        for component in variable_schema.values():
            if not isinstance(component, list):
                return self._invalid_schema_result(template_id, template_version, evaluated_at)
            for item in component:
                if not isinstance(item, dict):
                    return self._invalid_schema_result(template_id, template_version, evaluated_at)
                name = item.get("name")
                if not isinstance(name, str) or not name.strip():
                    return self._invalid_schema_result(template_id, template_version, evaluated_at)
                normalized_name = name.strip()
                if normalized_name in allowed_names:
                    return self._invalid_schema_result(template_id, template_version, evaluated_at)
                required = item.get("required", False)
                if not isinstance(required, bool):
                    return self._invalid_schema_result(template_id, template_version, evaluated_at)
                allowed_names.add(normalized_name)
                if required:
                    required_names.add(normalized_name)

        supplied_names = set(variables.keys())
        missing_names = required_names - supplied_names
        if missing_names:
            return self._result(
                TemplateGuardDecision.INELIGIBLE,
                TemplateGuardReason.REQUIRED_VARIABLE_MISSING,
                evaluated_at,
                template_id,
                template_version,
                details={"missing_variable_names": tuple(sorted(missing_names))},
            )
        unexpected_names = supplied_names - allowed_names
        if unexpected_names:
            return self._result(
                TemplateGuardDecision.INELIGIBLE,
                TemplateGuardReason.UNEXPECTED_VARIABLE,
                evaluated_at,
                template_id,
                template_version,
                details={"unexpected_variable_names": tuple(sorted(map(str, unexpected_names)))},
            )
        return None

    def _invalid_schema_result(
        self,
        template_id: int,
        template_version: int,
        evaluated_at: datetime,
    ) -> TemplateGuardResult:
        return self._result(
            TemplateGuardDecision.INDETERMINATE,
            TemplateGuardReason.VARIABLE_SCHEMA_INVALID,
            evaluated_at,
            template_id,
            template_version,
        )

    def _result(
        self,
        decision: TemplateGuardDecision,
        reason: TemplateGuardReason,
        evaluated_at: datetime,
        template_id: int | None = None,
        template_version: int | None = None,
        details: Mapping[str, object] | None = None,
    ) -> TemplateGuardResult:
        safe_details = MappingProxyType(dict(details)) if details is not None else None
        return TemplateGuardResult(decision, reason, evaluated_at, template_id, template_version, safe_details)

    def _validate_domain_value(self, value: str, allowed_values: set[str], label: str) -> None:
        if value not in allowed_values:
            raise ValueError(f"Invalid {label}.")

    def _validate_required_string(self, value: str, label: str) -> None:
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"{label} must be a non-empty string.")

    def _validate_aware_datetime(self, value: datetime, label: str) -> None:
        if not isinstance(value, datetime) or value.tzinfo is None or value.utcoffset() is None:
            raise ValueError(f"{label} must be timezone-aware.")
