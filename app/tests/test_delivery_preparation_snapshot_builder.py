from __future__ import annotations

import inspect
from dataclasses import FrozenInstanceError, fields, replace
from datetime import datetime, timedelta, timezone
from hashlib import sha256

import pytest

from app.models.outbound_message import OutboundMessage
from app.services.delivery_eligibility_service import (
    DeliveryEligibilityDecision,
    DeliveryEligibilityReason,
    DeliveryEligibilityResult,
    GuardDecisionSummary,
)
from app.services.delivery_guard import (
    DeliveryGuardDecision,
    DeliveryGuardReason,
    DeliveryGuardResult,
)
from app.services.delivery_preparation_service import (
    DeliveryPreparationContext,
    DeliveryPreparationService,
    PreparedOutboundSnapshot,
)
from app.services.delivery_preparation_snapshot_builder import (
    DeliveryPreparationSnapshotBuilder,
    DeliveryPreparationSnapshotError,
    DeliveryPreparationSnapshotReason,
)
from app.services.delivery_template_variable_resolver import DeliveryTemplateVariableComponent
from app.services.provider_template_component_builder import (
    ProviderTemplateComponent,
    ProviderTemplateComponents,
    ProviderTemplateParameter,
)


EVALUATED_AT = datetime(2026, 7, 22, 15, 30, tzinfo=timezone.utc)
DESTINATION = "+5511999999999"
ACCOUNT_REFERENCE = "account-reference-canary"
ROUTE_KEY = "route-key-canary"
IDEMPOTENCY_SEED = "private-idempotency-seed-canary"
FINGERPRINT = "a" * 64
RENDERED_FINGERPRINT = "b" * 64


def canonical_context(**overrides: object) -> DeliveryPreparationContext:
    values = {
        "workspace_id": 11,
        "job_id": 21,
        "event_id": 31,
        "notification_recipient_id": 41,
        "reminder_rule_id": 51,
        "contact_id": 61,
        "channel": "whatsapp",
        "destination": DESTINATION,
        "purpose": "appointment_reminder",
        "recipient_role": "patient",
        "environment": "staging",
        "template_provider": "meta",
        "template_key": "appointment_reminder_v1",
        "template_language": "pt_BR",
        "template_version": 7,
        "template_category": "utility",
        "provider_account_reference": ACCOUNT_REFERENCE,
        "provider_route_key": ROUTE_KEY,
        "template_variables": {},
        "evaluated_at": EVALUATED_AT,
        "message_template_id": 71,
        "template_content_fingerprint": FINGERPRINT,
        "provider_template_id": "provider-template-id-gap",
        "provider_template_name": "appointment_reminder_provider_v1",
        "job_idempotency_key": IDEMPOTENCY_SEED,
        "destination_normalization_version": "whatsapp-e164-v1",
        "template_variable_schema": {},
        "template_component_definitions": (
            {"type": "body", "parameters": [{"position": 1, "value_template": "Lembrete"}]},
        ),
        "rendering_version": "restricted-components-v1",
    }
    values.update(overrides)
    return DeliveryPreparationContext(**values)


def eligibility_result(
    context: DeliveryPreparationContext,
    *,
    decision: DeliveryEligibilityDecision = DeliveryEligibilityDecision.ELIGIBLE,
    **overrides: object,
) -> DeliveryEligibilityResult:
    if decision is DeliveryEligibilityDecision.ELIGIBLE:
        reason = DeliveryEligibilityReason.ALL_REQUIRED_GUARDRAILS_SATISFIED
    elif decision is DeliveryEligibilityDecision.NOT_ELIGIBLE:
        reason = DeliveryEligibilityReason.OPT_OUT_BLOCKED
    else:
        reason = DeliveryEligibilityReason.OPT_OUT_INDETERMINATE
    summary = GuardDecisionSummary(decision="allowed", reason="safe")
    values = {
        "decision": decision,
        "primary_reason": reason,
        "reason_codes": (reason,),
        "evaluated_at": context.evaluated_at,
        "workspace_id": context.workspace_id,
        "channel": context.channel,
        "purpose": context.purpose,
        "recipient_role": context.recipient_role,
        "environment": context.environment,
        "opt_out_summary": summary,
        "consent_summary": summary,
        "channel_policy_summary": summary,
        "template_summary": summary,
    }
    values.update(overrides)
    return DeliveryEligibilityResult(**values)


def guard_result(
    context: DeliveryPreparationContext,
    *,
    decision: DeliveryGuardDecision = DeliveryGuardDecision.PASSED,
    **overrides: object,
) -> DeliveryGuardResult:
    if decision is DeliveryGuardDecision.PASSED:
        reason = DeliveryGuardReason.ALL_OPERATIONAL_CHECKS_PASSED
    elif decision is DeliveryGuardDecision.BLOCKED:
        reason = DeliveryGuardReason.PRODUCTION_NOT_AUTHORIZED
    else:
        reason = DeliveryGuardReason.DESTINATION_VALIDATION_UNAVAILABLE
    values = {
        "decision": decision,
        "primary_reason": reason,
        "reason_codes": (reason,),
        "evaluated_at": context.evaluated_at,
        "workspace_id": context.workspace_id,
        "reminder_job_id": context.job_id,
        "channel": context.channel,
        "environment": context.environment,
        "checks": (),
    }
    values.update(overrides)
    return DeliveryGuardResult(**values)


def provider_components(context: DeliveryPreparationContext) -> ProviderTemplateComponents:
    return ProviderTemplateComponents(
        internal_message_template_id=context.message_template_id,
        provider=context.template_provider,
        provider_template_name=context.provider_template_name,
        provider_template_id=context.provider_template_id,
        language=context.template_language,
        template_version=context.template_version,
        template_content_fingerprint=context.template_content_fingerprint,
        rendering_version=context.rendering_version,
        components=(
            ProviderTemplateComponent(
                component_type=DeliveryTemplateVariableComponent.BODY,
                parameters=(ProviderTemplateParameter(1, "text", "Lembrete"),),
            ),
        ),
        rendered_components_fingerprint=RENDERED_FINGERPRINT,
    )


def build_snapshot(
    context: DeliveryPreparationContext | None = None,
    eligibility: object | None = None,
    guard: object | None = None,
    evaluated_at: datetime | None = None,
) -> PreparedOutboundSnapshot:
    resolved_context = context or canonical_context()
    resolved_eligibility = eligibility if eligibility is not None else eligibility_result(resolved_context)
    resolved_guard = guard if guard is not None else guard_result(resolved_context)
    resolved_evaluated_at = evaluated_at if evaluated_at is not None else resolved_context.evaluated_at
    return DeliveryPreparationSnapshotBuilder(max_attempts=5).build(
        context=resolved_context,
        eligibility_result=resolved_eligibility,
        guard_result=resolved_guard,
        provider_template_components=provider_components(resolved_context),
        evaluated_at=resolved_evaluated_at,
    )


def assert_reason(reason: DeliveryPreparationSnapshotReason, callable_) -> None:
    with pytest.raises(DeliveryPreparationSnapshotError) as captured:
        callable_()
    assert captured.value.reason is reason
    assert captured.value.retryable is False


def test_happy_path_builds_complete_immutable_persistable_snapshot():
    snapshot = build_snapshot()
    expected_digest = sha256(IDEMPOTENCY_SEED.encode("utf-8")).hexdigest()

    assert snapshot == PreparedOutboundSnapshot(
        workspace_id=11,
        reminder_job_id=21,
        destination=DESTINATION,
        channel="whatsapp",
        environment="staging",
        purpose="appointment_reminder",
        provider="meta",
        provider_account_reference=ACCOUNT_REFERENCE,
        provider_route_key=ROUTE_KEY,
        eligibility_evaluated_at=EVALUATED_AT,
        message_type="template",
        template_name="appointment_reminder_provider_v1",
        template_language="pt_BR",
        template_components=(
            {"type": "body", "parameters": [{"position": 1, "value_type": "text", "value": "Lembrete"}]},
        ),
        max_attempts=5,
        message_template_id=71,
        template_version=7,
        template_content_fingerprint=FINGERPRINT,
        idempotency_key=f"reminder-job:{expected_digest}:delivery:v1",
        recipient_role="patient",
        destination_normalization_version="whatsapp-e164-v1",
        provider_template_id="provider-template-id-gap",
        rendering_version="restricted-components-v1",
        rendered_components_fingerprint=RENDERED_FINGERPRINT,
    )
    with pytest.raises(FrozenInstanceError):
        snapshot.destination = "changed"


@pytest.mark.parametrize("max_attempts", (None, True, False, 0, -1, 1.5, "3"))
def test_constructor_rejects_invalid_attempt_policy(max_attempts):
    with pytest.raises(ValueError, match="positive integer"):
        DeliveryPreparationSnapshotBuilder(max_attempts=max_attempts)


@pytest.mark.parametrize("invalid_context", (None, True, {}, object()))
def test_rejects_invalid_context_type(invalid_context):
    context = canonical_context()
    assert_reason(
        DeliveryPreparationSnapshotReason.CONTEXT_INVALID,
        lambda: DeliveryPreparationSnapshotBuilder(max_attempts=3).build(
            context=invalid_context,
            eligibility_result=eligibility_result(context),
            guard_result=guard_result(context),
            provider_template_components=provider_components(context),
            evaluated_at=EVALUATED_AT,
        ),
    )


@pytest.mark.parametrize("invalid_value", (None, True, 0, -1, "11"))
def test_rejects_invalid_workspace_binding(invalid_value):
    context = canonical_context(workspace_id=invalid_value)
    assert_reason(
        DeliveryPreparationSnapshotReason.WORKSPACE_BINDING_INVALID,
        lambda: build_snapshot(context, eligibility_result(context), guard_result(context)),
    )


@pytest.mark.parametrize(
    "field_name,invalid_value",
    (
        ("job_id", None),
        ("event_id", 0),
        ("notification_recipient_id", -1),
        ("reminder_rule_id", True),
        ("contact_id", "61"),
    ),
)
def test_rejects_invalid_job_bindings(field_name, invalid_value):
    context = canonical_context(**{field_name: invalid_value})
    assert_reason(
        DeliveryPreparationSnapshotReason.JOB_BINDING_INVALID,
        lambda: build_snapshot(context, eligibility_result(context), guard_result(context)),
    )


@pytest.mark.parametrize("destination", (None, "", " ", " +5511999999999 "))
def test_rejects_missing_or_noncanonical_destination(destination):
    context = canonical_context(destination=destination)
    assert_reason(
        DeliveryPreparationSnapshotReason.DESTINATION_MISSING,
        lambda: build_snapshot(context, eligibility_result(context), guard_result(context)),
    )


@pytest.mark.parametrize("purpose", (None, "", " ", " appointment_reminder "))
def test_rejects_missing_or_noncanonical_purpose(purpose):
    context = canonical_context(purpose=purpose)
    assert_reason(
        DeliveryPreparationSnapshotReason.PURPOSE_MISSING,
        lambda: build_snapshot(context, eligibility_result(context), guard_result(context)),
    )


@pytest.mark.parametrize(
    "overrides,reason",
    (
        ({"message_template_id": None}, DeliveryPreparationSnapshotReason.TEMPLATE_IDENTITY_MISSING),
        ({"provider_template_name": ""}, DeliveryPreparationSnapshotReason.TEMPLATE_IDENTITY_MISSING),
        ({"template_version": 0}, DeliveryPreparationSnapshotReason.TEMPLATE_VERSION_INVALID),
        ({"template_content_fingerprint": None}, DeliveryPreparationSnapshotReason.TEMPLATE_FINGERPRINT_MISSING),
        ({"template_provider": ""}, DeliveryPreparationSnapshotReason.PROVIDER_BINDING_MISSING),
        ({"provider_account_reference": " account "}, DeliveryPreparationSnapshotReason.PROVIDER_BINDING_MISSING),
        ({"provider_route_key": None}, DeliveryPreparationSnapshotReason.PROVIDER_BINDING_MISSING),
        ({"job_idempotency_key": " "}, DeliveryPreparationSnapshotReason.IDEMPOTENCY_SEED_INVALID),
        ({"template_variables": {"patient": "sensitive"}}, DeliveryPreparationSnapshotReason.UNSUPPORTED_SNAPSHOT_FIELD),
    ),
)
def test_rejects_incomplete_template_provider_or_seed_binding(overrides, reason):
    context = canonical_context(**overrides)
    assert_reason(reason, lambda: build_snapshot(context, eligibility_result(context), guard_result(context)))


@pytest.mark.parametrize("invalid_result", (None, True, False, {}, object()))
def test_rejects_malformed_eligibility(invalid_result):
    context = canonical_context()
    assert_reason(
        DeliveryPreparationSnapshotReason.ELIGIBILITY_RESULT_INVALID,
        lambda: DeliveryPreparationSnapshotBuilder(max_attempts=5).build(
            context=context,
            eligibility_result=invalid_result,
            guard_result=guard_result(context),
            provider_template_components=provider_components(context),
            evaluated_at=EVALUATED_AT,
        ),
    )


def test_rejects_negative_eligibility():
    context = canonical_context()
    result = eligibility_result(context, decision=DeliveryEligibilityDecision.NOT_ELIGIBLE)
    assert_reason(
        DeliveryPreparationSnapshotReason.ELIGIBILITY_NOT_POSITIVE,
        lambda: build_snapshot(context, result, guard_result(context)),
    )


def test_rejects_indeterminate_eligibility():
    context = canonical_context()
    result = eligibility_result(context, decision=DeliveryEligibilityDecision.INDETERMINATE)
    assert_reason(
        DeliveryPreparationSnapshotReason.ELIGIBILITY_INDETERMINATE,
        lambda: build_snapshot(context, result, guard_result(context)),
    )


@pytest.mark.parametrize(
    "overrides",
    (
        {"workspace_id": 999},
        {"channel": "sms"},
        {"purpose": "follow_up"},
        {"recipient_role": "caregiver"},
        {"environment": "development"},
        {"reason_codes": ()},
    ),
)
def test_rejects_eligibility_context_or_reason_mismatch(overrides):
    context = canonical_context()
    result = eligibility_result(context, **overrides)
    assert_reason(
        DeliveryPreparationSnapshotReason.ELIGIBILITY_RESULT_INVALID,
        lambda: build_snapshot(context, result, guard_result(context)),
    )


@pytest.mark.parametrize("invalid_result", (None, True, False, {}, object()))
def test_rejects_malformed_guard(invalid_result):
    context = canonical_context()
    assert_reason(
        DeliveryPreparationSnapshotReason.GUARD_RESULT_INVALID,
        lambda: DeliveryPreparationSnapshotBuilder(max_attempts=5).build(
            context=context,
            eligibility_result=eligibility_result(context),
            guard_result=invalid_result,
            provider_template_components=provider_components(context),
            evaluated_at=EVALUATED_AT,
        ),
    )


def test_rejects_blocked_production_guard_without_bypass():
    context = canonical_context(environment="production")
    eligibility = eligibility_result(context)
    guard = guard_result(context, decision=DeliveryGuardDecision.BLOCKED)
    assert_reason(
        DeliveryPreparationSnapshotReason.GUARD_NOT_PASSED,
        lambda: build_snapshot(context, eligibility, guard),
    )


def test_rejects_indeterminate_guard():
    context = canonical_context()
    guard = guard_result(context, decision=DeliveryGuardDecision.INDETERMINATE)
    assert_reason(
        DeliveryPreparationSnapshotReason.GUARD_INDETERMINATE,
        lambda: build_snapshot(context, eligibility_result(context), guard),
    )


@pytest.mark.parametrize(
    "overrides",
    (
        {"workspace_id": 999},
        {"reminder_job_id": 999},
        {"channel": "sms"},
        {"environment": "development"},
        {"reason_codes": ()},
    ),
)
def test_rejects_guard_context_or_reason_mismatch(overrides):
    context = canonical_context()
    guard = guard_result(context, **overrides)
    assert_reason(
        DeliveryPreparationSnapshotReason.GUARD_RESULT_INVALID,
        lambda: build_snapshot(context, eligibility_result(context), guard),
    )


@pytest.mark.parametrize(
    "invalid_evaluated_at",
    (None, "2026-07-22", datetime(2026, 7, 22, 15, 30), EVALUATED_AT + timedelta(microseconds=1)),
)
def test_rejects_invalid_or_divergent_authoritative_time(invalid_evaluated_at):
    context = canonical_context()
    assert_reason(
        DeliveryPreparationSnapshotReason.EVALUATED_AT_MISMATCH,
        lambda: DeliveryPreparationSnapshotBuilder(max_attempts=5).build(
            context=context,
            eligibility_result=eligibility_result(context),
            guard_result=guard_result(context),
            provider_template_components=provider_components(context),
            evaluated_at=invalid_evaluated_at,
        ),
    )


def test_accepts_equivalent_aware_offset_and_preserves_received_value():
    equivalent = EVALUATED_AT.astimezone(timezone(timedelta(hours=-3)))
    context = canonical_context(evaluated_at=equivalent)
    snapshot = build_snapshot(
        context,
        eligibility_result(context),
        guard_result(context),
        equivalent,
    )
    assert snapshot.eligibility_evaluated_at is equivalent


@pytest.mark.parametrize("source", ("context", "eligibility", "guard"))
def test_rejects_each_divergent_evaluated_at_source(source):
    context = canonical_context()
    eligibility = eligibility_result(context)
    guard = guard_result(context)
    changed = EVALUATED_AT + timedelta(seconds=1)
    if source == "context":
        context = replace(context, evaluated_at=changed)
    elif source == "eligibility":
        eligibility = replace(eligibility, evaluated_at=changed)
    else:
        guard = replace(guard, evaluated_at=changed)
    assert_reason(
        DeliveryPreparationSnapshotReason.EVALUATED_AT_MISMATCH,
        lambda: build_snapshot(context, eligibility, guard, EVALUATED_AT),
    )


def test_fingerprint_is_copied_exactly_and_never_recalculated():
    snapshot = build_snapshot(canonical_context(template_content_fingerprint="Opaque-FP-V2"))
    assert snapshot.template_content_fingerprint == "Opaque-FP-V2"


def test_idempotency_is_namespaced_sha256_deterministic_and_seed_is_not_stored():
    first = build_snapshot()
    repeated = build_snapshot(canonical_context())
    changed = build_snapshot(canonical_context(job_idempotency_key="different-private-seed"))

    assert first == repeated
    assert first.idempotency_key != changed.idempotency_key
    assert first.idempotency_key.startswith("reminder-job:")
    assert first.idempotency_key.endswith(":delivery:v1")
    assert IDEMPOTENCY_SEED not in first.idempotency_key
    assert "job_idempotency_key" not in {item.name for item in fields(PreparedOutboundSnapshot)}


def test_repeated_builds_do_not_mutate_or_share_mutable_state():
    context = canonical_context()
    eligibility = eligibility_result(context)
    guard = guard_result(context)
    before = (context, eligibility, guard)

    first = build_snapshot(context, eligibility, guard)
    second = build_snapshot(replace(context), replace(eligibility), replace(guard))

    assert (context, eligibility, guard) == before
    assert first == second
    assert first.template_components == second.template_components
    assert first.template_components[0]["type"] == "body"


def test_repr_and_errors_do_not_expose_sensitive_operational_values():
    snapshot = build_snapshot()
    snapshot_repr = repr(snapshot)
    for sensitive in (DESTINATION, ACCOUNT_REFERENCE, ROUTE_KEY, IDEMPOTENCY_SEED, FINGERPRINT):
        assert sensitive not in snapshot_repr

    context = canonical_context(destination=" bad-destination ")
    with pytest.raises(DeliveryPreparationSnapshotError) as captured:
        build_snapshot(context, eligibility_result(context), guard_result(context))
    message = str(captured.value)
    assert "bad-destination" not in message
    assert message.endswith("destination_missing.")


def test_persistence_contract_maps_template_snapshot_and_legacy_nulls_without_database():
    snapshot = build_snapshot()
    service = object.__new__(DeliveryPreparationService)
    values = service._outbox_values(snapshot, snapshot.idempotency_key)
    outbound = OutboundMessage(**values)

    assert values["message_template_id"] == 71
    assert values["template_version"] == 7
    assert values["template_content_fingerprint"] == FINGERPRINT
    assert values["status"] == "pending"
    assert values["attempt_count"] == 0
    assert values["max_attempts"] == 5
    assert values["next_attempt_at"] == EVALUATED_AT
    assert values["last_error"] is None
    assert values["provider_message_id"] is None
    assert values["user_id"] is None
    assert values["reminder_id"] is None
    assert values["phone_number"] is None
    assert values["raw_payload"] is None
    assert outbound.reminder_job_id == snapshot.reminder_job_id


def test_snapshot_contains_already_prepared_consistency_bindings():
    names = {item.name for item in fields(PreparedOutboundSnapshot)}
    assert {
        "workspace_id",
        "reminder_job_id",
        "destination",
        "channel",
        "environment",
        "purpose",
        "provider",
        "provider_account_reference",
        "provider_route_key",
        "eligibility_evaluated_at",
        "message_template_id",
        "template_version",
        "template_content_fingerprint",
        "idempotency_key",
    } <= names


def test_rendering_bindings_are_part_of_outbox_snapshot_contract():
    names = {item.name for item in fields(PreparedOutboundSnapshot)}
    assert {
        "provider_template_id",
        "recipient_role",
        "destination_normalization_version",
        "rendering_version",
        "rendered_components_fingerprint",
    } <= names


def test_builder_module_has_no_database_clock_random_environment_network_or_provider_runtime():
    import app.services.delivery_preparation_snapshot_builder as module

    source = inspect.getsource(module).lower()
    for forbidden in (
        "sqlalchemy",
        "session",
        "select(",
        "insert(",
        "update(",
        "delete(",
        "datetime.now",
        "utcnow",
        "uuid",
        "random",
        "os.environ",
        "getenv",
        "requests",
        "httpx",
        "urllib",
        "whatsappservice",
    ):
        assert forbidden not in source


def test_snapshot_values_are_plain_immutable_domain_values_without_orm_objects():
    snapshot = build_snapshot()
    for item in fields(snapshot):
        value = getattr(snapshot, item.name)
        assert not hasattr(value, "_sa_instance_state")
    assert isinstance(snapshot.template_components, tuple)
