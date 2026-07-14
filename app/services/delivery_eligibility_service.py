"""Read-only composition of the four mandatory delivery eligibility guards."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from types import MappingProxyType

from app.services.channel_policy_guard import (
    ChannelPolicyContext,
    ChannelPolicyDecision,
    ChannelPolicyGuard,
    ChannelPolicyReason,
    ChannelPolicyResult,
)
from app.services.channel_policy_service import (
    ALLOWED_CHANNELS,
    ALLOWED_ENVIRONMENTS,
    ALLOWED_RECIPIENT_ROLES,
)
from app.services.consent_guard import (
    ConsentGuard,
    ConsentGuardContext,
    ConsentGuardDecision,
    ConsentGuardReason,
    ConsentGuardResult,
)
from app.services.consent_log_service import ConsentState
from app.services.message_template_service import ALLOWED_CATEGORIES, ALLOWED_PROVIDERS
from app.services.opt_out_guard import (
    OptOutGuard,
    OptOutGuardContext,
    OptOutGuardDecision,
    OptOutGuardReason,
    OptOutGuardResult,
)
from app.services.opt_out_service import OptOutState
from app.services.template_guard import (
    TemplateGuard,
    TemplateGuardContext,
    TemplateGuardDecision,
    TemplateGuardReason,
    TemplateGuardResult,
)
from app.utils.datetime_utils import now_utc, to_utc


class DeliveryEligibilityDecision(str, Enum):
    """A domain eligibility decision, never an operational send authorization."""

    ELIGIBLE = "eligible"
    NOT_ELIGIBLE = "not_eligible"
    INDETERMINATE = "indeterminate"


class DeliveryEligibilityReason(str, Enum):
    """Stable aggregate reasons in their documented canonical order."""

    ALL_REQUIRED_GUARDRAILS_SATISFIED = "all_required_guardrails_satisfied"
    OPT_OUT_BLOCKED = "opt_out_blocked"
    CONSENT_NOT_SATISFIED = "consent_not_satisfied"
    CHANNEL_POLICY_NOT_ALLOWED = "channel_policy_not_allowed"
    TEMPLATE_INELIGIBLE = "template_ineligible"
    OPT_OUT_INDETERMINATE = "opt_out_indeterminate"
    CONSENT_INDETERMINATE = "consent_indeterminate"
    CHANNEL_POLICY_INDETERMINATE = "channel_policy_indeterminate"
    TEMPLATE_INDETERMINATE = "template_indeterminate"
    CONTEXT_MISMATCH = "context_mismatch"
    GUARD_RESULT_INVALID = "guard_result_invalid"


@dataclass(frozen=True)
class _PurposeMapping:
    consent_type: str
    opt_out_scope: str


_PURPOSE_MAPPINGS: Mapping[str, _PurposeMapping] = MappingProxyType(
    {
        "appointment_reminder": _PurposeMapping("reminder", "reminder"),
        "appointment_confirmation": _PurposeMapping("confirmation", "transactional"),
        "reschedule": _PurposeMapping("transactional", "transactional"),
        "follow_up": _PurposeMapping("support", "transactional"),
        "marketing_campaign": _PurposeMapping("marketing", "marketing"),
    }
)


def _empty_variables() -> Mapping[str, object]:
    return MappingProxyType({})


@dataclass(frozen=True)
class DeliveryEligibilityContext:
    """One canonical context used to derive every guard context internally.

    ``follow_up`` is accepted only as the caller's explicit declaration that
    the communication was already classified as operational or care-related.
    Commercial cases must use ``marketing_campaign``.
    """

    workspace_id: int
    contact_id: int
    channel: str
    destination: str
    purpose: str
    recipient_role: str
    environment: str
    template_provider: str
    template_key: str
    template_language: str
    template_version: int
    template_category: str
    provider_account_reference: str
    template_variables: Mapping[str, object] = field(default_factory=_empty_variables)
    evaluated_at: datetime | None = None

    def __post_init__(self) -> None:
        if isinstance(self.template_variables, Mapping):
            object.__setattr__(
                self,
                "template_variables",
                MappingProxyType(dict(self.template_variables)),
            )


@dataclass(frozen=True)
class GuardDecisionSummary:
    """A minimized guard decision without destination or full guard state."""

    decision: str
    reason: str
    reference_id: int | None = None
    reference_version: int | None = None


@dataclass(frozen=True)
class DeliveryEligibilityResult:
    """A read-only domain result that does not authorize or perform delivery."""

    decision: DeliveryEligibilityDecision
    primary_reason: DeliveryEligibilityReason
    reason_codes: tuple[DeliveryEligibilityReason, ...]
    evaluated_at: datetime
    workspace_id: int
    channel: str
    purpose: str
    recipient_role: str
    environment: str
    opt_out_summary: GuardDecisionSummary
    consent_summary: GuardDecisionSummary
    channel_policy_summary: GuardDecisionSummary
    template_summary: GuardDecisionSummary


class _GuardOutcome(str, Enum):
    POSITIVE = "positive"
    NEGATIVE = "negative"
    INDETERMINATE = "indeterminate"
    INVALID = "invalid"


@dataclass(frozen=True)
class _ValidatedGuardResult:
    outcome: _GuardOutcome
    summary: GuardDecisionSummary
    reasons: tuple[DeliveryEligibilityReason, ...]


@dataclass(frozen=True)
class _ValidatedContext:
    destination: str
    evaluated_at: datetime
    purpose_mapping: _PurposeMapping


_REASON_ORDER = {
    reason: index
    for index, reason in enumerate(
        (
            DeliveryEligibilityReason.OPT_OUT_BLOCKED,
            DeliveryEligibilityReason.CONSENT_NOT_SATISFIED,
            DeliveryEligibilityReason.CHANNEL_POLICY_NOT_ALLOWED,
            DeliveryEligibilityReason.TEMPLATE_INELIGIBLE,
            DeliveryEligibilityReason.OPT_OUT_INDETERMINATE,
            DeliveryEligibilityReason.CONSENT_INDETERMINATE,
            DeliveryEligibilityReason.CHANNEL_POLICY_INDETERMINATE,
            DeliveryEligibilityReason.TEMPLATE_INDETERMINATE,
            DeliveryEligibilityReason.CONTEXT_MISMATCH,
            DeliveryEligibilityReason.GUARD_RESULT_INVALID,
        )
    )
}


class DeliveryEligibilityService:
    """Compose all mandatory guards without persistence or external effects.

    The caller must construct the four guards over the same SQLAlchemy session
    and read-only transaction. A positive result is eligibility only; it does
    not create a job or outbox record and does not call a provider.
    """

    def __init__(
        self,
        opt_out_guard: OptOutGuard,
        consent_guard: ConsentGuard,
        channel_policy_guard: ChannelPolicyGuard,
        template_guard: TemplateGuard,
    ):
        self._opt_out_guard = self._require_guard(opt_out_guard, "OptOutGuard")
        self._consent_guard = self._require_guard(consent_guard, "ConsentGuard")
        self._channel_policy_guard = self._require_guard(channel_policy_guard, "ChannelPolicyGuard")
        self._template_guard = self._require_guard(template_guard, "TemplateGuard")

    def evaluate(self, context: DeliveryEligibilityContext) -> DeliveryEligibilityResult:
        """Evaluate the four guards once in canonical order and aggregate them."""
        validated = self._validate_context(context)
        evaluated_at = validated.evaluated_at
        purpose_mapping = validated.purpose_mapping

        opt_out_result = self._opt_out_guard.evaluate(
            OptOutGuardContext(
                workspace_id=context.workspace_id,
                contact_id=context.contact_id,
                channel=context.channel,
                destination=validated.destination,
                scope=purpose_mapping.opt_out_scope,
                evaluated_at=evaluated_at,
            )
        )
        consent_result = self._consent_guard.evaluate(
            ConsentGuardContext(
                workspace_id=context.workspace_id,
                contact_id=context.contact_id,
                channel=context.channel,
                destination=validated.destination,
                consent_type=purpose_mapping.consent_type,
                evaluated_at=evaluated_at,
            )
        )
        channel_policy_result = self._channel_policy_guard.evaluate(
            ChannelPolicyContext(
                workspace_id=context.workspace_id,
                channel=context.channel,
                purpose=context.purpose,
                recipient_role=context.recipient_role,
                environment=context.environment,
                evaluated_at=evaluated_at,
            )
        )
        template_result = self._template_guard.evaluate(
            TemplateGuardContext(
                workspace_id=context.workspace_id,
                channel=context.channel,
                provider=context.template_provider,
                template_key=context.template_key,
                language=context.template_language,
                version=context.template_version,
                category=context.template_category,
                purpose=context.purpose,
                environment=context.environment,
                provider_account_reference=context.provider_account_reference,
                variables=context.template_variables,
                evaluated_at=evaluated_at,
            )
        )

        validated_results = (
            self._validate_opt_out_result(opt_out_result, purpose_mapping.opt_out_scope, evaluated_at),
            self._validate_consent_result(consent_result, purpose_mapping.consent_type, evaluated_at),
            self._validate_channel_policy_result(channel_policy_result, context, evaluated_at),
            self._validate_template_result(template_result, evaluated_at),
        )
        decision, reasons = self._aggregate(validated_results)

        return DeliveryEligibilityResult(
            decision=decision,
            primary_reason=reasons[0],
            reason_codes=reasons,
            evaluated_at=evaluated_at,
            workspace_id=context.workspace_id,
            channel=context.channel,
            purpose=context.purpose,
            recipient_role=context.recipient_role,
            environment=context.environment,
            opt_out_summary=validated_results[0].summary,
            consent_summary=validated_results[1].summary,
            channel_policy_summary=validated_results[2].summary,
            template_summary=validated_results[3].summary,
        )

    def _validate_context(self, context: DeliveryEligibilityContext) -> _ValidatedContext:
        if not isinstance(context, DeliveryEligibilityContext):
            raise ValueError("Context must be a DeliveryEligibilityContext.")
        self._validate_positive_id(context.workspace_id, "Workspace id")
        self._validate_positive_id(context.contact_id, "Contact id")
        self._validate_exact_domain_value(context.channel, ALLOWED_CHANNELS, "channel")
        purpose_mapping = self._validate_purpose(context.purpose)
        self._validate_exact_domain_value(context.recipient_role, ALLOWED_RECIPIENT_ROLES - {"all"}, "recipient role")
        self._validate_exact_domain_value(context.environment, ALLOWED_ENVIRONMENTS, "environment")
        self._validate_exact_domain_value(context.template_provider, ALLOWED_PROVIDERS, "template provider")
        self._validate_exact_string(context.template_key, "Template key")
        self._validate_exact_string(context.template_language, "Template language")
        self._validate_positive_id(context.template_version, "Template version")
        self._validate_exact_domain_value(context.template_category, ALLOWED_CATEGORIES, "template category")
        self._validate_exact_string(context.provider_account_reference, "Provider account reference")
        self._validate_template_variables(context.template_variables)

        if not isinstance(context.destination, str) or not context.destination.strip():
            raise ValueError("Destination is required.")
        destination = context.destination.strip()

        evaluated_at = now_utc() if context.evaluated_at is None else context.evaluated_at
        if not isinstance(evaluated_at, datetime) or evaluated_at.tzinfo is None or evaluated_at.utcoffset() is None:
            raise ValueError("Evaluated at must be timezone-aware.")
        evaluated_at = to_utc(evaluated_at)
        return _ValidatedContext(destination, evaluated_at, purpose_mapping)

    def _validate_opt_out_result(
        self,
        result: object,
        expected_scope: str,
        evaluated_at: datetime,
    ) -> _ValidatedGuardResult:
        if not isinstance(result, OptOutGuardResult):
            return self._invalid_guard_result()
        if not isinstance(result.decision, OptOutGuardDecision) or not isinstance(result.reason, OptOutGuardReason):
            return self._invalid_guard_result()
        if not self._reason_matches_opt_out_decision(result.decision, result.reason):
            return self._invalid_guard_result(result.decision.value, result.reason.value)
        if (
            not self._valid_result_datetime(result.evaluated_at)
            or not isinstance(result.exact_scope_state, OptOutState)
            or not isinstance(result.all_scope_state, OptOutState)
        ):
            return self._invalid_guard_result(result.decision.value, result.reason.value)
        if result.evaluated_at != evaluated_at or result.exact_scope != expected_scope:
            return self._context_mismatch(result.decision.value, result.reason.value)
        if result.decision is OptOutGuardDecision.BLOCKED:
            return self._normal_result(
                _GuardOutcome.NEGATIVE,
                result.decision.value,
                result.reason.value,
                DeliveryEligibilityReason.OPT_OUT_BLOCKED,
            )
        if result.decision is OptOutGuardDecision.INDETERMINATE:
            return self._normal_result(
                _GuardOutcome.INDETERMINATE,
                result.decision.value,
                result.reason.value,
                DeliveryEligibilityReason.OPT_OUT_INDETERMINATE,
            )
        return self._normal_result(_GuardOutcome.POSITIVE, result.decision.value, result.reason.value)

    def _validate_consent_result(
        self,
        result: object,
        expected_consent_type: str,
        evaluated_at: datetime,
    ) -> _ValidatedGuardResult:
        if not isinstance(result, ConsentGuardResult):
            return self._invalid_guard_result()
        if not isinstance(result.decision, ConsentGuardDecision) or not isinstance(result.reason, ConsentGuardReason):
            return self._invalid_guard_result()
        if not self._reason_matches_consent_decision(result.decision, result.reason):
            return self._invalid_guard_result(result.decision.value, result.reason.value)
        if not self._valid_result_datetime(result.evaluated_at) or not isinstance(result.state, ConsentState):
            return self._invalid_guard_result(result.decision.value, result.reason.value)
        if not self._state_matches_consent_reason(result.reason, result.state):
            return self._invalid_guard_result(result.decision.value, result.reason.value)
        if result.evaluated_at != evaluated_at or result.consent_type != expected_consent_type:
            return self._context_mismatch(result.decision.value, result.reason.value)
        if result.decision is ConsentGuardDecision.NOT_SATISFIED:
            return self._normal_result(
                _GuardOutcome.NEGATIVE,
                result.decision.value,
                result.reason.value,
                DeliveryEligibilityReason.CONSENT_NOT_SATISFIED,
            )
        if result.decision is ConsentGuardDecision.INDETERMINATE:
            return self._normal_result(
                _GuardOutcome.INDETERMINATE,
                result.decision.value,
                result.reason.value,
                DeliveryEligibilityReason.CONSENT_INDETERMINATE,
            )
        return self._normal_result(_GuardOutcome.POSITIVE, result.decision.value, result.reason.value)

    def _validate_channel_policy_result(
        self,
        result: object,
        context: DeliveryEligibilityContext,
        evaluated_at: datetime,
    ) -> _ValidatedGuardResult:
        if not isinstance(result, ChannelPolicyResult):
            return self._invalid_guard_result()
        if not isinstance(result.decision, ChannelPolicyDecision) or not isinstance(result.reason, ChannelPolicyReason):
            return self._invalid_guard_result()
        if not self._reason_matches_channel_policy_decision(result.decision, result.reason):
            return self._invalid_guard_result(result.decision.value, result.reason.value)
        if not self._valid_result_datetime(result.evaluated_at) or not self._valid_optional_positive_id(
            result.matched_rule_id
        ):
            return self._invalid_guard_result(result.decision.value, result.reason.value)
        expected_dimensions = (
            evaluated_at,
            context.channel,
            context.purpose,
            context.recipient_role,
            context.environment,
        )
        actual_dimensions = (
            result.evaluated_at,
            result.channel,
            result.purpose,
            result.recipient_role,
            result.environment,
        )
        if actual_dimensions != expected_dimensions:
            return self._context_mismatch(
                result.decision.value,
                result.reason.value,
                reference_id=result.matched_rule_id,
            )
        if result.decision is ChannelPolicyDecision.ALLOWED and result.matched_rule_id is None:
            return self._invalid_guard_result(result.decision.value, result.reason.value)
        if result.reason is ChannelPolicyReason.CHANNEL_POLICY_DENIED and result.matched_rule_id is None:
            return self._invalid_guard_result(result.decision.value, result.reason.value)
        if result.reason in {ChannelPolicyReason.NO_MATCHING_POLICY, ChannelPolicyReason.STATE_INDETERMINATE} and (
            result.matched_rule_id is not None
        ):
            return self._invalid_guard_result(result.decision.value, result.reason.value)
        if result.decision is ChannelPolicyDecision.NOT_ALLOWED:
            return self._normal_result(
                _GuardOutcome.NEGATIVE,
                result.decision.value,
                result.reason.value,
                DeliveryEligibilityReason.CHANNEL_POLICY_NOT_ALLOWED,
                reference_id=result.matched_rule_id,
            )
        if result.decision is ChannelPolicyDecision.INDETERMINATE:
            return self._normal_result(
                _GuardOutcome.INDETERMINATE,
                result.decision.value,
                result.reason.value,
                DeliveryEligibilityReason.CHANNEL_POLICY_INDETERMINATE,
                reference_id=result.matched_rule_id,
            )
        return self._normal_result(
            _GuardOutcome.POSITIVE,
            result.decision.value,
            result.reason.value,
            reference_id=result.matched_rule_id,
        )

    def _validate_template_result(
        self,
        result: object,
        evaluated_at: datetime,
    ) -> _ValidatedGuardResult:
        if not isinstance(result, TemplateGuardResult):
            return self._invalid_guard_result()
        if not isinstance(result.decision, TemplateGuardDecision) or not isinstance(result.reason, TemplateGuardReason):
            return self._invalid_guard_result()
        if not self._reason_matches_template_decision(result.decision, result.reason):
            return self._invalid_guard_result(result.decision.value, result.reason.value)
        if (
            not self._valid_result_datetime(result.evaluated_at)
            or not self._valid_optional_positive_id(result.template_id)
            or not self._valid_optional_positive_id(result.template_version)
        ):
            return self._invalid_guard_result(result.decision.value, result.reason.value)
        if result.evaluated_at != evaluated_at:
            return self._context_mismatch(
                result.decision.value,
                result.reason.value,
                reference_id=result.template_id,
                reference_version=result.template_version,
            )
        if result.reason is TemplateGuardReason.TEMPLATE_NOT_FOUND and (
            result.template_id is not None or result.template_version is not None
        ):
            return self._invalid_guard_result(result.decision.value, result.reason.value)
        if result.reason is not TemplateGuardReason.TEMPLATE_NOT_FOUND and (
            result.template_id is None or result.template_version is None
        ):
            return self._invalid_guard_result(result.decision.value, result.reason.value)
        if result.decision is TemplateGuardDecision.INELIGIBLE:
            return self._normal_result(
                _GuardOutcome.NEGATIVE,
                result.decision.value,
                result.reason.value,
                DeliveryEligibilityReason.TEMPLATE_INELIGIBLE,
                reference_id=result.template_id,
                reference_version=result.template_version,
            )
        if result.decision is TemplateGuardDecision.INDETERMINATE:
            return self._normal_result(
                _GuardOutcome.INDETERMINATE,
                result.decision.value,
                result.reason.value,
                DeliveryEligibilityReason.TEMPLATE_INDETERMINATE,
                reference_id=result.template_id,
                reference_version=result.template_version,
            )
        return self._normal_result(
            _GuardOutcome.POSITIVE,
            result.decision.value,
            result.reason.value,
            reference_id=result.template_id,
            reference_version=result.template_version,
        )

    def _aggregate(
        self,
        results: tuple[_ValidatedGuardResult, ...],
    ) -> tuple[DeliveryEligibilityDecision, tuple[DeliveryEligibilityReason, ...]]:
        outcomes = {result.outcome for result in results}
        if outcomes == {_GuardOutcome.POSITIVE}:
            success = DeliveryEligibilityReason.ALL_REQUIRED_GUARDRAILS_SATISFIED
            return DeliveryEligibilityDecision.ELIGIBLE, (success,)

        reasons = tuple(
            sorted(
                {reason for result in results for reason in result.reasons},
                key=_REASON_ORDER.__getitem__,
            )
        )
        if _GuardOutcome.NEGATIVE in outcomes:
            return DeliveryEligibilityDecision.NOT_ELIGIBLE, reasons
        return DeliveryEligibilityDecision.INDETERMINATE, reasons

    def _normal_result(
        self,
        outcome: _GuardOutcome,
        decision: str,
        reason: str,
        aggregate_reason: DeliveryEligibilityReason | None = None,
        *,
        reference_id: int | None = None,
        reference_version: int | None = None,
    ) -> _ValidatedGuardResult:
        reasons = () if aggregate_reason is None else (aggregate_reason,)
        return _ValidatedGuardResult(
            outcome,
            GuardDecisionSummary(decision, reason, reference_id, reference_version),
            reasons,
        )

    def _context_mismatch(
        self,
        decision: str,
        reason: str,
        *,
        reference_id: int | None = None,
        reference_version: int | None = None,
    ) -> _ValidatedGuardResult:
        return _ValidatedGuardResult(
            _GuardOutcome.INVALID,
            GuardDecisionSummary(decision, reason, reference_id, reference_version),
            (DeliveryEligibilityReason.CONTEXT_MISMATCH,),
        )

    def _invalid_guard_result(
        self,
        decision: str = "indeterminate",
        reason: str = "guard_result_invalid",
    ) -> _ValidatedGuardResult:
        return _ValidatedGuardResult(
            _GuardOutcome.INVALID,
            GuardDecisionSummary(decision, reason),
            (DeliveryEligibilityReason.GUARD_RESULT_INVALID,),
        )

    def _validate_purpose(self, purpose: object) -> _PurposeMapping:
        if not isinstance(purpose, str) or not purpose or purpose != purpose.strip():
            raise ValueError("Purpose must have an approved eligibility mapping.")
        mapping = _PURPOSE_MAPPINGS.get(purpose)
        if mapping is None:
            raise ValueError("Purpose must have an approved eligibility mapping.")
        return mapping

    def _validate_exact_domain_value(self, value: object, allowed: set[str], label: str) -> None:
        if not isinstance(value, str) or value != value.strip() or value not in allowed:
            raise ValueError(f"Invalid {label}.")

    def _validate_exact_string(self, value: object, label: str) -> None:
        if not isinstance(value, str) or not value or value != value.strip():
            raise ValueError(f"{label} must be a non-empty exact string.")

    def _validate_positive_id(self, value: object, label: str) -> None:
        if not isinstance(value, int) or isinstance(value, bool) or value < 1:
            raise ValueError(f"{label} must be a positive integer.")

    def _validate_template_variables(self, variables: object) -> None:
        if not isinstance(variables, Mapping):
            raise ValueError("Template variables must be a mapping.")
        for name in variables:
            if not isinstance(name, str) or not name or name != name.strip():
                raise ValueError("Template variable names must be non-empty exact strings.")

    def _require_guard(self, guard: object, label: str):
        if guard is None or not callable(getattr(guard, "evaluate", None)):
            raise ValueError(f"{label} is required.")
        return guard

    def _valid_result_datetime(self, value: object) -> bool:
        return isinstance(value, datetime) and value.tzinfo is not None and value.utcoffset() is not None

    def _valid_optional_positive_id(self, value: object) -> bool:
        return value is None or (isinstance(value, int) and not isinstance(value, bool) and value > 0)

    def _reason_matches_opt_out_decision(
        self,
        decision: OptOutGuardDecision,
        reason: OptOutGuardReason,
    ) -> bool:
        allowed = {
            OptOutGuardDecision.BLOCKED: {
                OptOutGuardReason.EXACT_SCOPE_OPTED_OUT,
                OptOutGuardReason.ALL_SCOPE_OPTED_OUT,
            },
            OptOutGuardDecision.NOT_BLOCKED: {
                OptOutGuardReason.EXACT_SCOPE_RESUBSCRIBED,
                OptOutGuardReason.ALL_SCOPE_RESUBSCRIBED,
                OptOutGuardReason.NO_ACTIVE_OPT_OUT,
            },
            OptOutGuardDecision.INDETERMINATE: {OptOutGuardReason.STATE_INDETERMINATE},
        }
        return reason in allowed[decision]

    def _reason_matches_consent_decision(
        self,
        decision: ConsentGuardDecision,
        reason: ConsentGuardReason,
    ) -> bool:
        allowed = {
            ConsentGuardDecision.SATISFIED: {ConsentGuardReason.CONSENT_GRANTED},
            ConsentGuardDecision.NOT_SATISFIED: {
                ConsentGuardReason.CONSENT_REVOKED,
                ConsentGuardReason.CONSENT_EXPIRED,
                ConsentGuardReason.CONSENT_UNKNOWN,
            },
            ConsentGuardDecision.INDETERMINATE: {ConsentGuardReason.STATE_INDETERMINATE},
        }
        return reason in allowed[decision]

    def _reason_matches_channel_policy_decision(
        self,
        decision: ChannelPolicyDecision,
        reason: ChannelPolicyReason,
    ) -> bool:
        allowed = {
            ChannelPolicyDecision.ALLOWED: {ChannelPolicyReason.CHANNEL_POLICY_ALLOWED},
            ChannelPolicyDecision.NOT_ALLOWED: {
                ChannelPolicyReason.CHANNEL_POLICY_DENIED,
                ChannelPolicyReason.NO_MATCHING_POLICY,
            },
            ChannelPolicyDecision.INDETERMINATE: {ChannelPolicyReason.STATE_INDETERMINATE},
        }
        return reason in allowed[decision]

    def _reason_matches_template_decision(
        self,
        decision: TemplateGuardDecision,
        reason: TemplateGuardReason,
    ) -> bool:
        indeterminate = {
            TemplateGuardReason.PROVIDER_STATUS_UNKNOWN,
            TemplateGuardReason.PROVIDER_STATUS_PENDING,
            TemplateGuardReason.PROVIDER_STATUS_NEVER_SYNCED,
            TemplateGuardReason.PROVIDER_STATUS_STALE,
            TemplateGuardReason.VARIABLE_SCHEMA_INVALID,
        }
        if decision is TemplateGuardDecision.ELIGIBLE:
            return reason is TemplateGuardReason.TEMPLATE_ELIGIBLE
        if decision is TemplateGuardDecision.INDETERMINATE:
            return reason in indeterminate
        return reason is not TemplateGuardReason.TEMPLATE_ELIGIBLE and reason not in indeterminate

    def _state_matches_consent_reason(self, reason: ConsentGuardReason, state: ConsentState) -> bool:
        expected = {
            ConsentGuardReason.CONSENT_GRANTED: ConsentState.GRANTED,
            ConsentGuardReason.CONSENT_REVOKED: ConsentState.REVOKED,
            ConsentGuardReason.CONSENT_EXPIRED: ConsentState.EXPIRED,
            ConsentGuardReason.CONSENT_UNKNOWN: ConsentState.UNKNOWN,
            ConsentGuardReason.STATE_INDETERMINATE: ConsentState.UNKNOWN,
        }
        return state is expected[reason]
