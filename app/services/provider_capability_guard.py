"""Pure provider capability validation for preparation and send decisions."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from enum import Enum
import unicodedata


PROVIDER_CAPABILITY_VERSION = "meta-whatsapp-template-v1"
PROVIDER_READINESS_SOURCE_VERSION = "provider-readiness-v1"
PROVIDER_KILL_SWITCH_VERSION = "provider-kill-switch-v1"
PROVIDER_FEATURE_FLAG_VERSION = "provider-feature-flag-v1"
PROVIDER_RATE_STATE_VERSION = "provider-rate-readiness-v1"
WHATSAPP_CHANNEL = "whatsapp"
META_PROVIDER = "meta"
TEMPLATE_MESSAGE_TYPE = "template"
SUPPORTED_LANGUAGE = "pt_BR"
SUPPORTED_RENDERING_VERSION = "restricted-components-v1"

PREPARATION_CAPABILITY_MAX_AGE = timedelta(minutes=5)
SEND_CAPABILITY_MAX_AGE = timedelta(seconds=30)
PREPARATION_SWITCH_MAX_AGE = timedelta(seconds=30)
SEND_SWITCH_MAX_AGE = timedelta(seconds=5)
PREPARATION_RATE_MAX_AGE = timedelta(seconds=30)
SEND_RATE_MAX_AGE = timedelta(seconds=10)

_KNOWN_ENVIRONMENTS = frozenset({"development", "staging", "production"})
_COMPONENT_ORDER = {"header": 0, "body": 1}


class ProviderCapabilityGuardPhase(str, Enum):
    PREPARATION = "preparation"
    SEND = "send"


class ProviderCapabilityGuardDecision(str, Enum):
    PASSED = "passed"
    BLOCKED = "blocked"
    INDETERMINATE = "indeterminate"


class ProviderCapabilityGuardReason(str, Enum):
    PROVIDER_CAPABILITY_ALLOWED = "provider_capability_allowed"
    PROVIDER_UNSUPPORTED = "provider_unsupported"
    PROVIDER_ACCOUNT_REFERENCE_MISSING = "provider_account_reference_missing"
    PROVIDER_ROUTE_MISSING = "provider_route_missing"
    PROVIDER_TEMPLATE_IDENTITY_INCOMPLETE = "provider_template_identity_incomplete"
    PROVIDER_LANGUAGE_UNSUPPORTED = "provider_language_unsupported"
    PROVIDER_RENDERING_VERSION_UNSUPPORTED = "provider_rendering_version_unsupported"
    PROVIDER_COMPONENT_TYPE_UNSUPPORTED = "provider_component_type_unsupported"
    PROVIDER_MESSAGE_TYPE_UNSUPPORTED = "provider_message_type_unsupported"
    PROVIDER_ENVIRONMENT_NOT_ALLOWED = "provider_environment_not_allowed"
    PROVIDER_CROSS_WORKSPACE = "provider_cross_workspace"
    PROVIDER_SNAPSHOT_OUTBOX_MISMATCH = "provider_snapshot_outbox_mismatch"
    PROVIDER_KILL_SWITCH_ACTIVE = "provider_kill_switch_active"
    PROVIDER_FEATURE_DISABLED = "provider_feature_disabled"
    PROVIDER_ACCOUNT_INACTIVE = "provider_account_inactive"
    PROVIDER_ROUTE_UNAVAILABLE = "provider_route_unavailable"
    PROVIDER_TEMPLATE_UNAVAILABLE = "provider_template_unavailable"
    PROVIDER_CAPABILITY_NOT_SUPPORTED = "provider_capability_not_supported"
    PROVIDER_RATE_LIMITED = "provider_rate_limited"
    PROVIDER_CONTEXT_INCOMPLETE = "provider_context_incomplete"
    PROVIDER_CAPABILITY_EVIDENCE_MISSING = "provider_capability_evidence_missing"
    PROVIDER_CAPABILITY_EVIDENCE_STALE = "provider_capability_evidence_stale"
    PROVIDER_CAPABILITY_EVIDENCE_INVALID = "provider_capability_evidence_invalid"
    PROVIDER_ACCOUNT_STATE_UNKNOWN = "provider_account_state_unknown"
    PROVIDER_ROUTE_STATE_UNKNOWN = "provider_route_state_unknown"
    PROVIDER_TEMPLATE_STATE_UNKNOWN = "provider_template_state_unknown"
    PROVIDER_KILL_SWITCH_STATE_UNKNOWN = "provider_kill_switch_state_unknown"
    PROVIDER_FEATURE_STATE_UNKNOWN = "provider_feature_state_unknown"
    PROVIDER_RATE_STATE_UNKNOWN = "provider_rate_state_unknown"
    PROVIDER_READINESS_UNAVAILABLE = "provider_readiness_unavailable"


class ProviderCapabilityGuardCheck(str, Enum):
    CONTEXT = "context"
    CATALOG = "catalog"
    IDENTITY = "identity"
    BINDINGS = "bindings"
    TENANT_SCOPE = "tenant_scope"
    EVIDENCE_BINDING = "evidence_binding"
    CAPABILITY_FRESHNESS = "capability_freshness"
    SWITCH_FRESHNESS = "switch_freshness"
    FEATURE_FRESHNESS = "feature_freshness"
    RATE_FRESHNESS = "rate_freshness"
    ENVIRONMENT = "environment"
    CAPABILITY = "capability"
    ACCOUNT = "account"
    ROUTE = "route"
    TEMPLATE = "template"
    KILL_SWITCH = "kill_switch"
    FEATURE_FLAG = "feature_flag"
    RATE_READINESS = "rate_readiness"


class ProviderCapabilityGuardCheckDecision(str, Enum):
    PASSED = "passed"
    BLOCKED = "blocked"
    INDETERMINATE = "indeterminate"


class ProviderReadinessState(str, Enum):
    READY = "ready"
    BLOCKED = "blocked"
    UNKNOWN = "unknown"


class ProviderKillSwitchState(str, Enum):
    INACTIVE = "inactive"
    ACTIVE = "active"
    UNKNOWN = "unknown"


class ProviderFeatureState(str, Enum):
    ENABLED = "enabled"
    DISABLED = "disabled"
    UNKNOWN = "unknown"


class ProviderRateState(str, Enum):
    READY = "ready"
    LIMITED = "limited"
    UNKNOWN = "unknown"


class ProviderCapabilityGuardInputError(ValueError):
    """Sanitized error for invalid API shape, never provider references."""

    def __init__(self, reason: ProviderCapabilityGuardReason) -> None:
        self.reason = reason
        super().__init__(f"Provider capability guard input invalid: {reason.value}.")


@dataclass(frozen=True)
class ProviderBindingIdentity:
    workspace_id: int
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
class ProviderCapabilityEvidence:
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


@dataclass(frozen=True)
class ProviderCapabilityGuardContext:
    phase: ProviderCapabilityGuardPhase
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
    capability_evidence: object = field(repr=False)
    snapshot_identity: object | None = field(default=None, repr=False)
    outbound_message_id: int | None = None
    outbox_identity: object | None = field(default=None, repr=False)


@dataclass(frozen=True)
class ProviderCapabilityGuardCheckSummary:
    check: ProviderCapabilityGuardCheck
    decision: ProviderCapabilityGuardCheckDecision


@dataclass(frozen=True)
class ProviderCapabilityGuardResult:
    decision: ProviderCapabilityGuardDecision
    primary_reason: ProviderCapabilityGuardReason
    reason_codes: tuple[ProviderCapabilityGuardReason, ...]
    phase: ProviderCapabilityGuardPhase
    evaluated_at: datetime
    workspace_id: int
    job_id: int
    outbound_message_id: int | None
    channel: str
    environment: str
    provider: str
    retryable: bool
    capability_version: str | None
    source_version: str | None
    kill_switch_version: str | None
    feature_flag_version: str | None
    rate_state_version: str | None
    capability_evaluated_at: datetime | None
    kill_switch_evaluated_at: datetime | None
    feature_evaluated_at: datetime | None
    rate_evaluated_at: datetime | None
    checks: tuple[ProviderCapabilityGuardCheckSummary, ...]


@dataclass(frozen=True)
class _CheckResult:
    check: ProviderCapabilityGuardCheck
    decision: ProviderCapabilityGuardCheckDecision
    reasons: tuple[ProviderCapabilityGuardReason, ...] = ()


_BLOCKED_REASONS = frozenset(
    {
        ProviderCapabilityGuardReason.PROVIDER_UNSUPPORTED,
        ProviderCapabilityGuardReason.PROVIDER_ACCOUNT_REFERENCE_MISSING,
        ProviderCapabilityGuardReason.PROVIDER_ROUTE_MISSING,
        ProviderCapabilityGuardReason.PROVIDER_TEMPLATE_IDENTITY_INCOMPLETE,
        ProviderCapabilityGuardReason.PROVIDER_LANGUAGE_UNSUPPORTED,
        ProviderCapabilityGuardReason.PROVIDER_RENDERING_VERSION_UNSUPPORTED,
        ProviderCapabilityGuardReason.PROVIDER_COMPONENT_TYPE_UNSUPPORTED,
        ProviderCapabilityGuardReason.PROVIDER_MESSAGE_TYPE_UNSUPPORTED,
        ProviderCapabilityGuardReason.PROVIDER_ENVIRONMENT_NOT_ALLOWED,
        ProviderCapabilityGuardReason.PROVIDER_CROSS_WORKSPACE,
        ProviderCapabilityGuardReason.PROVIDER_SNAPSHOT_OUTBOX_MISMATCH,
        ProviderCapabilityGuardReason.PROVIDER_KILL_SWITCH_ACTIVE,
        ProviderCapabilityGuardReason.PROVIDER_FEATURE_DISABLED,
        ProviderCapabilityGuardReason.PROVIDER_ACCOUNT_INACTIVE,
        ProviderCapabilityGuardReason.PROVIDER_ROUTE_UNAVAILABLE,
        ProviderCapabilityGuardReason.PROVIDER_TEMPLATE_UNAVAILABLE,
        ProviderCapabilityGuardReason.PROVIDER_CAPABILITY_NOT_SUPPORTED,
        ProviderCapabilityGuardReason.PROVIDER_RATE_LIMITED,
    }
)
_REASON_ORDER = tuple(
    reason
    for reason in ProviderCapabilityGuardReason
    if reason is not ProviderCapabilityGuardReason.PROVIDER_CAPABILITY_ALLOWED
)


class ProviderCapabilityGuard:
    """Evaluate provider capability without database, clock, network or writes."""

    def evaluate(
        self,
        context: ProviderCapabilityGuardContext,
        evaluated_at: datetime,
    ) -> ProviderCapabilityGuardResult:
        evaluated_at = self._validate_input(context, evaluated_at)
        evidence = (
            context.capability_evidence
            if isinstance(context.capability_evidence, ProviderCapabilityEvidence)
            else None
        )
        checks = (
            self._context_check(context),
            self._catalog_check(context),
            self._identity_check(context),
            self._bindings_check(context),
            self._tenant_scope_check(context, evidence),
            self._evidence_binding_check(context, evidence),
            self._freshness_check(
                context,
                evidence,
                evaluated_at,
                check=ProviderCapabilityGuardCheck.CAPABILITY_FRESHNESS,
                group="capability",
            ),
            self._freshness_check(
                context,
                evidence,
                evaluated_at,
                check=ProviderCapabilityGuardCheck.SWITCH_FRESHNESS,
                group="kill_switch",
            ),
            self._freshness_check(
                context,
                evidence,
                evaluated_at,
                check=ProviderCapabilityGuardCheck.FEATURE_FRESHNESS,
                group="feature",
            ),
            self._freshness_check(
                context,
                evidence,
                evaluated_at,
                check=ProviderCapabilityGuardCheck.RATE_FRESHNESS,
                group="rate",
            ),
            self._environment_check(context, evidence),
            self._capability_check(context, evidence),
            self._readiness_check(
                context,
                evidence,
                check=ProviderCapabilityGuardCheck.ACCOUNT,
                field_name="account_state",
                blocked_reason=ProviderCapabilityGuardReason.PROVIDER_ACCOUNT_INACTIVE,
                unknown_reason=ProviderCapabilityGuardReason.PROVIDER_ACCOUNT_STATE_UNKNOWN,
            ),
            self._readiness_check(
                context,
                evidence,
                check=ProviderCapabilityGuardCheck.ROUTE,
                field_name="route_state",
                blocked_reason=ProviderCapabilityGuardReason.PROVIDER_ROUTE_UNAVAILABLE,
                unknown_reason=ProviderCapabilityGuardReason.PROVIDER_ROUTE_STATE_UNKNOWN,
            ),
            self._readiness_check(
                context,
                evidence,
                check=ProviderCapabilityGuardCheck.TEMPLATE,
                field_name="template_state",
                blocked_reason=ProviderCapabilityGuardReason.PROVIDER_TEMPLATE_UNAVAILABLE,
                unknown_reason=ProviderCapabilityGuardReason.PROVIDER_TEMPLATE_STATE_UNKNOWN,
            ),
            self._kill_switch_check(context, evidence),
            self._feature_check(context, evidence),
            self._rate_check(context, evidence),
        )
        return self._aggregate(context, evidence, evaluated_at, checks)

    def _validate_input(
        self,
        context: object,
        evaluated_at: object,
    ) -> datetime:
        if not isinstance(context, ProviderCapabilityGuardContext):
            self._invalid_input()
        if not isinstance(context.phase, ProviderCapabilityGuardPhase):
            self._invalid_input()
        if not self._positive_integer(context.workspace_id) or not self._positive_integer(
            context.job_id
        ):
            self._invalid_input()
        if not self._is_utc_datetime(evaluated_at):
            self._invalid_input()
        return evaluated_at.astimezone(timezone.utc)

    def _context_check(self, context: ProviderCapabilityGuardContext) -> _CheckResult:
        snapshot_present = context.snapshot_identity is not None
        outbox_present = context.outbox_identity is not None
        if snapshot_present and not isinstance(
            context.snapshot_identity, ProviderBindingIdentity
        ):
            return self._indeterminate(
                ProviderCapabilityGuardCheck.CONTEXT,
                ProviderCapabilityGuardReason.PROVIDER_CONTEXT_INCOMPLETE,
            )
        if outbox_present and not isinstance(context.outbox_identity, ProviderBindingIdentity):
            return self._indeterminate(
                ProviderCapabilityGuardCheck.CONTEXT,
                ProviderCapabilityGuardReason.PROVIDER_CONTEXT_INCOMPLETE,
            )
        if context.outbound_message_id is not None and not self._positive_integer(
            context.outbound_message_id
        ):
            return self._indeterminate(
                ProviderCapabilityGuardCheck.CONTEXT,
                ProviderCapabilityGuardReason.PROVIDER_CONTEXT_INCOMPLETE,
            )
        if outbox_present and (not snapshot_present or context.outbound_message_id is None):
            return self._indeterminate(
                ProviderCapabilityGuardCheck.CONTEXT,
                ProviderCapabilityGuardReason.PROVIDER_CONTEXT_INCOMPLETE,
            )
        if context.outbound_message_id is not None and not outbox_present:
            return self._indeterminate(
                ProviderCapabilityGuardCheck.CONTEXT,
                ProviderCapabilityGuardReason.PROVIDER_CONTEXT_INCOMPLETE,
            )
        if context.phase is ProviderCapabilityGuardPhase.SEND and not (
            snapshot_present and outbox_present and context.outbound_message_id is not None
        ):
            return self._indeterminate(
                ProviderCapabilityGuardCheck.CONTEXT,
                ProviderCapabilityGuardReason.PROVIDER_CONTEXT_INCOMPLETE,
            )
        return self._passed(ProviderCapabilityGuardCheck.CONTEXT)

    def _catalog_check(self, context: ProviderCapabilityGuardContext) -> _CheckResult:
        reasons: list[ProviderCapabilityGuardReason] = []
        if context.provider != META_PROVIDER or context.channel != WHATSAPP_CHANNEL:
            reasons.append(ProviderCapabilityGuardReason.PROVIDER_UNSUPPORTED)
        if context.message_type != TEMPLATE_MESSAGE_TYPE:
            reasons.append(ProviderCapabilityGuardReason.PROVIDER_MESSAGE_TYPE_UNSUPPORTED)
        if context.template_language != SUPPORTED_LANGUAGE:
            reasons.append(ProviderCapabilityGuardReason.PROVIDER_LANGUAGE_UNSUPPORTED)
        if context.rendering_version != SUPPORTED_RENDERING_VERSION:
            reasons.append(
                ProviderCapabilityGuardReason.PROVIDER_RENDERING_VERSION_UNSUPPORTED
            )
        if not self._component_types_valid(context.component_types):
            reasons.append(ProviderCapabilityGuardReason.PROVIDER_COMPONENT_TYPE_UNSUPPORTED)
        if context.environment not in _KNOWN_ENVIRONMENTS or context.environment == "production":
            reasons.append(ProviderCapabilityGuardReason.PROVIDER_ENVIRONMENT_NOT_ALLOWED)
        if reasons:
            return self._blocked(ProviderCapabilityGuardCheck.CATALOG, *reasons)
        return self._passed(ProviderCapabilityGuardCheck.CATALOG)

    def _identity_check(self, context: ProviderCapabilityGuardContext) -> _CheckResult:
        reasons: list[ProviderCapabilityGuardReason] = []
        if not self._required_reference(context.provider_account_reference):
            reasons.append(
                ProviderCapabilityGuardReason.PROVIDER_ACCOUNT_REFERENCE_MISSING
            )
        if not self._required_reference(context.provider_route_key):
            reasons.append(ProviderCapabilityGuardReason.PROVIDER_ROUTE_MISSING)
        if not self._required_reference(
            context.provider_template_id
        ) or not self._required_reference(context.provider_template_name):
            reasons.append(
                ProviderCapabilityGuardReason.PROVIDER_TEMPLATE_IDENTITY_INCOMPLETE
            )
        if reasons:
            return self._blocked(ProviderCapabilityGuardCheck.IDENTITY, *reasons)
        return self._passed(ProviderCapabilityGuardCheck.IDENTITY)

    def _bindings_check(self, context: ProviderCapabilityGuardContext) -> _CheckResult:
        identities = tuple(
            identity
            for identity in (context.snapshot_identity, context.outbox_identity)
            if isinstance(identity, ProviderBindingIdentity)
        )
        if any(identity.workspace_id != context.workspace_id for identity in identities):
            return self._blocked(
                ProviderCapabilityGuardCheck.BINDINGS,
                ProviderCapabilityGuardReason.PROVIDER_CROSS_WORKSPACE,
            )
        expected = self._context_identity(context)
        if any(identity != expected for identity in identities):
            return self._blocked(
                ProviderCapabilityGuardCheck.BINDINGS,
                ProviderCapabilityGuardReason.PROVIDER_SNAPSHOT_OUTBOX_MISMATCH,
            )
        if len(identities) == 2 and identities[0] != identities[1]:
            return self._blocked(
                ProviderCapabilityGuardCheck.BINDINGS,
                ProviderCapabilityGuardReason.PROVIDER_SNAPSHOT_OUTBOX_MISMATCH,
            )
        return self._passed(ProviderCapabilityGuardCheck.BINDINGS)

    def _tenant_scope_check(
        self,
        context: ProviderCapabilityGuardContext,
        evidence: ProviderCapabilityEvidence | None,
    ) -> _CheckResult:
        issue = self._evidence_base_issue(context, evidence)
        if issue is not None:
            return self._indeterminate(ProviderCapabilityGuardCheck.TENANT_SCOPE, issue)
        if not self._positive_integer(evidence.workspace_id):
            return self._invalid_evidence(ProviderCapabilityGuardCheck.TENANT_SCOPE)
        if evidence.workspace_id != context.workspace_id:
            return self._blocked(
                ProviderCapabilityGuardCheck.TENANT_SCOPE,
                ProviderCapabilityGuardReason.PROVIDER_CROSS_WORKSPACE,
            )
        return self._passed(ProviderCapabilityGuardCheck.TENANT_SCOPE)

    def _evidence_binding_check(
        self,
        context: ProviderCapabilityGuardContext,
        evidence: ProviderCapabilityEvidence | None,
    ) -> _CheckResult:
        issue = self._evidence_base_issue(context, evidence)
        if issue is not None:
            return self._indeterminate(ProviderCapabilityGuardCheck.EVIDENCE_BINDING, issue)
        if not self._evidence_shape_valid(evidence):
            return self._invalid_evidence(ProviderCapabilityGuardCheck.EVIDENCE_BINDING)
        if (
            evidence.environment != context.environment
            or evidence.channel != context.channel
            or evidence.message_type != context.message_type
            or evidence.provider != context.provider
            or evidence.provider_account_reference != context.provider_account_reference
            or evidence.provider_route_key != context.provider_route_key
            or evidence.provider_template_id != context.provider_template_id
            or evidence.provider_template_name != context.provider_template_name
        ):
            return self._invalid_evidence(ProviderCapabilityGuardCheck.EVIDENCE_BINDING)
        return self._passed(ProviderCapabilityGuardCheck.EVIDENCE_BINDING)

    def _freshness_check(
        self,
        context: ProviderCapabilityGuardContext,
        evidence: ProviderCapabilityEvidence | None,
        evaluated_at: datetime,
        *,
        check: ProviderCapabilityGuardCheck,
        group: str,
    ) -> _CheckResult:
        issue = self._evidence_base_issue(context, evidence)
        if issue is not None:
            return self._indeterminate(check, issue)
        group_values = self._freshness_values(context.phase, evidence, group)
        if group_values is None:
            return self._invalid_evidence(check)
        version, expected_version, evidence_at, valid_until, max_age = group_values
        if version != expected_version:
            return self._invalid_evidence(check)
        if not self._is_utc_datetime(evidence_at) or not self._is_utc_datetime(valid_until):
            return self._invalid_evidence(check)
        evidence_at = evidence_at.astimezone(timezone.utc)
        valid_until = valid_until.astimezone(timezone.utc)
        if evidence_at > evaluated_at or valid_until < evidence_at:
            return self._invalid_evidence(check)
        if evaluated_at - evidence_at > max_age or evaluated_at > valid_until:
            return self._indeterminate(
                check,
                ProviderCapabilityGuardReason.PROVIDER_CAPABILITY_EVIDENCE_STALE,
            )
        return self._passed(check)

    def _environment_check(
        self,
        context: ProviderCapabilityGuardContext,
        evidence: ProviderCapabilityEvidence | None,
    ) -> _CheckResult:
        issue = self._evidence_base_issue(context, evidence)
        if issue is not None:
            return self._indeterminate(ProviderCapabilityGuardCheck.ENVIRONMENT, issue)
        if not isinstance(evidence.environment_state, ProviderReadinessState):
            return self._invalid_evidence(ProviderCapabilityGuardCheck.ENVIRONMENT)
        if evidence.environment_state is ProviderReadinessState.BLOCKED:
            return self._blocked(
                ProviderCapabilityGuardCheck.ENVIRONMENT,
                ProviderCapabilityGuardReason.PROVIDER_ENVIRONMENT_NOT_ALLOWED,
            )
        if evidence.environment_state is ProviderReadinessState.UNKNOWN:
            return self._indeterminate(
                ProviderCapabilityGuardCheck.ENVIRONMENT,
                ProviderCapabilityGuardReason.PROVIDER_READINESS_UNAVAILABLE,
            )
        return self._passed(ProviderCapabilityGuardCheck.ENVIRONMENT)

    def _capability_check(
        self,
        context: ProviderCapabilityGuardContext,
        evidence: ProviderCapabilityEvidence | None,
    ) -> _CheckResult:
        issue = self._evidence_base_issue(context, evidence)
        if issue is not None:
            return self._indeterminate(ProviderCapabilityGuardCheck.CAPABILITY, issue)
        if not isinstance(evidence.capability_state, ProviderReadinessState):
            return self._invalid_evidence(ProviderCapabilityGuardCheck.CAPABILITY)
        reasons: list[ProviderCapabilityGuardReason] = []
        if evidence.capability_state is ProviderReadinessState.BLOCKED:
            reasons.append(ProviderCapabilityGuardReason.PROVIDER_CAPABILITY_NOT_SUPPORTED)
        elif evidence.capability_state is ProviderReadinessState.UNKNOWN:
            return self._indeterminate(
                ProviderCapabilityGuardCheck.CAPABILITY,
                ProviderCapabilityGuardReason.PROVIDER_READINESS_UNAVAILABLE,
            )
        if context.message_type not in evidence.supported_message_types:
            reasons.append(ProviderCapabilityGuardReason.PROVIDER_MESSAGE_TYPE_UNSUPPORTED)
        if context.template_language not in evidence.supported_languages:
            reasons.append(ProviderCapabilityGuardReason.PROVIDER_LANGUAGE_UNSUPPORTED)
        if context.rendering_version not in evidence.supported_rendering_versions:
            reasons.append(
                ProviderCapabilityGuardReason.PROVIDER_RENDERING_VERSION_UNSUPPORTED
            )
        if any(
            component not in evidence.supported_component_types
            for component in context.component_types
        ):
            reasons.append(ProviderCapabilityGuardReason.PROVIDER_COMPONENT_TYPE_UNSUPPORTED)
        if reasons:
            return self._blocked(ProviderCapabilityGuardCheck.CAPABILITY, *reasons)
        return self._passed(ProviderCapabilityGuardCheck.CAPABILITY)

    def _readiness_check(
        self,
        context: ProviderCapabilityGuardContext,
        evidence: ProviderCapabilityEvidence | None,
        *,
        check: ProviderCapabilityGuardCheck,
        field_name: str,
        blocked_reason: ProviderCapabilityGuardReason,
        unknown_reason: ProviderCapabilityGuardReason,
    ) -> _CheckResult:
        issue = self._evidence_base_issue(context, evidence)
        if issue is not None:
            return self._indeterminate(check, issue)
        state = getattr(evidence, field_name, None)
        if not isinstance(state, ProviderReadinessState):
            return self._invalid_evidence(check)
        if state is ProviderReadinessState.BLOCKED:
            return self._blocked(check, blocked_reason)
        if state is ProviderReadinessState.UNKNOWN:
            return self._indeterminate(check, unknown_reason)
        return self._passed(check)

    def _kill_switch_check(
        self,
        context: ProviderCapabilityGuardContext,
        evidence: ProviderCapabilityEvidence | None,
    ) -> _CheckResult:
        issue = self._evidence_base_issue(context, evidence)
        if issue is not None:
            return self._indeterminate(ProviderCapabilityGuardCheck.KILL_SWITCH, issue)
        if not isinstance(evidence.kill_switch_state, ProviderKillSwitchState):
            return self._invalid_evidence(ProviderCapabilityGuardCheck.KILL_SWITCH)
        if evidence.kill_switch_state is ProviderKillSwitchState.ACTIVE:
            return self._blocked(
                ProviderCapabilityGuardCheck.KILL_SWITCH,
                ProviderCapabilityGuardReason.PROVIDER_KILL_SWITCH_ACTIVE,
            )
        if evidence.kill_switch_state is ProviderKillSwitchState.UNKNOWN:
            return self._indeterminate(
                ProviderCapabilityGuardCheck.KILL_SWITCH,
                ProviderCapabilityGuardReason.PROVIDER_KILL_SWITCH_STATE_UNKNOWN,
            )
        return self._passed(ProviderCapabilityGuardCheck.KILL_SWITCH)

    def _feature_check(
        self,
        context: ProviderCapabilityGuardContext,
        evidence: ProviderCapabilityEvidence | None,
    ) -> _CheckResult:
        issue = self._evidence_base_issue(context, evidence)
        if issue is not None:
            return self._indeterminate(ProviderCapabilityGuardCheck.FEATURE_FLAG, issue)
        if not isinstance(evidence.feature_state, ProviderFeatureState):
            return self._invalid_evidence(ProviderCapabilityGuardCheck.FEATURE_FLAG)
        if evidence.feature_state is ProviderFeatureState.DISABLED:
            return self._blocked(
                ProviderCapabilityGuardCheck.FEATURE_FLAG,
                ProviderCapabilityGuardReason.PROVIDER_FEATURE_DISABLED,
            )
        if evidence.feature_state is ProviderFeatureState.UNKNOWN:
            return self._indeterminate(
                ProviderCapabilityGuardCheck.FEATURE_FLAG,
                ProviderCapabilityGuardReason.PROVIDER_FEATURE_STATE_UNKNOWN,
            )
        return self._passed(ProviderCapabilityGuardCheck.FEATURE_FLAG)

    def _rate_check(
        self,
        context: ProviderCapabilityGuardContext,
        evidence: ProviderCapabilityEvidence | None,
    ) -> _CheckResult:
        issue = self._evidence_base_issue(context, evidence)
        if issue is not None:
            return self._indeterminate(ProviderCapabilityGuardCheck.RATE_READINESS, issue)
        if not isinstance(evidence.rate_state, ProviderRateState):
            return self._invalid_evidence(ProviderCapabilityGuardCheck.RATE_READINESS)
        if evidence.rate_state is ProviderRateState.LIMITED:
            return self._blocked(
                ProviderCapabilityGuardCheck.RATE_READINESS,
                ProviderCapabilityGuardReason.PROVIDER_RATE_LIMITED,
            )
        if evidence.rate_state is ProviderRateState.UNKNOWN:
            return self._indeterminate(
                ProviderCapabilityGuardCheck.RATE_READINESS,
                ProviderCapabilityGuardReason.PROVIDER_RATE_STATE_UNKNOWN,
            )
        return self._passed(ProviderCapabilityGuardCheck.RATE_READINESS)

    def _aggregate(
        self,
        context: ProviderCapabilityGuardContext,
        evidence: ProviderCapabilityEvidence | None,
        evaluated_at: datetime,
        checks: tuple[_CheckResult, ...],
    ) -> ProviderCapabilityGuardResult:
        reasons = tuple(
            sorted(
                {reason for check in checks for reason in check.reasons},
                key=_REASON_ORDER.index,
            )
        )
        if any(reason in _BLOCKED_REASONS for reason in reasons):
            decision = ProviderCapabilityGuardDecision.BLOCKED
        elif reasons:
            decision = ProviderCapabilityGuardDecision.INDETERMINATE
        else:
            decision = ProviderCapabilityGuardDecision.PASSED
            reasons = (ProviderCapabilityGuardReason.PROVIDER_CAPABILITY_ALLOWED,)
        metadata = self._evidence_metadata(evidence)
        rate_only_block = reasons == (
            ProviderCapabilityGuardReason.PROVIDER_RATE_LIMITED,
        )
        return ProviderCapabilityGuardResult(
            decision=decision,
            primary_reason=reasons[0],
            reason_codes=reasons,
            phase=context.phase,
            evaluated_at=evaluated_at,
            workspace_id=context.workspace_id,
            job_id=context.job_id,
            outbound_message_id=context.outbound_message_id,
            channel=context.channel,
            environment=context.environment,
            provider=context.provider,
            retryable=(
                decision is ProviderCapabilityGuardDecision.INDETERMINATE
                or rate_only_block
            ),
            capability_version=metadata[0],
            source_version=metadata[1],
            kill_switch_version=metadata[2],
            feature_flag_version=metadata[3],
            rate_state_version=metadata[4],
            capability_evaluated_at=metadata[5],
            kill_switch_evaluated_at=metadata[6],
            feature_evaluated_at=metadata[7],
            rate_evaluated_at=metadata[8],
            checks=tuple(
                ProviderCapabilityGuardCheckSummary(
                    check=check.check,
                    decision=check.decision,
                )
                for check in checks
            ),
        )

    def _context_identity(
        self,
        context: ProviderCapabilityGuardContext,
    ) -> ProviderBindingIdentity:
        return ProviderBindingIdentity(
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

    def _freshness_values(
        self,
        phase: ProviderCapabilityGuardPhase,
        evidence: ProviderCapabilityEvidence,
        group: str,
    ) -> tuple[str, str, datetime, datetime, timedelta] | None:
        if group == "capability":
            max_age = (
                PREPARATION_CAPABILITY_MAX_AGE
                if phase is ProviderCapabilityGuardPhase.PREPARATION
                else SEND_CAPABILITY_MAX_AGE
            )
            return (
                evidence.capability_version,
                PROVIDER_CAPABILITY_VERSION,
                evidence.capability_evaluated_at,
                evidence.capability_valid_until,
                max_age,
            )
        if group == "kill_switch":
            max_age = (
                PREPARATION_SWITCH_MAX_AGE
                if phase is ProviderCapabilityGuardPhase.PREPARATION
                else SEND_SWITCH_MAX_AGE
            )
            return (
                evidence.kill_switch_version,
                PROVIDER_KILL_SWITCH_VERSION,
                evidence.kill_switch_evaluated_at,
                evidence.kill_switch_valid_until,
                max_age,
            )
        if group == "feature":
            max_age = (
                PREPARATION_SWITCH_MAX_AGE
                if phase is ProviderCapabilityGuardPhase.PREPARATION
                else SEND_SWITCH_MAX_AGE
            )
            return (
                evidence.feature_flag_version,
                PROVIDER_FEATURE_FLAG_VERSION,
                evidence.feature_evaluated_at,
                evidence.feature_valid_until,
                max_age,
            )
        if group == "rate":
            max_age = (
                PREPARATION_RATE_MAX_AGE
                if phase is ProviderCapabilityGuardPhase.PREPARATION
                else SEND_RATE_MAX_AGE
            )
            return (
                evidence.rate_state_version,
                PROVIDER_RATE_STATE_VERSION,
                evidence.rate_evaluated_at,
                evidence.rate_valid_until,
                max_age,
            )
        return None

    def _evidence_shape_valid(self, evidence: ProviderCapabilityEvidence) -> bool:
        return (
            isinstance(evidence.available, bool)
            and self._positive_integer(evidence.workspace_id)
            and self._required_reference(evidence.provider_account_reference)
            and self._required_reference(evidence.provider_route_key)
            and self._required_reference(evidence.provider_template_id)
            and self._required_reference(evidence.provider_template_name)
            and evidence.capability_version == PROVIDER_CAPABILITY_VERSION
            and evidence.source_version == PROVIDER_READINESS_SOURCE_VERSION
            and evidence.kill_switch_version == PROVIDER_KILL_SWITCH_VERSION
            and evidence.feature_flag_version == PROVIDER_FEATURE_FLAG_VERSION
            and evidence.rate_state_version == PROVIDER_RATE_STATE_VERSION
            and self._string_tuple_valid(evidence.supported_message_types)
            and self._string_tuple_valid(evidence.supported_languages)
            and self._supported_components_valid(evidence.supported_component_types)
            and self._string_tuple_valid(evidence.supported_rendering_versions)
            and isinstance(evidence.environment_state, ProviderReadinessState)
            and isinstance(evidence.capability_state, ProviderReadinessState)
            and isinstance(evidence.account_state, ProviderReadinessState)
            and isinstance(evidence.route_state, ProviderReadinessState)
            and isinstance(evidence.template_state, ProviderReadinessState)
            and isinstance(evidence.kill_switch_state, ProviderKillSwitchState)
            and isinstance(evidence.feature_state, ProviderFeatureState)
            and isinstance(evidence.rate_state, ProviderRateState)
            and all(
                self._is_utc_datetime(value)
                for value in (
                    evidence.capability_evaluated_at,
                    evidence.capability_valid_until,
                    evidence.kill_switch_evaluated_at,
                    evidence.kill_switch_valid_until,
                    evidence.feature_evaluated_at,
                    evidence.feature_valid_until,
                    evidence.rate_evaluated_at,
                    evidence.rate_valid_until,
                )
            )
        )

    def _evidence_base_issue(
        self,
        context: ProviderCapabilityGuardContext,
        evidence: ProviderCapabilityEvidence | None,
    ) -> ProviderCapabilityGuardReason | None:
        if evidence is None:
            return (
                ProviderCapabilityGuardReason.PROVIDER_CAPABILITY_EVIDENCE_MISSING
                if context.capability_evidence is None
                else ProviderCapabilityGuardReason.PROVIDER_CAPABILITY_EVIDENCE_INVALID
            )
        if not self._evidence_shape_valid(evidence):
            return ProviderCapabilityGuardReason.PROVIDER_CAPABILITY_EVIDENCE_INVALID
        if not evidence.available:
            return ProviderCapabilityGuardReason.PROVIDER_READINESS_UNAVAILABLE
        return None

    def _evidence_metadata(
        self,
        evidence: ProviderCapabilityEvidence | None,
    ) -> tuple[
        str | None,
        str | None,
        str | None,
        str | None,
        str | None,
        datetime | None,
        datetime | None,
        datetime | None,
        datetime | None,
    ]:
        if evidence is None:
            return (None,) * 9
        return (
            evidence.capability_version
            if evidence.capability_version == PROVIDER_CAPABILITY_VERSION
            else None,
            evidence.source_version
            if evidence.source_version == PROVIDER_READINESS_SOURCE_VERSION
            else None,
            evidence.kill_switch_version
            if evidence.kill_switch_version == PROVIDER_KILL_SWITCH_VERSION
            else None,
            evidence.feature_flag_version
            if evidence.feature_flag_version == PROVIDER_FEATURE_FLAG_VERSION
            else None,
            evidence.rate_state_version
            if evidence.rate_state_version == PROVIDER_RATE_STATE_VERSION
            else None,
            self._normalized_time(evidence.capability_evaluated_at),
            self._normalized_time(evidence.kill_switch_evaluated_at),
            self._normalized_time(evidence.feature_evaluated_at),
            self._normalized_time(evidence.rate_evaluated_at),
        )

    def _component_types_valid(self, values: object) -> bool:
        if (
            not isinstance(values, tuple)
            or not values
            or not all(isinstance(value, str) for value in values)
            or len(values) != len(set(values))
        ):
            return False
        if "body" not in values:
            return False
        prior_order = -1
        for value in values:
            if value not in _COMPONENT_ORDER or _COMPONENT_ORDER[value] <= prior_order:
                return False
            prior_order = _COMPONENT_ORDER[value]
        return True

    def _supported_components_valid(self, values: object) -> bool:
        if (
            not isinstance(values, tuple)
            or not values
            or not all(isinstance(value, str) for value in values)
            or len(values) != len(set(values))
        ):
            return False
        prior_order = -1
        for value in values:
            if value not in _COMPONENT_ORDER or _COMPONENT_ORDER[value] <= prior_order:
                return False
            prior_order = _COMPONENT_ORDER[value]
        return "body" in values

    def _string_tuple_valid(self, values: object) -> bool:
        return (
            isinstance(values, tuple)
            and bool(values)
            and all(isinstance(value, str) for value in values)
            and len(values) == len(set(values))
            and all(self._required_reference(value) for value in values)
        )

    def _required_reference(self, value: object) -> bool:
        return (
            isinstance(value, str)
            and bool(value)
            and bool(value.strip())
            and len(value) <= 255
            and value == unicodedata.normalize("NFC", value)
            and all(
                unicodedata.category(character) not in {"Cc", "Cf", "Cs"}
                for character in value
            )
        )

    def _passed(self, check: ProviderCapabilityGuardCheck) -> _CheckResult:
        return _CheckResult(
            check=check,
            decision=ProviderCapabilityGuardCheckDecision.PASSED,
        )

    def _blocked(
        self,
        check: ProviderCapabilityGuardCheck,
        *reasons: ProviderCapabilityGuardReason,
    ) -> _CheckResult:
        return _CheckResult(
            check=check,
            decision=ProviderCapabilityGuardCheckDecision.BLOCKED,
            reasons=reasons,
        )

    def _indeterminate(
        self,
        check: ProviderCapabilityGuardCheck,
        *reasons: ProviderCapabilityGuardReason,
    ) -> _CheckResult:
        return _CheckResult(
            check=check,
            decision=ProviderCapabilityGuardCheckDecision.INDETERMINATE,
            reasons=reasons,
        )

    def _invalid_evidence(self, check: ProviderCapabilityGuardCheck) -> _CheckResult:
        return self._indeterminate(
            check,
            ProviderCapabilityGuardReason.PROVIDER_CAPABILITY_EVIDENCE_INVALID,
        )

    def _invalid_input(self) -> None:
        raise ProviderCapabilityGuardInputError(
            ProviderCapabilityGuardReason.PROVIDER_CONTEXT_INCOMPLETE
        )

    def _normalized_time(self, value: object) -> datetime | None:
        return value.astimezone(timezone.utc) if self._is_utc_datetime(value) else None

    def _is_utc_datetime(self, value: object) -> bool:
        return (
            isinstance(value, datetime)
            and value.tzinfo is not None
            and value.utcoffset() is not None
            and value.utcoffset() == timedelta(0)
        )

    def _positive_integer(self, value: object) -> bool:
        return isinstance(value, int) and not isinstance(value, bool) and value > 0
