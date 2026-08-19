from dataclasses import replace
from datetime import datetime, timedelta, timezone

import pytest

from app.services.destination_guard import (
    DESTINATION_POLICY_VERSION,
    PREPARATION_POLICY_MAX_AGE,
    SEND_POLICY_MAX_AGE,
    WHATSAPP_NORMALIZATION_VERSION,
    DestinationGuard,
    DestinationGuardContext,
    DestinationGuardDecision,
    DestinationGuardInputError,
    DestinationGuardPhase,
    DestinationGuardReason,
    DestinationNumberKind,
    DestinationPolicyEvidence,
    DestinationPolicyState,
)


NOW = datetime(2026, 8, 19, 12, 0, tzinfo=timezone.utc)
DESTINATION = "+5511999999999"


def policy_evidence(**overrides) -> DestinationPolicyEvidence:
    values = {
        "workspace_id": 10,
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
        "evaluated_at": NOW - timedelta(seconds=5),
        "valid_until": NOW + timedelta(minutes=1),
    }
    values.update(overrides)
    return DestinationPolicyEvidence(**values)


def guard_context(**overrides) -> DestinationGuardContext:
    values = {
        "phase": DestinationGuardPhase.PREPARATION,
        "workspace_id": 10,
        "job_id": 20,
        "notification_recipient_id": 30,
        "channel": "whatsapp",
        "environment": "staging",
        "recipient_destination": DESTINATION,
        "recipient_normalization_version": WHATSAPP_NORMALIZATION_VERSION,
        "recipient_active": True,
        "recipient_updated_at": NOW - timedelta(minutes=1),
        "policy_evidence": policy_evidence(),
    }
    values.update(overrides)
    return DestinationGuardContext(**values)


def assert_reason(result, reason: DestinationGuardReason) -> None:
    assert reason in result.reason_codes


def test_preparation_happy_path_passes_without_authorizing_send():
    result = DestinationGuard().evaluate(guard_context(), NOW)

    assert result.decision is DestinationGuardDecision.PASSED
    assert result.primary_reason is DestinationGuardReason.DESTINATION_ALLOWED
    assert result.reason_codes == (DestinationGuardReason.DESTINATION_ALLOWED,)
    assert result.phase is DestinationGuardPhase.PREPARATION
    assert result.retryable is False
    assert result.outbound_message_id is None
    assert result.policy_version == DESTINATION_POLICY_VERSION


def test_send_happy_path_requires_and_preserves_complete_bindings():
    context = guard_context(
        phase=DestinationGuardPhase.SEND,
        snapshot_destination=DESTINATION,
        snapshot_normalization_version=WHATSAPP_NORMALIZATION_VERSION,
        outbound_message_id=40,
        outbox_destination=DESTINATION,
        outbox_normalization_version=WHATSAPP_NORMALIZATION_VERSION,
        policy_evidence=policy_evidence(evaluated_at=NOW - timedelta(seconds=10)),
    )

    result = DestinationGuard().evaluate(context, NOW)

    assert result.decision is DestinationGuardDecision.PASSED
    assert result.phase is DestinationGuardPhase.SEND
    assert result.outbound_message_id == 40


@pytest.mark.parametrize(
    "destination",
    (
        "+12345678",
        "+123456789012345",
        "+5511999999999",
    ),
)
def test_e164_supported_boundaries_pass(destination: str):
    result = DestinationGuard().evaluate(
        guard_context(
            recipient_destination=destination,
            policy_evidence=policy_evidence(destination=destination),
        ),
        NOW,
    )

    assert result.decision is DestinationGuardDecision.PASSED


@pytest.mark.parametrize(
    "destination",
    (
        "+1234567",
        "+1234567890123456",
        "+012345678",
        "5511999999999",
        "005511999999999",
        "+55 11 99999-9999",
        "+5511999999999x1",
        " +5511999999999",
        "+5511999999999 ",
    ),
)
def test_invalid_destination_is_blocked_without_normalization(destination: str):
    result = DestinationGuard().evaluate(
        guard_context(
            recipient_destination=destination,
            policy_evidence=policy_evidence(destination=destination),
        ),
        NOW,
    )

    assert result.decision is DestinationGuardDecision.BLOCKED
    assert_reason(result, DestinationGuardReason.DESTINATION_FORMAT_INVALID)


@pytest.mark.parametrize("destination", (None, "", "   "))
def test_missing_destination_is_blocked(destination):
    result = DestinationGuard().evaluate(
        guard_context(
            recipient_destination=destination,
            policy_evidence=policy_evidence(destination=destination),
        ),
        NOW,
    )

    assert result.decision is DestinationGuardDecision.BLOCKED
    assert_reason(result, DestinationGuardReason.DESTINATION_MISSING)


@pytest.mark.parametrize("channel", ("sms", "email", "voice", "in_app", "all", "unknown"))
def test_non_whatsapp_channels_are_blocked(channel: str):
    result = DestinationGuard().evaluate(
        guard_context(channel=channel, policy_evidence=policy_evidence(channel=channel)),
        NOW,
    )

    assert result.decision is DestinationGuardDecision.BLOCKED
    assert_reason(result, DestinationGuardReason.DESTINATION_CHANNEL_UNSUPPORTED)


@pytest.mark.parametrize("version", (None, "", "e164", "whatsapp-e164-v2"))
def test_unknown_normalization_version_is_blocked(version):
    result = DestinationGuard().evaluate(
        guard_context(
            recipient_normalization_version=version,
            policy_evidence=policy_evidence(normalization_version=version),
        ),
        NOW,
    )

    assert result.decision is DestinationGuardDecision.BLOCKED
    assert_reason(
        result,
        DestinationGuardReason.DESTINATION_NORMALIZATION_VERSION_UNSUPPORTED,
    )


@pytest.mark.parametrize("environment", ("production", "qa", "", "all"))
def test_unknown_or_production_environment_is_blocked(environment: str):
    result = DestinationGuard().evaluate(
        guard_context(
            environment=environment,
            policy_evidence=policy_evidence(environment=environment),
        ),
        NOW,
    )

    assert result.decision is DestinationGuardDecision.BLOCKED
    assert_reason(result, DestinationGuardReason.DESTINATION_ENVIRONMENT_NOT_ALLOWED)


def test_cross_workspace_policy_is_blocked_without_enumeration():
    result = DestinationGuard().evaluate(
        guard_context(policy_evidence=policy_evidence(workspace_id=11)),
        NOW,
    )

    assert result.decision is DestinationGuardDecision.BLOCKED
    assert result.primary_reason is DestinationGuardReason.DESTINATION_CROSS_WORKSPACE


@pytest.mark.parametrize(
    "override",
    (
        {"channel": "sms"},
        {"destination": "+5511888888888"},
        {"normalization_version": "whatsapp-e164-v2"},
        {"policy_version": "destination-policy-v2"},
    ),
)
def test_policy_binding_mismatch_is_indeterminate(override):
    result = DestinationGuard().evaluate(
        guard_context(policy_evidence=policy_evidence(**override)),
        NOW,
    )

    assert result.decision is DestinationGuardDecision.INDETERMINATE
    assert_reason(result, DestinationGuardReason.DESTINATION_POLICY_EVIDENCE_INVALID)
    assert result.retryable is True


def test_missing_policy_evidence_is_indeterminate():
    result = DestinationGuard().evaluate(guard_context(policy_evidence=None), NOW)

    assert result.decision is DestinationGuardDecision.INDETERMINATE
    assert result.primary_reason is DestinationGuardReason.DESTINATION_POLICY_EVIDENCE_MISSING


def test_unavailable_policy_evidence_is_indeterminate():
    result = DestinationGuard().evaluate(
        guard_context(policy_evidence=policy_evidence(available=False)),
        NOW,
    )

    assert result.decision is DestinationGuardDecision.INDETERMINATE
    assert_reason(result, DestinationGuardReason.DESTINATION_POLICY_UNAVAILABLE)


@pytest.mark.parametrize(
    ("field", "reason"),
    (
        ("environment_state", DestinationGuardReason.DESTINATION_ENVIRONMENT_NOT_ALLOWED),
        ("region_state", DestinationGuardReason.DESTINATION_REGION_NOT_ALLOWED),
    ),
)
def test_explicit_policy_block_is_blocked(field: str, reason: DestinationGuardReason):
    result = DestinationGuard().evaluate(
        guard_context(
            policy_evidence=policy_evidence(**{field: DestinationPolicyState.BLOCKED})
        ),
        NOW,
    )

    assert result.decision is DestinationGuardDecision.BLOCKED
    assert_reason(result, reason)


def test_test_number_block_is_explicit():
    result = DestinationGuard().evaluate(
        guard_context(
            policy_evidence=policy_evidence(
                number_kind=DestinationNumberKind.TEST,
                test_number_state=DestinationPolicyState.BLOCKED,
            )
        ),
        NOW,
    )

    assert result.decision is DestinationGuardDecision.BLOCKED
    assert_reason(result, DestinationGuardReason.DESTINATION_TEST_NUMBER_NOT_ALLOWED)


@pytest.mark.parametrize("environment", ("development", "staging"))
def test_real_destination_requires_explicit_permission(environment: str):
    result = DestinationGuard().evaluate(
        guard_context(
            environment=environment,
            policy_evidence=policy_evidence(
                environment=environment,
                number_kind=DestinationNumberKind.REAL,
                real_destination_state=DestinationPolicyState.BLOCKED,
            ),
        ),
        NOW,
    )

    assert result.decision is DestinationGuardDecision.BLOCKED
    assert_reason(result, DestinationGuardReason.DESTINATION_TEST_NUMBER_REQUIRED)


def test_real_destination_with_explicit_staging_permission_passes():
    result = DestinationGuard().evaluate(
        guard_context(
            policy_evidence=policy_evidence(
                number_kind=DestinationNumberKind.REAL,
                real_destination_state=DestinationPolicyState.ALLOWED,
            )
        ),
        NOW,
    )

    assert result.decision is DestinationGuardDecision.PASSED


@pytest.mark.parametrize(
    ("phase", "max_age"),
    (
        (DestinationGuardPhase.PREPARATION, PREPARATION_POLICY_MAX_AGE),
        (DestinationGuardPhase.SEND, SEND_POLICY_MAX_AGE),
    ),
)
def test_freshness_exact_limit_is_accepted(phase, max_age):
    send_fields = {}
    if phase is DestinationGuardPhase.SEND:
        send_fields = {
            "snapshot_destination": DESTINATION,
            "snapshot_normalization_version": WHATSAPP_NORMALIZATION_VERSION,
            "outbound_message_id": 40,
            "outbox_destination": DESTINATION,
            "outbox_normalization_version": WHATSAPP_NORMALIZATION_VERSION,
        }
    evidence = policy_evidence(evaluated_at=NOW - max_age, valid_until=NOW)
    result = DestinationGuard().evaluate(
        guard_context(phase=phase, policy_evidence=evidence, **send_fields),
        NOW,
    )

    assert result.decision is DestinationGuardDecision.PASSED


@pytest.mark.parametrize(
    ("phase", "age"),
    (
        (DestinationGuardPhase.PREPARATION, PREPARATION_POLICY_MAX_AGE + timedelta(microseconds=1)),
        (DestinationGuardPhase.SEND, SEND_POLICY_MAX_AGE + timedelta(microseconds=1)),
    ),
)
def test_stale_policy_is_indeterminate(phase, age):
    send_fields = {}
    if phase is DestinationGuardPhase.SEND:
        send_fields = {
            "snapshot_destination": DESTINATION,
            "snapshot_normalization_version": WHATSAPP_NORMALIZATION_VERSION,
            "outbound_message_id": 40,
            "outbox_destination": DESTINATION,
            "outbox_normalization_version": WHATSAPP_NORMALIZATION_VERSION,
        }
    result = DestinationGuard().evaluate(
        guard_context(
            phase=phase,
            policy_evidence=policy_evidence(evaluated_at=NOW - age),
            **send_fields,
        ),
        NOW,
    )

    assert result.decision is DestinationGuardDecision.INDETERMINATE
    assert_reason(result, DestinationGuardReason.DESTINATION_POLICY_EVIDENCE_STALE)


def test_expired_policy_is_indeterminate():
    result = DestinationGuard().evaluate(
        guard_context(policy_evidence=policy_evidence(valid_until=NOW - timedelta(microseconds=1))),
        NOW,
    )

    assert result.decision is DestinationGuardDecision.INDETERMINATE
    assert_reason(result, DestinationGuardReason.DESTINATION_POLICY_EVIDENCE_STALE)


def test_future_policy_time_is_indeterminate():
    result = DestinationGuard().evaluate(
        guard_context(
            policy_evidence=policy_evidence(
                evaluated_at=NOW + timedelta(microseconds=1),
                valid_until=NOW + timedelta(minutes=1),
            )
        ),
        NOW,
    )

    assert result.decision is DestinationGuardDecision.INDETERMINATE
    assert_reason(result, DestinationGuardReason.DESTINATION_POLICY_EVIDENCE_INVALID)


def test_preparation_recipient_snapshot_mismatch_is_blocked():
    result = DestinationGuard().evaluate(
        guard_context(
            snapshot_destination="+5511888888888",
            snapshot_normalization_version=WHATSAPP_NORMALIZATION_VERSION,
        ),
        NOW,
    )

    assert result.decision is DestinationGuardDecision.BLOCKED
    assert_reason(
        result,
        DestinationGuardReason.DESTINATION_RECIPIENT_SNAPSHOT_MISMATCH,
    )


def test_send_recipient_change_is_blocked():
    result = DestinationGuard().evaluate(
        guard_context(
            phase=DestinationGuardPhase.SEND,
            snapshot_destination="+5511888888888",
            snapshot_normalization_version=WHATSAPP_NORMALIZATION_VERSION,
            outbound_message_id=40,
            outbox_destination="+5511888888888",
            outbox_normalization_version=WHATSAPP_NORMALIZATION_VERSION,
        ),
        NOW,
    )

    assert result.decision is DestinationGuardDecision.BLOCKED
    assert_reason(result, DestinationGuardReason.DESTINATION_CHANGED_SINCE_PREPARATION)


def test_snapshot_outbox_mismatch_is_blocked():
    result = DestinationGuard().evaluate(
        guard_context(
            phase=DestinationGuardPhase.SEND,
            snapshot_destination=DESTINATION,
            snapshot_normalization_version=WHATSAPP_NORMALIZATION_VERSION,
            outbound_message_id=40,
            outbox_destination="+5511888888888",
            outbox_normalization_version=WHATSAPP_NORMALIZATION_VERSION,
        ),
        NOW,
    )

    assert result.decision is DestinationGuardDecision.BLOCKED
    assert_reason(result, DestinationGuardReason.DESTINATION_SNAPSHOT_OUTBOX_MISMATCH)


@pytest.mark.parametrize(
    "overrides",
    (
        {},
        {"snapshot_destination": DESTINATION},
        {
            "snapshot_destination": DESTINATION,
            "snapshot_normalization_version": WHATSAPP_NORMALIZATION_VERSION,
            "outbound_message_id": 40,
        },
    ),
)
def test_send_incomplete_bindings_are_indeterminate(overrides):
    result = DestinationGuard().evaluate(
        guard_context(phase=DestinationGuardPhase.SEND, **overrides),
        NOW,
    )

    assert result.decision is DestinationGuardDecision.INDETERMINATE
    assert_reason(result, DestinationGuardReason.DESTINATION_CONTEXT_INCOMPLETE)


def test_inactive_recipient_is_blocked():
    result = DestinationGuard().evaluate(guard_context(recipient_active=False), NOW)

    assert result.decision is DestinationGuardDecision.BLOCKED
    assert_reason(result, DestinationGuardReason.DESTINATION_RECIPIENT_INACTIVE)


@pytest.mark.parametrize(
    "context",
    (
        None,
        object(),
        guard_context(workspace_id=0),
        guard_context(job_id=True),
        guard_context(notification_recipient_id=-1),
        guard_context(phase="preparation"),
        guard_context(recipient_active=1),
    ),
)
def test_invalid_context_shape_raises_sanitized_error(context):
    with pytest.raises(DestinationGuardInputError) as error:
        DestinationGuard().evaluate(context, NOW)

    assert error.value.reason is DestinationGuardReason.DESTINATION_CONTEXT_INCOMPLETE
    assert DESTINATION not in str(error.value)


@pytest.mark.parametrize(
    "evaluated_at",
    (
        None,
        datetime(2026, 8, 19, 12, 0),
        datetime(2026, 8, 19, 9, 0, tzinfo=timezone(timedelta(hours=-3))),
    ),
)
def test_evaluated_at_must_be_explicit_utc(evaluated_at):
    with pytest.raises(DestinationGuardInputError):
        DestinationGuard().evaluate(guard_context(), evaluated_at)


def test_recipient_updated_at_cannot_be_future():
    with pytest.raises(DestinationGuardInputError):
        DestinationGuard().evaluate(
            guard_context(recipient_updated_at=NOW + timedelta(microseconds=1)),
            NOW,
        )


def test_result_contains_only_sanitized_policy_metadata():
    result = DestinationGuard().evaluate(guard_context(), NOW)

    assert result.policy_evaluated_at == NOW - timedelta(seconds=5)
    assert result.policy_valid_until == NOW + timedelta(minutes=1)
    assert DESTINATION not in repr(result)
    assert DESTINATION not in str(result.reason_codes)
