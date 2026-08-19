import ast
from dataclasses import FrozenInstanceError, fields, replace
from datetime import datetime, timedelta, timezone
import inspect
from pathlib import Path

import pytest

import app.services.provider_capability_guard as guard_module
from app.services.provider_capability_guard import (
    ProviderBindingIdentity,
    ProviderCapabilityEvidence,
    ProviderCapabilityGuard,
    ProviderCapabilityGuardCheck,
    ProviderCapabilityGuardContext,
    ProviderCapabilityGuardDecision,
    ProviderCapabilityGuardInputError,
    ProviderCapabilityGuardPhase,
    ProviderCapabilityGuardReason,
    ProviderFeatureState,
    ProviderKillSwitchState,
    ProviderRateState,
    ProviderReadinessState,
)


NOW = datetime(2035, 6, 1, 12, 0, tzinfo=timezone.utc)
SENSITIVE_VALUES = (
    "sensitive-account-reference",
    "sensitive-route-reference",
    "sensitive-template-id",
    "sensitive-template-name",
)


def evidence(**overrides):
    defaults = {
        "workspace_id": 7,
        "environment": "staging",
        "channel": "whatsapp",
        "message_type": "template",
        "provider": "meta",
        "provider_account_reference": SENSITIVE_VALUES[0],
        "provider_route_key": SENSITIVE_VALUES[1],
        "provider_template_id": SENSITIVE_VALUES[2],
        "provider_template_name": SENSITIVE_VALUES[3],
        "capability_version": "meta-whatsapp-template-v1",
        "source_version": "provider-readiness-v1",
        "available": True,
        "supported_message_types": ("template",),
        "supported_languages": ("pt_BR",),
        "supported_rendering_versions": ("restricted-components-v1",),
        "supported_component_types": ("header", "body"),
        "environment_state": ProviderReadinessState.READY,
        "capability_state": ProviderReadinessState.READY,
        "account_state": ProviderReadinessState.READY,
        "route_state": ProviderReadinessState.READY,
        "template_state": ProviderReadinessState.READY,
        "kill_switch_state": ProviderKillSwitchState.INACTIVE,
        "feature_state": ProviderFeatureState.ENABLED,
        "rate_state": ProviderRateState.READY,
        "kill_switch_version": "provider-kill-switch-v1",
        "feature_flag_version": "provider-feature-flag-v1",
        "rate_state_version": "provider-rate-readiness-v1",
        "capability_evaluated_at": NOW - timedelta(seconds=1),
        "capability_valid_until": NOW + timedelta(minutes=5),
        "kill_switch_evaluated_at": NOW - timedelta(seconds=1),
        "kill_switch_valid_until": NOW + timedelta(minutes=1),
        "feature_evaluated_at": NOW - timedelta(seconds=1),
        "feature_valid_until": NOW + timedelta(minutes=1),
        "rate_evaluated_at": NOW - timedelta(seconds=1),
        "rate_valid_until": NOW + timedelta(minutes=1),
    }
    defaults.update(overrides)
    return ProviderCapabilityEvidence(**defaults)


def identity(**overrides):
    defaults = {
        "workspace_id": 7,
        "environment": "staging",
        "channel": "whatsapp",
        "message_type": "template",
        "provider": "meta",
        "provider_account_reference": SENSITIVE_VALUES[0],
        "provider_route_key": SENSITIVE_VALUES[1],
        "provider_template_id": SENSITIVE_VALUES[2],
        "provider_template_name": SENSITIVE_VALUES[3],
        "template_language": "pt_BR",
        "rendering_version": "restricted-components-v1",
        "component_types": ("body",),
    }
    defaults.update(overrides)
    return ProviderBindingIdentity(**defaults)


def context(**overrides):
    defaults = {
        "phase": ProviderCapabilityGuardPhase.PREPARATION,
        "workspace_id": 7,
        "job_id": 11,
        "environment": "staging",
        "channel": "whatsapp",
        "message_type": "template",
        "provider": "meta",
        "provider_account_reference": SENSITIVE_VALUES[0],
        "provider_route_key": SENSITIVE_VALUES[1],
        "provider_template_id": SENSITIVE_VALUES[2],
        "provider_template_name": SENSITIVE_VALUES[3],
        "template_language": "pt_BR",
        "rendering_version": "restricted-components-v1",
        "component_types": ("body",),
        "capability_evidence": evidence(),
    }
    defaults.update(overrides)
    return ProviderCapabilityGuardContext(**defaults)


def test_public_contract_is_closed_and_result_has_no_sensitive_reference_fields():
    result = ProviderCapabilityGuard().evaluate(context(), NOW)
    result_fields = {item.name for item in fields(result)}

    assert result_fields == {
        "decision",
        "primary_reason",
        "reason_codes",
        "phase",
        "evaluated_at",
        "workspace_id",
        "job_id",
        "outbound_message_id",
        "channel",
        "environment",
        "provider",
        "retryable",
        "capability_version",
        "source_version",
        "kill_switch_version",
        "feature_flag_version",
        "rate_state_version",
        "capability_evaluated_at",
        "kill_switch_evaluated_at",
        "feature_evaluated_at",
        "rate_evaluated_at",
        "checks",
    }
    assert result.decision is ProviderCapabilityGuardDecision.PASSED


def test_context_identity_evidence_checks_and_result_are_frozen():
    values = [context(), identity(), evidence(), ProviderCapabilityGuard().evaluate(context(), NOW)]

    for value in values:
        first_field = fields(value)[0].name
        with pytest.raises(FrozenInstanceError):
            setattr(value, first_field, None)


def test_sensitive_references_are_excluded_from_repr_result_and_errors():
    values = [context(), identity(), evidence(), ProviderCapabilityGuard().evaluate(context(), NOW)]

    for value in values:
        rendered = repr(value)
        assert all(secret not in rendered for secret in SENSITIVE_VALUES)

    with pytest.raises(ProviderCapabilityGuardInputError) as raised:
        ProviderCapabilityGuard().evaluate(object(), NOW)
    assert all(secret not in str(raised.value) for secret in SENSITIVE_VALUES)


def test_repeated_evaluation_is_deterministic_and_does_not_mutate_inputs():
    guard = ProviderCapabilityGuard()
    original_context = context()
    original_evidence = original_context.capability_evidence

    first = guard.evaluate(original_context, NOW)
    second = guard.evaluate(original_context, NOW)

    assert first == second
    assert original_context == context()
    assert original_evidence == evidence()


def test_blocked_precedes_indeterminate_and_reasons_are_canonical():
    result = ProviderCapabilityGuard().evaluate(
        context(
            provider="unsupported",
            capability_evidence=evidence(account_state=ProviderReadinessState.UNKNOWN),
        ),
        NOW,
    )

    assert result.decision is ProviderCapabilityGuardDecision.BLOCKED
    assert ProviderCapabilityGuardReason.PROVIDER_UNSUPPORTED in result.reason_codes
    assert ProviderCapabilityGuardReason.PROVIDER_ACCOUNT_STATE_UNKNOWN in result.reason_codes
    assert result.reason_codes == tuple(
        sorted(
            set(result.reason_codes),
            key=lambda reason: list(ProviderCapabilityGuardReason).index(reason),
        )
    )


def test_repeated_evidence_failures_are_deduplicated():
    result = ProviderCapabilityGuard().evaluate(context(capability_evidence=None), NOW)

    assert result.reason_codes == (
        ProviderCapabilityGuardReason.PROVIDER_CAPABILITY_EVIDENCE_MISSING,
    )


def test_invalid_evidence_metadata_is_not_echoed_as_trusted_version():
    result = ProviderCapabilityGuard().evaluate(
        context(capability_evidence=evidence(capability_version="sensitive-version")),
        NOW,
    )

    assert result.capability_version is None
    assert "sensitive-version" not in repr(result)


def test_complete_check_order_is_stable():
    result = ProviderCapabilityGuard().evaluate(context(), NOW)

    assert tuple(summary.check for summary in result.checks) == tuple(
        ProviderCapabilityGuardCheck
    )


def test_partial_send_bindings_never_pass():
    binding = identity()
    variants = (
        context(phase=ProviderCapabilityGuardPhase.SEND),
        context(phase=ProviderCapabilityGuardPhase.SEND, snapshot_identity=binding),
        context(
            phase=ProviderCapabilityGuardPhase.SEND,
            snapshot_identity=binding,
            outbound_message_id=31,
        ),
    )

    for candidate in variants:
        result = ProviderCapabilityGuard().evaluate(candidate, NOW)
        assert result.decision is not ProviderCapabilityGuardDecision.PASSED


def test_module_has_no_database_network_settings_clock_or_logging_imports():
    source_path = Path(guard_module.__file__)
    source = source_path.read_text(encoding="utf-8")
    tree = ast.parse(source)
    banned_roots = {
        "sqlalchemy",
        "requests",
        "httpx",
        "logging",
        "pathlib",
        "random",
        "uuid",
    }
    imported_roots = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported_roots.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            imported_roots.add(node.module.split(".")[0])

    assert imported_roots.isdisjoint(banned_roots)
    assert "app.core.config" not in source
    assert "Session" not in source
    assert "datetime.now" not in source
    assert "datetime.utcnow" not in source
    assert "WhatsAppService" not in source
    assert "ProviderCapabilityGuard.evaluate" not in source


def test_evaluate_signature_has_only_explicit_context_and_time():
    signature = inspect.signature(ProviderCapabilityGuard.evaluate)

    assert tuple(signature.parameters) == ("self", "context", "evaluated_at")


def test_module_does_not_expose_operational_provider_objects():
    forbidden = {
        "Session",
        "WhatsAppService",
        "Dispatcher",
        "ProviderAdapter",
        "ProviderClient",
        "HttpClient",
    }

    assert forbidden.isdisjoint(vars(guard_module))


def test_result_never_contains_identity_objects_or_component_values():
    result = ProviderCapabilityGuard().evaluate(context(), NOW)

    assert not any(
        isinstance(getattr(result, item.name), ProviderBindingIdentity)
        for item in fields(result)
    )
    assert not hasattr(result, "component_types")
    assert not hasattr(result, "capability_evidence")


def test_context_and_evidence_objects_remain_unchanged_after_blocked_evaluation():
    original_evidence = evidence(kill_switch_state=ProviderKillSwitchState.ACTIVE)
    original_context = context(capability_evidence=original_evidence)
    copied_context = replace(original_context)
    copied_evidence = replace(original_evidence)

    ProviderCapabilityGuard().evaluate(original_context, NOW)

    assert original_context == copied_context
    assert original_evidence == copied_evidence
