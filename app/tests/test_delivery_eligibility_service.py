from dataclasses import FrozenInstanceError, replace
from datetime import datetime, timedelta, timezone
import inspect

import pytest

import app.services.delivery_eligibility_service as eligibility_module
from app.services.channel_policy_guard import (
    ChannelPolicyDecision,
    ChannelPolicyReason,
    ChannelPolicyResult,
)
from app.services.consent_guard import (
    ConsentGuardDecision,
    ConsentGuardReason,
    ConsentGuardResult,
)
from app.services.consent_log_service import ConsentState
from app.services.delivery_eligibility_service import (
    DeliveryEligibilityContext,
    DeliveryEligibilityDecision,
    DeliveryEligibilityReason,
    DeliveryEligibilityResult,
    DeliveryEligibilityService,
    GuardDecisionSummary,
)
from app.services.opt_out_guard import (
    OptOutGuardDecision,
    OptOutGuardReason,
    OptOutGuardResult,
)
from app.services.opt_out_service import OptOutState
from app.services.template_guard import (
    TemplateGuardDecision,
    TemplateGuardReason,
    TemplateGuardResult,
)


EVALUATED_AT = datetime(2099, 1, 1, 12, 0, tzinfo=timezone.utc)
_UNSET = object()


class RecordingGuard:
    def __init__(self, name: str, result: object, calls: list[tuple[str, object]], error: Exception | None = None):
        self.name = name
        self.result = result
        self.calls = calls
        self.error = error

    def evaluate(self, context):
        self.calls.append((self.name, context))
        if self.error is not None:
            raise self.error
        return self.result


def context_for(**overrides) -> DeliveryEligibilityContext:
    payload = {
        "workspace_id": 7,
        "contact_id": 11,
        "channel": "whatsapp",
        "destination": "+15550008001",
        "purpose": "appointment_reminder",
        "recipient_role": "patient",
        "environment": "staging",
        "template_provider": "meta",
        "template_key": "appointment_reminder",
        "template_language": "pt-BR",
        "template_version": 3,
        "template_category": "utility",
        "provider_account_reference": "meta-account-eligibility",
        "template_variables": {"appointment_date": "2099-01-02"},
        "evaluated_at": EVALUATED_AT,
    }
    payload.update(overrides)
    return DeliveryEligibilityContext(**payload)


def opt_out_result(
    *,
    decision: OptOutGuardDecision = OptOutGuardDecision.NOT_BLOCKED,
    reason: OptOutGuardReason = OptOutGuardReason.NO_ACTIVE_OPT_OUT,
    scope: str = "reminder",
    evaluated_at: datetime = EVALUATED_AT,
) -> OptOutGuardResult:
    return OptOutGuardResult(
        decision,
        reason,
        evaluated_at,
        scope,
        OptOutState.UNKNOWN,
        OptOutState.UNKNOWN,
    )


def consent_result(
    *,
    decision: ConsentGuardDecision = ConsentGuardDecision.SATISFIED,
    reason: ConsentGuardReason = ConsentGuardReason.CONSENT_GRANTED,
    consent_type: str = "reminder",
    evaluated_at: datetime = EVALUATED_AT,
) -> ConsentGuardResult:
    states = {
        ConsentGuardReason.CONSENT_GRANTED: ConsentState.GRANTED,
        ConsentGuardReason.CONSENT_REVOKED: ConsentState.REVOKED,
        ConsentGuardReason.CONSENT_EXPIRED: ConsentState.EXPIRED,
        ConsentGuardReason.CONSENT_UNKNOWN: ConsentState.UNKNOWN,
        ConsentGuardReason.STATE_INDETERMINATE: ConsentState.UNKNOWN,
    }
    state = states[reason]
    return ConsentGuardResult(decision, reason, evaluated_at, consent_type, state)


def channel_result(
    *,
    decision: ChannelPolicyDecision = ChannelPolicyDecision.ALLOWED,
    reason: ChannelPolicyReason = ChannelPolicyReason.CHANNEL_POLICY_ALLOWED,
    purpose: str = "appointment_reminder",
    evaluated_at: datetime = EVALUATED_AT,
    channel: str = "whatsapp",
    recipient_role: str = "patient",
    environment: str = "staging",
    matched_rule_id: int | None = 31,
) -> ChannelPolicyResult:
    return ChannelPolicyResult(
        decision,
        reason,
        evaluated_at,
        channel,
        purpose,
        recipient_role,
        environment,
        matched_rule_id,
    )


def template_result(
    *,
    decision: TemplateGuardDecision = TemplateGuardDecision.ELIGIBLE,
    reason: TemplateGuardReason = TemplateGuardReason.TEMPLATE_ELIGIBLE,
    evaluated_at: datetime = EVALUATED_AT,
    template_id: int | None = 41,
    template_version: int | None = 3,
) -> TemplateGuardResult:
    return TemplateGuardResult(
        decision,
        reason,
        evaluated_at,
        template_id,
        template_version,
        None,
    )


def service_with(
    *,
    purpose: str = "appointment_reminder",
    consent_type: str = "reminder",
    scope: str = "reminder",
    evaluated_at: datetime = EVALUATED_AT,
    opt_out: object = _UNSET,
    consent: object = _UNSET,
    channel: object = _UNSET,
    template: object = _UNSET,
    errors: dict[str, Exception] | None = None,
) -> tuple[DeliveryEligibilityService, list[tuple[str, object]]]:
    calls: list[tuple[str, object]] = []
    errors = errors or {}
    results = {
        "opt_out": opt_out_result(scope=scope, evaluated_at=evaluated_at) if opt_out is _UNSET else opt_out,
        "consent": (
            consent_result(consent_type=consent_type, evaluated_at=evaluated_at) if consent is _UNSET else consent
        ),
        "channel_policy": (
            channel_result(purpose=purpose, evaluated_at=evaluated_at) if channel is _UNSET else channel
        ),
        "template": template_result(evaluated_at=evaluated_at) if template is _UNSET else template,
    }
    guards = {
        name: RecordingGuard(name, result, calls, errors.get(name))
        for name, result in results.items()
    }
    service = DeliveryEligibilityService(
        guards["opt_out"],
        guards["consent"],
        guards["channel_policy"],
        guards["template"],
    )
    return service, calls


def contexts_by_name(calls: list[tuple[str, object]]) -> dict[str, object]:
    return dict(calls)


def test_public_types_and_reason_values_are_closed_and_stable():
    assert [decision.value for decision in DeliveryEligibilityDecision] == [
        "eligible",
        "not_eligible",
        "indeterminate",
    ]
    assert [reason.value for reason in DeliveryEligibilityReason] == [
        "all_required_guardrails_satisfied",
        "opt_out_blocked",
        "consent_not_satisfied",
        "channel_policy_not_allowed",
        "template_ineligible",
        "opt_out_indeterminate",
        "consent_indeterminate",
        "channel_policy_indeterminate",
        "template_indeterminate",
        "context_mismatch",
        "guard_result_invalid",
    ]


@pytest.mark.parametrize(
    ("purpose", "consent_type", "scope"),
    [
        ("appointment_reminder", "reminder", "reminder"),
        ("appointment_confirmation", "confirmation", "transactional"),
        ("reschedule", "transactional", "transactional"),
        ("follow_up", "support", "transactional"),
        ("marketing_campaign", "marketing", "marketing"),
    ],
)
def test_approved_purpose_mapping_and_subcontexts_are_exact(purpose: str, consent_type: str, scope: str):
    service, calls = service_with(purpose=purpose, consent_type=consent_type, scope=scope)

    result = service.evaluate(context_for(purpose=purpose))
    received = contexts_by_name(calls)

    assert result.decision is DeliveryEligibilityDecision.ELIGIBLE
    assert received["opt_out"].scope == scope
    assert received["consent"].consent_type == consent_type
    assert received["channel_policy"].purpose == purpose
    assert received["template"].purpose == purpose
    assert received["opt_out"].scope != "all"


@pytest.mark.parametrize(
    "purpose",
    ["authentication", "unknown", "", "all", "Appointment_reminder", " appointment_reminder ", None],
)
def test_unapproved_or_invalid_purpose_is_rejected_before_guards(purpose):
    service, calls = service_with()

    with pytest.raises(ValueError, match="approved eligibility mapping"):
        service.evaluate(context_for(purpose=purpose))

    assert calls == []


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("workspace_id", 0),
        ("workspace_id", True),
        ("contact_id", 0),
        ("channel", "all"),
        ("channel", " sms "),
        ("channel", "push"),
        ("destination", ""),
        ("destination", "   "),
        ("recipient_role", "all"),
        ("recipient_role", " patient "),
        ("recipient_role", "unknown"),
        ("environment", "all"),
        ("environment", " staging "),
        ("environment", "unknown"),
        ("template_provider", " meta "),
        ("template_provider", "unknown"),
        ("template_key", ""),
        ("template_key", " appointment_reminder "),
        ("template_language", ""),
        ("template_language", " pt-BR "),
        ("template_version", 0),
        ("template_version", True),
        ("template_category", " utility "),
        ("template_category", "unknown"),
        ("provider_account_reference", ""),
        ("provider_account_reference", " account "),
        ("template_variables", []),
        ("template_variables", {" appointment_date ": "value"}),
        ("template_variables", {"": "value"}),
        ("evaluated_at", datetime(2099, 1, 1, 12, 0)),
        ("evaluated_at", "not-a-datetime"),
    ],
)
def test_invalid_canonical_context_is_rejected_without_guard_calls(field: str, value):
    service, calls = service_with()

    with pytest.raises(ValueError):
        service.evaluate(context_for(**{field: value}))

    assert calls == []


def test_destination_is_trimmed_once_only_for_the_applicable_guards():
    service, calls = service_with()

    service.evaluate(context_for(destination="  +15550008001  "))
    received = contexts_by_name(calls)

    assert received["opt_out"].destination == "+15550008001"
    assert received["consent"].destination == "+15550008001"
    assert "destination" not in received["channel_policy"].__dataclass_fields__
    assert "destination" not in received["template"].__dataclass_fields__


def test_all_shared_dimensions_and_template_identity_are_propagated_exactly():
    variables = {"appointment_date": "2099-01-02"}
    service, calls = service_with()

    service.evaluate(context_for(template_variables=variables))
    received = contexts_by_name(calls)

    assert [context.workspace_id for context in received.values()] == [7, 7, 7, 7]
    assert [context.channel for context in received.values()] == ["whatsapp"] * 4
    assert received["channel_policy"].recipient_role == "patient"
    assert received["channel_policy"].environment == "staging"
    assert received["template"].provider == "meta"
    assert received["template"].template_key == "appointment_reminder"
    assert received["template"].language == "pt-BR"
    assert received["template"].version == 3
    assert received["template"].category == "utility"
    assert received["template"].environment == "staging"
    assert received["template"].provider_account_reference == "meta-account-eligibility"
    assert received["template"].variables == variables


def test_explicit_evaluated_at_is_normalized_once_and_reused_by_identity():
    supplied = datetime(2099, 1, 1, 9, 0, tzinfo=timezone(timedelta(hours=-3)))
    normalized = EVALUATED_AT
    service, calls = service_with(evaluated_at=normalized)

    result = service.evaluate(context_for(evaluated_at=supplied))

    assert result.evaluated_at == normalized
    assert all(context.evaluated_at is result.evaluated_at for _, context in calls)


def test_omitted_evaluated_at_calls_clock_once_and_reuses_the_value(monkeypatch):
    clock_calls = []

    def fixed_now():
        clock_calls.append(True)
        return EVALUATED_AT

    monkeypatch.setattr(eligibility_module, "now_utc", fixed_now)
    service, calls = service_with()

    result = service.evaluate(context_for(evaluated_at=None))

    assert clock_calls == [True]
    assert result.evaluated_at == EVALUATED_AT
    assert all(context.evaluated_at is result.evaluated_at for _, context in calls)


def test_four_positive_results_are_eligible_with_one_success_reason():
    service, calls = service_with()

    result = service.evaluate(context_for())

    assert [name for name, _ in calls] == ["opt_out", "consent", "channel_policy", "template"]
    assert result.decision is DeliveryEligibilityDecision.ELIGIBLE
    assert result.primary_reason is DeliveryEligibilityReason.ALL_REQUIRED_GUARDRAILS_SATISFIED
    assert result.reason_codes == (DeliveryEligibilityReason.ALL_REQUIRED_GUARDRAILS_SATISFIED,)


@pytest.mark.parametrize(
    ("override", "expected_reason"),
    [
        (
            {"opt_out": opt_out_result(decision=OptOutGuardDecision.BLOCKED, reason=OptOutGuardReason.EXACT_SCOPE_OPTED_OUT)},
            DeliveryEligibilityReason.OPT_OUT_BLOCKED,
        ),
        (
            {"consent": consent_result(decision=ConsentGuardDecision.NOT_SATISFIED, reason=ConsentGuardReason.CONSENT_REVOKED)},
            DeliveryEligibilityReason.CONSENT_NOT_SATISFIED,
        ),
        (
            {"channel": channel_result(decision=ChannelPolicyDecision.NOT_ALLOWED, reason=ChannelPolicyReason.NO_MATCHING_POLICY, matched_rule_id=None)},
            DeliveryEligibilityReason.CHANNEL_POLICY_NOT_ALLOWED,
        ),
        (
            {"template": template_result(decision=TemplateGuardDecision.INELIGIBLE, reason=TemplateGuardReason.TEMPLATE_DISABLED)},
            DeliveryEligibilityReason.TEMPLATE_INELIGIBLE,
        ),
    ],
)
def test_each_explicit_negative_is_not_eligible_and_does_not_short_circuit(override, expected_reason):
    service, calls = service_with(**override)

    result = service.evaluate(context_for())

    assert result.decision is DeliveryEligibilityDecision.NOT_ELIGIBLE
    assert result.reason_codes == (expected_reason,)
    assert [name for name, _ in calls] == ["opt_out", "consent", "channel_policy", "template"]


@pytest.mark.parametrize(
    ("override", "expected_reason"),
    [
        (
            {"opt_out": opt_out_result(decision=OptOutGuardDecision.INDETERMINATE, reason=OptOutGuardReason.STATE_INDETERMINATE)},
            DeliveryEligibilityReason.OPT_OUT_INDETERMINATE,
        ),
        (
            {"consent": consent_result(decision=ConsentGuardDecision.INDETERMINATE, reason=ConsentGuardReason.STATE_INDETERMINATE)},
            DeliveryEligibilityReason.CONSENT_INDETERMINATE,
        ),
        (
            {"channel": channel_result(decision=ChannelPolicyDecision.INDETERMINATE, reason=ChannelPolicyReason.STATE_INDETERMINATE, matched_rule_id=None)},
            DeliveryEligibilityReason.CHANNEL_POLICY_INDETERMINATE,
        ),
        (
            {"template": template_result(decision=TemplateGuardDecision.INDETERMINATE, reason=TemplateGuardReason.PROVIDER_STATUS_STALE)},
            DeliveryEligibilityReason.TEMPLATE_INDETERMINATE,
        ),
    ],
)
def test_each_indeterminate_without_negative_stays_indeterminate(override, expected_reason):
    service, calls = service_with(**override)

    result = service.evaluate(context_for())

    assert result.decision is DeliveryEligibilityDecision.INDETERMINATE
    assert result.reason_codes == (expected_reason,)
    assert len(calls) == 4


def test_explicit_negative_prevails_over_indeterminate_with_both_reasons():
    service, _ = service_with(
        opt_out=opt_out_result(
            decision=OptOutGuardDecision.INDETERMINATE,
            reason=OptOutGuardReason.STATE_INDETERMINATE,
        ),
        template=template_result(
            decision=TemplateGuardDecision.INELIGIBLE,
            reason=TemplateGuardReason.TEMPLATE_EXPIRED,
        ),
    )

    result = service.evaluate(context_for())

    assert result.decision is DeliveryEligibilityDecision.NOT_ELIGIBLE
    assert result.reason_codes == (
        DeliveryEligibilityReason.TEMPLATE_INELIGIBLE,
        DeliveryEligibilityReason.OPT_OUT_INDETERMINATE,
    )


def test_multiple_negatives_use_canonical_reason_order_and_primary_reason():
    service, _ = service_with(
        opt_out=opt_out_result(
            decision=OptOutGuardDecision.BLOCKED,
            reason=OptOutGuardReason.ALL_SCOPE_OPTED_OUT,
        ),
        consent=consent_result(
            decision=ConsentGuardDecision.NOT_SATISFIED,
            reason=ConsentGuardReason.CONSENT_UNKNOWN,
        ),
        channel=channel_result(
            decision=ChannelPolicyDecision.NOT_ALLOWED,
            reason=ChannelPolicyReason.CHANNEL_POLICY_DENIED,
        ),
        template=template_result(
            decision=TemplateGuardDecision.INELIGIBLE,
            reason=TemplateGuardReason.TEMPLATE_PAUSED,
        ),
    )

    result = service.evaluate(context_for())

    assert result.reason_codes == (
        DeliveryEligibilityReason.OPT_OUT_BLOCKED,
        DeliveryEligibilityReason.CONSENT_NOT_SATISFIED,
        DeliveryEligibilityReason.CHANNEL_POLICY_NOT_ALLOWED,
        DeliveryEligibilityReason.TEMPLATE_INELIGIBLE,
    )
    assert result.primary_reason is DeliveryEligibilityReason.OPT_OUT_BLOCKED


def test_multiple_indeterminate_reasons_keep_canonical_order_without_duplicates():
    service, _ = service_with(
        consent=consent_result(
            decision=ConsentGuardDecision.INDETERMINATE,
            reason=ConsentGuardReason.STATE_INDETERMINATE,
        ),
        channel=channel_result(
            decision=ChannelPolicyDecision.INDETERMINATE,
            reason=ChannelPolicyReason.STATE_INDETERMINATE,
            matched_rule_id=None,
        ),
        template=template_result(
            decision=TemplateGuardDecision.INDETERMINATE,
            reason=TemplateGuardReason.PROVIDER_STATUS_PENDING,
        ),
    )

    result = service.evaluate(context_for())

    assert result.decision is DeliveryEligibilityDecision.INDETERMINATE
    assert result.reason_codes == (
        DeliveryEligibilityReason.CONSENT_INDETERMINATE,
        DeliveryEligibilityReason.CHANNEL_POLICY_INDETERMINATE,
        DeliveryEligibilityReason.TEMPLATE_INDETERMINATE,
    )


def test_summaries_are_minimized_and_ordered_like_guard_evaluation():
    service, _ = service_with()

    result = service.evaluate(context_for())

    summary_fields = tuple(result.__dict__)[9:]
    assert summary_fields == (
        "opt_out_summary",
        "consent_summary",
        "channel_policy_summary",
        "template_summary",
    )
    assert result.opt_out_summary == GuardDecisionSummary("not_blocked", "no_active_opt_out")
    assert result.consent_summary == GuardDecisionSummary("satisfied", "consent_granted")
    assert result.channel_policy_summary.reference_id == 31
    assert result.template_summary.reference_id == 41
    assert result.template_summary.reference_version == 3


def test_context_result_summaries_reasons_and_variables_are_immutable():
    variables = {"appointment_date": "2099-01-02"}
    context = context_for(template_variables=variables)
    service, _ = service_with()
    result = service.evaluate(context)
    variables["new"] = "outside-copy"

    with pytest.raises(FrozenInstanceError):
        context.purpose = "marketing_campaign"
    with pytest.raises(TypeError):
        context.template_variables["new"] = "value"
    with pytest.raises(FrozenInstanceError):
        result.decision = DeliveryEligibilityDecision.NOT_ELIGIBLE
    with pytest.raises(FrozenInstanceError):
        result.template_summary.reason = "other"
    with pytest.raises(TypeError):
        result.reason_codes[0] = DeliveryEligibilityReason.GUARD_RESULT_INVALID
    assert "new" not in context.template_variables


def test_result_does_not_expose_destination_variables_or_full_guard_results():
    service, _ = service_with()

    result = service.evaluate(context_for())

    assert not {"destination", "template_variables", "variables", "guard_results"}.intersection(
        result.__dataclass_fields__
    )
    assert "+15550008001" not in repr(result)
    assert "2099-01-02" not in repr(result)


@pytest.mark.parametrize("missing", ["opt_out", "consent", "channel_policy", "template"])
def test_constructor_requires_all_four_guards(missing: str):
    calls = []
    guard = RecordingGuard("guard", object(), calls)
    values = {
        "opt_out": guard,
        "consent": guard,
        "channel_policy": guard,
        "template": guard,
    }
    values[missing] = None

    with pytest.raises(ValueError, match="required"):
        DeliveryEligibilityService(
            values["opt_out"],
            values["consent"],
            values["channel_policy"],
            values["template"],
        )


@pytest.mark.parametrize("invalid_result", [None, object()])
def test_wrong_or_missing_guard_result_is_indeterminate_after_all_guards_run(invalid_result):
    service, calls = service_with(opt_out=invalid_result)

    result = service.evaluate(context_for())

    assert len(calls) == 4
    assert result.decision is DeliveryEligibilityDecision.INDETERMINATE
    assert result.reason_codes == (DeliveryEligibilityReason.GUARD_RESULT_INVALID,)
    assert result.opt_out_summary == GuardDecisionSummary("indeterminate", "guard_result_invalid")


def test_unknown_decision_and_incompatible_reason_are_invalid_contracts():
    unknown_decision = replace(opt_out_result(), decision="unexpected")
    service, _ = service_with(opt_out=unknown_decision)
    assert service.evaluate(context_for()).reason_codes == (DeliveryEligibilityReason.GUARD_RESULT_INVALID,)


@pytest.mark.parametrize(
    "override",
    [
        {"opt_out": replace(opt_out_result(), exact_scope_state="unknown")},
        {"consent": replace(consent_result(), state=ConsentState.REVOKED)},
        {"channel": channel_result(matched_rule_id=None)},
        {"template": template_result(template_id=None)},
        {
            "template": template_result(
                decision=TemplateGuardDecision.INELIGIBLE,
                reason=TemplateGuardReason.TEMPLATE_NOT_FOUND,
                template_id=41,
                template_version=3,
            )
        },
    ],
)
def test_structurally_incomplete_or_inconsistent_guard_results_are_invalid(override):
    service, calls = service_with(**override)

    result = service.evaluate(context_for())

    assert len(calls) == 4
    assert result.decision is DeliveryEligibilityDecision.INDETERMINATE
    assert result.reason_codes == (DeliveryEligibilityReason.GUARD_RESULT_INVALID,)

    incompatible_reason = opt_out_result(
        decision=OptOutGuardDecision.BLOCKED,
        reason=OptOutGuardReason.NO_ACTIVE_OPT_OUT,
    )
    service, _ = service_with(opt_out=incompatible_reason)
    assert service.evaluate(context_for()).reason_codes == (DeliveryEligibilityReason.GUARD_RESULT_INVALID,)


@pytest.mark.parametrize(
    ("override", "expected_summary"),
    [
        (
            {"opt_out": opt_out_result(scope="marketing")},
            "opt_out_summary",
        ),
        (
            {"consent": consent_result(consent_type="marketing")},
            "consent_summary",
        ),
        (
            {"channel": channel_result(environment="production")},
            "channel_policy_summary",
        ),
        (
            {"template": template_result(evaluated_at=EVALUATED_AT + timedelta(seconds=1))},
            "template_summary",
        ),
    ],
)
def test_result_context_mismatch_is_indeterminate_and_never_eligible(override, expected_summary):
    service, _ = service_with(**override)

    result = service.evaluate(context_for())

    assert result.decision is DeliveryEligibilityDecision.INDETERMINATE
    assert result.reason_codes == (DeliveryEligibilityReason.CONTEXT_MISMATCH,)
    assert getattr(result, expected_summary).decision != "guard_result_invalid"


def test_invalid_contract_plus_explicit_negative_remains_not_eligible():
    service, _ = service_with(
        opt_out=None,
        template=template_result(
            decision=TemplateGuardDecision.INELIGIBLE,
            reason=TemplateGuardReason.TEMPLATE_ARCHIVED,
        ),
    )

    result = service.evaluate(context_for())

    assert result.decision is DeliveryEligibilityDecision.NOT_ELIGIBLE
    assert result.reason_codes == (
        DeliveryEligibilityReason.TEMPLATE_INELIGIBLE,
        DeliveryEligibilityReason.GUARD_RESULT_INVALID,
    )


def test_unexpected_guard_exception_is_propagated_without_conversion():
    service, _ = service_with(errors={"consent": RuntimeError("unexpected guard failure")})

    with pytest.raises(RuntimeError, match="unexpected guard failure"):
        service.evaluate(context_for())


def test_service_public_api_is_limited_and_source_has_no_operational_dependencies():
    public_methods = {
        name
        for name, member in inspect.getmembers(DeliveryEligibilityService, inspect.isfunction)
        if not name.startswith("_")
    }
    source = inspect.getsource(DeliveryEligibilityService)

    assert public_methods == {"evaluate"}
    assert not any(
        forbidden in source
        for forbidden in (
            "session.add",
            "session.flush",
            "session.commit",
            "session.rollback",
            "OutboundMessage",
            "ReminderJob",
            "WhatsAppService",
            "requests",
            "httpx",
        )
    )
