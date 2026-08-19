from dataclasses import replace
from datetime import datetime, timedelta, timezone

import pytest

from app.services.provider_capability_guard import (
    META_PROVIDER,
    PREPARATION_CAPABILITY_MAX_AGE,
    PREPARATION_RATE_MAX_AGE,
    PREPARATION_SWITCH_MAX_AGE,
    PROVIDER_CAPABILITY_VERSION,
    PROVIDER_FEATURE_FLAG_VERSION,
    PROVIDER_KILL_SWITCH_VERSION,
    PROVIDER_RATE_STATE_VERSION,
    PROVIDER_READINESS_SOURCE_VERSION,
    SEND_CAPABILITY_MAX_AGE,
    SEND_RATE_MAX_AGE,
    SEND_SWITCH_MAX_AGE,
    SUPPORTED_LANGUAGE,
    SUPPORTED_RENDERING_VERSION,
    TEMPLATE_MESSAGE_TYPE,
    WHATSAPP_CHANNEL,
    ProviderBindingIdentity,
    ProviderCapabilityEvidence,
    ProviderCapabilityGuard,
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


def evidence(**overrides) -> ProviderCapabilityEvidence:
    defaults = {
        "workspace_id": 7,
        "environment": "staging",
        "channel": WHATSAPP_CHANNEL,
        "message_type": TEMPLATE_MESSAGE_TYPE,
        "provider": META_PROVIDER,
        "provider_account_reference": "sensitive-account-reference",
        "provider_route_key": "sensitive-route-reference",
        "provider_template_id": "sensitive-template-id",
        "provider_template_name": "sensitive-template-name",
        "capability_version": PROVIDER_CAPABILITY_VERSION,
        "source_version": PROVIDER_READINESS_SOURCE_VERSION,
        "available": True,
        "supported_message_types": (TEMPLATE_MESSAGE_TYPE,),
        "supported_languages": (SUPPORTED_LANGUAGE,),
        "supported_rendering_versions": (SUPPORTED_RENDERING_VERSION,),
        "supported_component_types": ("header", "body"),
        "environment_state": ProviderReadinessState.READY,
        "capability_state": ProviderReadinessState.READY,
        "account_state": ProviderReadinessState.READY,
        "route_state": ProviderReadinessState.READY,
        "template_state": ProviderReadinessState.READY,
        "kill_switch_state": ProviderKillSwitchState.INACTIVE,
        "feature_state": ProviderFeatureState.ENABLED,
        "rate_state": ProviderRateState.READY,
        "kill_switch_version": PROVIDER_KILL_SWITCH_VERSION,
        "feature_flag_version": PROVIDER_FEATURE_FLAG_VERSION,
        "rate_state_version": PROVIDER_RATE_STATE_VERSION,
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


def context(**overrides) -> ProviderCapabilityGuardContext:
    defaults = {
        "phase": ProviderCapabilityGuardPhase.PREPARATION,
        "workspace_id": 7,
        "job_id": 11,
        "environment": "staging",
        "channel": WHATSAPP_CHANNEL,
        "message_type": TEMPLATE_MESSAGE_TYPE,
        "provider": META_PROVIDER,
        "provider_account_reference": "sensitive-account-reference",
        "provider_route_key": "sensitive-route-reference",
        "provider_template_id": "sensitive-template-id",
        "provider_template_name": "sensitive-template-name",
        "template_language": SUPPORTED_LANGUAGE,
        "rendering_version": SUPPORTED_RENDERING_VERSION,
        "component_types": ("body",),
        "capability_evidence": evidence(),
    }
    defaults.update(overrides)
    return ProviderCapabilityGuardContext(**defaults)


def identity(**overrides) -> ProviderBindingIdentity:
    defaults = {
        "workspace_id": 7,
        "environment": "staging",
        "channel": WHATSAPP_CHANNEL,
        "message_type": TEMPLATE_MESSAGE_TYPE,
        "provider": META_PROVIDER,
        "provider_account_reference": "sensitive-account-reference",
        "provider_route_key": "sensitive-route-reference",
        "provider_template_id": "sensitive-template-id",
        "provider_template_name": "sensitive-template-name",
        "template_language": SUPPORTED_LANGUAGE,
        "rendering_version": SUPPORTED_RENDERING_VERSION,
        "component_types": ("body",),
    }
    defaults.update(overrides)
    return ProviderBindingIdentity(**defaults)


def evaluate(**overrides):
    return ProviderCapabilityGuard().evaluate(context(**overrides), NOW)


def test_preparation_happy_path_passes_without_authorizing_send():
    result = evaluate()

    assert result.decision is ProviderCapabilityGuardDecision.PASSED
    assert result.reason_codes == (
        ProviderCapabilityGuardReason.PROVIDER_CAPABILITY_ALLOWED,
    )
    assert result.retryable is False
    assert result.phase is ProviderCapabilityGuardPhase.PREPARATION


def test_send_happy_path_requires_current_matching_bindings():
    binding = identity()
    result = evaluate(
        phase=ProviderCapabilityGuardPhase.SEND,
        snapshot_identity=binding,
        outbound_message_id=31,
        outbox_identity=binding,
    )

    assert result.decision is ProviderCapabilityGuardDecision.PASSED
    assert result.outbound_message_id == 31
    assert result.phase is ProviderCapabilityGuardPhase.SEND


@pytest.mark.parametrize("component_types", [("body",), ("header", "body")])
def test_supported_component_contracts_pass(component_types):
    result = evaluate(component_types=component_types)

    assert result.decision is ProviderCapabilityGuardDecision.PASSED


@pytest.mark.parametrize(
    ("overrides", "reason"),
    [
        ({"provider": "twilio"}, ProviderCapabilityGuardReason.PROVIDER_UNSUPPORTED),
        ({"channel": "sms"}, ProviderCapabilityGuardReason.PROVIDER_UNSUPPORTED),
        (
            {"message_type": "text"},
            ProviderCapabilityGuardReason.PROVIDER_MESSAGE_TYPE_UNSUPPORTED,
        ),
        (
            {"template_language": "en_US"},
            ProviderCapabilityGuardReason.PROVIDER_LANGUAGE_UNSUPPORTED,
        ),
        (
            {"rendering_version": "legacy-v1"},
            ProviderCapabilityGuardReason.PROVIDER_RENDERING_VERSION_UNSUPPORTED,
        ),
        (
            {"environment": "production"},
            ProviderCapabilityGuardReason.PROVIDER_ENVIRONMENT_NOT_ALLOWED,
        ),
        (
            {"environment": "unknown"},
            ProviderCapabilityGuardReason.PROVIDER_ENVIRONMENT_NOT_ALLOWED,
        ),
    ],
)
def test_catalog_rejects_unsupported_binding(overrides, reason):
    result = evaluate(**overrides)

    assert result.decision is ProviderCapabilityGuardDecision.BLOCKED
    assert reason in result.reason_codes


@pytest.mark.parametrize(
    "component_types",
    [(), ("header",), ("buttons", "body"), ("body", "header"), ("body", "body"), ["body"]],
)
def test_component_shape_is_closed_and_ordered(component_types):
    result = evaluate(component_types=component_types)

    assert result.decision is ProviderCapabilityGuardDecision.BLOCKED
    assert (
        ProviderCapabilityGuardReason.PROVIDER_COMPONENT_TYPE_UNSUPPORTED
        in result.reason_codes
    )


@pytest.mark.parametrize(
    ("field_name", "value", "reason"),
    [
        (
            "provider_account_reference",
            " ",
            ProviderCapabilityGuardReason.PROVIDER_ACCOUNT_REFERENCE_MISSING,
        ),
        (
            "provider_route_key",
            "",
            ProviderCapabilityGuardReason.PROVIDER_ROUTE_MISSING,
        ),
        (
            "provider_route_key",
            "route\nkey",
            ProviderCapabilityGuardReason.PROVIDER_ROUTE_MISSING,
        ),
        (
            "provider_template_id",
            None,
            ProviderCapabilityGuardReason.PROVIDER_TEMPLATE_IDENTITY_INCOMPLETE,
        ),
        (
            "provider_template_name",
            " ",
            ProviderCapabilityGuardReason.PROVIDER_TEMPLATE_IDENTITY_INCOMPLETE,
        ),
    ],
)
def test_required_provider_identity_is_fail_closed(field_name, value, reason):
    result = evaluate(**{field_name: value})

    assert result.decision is ProviderCapabilityGuardDecision.BLOCKED
    assert reason in result.reason_codes


@pytest.mark.parametrize(
    "overrides",
    [
        {"snapshot_identity": object()},
        {"outbox_identity": identity()},
        {"outbound_message_id": 31},
        {"outbound_message_id": 0},
        {"snapshot_identity": identity(), "outbound_message_id": 31},
    ],
)
def test_partial_or_malformed_bindings_are_indeterminate(overrides):
    result = evaluate(**overrides)

    assert result.decision is ProviderCapabilityGuardDecision.INDETERMINATE
    assert (
        ProviderCapabilityGuardReason.PROVIDER_CONTEXT_INCOMPLETE
        in result.reason_codes
    )


def test_send_without_snapshot_and_outbox_is_indeterminate():
    result = evaluate(phase=ProviderCapabilityGuardPhase.SEND)

    assert result.decision is ProviderCapabilityGuardDecision.INDETERMINATE
    assert result.retryable is True


@pytest.mark.parametrize(
    ("field_name", "value"),
    [
        ("provider", "other"),
        ("provider_account_reference", "other-account"),
        ("provider_route_key", "other-route"),
        ("provider_template_id", "other-template-id"),
        ("provider_template_name", "other-template-name"),
        ("template_language", "en_US"),
        ("rendering_version", "other-rendering"),
        ("component_types", ("header", "body")),
    ],
)
def test_snapshot_or_outbox_identity_mismatch_blocks(field_name, value):
    mismatched = identity(**{field_name: value})
    result = evaluate(snapshot_identity=mismatched)

    assert result.decision is ProviderCapabilityGuardDecision.BLOCKED
    assert (
        ProviderCapabilityGuardReason.PROVIDER_SNAPSHOT_OUTBOX_MISMATCH
        in result.reason_codes
    )


def test_binding_cross_workspace_blocks_without_enumeration():
    result = evaluate(snapshot_identity=identity(workspace_id=999))

    assert result.decision is ProviderCapabilityGuardDecision.BLOCKED
    assert result.primary_reason is ProviderCapabilityGuardReason.PROVIDER_CROSS_WORKSPACE


def test_evidence_cross_workspace_blocks():
    result = evaluate(capability_evidence=evidence(workspace_id=999))

    assert result.decision is ProviderCapabilityGuardDecision.BLOCKED
    assert ProviderCapabilityGuardReason.PROVIDER_CROSS_WORKSPACE in result.reason_codes


@pytest.mark.parametrize(
    "field_name",
    [
        "environment",
        "channel",
        "message_type",
        "provider",
        "provider_account_reference",
        "provider_route_key",
        "provider_template_id",
        "provider_template_name",
    ],
)
def test_evidence_binding_mismatch_is_indeterminate(field_name):
    result = evaluate(capability_evidence=evidence(**{field_name: "mismatch"}))

    assert result.decision is ProviderCapabilityGuardDecision.INDETERMINATE
    assert (
        ProviderCapabilityGuardReason.PROVIDER_CAPABILITY_EVIDENCE_INVALID
        in result.reason_codes
    )


@pytest.mark.parametrize(
    ("evidence_value", "reason"),
    [
        (None, ProviderCapabilityGuardReason.PROVIDER_CAPABILITY_EVIDENCE_MISSING),
        (object(), ProviderCapabilityGuardReason.PROVIDER_CAPABILITY_EVIDENCE_INVALID),
        (
            evidence(available=False),
            ProviderCapabilityGuardReason.PROVIDER_READINESS_UNAVAILABLE,
        ),
    ],
)
def test_missing_invalid_or_unavailable_evidence_is_indeterminate(
    evidence_value,
    reason,
):
    result = evaluate(capability_evidence=evidence_value)

    assert result.decision is ProviderCapabilityGuardDecision.INDETERMINATE
    assert result.reason_codes == (reason,)


@pytest.mark.parametrize(
    ("field_name", "reason"),
    [
        ("environment_state", ProviderCapabilityGuardReason.PROVIDER_ENVIRONMENT_NOT_ALLOWED),
        ("capability_state", ProviderCapabilityGuardReason.PROVIDER_CAPABILITY_NOT_SUPPORTED),
        ("account_state", ProviderCapabilityGuardReason.PROVIDER_ACCOUNT_INACTIVE),
        ("route_state", ProviderCapabilityGuardReason.PROVIDER_ROUTE_UNAVAILABLE),
        ("template_state", ProviderCapabilityGuardReason.PROVIDER_TEMPLATE_UNAVAILABLE),
    ],
)
def test_explicit_readiness_block_is_blocked(field_name, reason):
    result = evaluate(
        capability_evidence=evidence(**{field_name: ProviderReadinessState.BLOCKED})
    )

    assert result.decision is ProviderCapabilityGuardDecision.BLOCKED
    assert reason in result.reason_codes


@pytest.mark.parametrize(
    ("field_name", "reason"),
    [
        ("account_state", ProviderCapabilityGuardReason.PROVIDER_ACCOUNT_STATE_UNKNOWN),
        ("route_state", ProviderCapabilityGuardReason.PROVIDER_ROUTE_STATE_UNKNOWN),
        ("template_state", ProviderCapabilityGuardReason.PROVIDER_TEMPLATE_STATE_UNKNOWN),
    ],
)
def test_unknown_readiness_state_is_indeterminate(field_name, reason):
    result = evaluate(
        capability_evidence=evidence(**{field_name: ProviderReadinessState.UNKNOWN})
    )

    assert result.decision is ProviderCapabilityGuardDecision.INDETERMINATE
    assert reason in result.reason_codes


def test_unknown_capability_or_environment_state_is_indeterminate():
    result = evaluate(
        capability_evidence=evidence(
            environment_state=ProviderReadinessState.UNKNOWN,
            capability_state=ProviderReadinessState.UNKNOWN,
        )
    )

    assert result.decision is ProviderCapabilityGuardDecision.INDETERMINATE
    assert result.reason_codes == (
        ProviderCapabilityGuardReason.PROVIDER_READINESS_UNAVAILABLE,
    )


def test_kill_switch_active_blocks():
    result = evaluate(
        capability_evidence=evidence(
            kill_switch_state=ProviderKillSwitchState.ACTIVE
        )
    )

    assert result.decision is ProviderCapabilityGuardDecision.BLOCKED
    assert (
        ProviderCapabilityGuardReason.PROVIDER_KILL_SWITCH_ACTIVE
        in result.reason_codes
    )


def test_feature_disabled_blocks():
    result = evaluate(
        capability_evidence=evidence(feature_state=ProviderFeatureState.DISABLED)
    )

    assert result.decision is ProviderCapabilityGuardDecision.BLOCKED
    assert ProviderCapabilityGuardReason.PROVIDER_FEATURE_DISABLED in result.reason_codes


@pytest.mark.parametrize(
    ("field_name", "value", "reason"),
    [
        (
            "kill_switch_state",
            ProviderKillSwitchState.UNKNOWN,
            ProviderCapabilityGuardReason.PROVIDER_KILL_SWITCH_STATE_UNKNOWN,
        ),
        (
            "feature_state",
            ProviderFeatureState.UNKNOWN,
            ProviderCapabilityGuardReason.PROVIDER_FEATURE_STATE_UNKNOWN,
        ),
        (
            "rate_state",
            ProviderRateState.UNKNOWN,
            ProviderCapabilityGuardReason.PROVIDER_RATE_STATE_UNKNOWN,
        ),
    ],
)
def test_unknown_operational_state_is_indeterminate(field_name, value, reason):
    result = evaluate(capability_evidence=evidence(**{field_name: value}))

    assert result.decision is ProviderCapabilityGuardDecision.INDETERMINATE
    assert reason in result.reason_codes


def test_rate_limited_is_the_only_retryable_block():
    result = evaluate(capability_evidence=evidence(rate_state=ProviderRateState.LIMITED))

    assert result.decision is ProviderCapabilityGuardDecision.BLOCKED
    assert result.reason_codes == (
        ProviderCapabilityGuardReason.PROVIDER_RATE_LIMITED,
    )
    assert result.retryable is True


def test_rate_limit_with_other_block_is_not_retryable():
    result = evaluate(
        capability_evidence=evidence(
            rate_state=ProviderRateState.LIMITED,
            kill_switch_state=ProviderKillSwitchState.ACTIVE,
        )
    )

    assert result.decision is ProviderCapabilityGuardDecision.BLOCKED
    assert result.retryable is False


@pytest.mark.parametrize(
    ("field_name", "supported"),
    [
        ("supported_message_types", ("text",)),
        ("supported_languages", ("en_US",)),
        ("supported_rendering_versions", ("legacy-v1",)),
        ("supported_component_types", ("body",)),
    ],
)
def test_capability_catalog_must_cover_requested_binding(field_name, supported):
    overrides = {field_name: supported}
    context_overrides = {"component_types": ("header", "body")} if field_name == "supported_component_types" else {}
    result = evaluate(capability_evidence=evidence(**overrides), **context_overrides)

    assert result.decision is ProviderCapabilityGuardDecision.BLOCKED


@pytest.mark.parametrize(
    ("phase", "group", "max_age"),
    [
        (ProviderCapabilityGuardPhase.PREPARATION, "capability", PREPARATION_CAPABILITY_MAX_AGE),
        (ProviderCapabilityGuardPhase.SEND, "capability", SEND_CAPABILITY_MAX_AGE),
        (ProviderCapabilityGuardPhase.PREPARATION, "kill_switch", PREPARATION_SWITCH_MAX_AGE),
        (ProviderCapabilityGuardPhase.SEND, "kill_switch", SEND_SWITCH_MAX_AGE),
        (ProviderCapabilityGuardPhase.PREPARATION, "feature", PREPARATION_SWITCH_MAX_AGE),
        (ProviderCapabilityGuardPhase.SEND, "feature", SEND_SWITCH_MAX_AGE),
        (ProviderCapabilityGuardPhase.PREPARATION, "rate", PREPARATION_RATE_MAX_AGE),
        (ProviderCapabilityGuardPhase.SEND, "rate", SEND_RATE_MAX_AGE),
    ],
)
def test_exact_freshness_boundary_is_accepted(phase, group, max_age):
    group_field = {
        "capability": "capability_evaluated_at",
        "kill_switch": "kill_switch_evaluated_at",
        "feature": "feature_evaluated_at",
        "rate": "rate_evaluated_at",
    }[group]
    binding_args = {}
    if phase is ProviderCapabilityGuardPhase.SEND:
        binding = identity()
        binding_args = {
            "snapshot_identity": binding,
            "outbound_message_id": 31,
            "outbox_identity": binding,
        }
    result = evaluate(
        phase=phase,
        capability_evidence=evidence(**{group_field: NOW - max_age}),
        **binding_args,
    )

    assert result.decision is ProviderCapabilityGuardDecision.PASSED


@pytest.mark.parametrize(
    ("phase", "group", "max_age"),
    [
        (ProviderCapabilityGuardPhase.PREPARATION, "capability", PREPARATION_CAPABILITY_MAX_AGE),
        (ProviderCapabilityGuardPhase.SEND, "capability", SEND_CAPABILITY_MAX_AGE),
        (ProviderCapabilityGuardPhase.PREPARATION, "kill_switch", PREPARATION_SWITCH_MAX_AGE),
        (ProviderCapabilityGuardPhase.SEND, "kill_switch", SEND_SWITCH_MAX_AGE),
        (ProviderCapabilityGuardPhase.PREPARATION, "feature", PREPARATION_SWITCH_MAX_AGE),
        (ProviderCapabilityGuardPhase.SEND, "feature", SEND_SWITCH_MAX_AGE),
        (ProviderCapabilityGuardPhase.PREPARATION, "rate", PREPARATION_RATE_MAX_AGE),
        (ProviderCapabilityGuardPhase.SEND, "rate", SEND_RATE_MAX_AGE),
    ],
)
def test_stale_evidence_is_indeterminate(phase, group, max_age):
    group_field = {
        "capability": "capability_evaluated_at",
        "kill_switch": "kill_switch_evaluated_at",
        "feature": "feature_evaluated_at",
        "rate": "rate_evaluated_at",
    }[group]
    binding_args = {}
    if phase is ProviderCapabilityGuardPhase.SEND:
        binding = identity()
        binding_args = {
            "snapshot_identity": binding,
            "outbound_message_id": 31,
            "outbox_identity": binding,
        }
    result = evaluate(
        phase=phase,
        capability_evidence=evidence(
            **{group_field: NOW - max_age - timedelta(microseconds=1)}
        ),
        **binding_args,
    )

    assert result.decision is ProviderCapabilityGuardDecision.INDETERMINATE
    assert (
        ProviderCapabilityGuardReason.PROVIDER_CAPABILITY_EVIDENCE_STALE
        in result.reason_codes
    )


@pytest.mark.parametrize(
    "overrides",
    [
        {"capability_evaluated_at": NOW + timedelta(microseconds=1)},
        {"kill_switch_evaluated_at": NOW + timedelta(microseconds=1)},
        {"feature_evaluated_at": NOW + timedelta(microseconds=1)},
        {"rate_evaluated_at": NOW + timedelta(microseconds=1)},
        {"capability_valid_until": NOW - timedelta(seconds=2)},
        {"kill_switch_valid_until": NOW - timedelta(seconds=2)},
        {"feature_valid_until": NOW - timedelta(seconds=2)},
        {"rate_valid_until": NOW - timedelta(seconds=2)},
    ],
)
def test_future_or_invalid_evidence_window_is_indeterminate(overrides):
    result = evaluate(capability_evidence=evidence(**overrides))

    assert result.decision is ProviderCapabilityGuardDecision.INDETERMINATE
    assert (
        ProviderCapabilityGuardReason.PROVIDER_CAPABILITY_EVIDENCE_INVALID
        in result.reason_codes
    )


@pytest.mark.parametrize(
    ("field_name", "value"),
    [
        ("capability_version", "unknown"),
        ("source_version", "unknown"),
        ("kill_switch_version", "unknown"),
        ("feature_flag_version", "unknown"),
        ("rate_state_version", "unknown"),
        ("supported_message_types", []),
        ("supported_languages", ()),
        ("supported_component_types", ("body", "body")),
        ("account_state", "ready"),
        ("kill_switch_state", "inactive"),
        ("rate_evaluated_at", NOW.replace(tzinfo=None)),
    ],
)
def test_malformed_evidence_never_passes(field_name, value):
    result = evaluate(capability_evidence=evidence(**{field_name: value}))

    assert result.decision is ProviderCapabilityGuardDecision.INDETERMINATE
    assert (
        ProviderCapabilityGuardReason.PROVIDER_CAPABILITY_EVIDENCE_INVALID
        in result.reason_codes
    )


@pytest.mark.parametrize(
    "evaluated_at",
    [NOW.replace(tzinfo=None), NOW.astimezone(timezone(timedelta(hours=-3))), "now"],
)
def test_evaluated_at_must_be_explicit_utc(evaluated_at):
    with pytest.raises(ProviderCapabilityGuardInputError):
        ProviderCapabilityGuard().evaluate(context(), evaluated_at)


@pytest.mark.parametrize(
    "bad_context",
    [None, object(), replace(context(), phase="send"), replace(context(), workspace_id=0), replace(context(), job_id=True)],
)
def test_invalid_context_shape_raises_sanitized_error(bad_context):
    with pytest.raises(ProviderCapabilityGuardInputError) as raised:
        ProviderCapabilityGuard().evaluate(bad_context, NOW)

    assert "sensitive" not in str(raised.value)


def test_result_contains_only_sanitized_evidence_metadata():
    result = evaluate()

    assert result.capability_version == PROVIDER_CAPABILITY_VERSION
    assert result.source_version == PROVIDER_READINESS_SOURCE_VERSION
    assert result.kill_switch_version == PROVIDER_KILL_SWITCH_VERSION
    assert result.feature_flag_version == PROVIDER_FEATURE_FLAG_VERSION
    assert result.rate_state_version == PROVIDER_RATE_STATE_VERSION
    assert not hasattr(result, "provider_account_reference")
    assert not hasattr(result, "provider_route_key")
    assert not hasattr(result, "provider_template_id")
    assert not hasattr(result, "provider_template_name")
