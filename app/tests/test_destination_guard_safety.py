import ast
from dataclasses import FrozenInstanceError, fields, replace
from datetime import datetime, timedelta, timezone
import inspect
from pathlib import Path

import pytest

import app.services.destination_guard as destination_guard_module
from app.services.destination_guard import (
    DESTINATION_POLICY_VERSION,
    WHATSAPP_NORMALIZATION_VERSION,
    DestinationGuard,
    DestinationGuardCheck,
    DestinationGuardCheckDecision,
    DestinationGuardContext,
    DestinationGuardDecision,
    DestinationGuardInputError,
    DestinationGuardPhase,
    DestinationGuardReason,
    DestinationGuardResult,
    DestinationNumberKind,
    DestinationPolicyEvidence,
    DestinationPolicyState,
)


NOW = datetime(2026, 8, 19, 12, 0, tzinfo=timezone.utc)
DESTINATION = "+5511999999999"


def evidence(**overrides) -> DestinationPolicyEvidence:
    values = {
        "workspace_id": 1,
        "environment": "staging",
        "channel": "whatsapp",
        "destination": DESTINATION,
        "normalization_version": WHATSAPP_NORMALIZATION_VERSION,
        "policy_version": DESTINATION_POLICY_VERSION,
        "available": True,
        "environment_state": DestinationPolicyState.ALLOWED,
        "region_state": DestinationPolicyState.ALLOWED,
        "number_kind": DestinationNumberKind.TEST,
        "test_number_state": DestinationPolicyState.ALLOWED,
        "real_destination_state": DestinationPolicyState.BLOCKED,
        "evaluated_at": NOW,
        "valid_until": NOW + timedelta(minutes=1),
    }
    values.update(overrides)
    return DestinationPolicyEvidence(**values)


def context(**overrides) -> DestinationGuardContext:
    values = {
        "phase": DestinationGuardPhase.PREPARATION,
        "workspace_id": 1,
        "job_id": 2,
        "notification_recipient_id": 3,
        "channel": "whatsapp",
        "environment": "staging",
        "recipient_destination": DESTINATION,
        "recipient_normalization_version": WHATSAPP_NORMALIZATION_VERSION,
        "recipient_active": True,
        "recipient_updated_at": NOW,
        "policy_evidence": evidence(),
    }
    values.update(overrides)
    return DestinationGuardContext(**values)


def test_public_contract_is_closed_and_result_has_no_destination_field():
    assert {member for member in dir(DestinationGuard) if not member.startswith("_")} == {
        "evaluate"
    }
    assert tuple(item.value for item in DestinationGuardDecision) == (
        "passed",
        "blocked",
        "indeterminate",
    )
    assert "destination" not in {field.name for field in fields(DestinationGuardResult)}
    assert tuple(reason.value for reason in DestinationGuardReason) == (
        "destination_allowed",
        "destination_missing",
        "destination_channel_unsupported",
        "destination_format_invalid",
        "destination_normalization_version_unsupported",
        "destination_environment_not_allowed",
        "destination_region_not_allowed",
        "destination_test_number_required",
        "destination_test_number_not_allowed",
        "destination_cross_workspace",
        "destination_recipient_snapshot_mismatch",
        "destination_snapshot_outbox_mismatch",
        "destination_changed_since_preparation",
        "destination_recipient_inactive",
        "destination_policy_blocked",
        "destination_context_incomplete",
        "destination_policy_evidence_missing",
        "destination_policy_evidence_stale",
        "destination_policy_evidence_invalid",
        "destination_policy_unavailable",
    )


def test_context_evidence_checks_and_result_are_frozen_and_sensitive_repr_is_redacted():
    guard_context = context()
    policy_evidence = evidence()
    result = DestinationGuard().evaluate(guard_context, NOW)

    for frozen, name in (
        (guard_context, "workspace_id"),
        (policy_evidence, "workspace_id"),
        (result, "workspace_id"),
        (result.checks[0], "decision"),
    ):
        with pytest.raises(FrozenInstanceError):
            setattr(frozen, name, 999)
    assert DESTINATION not in repr(guard_context)
    assert DESTINATION not in repr(policy_evidence)
    assert DESTINATION not in repr(result)


def test_repeated_evaluation_is_deterministic_and_does_not_mutate_inputs():
    guard_context = context()
    before_context = repr(guard_context)
    before_evidence = repr(guard_context.policy_evidence)

    first = DestinationGuard().evaluate(guard_context, NOW)
    second = DestinationGuard().evaluate(guard_context, NOW)

    assert first == second
    assert repr(guard_context) == before_context
    assert repr(guard_context.policy_evidence) == before_evidence


def test_blocked_precedes_indeterminate_and_reasons_remain_canonical():
    result = DestinationGuard().evaluate(
        context(
            recipient_destination="invalid",
            policy_evidence=evidence(
                destination="invalid",
                evaluated_at=NOW - timedelta(minutes=6),
                valid_until=NOW + timedelta(minutes=1),
            ),
        ),
        NOW,
    )

    assert result.decision is DestinationGuardDecision.BLOCKED
    assert result.primary_reason is DestinationGuardReason.DESTINATION_FORMAT_INVALID
    assert result.reason_codes == (
        DestinationGuardReason.DESTINATION_FORMAT_INVALID,
        DestinationGuardReason.DESTINATION_POLICY_EVIDENCE_STALE,
    )
    assert len(result.reason_codes) == len(set(result.reason_codes))


def test_multiple_indeterminate_checks_deduplicate_evidence_reason():
    result = DestinationGuard().evaluate(context(policy_evidence=None), NOW)

    assert result.reason_codes == (
        DestinationGuardReason.DESTINATION_POLICY_EVIDENCE_MISSING,
    )
    assert len(result.reason_codes) == len(set(result.reason_codes))


def test_wrong_evidence_object_is_invalid_not_missing():
    result = DestinationGuard().evaluate(context(policy_evidence=object()), NOW)

    assert result.reason_codes == (
        DestinationGuardReason.DESTINATION_POLICY_EVIDENCE_INVALID,
    )
    assert result.decision is DestinationGuardDecision.INDETERMINATE


@pytest.mark.parametrize(
    ("field", "value"),
    (
        ("available", "yes"),
        ("environment_state", "allowed"),
        ("region_state", "allowed"),
        ("number_kind", "test"),
        ("test_number_state", "allowed"),
        ("real_destination_state", "blocked"),
        ("evaluated_at", datetime(2026, 8, 19, 12, 0)),
        ("valid_until", datetime(2026, 8, 19, 12, 1)),
    ),
)
def test_malformed_evidence_never_passes(field: str, value):
    result = DestinationGuard().evaluate(
        context(policy_evidence=replace(evidence(), **{field: value})),
        NOW,
    )

    assert result.decision is not DestinationGuardDecision.PASSED
    assert DestinationGuardReason.DESTINATION_POLICY_EVIDENCE_INVALID in result.reason_codes


def test_invalid_validity_window_is_indeterminate():
    result = DestinationGuard().evaluate(
        context(
            policy_evidence=evidence(
                evaluated_at=NOW,
                valid_until=NOW - timedelta(microseconds=1),
            )
        ),
        NOW,
    )

    assert result.decision is DestinationGuardDecision.INDETERMINATE
    assert DestinationGuardReason.DESTINATION_POLICY_EVIDENCE_INVALID in result.reason_codes


def test_partial_snapshot_and_outbox_bundles_never_pass():
    partial_contexts = (
        context(snapshot_destination=DESTINATION),
        context(snapshot_normalization_version=WHATSAPP_NORMALIZATION_VERSION),
        context(outbound_message_id=4),
        context(outbox_destination=DESTINATION),
        context(outbox_normalization_version=WHATSAPP_NORMALIZATION_VERSION),
    )

    for partial in partial_contexts:
        result = DestinationGuard().evaluate(partial, NOW)
        assert result.decision is DestinationGuardDecision.INDETERMINATE
        assert DestinationGuardReason.DESTINATION_CONTEXT_INCOMPLETE in result.reason_codes


def test_snapshot_and_outbox_mismatches_do_not_echo_sensitive_values():
    other_destination = "+5511888888888"
    result = DestinationGuard().evaluate(
        context(
            phase=DestinationGuardPhase.SEND,
            snapshot_destination=other_destination,
            snapshot_normalization_version=WHATSAPP_NORMALIZATION_VERSION,
            outbound_message_id=4,
            outbox_destination=DESTINATION,
            outbox_normalization_version=WHATSAPP_NORMALIZATION_VERSION,
        ),
        NOW,
    )

    rendered = repr(result) + str(result.reason_codes)
    assert DESTINATION not in rendered
    assert other_destination not in rendered
    assert result.decision is DestinationGuardDecision.BLOCKED


def test_sanitized_input_error_never_contains_sensitive_values():
    sensitive_context = context(workspace_id=0)

    with pytest.raises(DestinationGuardInputError) as error:
        DestinationGuard().evaluate(sensitive_context, NOW)

    assert DESTINATION not in str(error.value)
    assert str(error.value) == (
        "Destination guard input invalid: destination_context_incomplete."
    )


def test_checks_are_complete_ordered_and_minimized():
    result = DestinationGuard().evaluate(context(), NOW)

    assert tuple(summary.check for summary in result.checks) == tuple(DestinationGuardCheck)
    assert all(
        summary.decision is DestinationGuardCheckDecision.PASSED
        for summary in result.checks
    )
    assert all(not hasattr(summary, "reason_codes") for summary in result.checks)


def test_module_has_no_database_network_settings_clock_or_logging_imports():
    source_path = Path(destination_guard_module.__file__)
    source = source_path.read_text(encoding="utf-8")
    tree = ast.parse(source)
    imported_roots: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported_roots.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            imported_roots.add(node.module.split(".")[0])

    assert imported_roots.isdisjoint(
        {
            "sqlalchemy",
            "requests",
            "httpx",
            "socket",
            "pathlib",
            "os",
            "logging",
            "random",
            "uuid",
        }
    )
    assert "datetime.now" not in source
    assert "datetime.utcnow" not in source
    assert "Session" not in source
    assert "commit(" not in source
    assert "rollback(" not in source
    assert "flush(" not in source


def test_evaluate_signature_has_only_explicit_context_and_time():
    signature = inspect.signature(DestinationGuard.evaluate)

    assert tuple(signature.parameters) == ("self", "context", "evaluated_at")
    assert signature.parameters["evaluated_at"].default is inspect.Parameter.empty


def test_module_does_not_expose_provider_capability_guard_or_operational_objects():
    assert not hasattr(destination_guard_module, "ProviderCapabilityGuard")
    assert not hasattr(destination_guard_module, "Session")
    assert not hasattr(destination_guard_module, "WhatsAppService")
    assert not hasattr(destination_guard_module, "Dispatcher")
