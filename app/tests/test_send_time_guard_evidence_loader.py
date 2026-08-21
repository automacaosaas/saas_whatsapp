from dataclasses import FrozenInstanceError
from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import create_engine, event, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import app.models  # noqa: F401
from app.core.database import Base
from app.models.workspace import Workspace
from app.services.destination_guard import (
    DESTINATION_POLICY_VERSION,
    DestinationGuard,
    DestinationGuardContext,
    DestinationGuardDecision,
    DestinationGuardPhase,
    DestinationNumberKind,
    DestinationPolicyState,
)
from app.services.provider_capability_guard import (
    PROVIDER_CAPABILITY_VERSION,
    PROVIDER_FEATURE_FLAG_VERSION,
    PROVIDER_KILL_SWITCH_VERSION,
    PROVIDER_RATE_STATE_VERSION,
    PROVIDER_READINESS_SOURCE_VERSION,
    ProviderBindingIdentity,
    ProviderCapabilityGuard,
    ProviderCapabilityGuardContext,
    ProviderCapabilityGuardDecision,
    ProviderCapabilityGuardPhase,
    ProviderFeatureState,
    ProviderKillSwitchState,
    ProviderRateState,
    ProviderReadinessState,
)
from app.services.send_time_guard_evidence_loader import (
    SendTimeComplianceEvidenceLoader,
    SendTimeComplianceEvidenceRecord,
    SendTimeComplianceLoadContext,
    SendTimeComplianceState,
    SendTimeDestinationPolicyEvidenceLoader,
    SendTimeDestinationPolicyEvidenceRecord,
    SendTimeDestinationPolicyLoadContext,
    SendTimeDispatchIdentity,
    SendTimeEvidenceContext,
    SendTimeEvidenceLoadDecision,
    SendTimeEvidenceLoadReason,
    SendTimeGuardEvidenceLoader,
    SendTimeProviderCapabilityEvidenceLoader,
    SendTimeProviderCapabilityEvidenceRecord,
    SendTimeProviderCapabilityLoadContext,
)


NOW = datetime(2026, 8, 21, 15, 0, tzinfo=timezone.utc)
DESTINATION = "+5511999990001"
ATTEMPT_ID = "11111111-1111-4111-8111-111111111111"
DISPATCH_TOKEN = "22222222-2222-4222-8222-222222222222"


@pytest.fixture
def database():
    engine = create_engine(
        "sqlite:///:memory:",
        future=True,
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    session_local = sessionmaker(bind=engine, autoflush=True, future=True)
    Base.metadata.create_all(bind=engine)
    try:
        with session_local() as db:
            yield db
    finally:
        engine.dispose()


class StaticSource:
    def __init__(self, record=None, *, error=False, query=False, mutate=False):
        self.record = record
        self.error = error
        self.query = query
        self.mutate = mutate
        self.calls = []

    def load(self, *, db, context, evaluated_at):
        self.calls.append((context, evaluated_at))
        if self.query:
            db.execute(select(Workspace).limit(1)).all()
        if self.mutate:
            db.add(Workspace(name="Unexpected mutation", type="business"))
        if self.error:
            raise RuntimeError("sanitized source failure")
        return self.record


def dispatch(**overrides):
    values = {
        "workspace_id": 1,
        "outbound_message_id": 20,
        "dispatch_attempt_id": 30,
        "attempt_id": ATTEMPT_ID,
        "dispatch_token": DISPATCH_TOKEN,
    }
    values.update(overrides)
    return SendTimeDispatchIdentity(**values)


def compliance_context(**overrides):
    values = {
        "dispatch": dispatch(),
        "job_id": 10,
        "notification_recipient_id": 11,
        "contact_id": 12,
        "environment": "staging",
        "channel": "whatsapp",
        "purpose": "reminder",
        "recipient_role": "primary",
        "destination": DESTINATION,
    }
    values.update(overrides)
    return SendTimeComplianceLoadContext(**values)


def destination_context(**overrides):
    values = {
        "dispatch": dispatch(),
        "job_id": 10,
        "notification_recipient_id": 11,
        "environment": "staging",
        "channel": "whatsapp",
        "destination": DESTINATION,
        "normalization_version": "whatsapp-e164-v1",
    }
    values.update(overrides)
    return SendTimeDestinationPolicyLoadContext(**values)


def provider_context(**overrides):
    values = {
        "dispatch": dispatch(),
        "job_id": 10,
        "environment": "staging",
        "channel": "whatsapp",
        "message_type": "template",
        "provider": "meta",
        "provider_account_reference": "account-ref",
        "provider_route_key": "route-ref",
        "provider_template_id": "template-id",
        "provider_template_name": "appointment_reminder",
        "template_language": "pt_BR",
        "rendering_version": "restricted-components-v1",
        "component_types": ("body",),
    }
    values.update(overrides)
    return SendTimeProviderCapabilityLoadContext(**values)


def evidence_context(**overrides):
    values = {
        "workspace_id": 1,
        "job_id": 10,
        "outbound_message_id": 20,
        "dispatch_attempt_id": 30,
        "attempt_id": ATTEMPT_ID,
        "dispatch_token": DISPATCH_TOKEN,
        "notification_recipient_id": 11,
        "contact_id": 12,
        "environment": "staging",
        "channel": "whatsapp",
        "purpose": "reminder",
        "recipient_role": "primary",
        "destination": DESTINATION,
        "destination_normalization_version": "whatsapp-e164-v1",
        "message_type": "template",
        "provider": "meta",
        "provider_account_reference": "account-ref",
        "provider_route_key": "route-ref",
        "provider_template_id": "template-id",
        "provider_template_name": "appointment_reminder",
        "template_language": "pt_BR",
        "rendering_version": "restricted-components-v1",
        "component_types": ("body",),
    }
    values.update(overrides)
    return SendTimeEvidenceContext(**values)


def compliance_record(**overrides):
    values = {
        "dispatch": dispatch(),
        "job_id": 10,
        "notification_recipient_id": 11,
        "contact_id": 12,
        "environment": "staging",
        "channel": "whatsapp",
        "purpose": "reminder",
        "recipient_role": "primary",
        "destination": DESTINATION,
        "available": True,
        "recipient_active": True,
        "contact_active": True,
        "opt_out_state": SendTimeComplianceState.ALLOWED,
        "opt_out_version": "opt-out-v1",
        "consent_state": SendTimeComplianceState.ALLOWED,
        "consent_version": "consent-v1",
        "channel_policy_state": SendTimeComplianceState.ALLOWED,
        "channel_policy_version": "channel-policy-v1",
        "evaluated_at": NOW - timedelta(seconds=1),
        "valid_until": NOW + timedelta(seconds=4),
    }
    values.update(overrides)
    return SendTimeComplianceEvidenceRecord(**values)


def destination_record(**overrides):
    values = {
        "dispatch": dispatch(),
        "job_id": 10,
        "notification_recipient_id": 11,
        "environment": "staging",
        "channel": "whatsapp",
        "destination": DESTINATION,
        "normalization_version": "whatsapp-e164-v1",
        "recipient_active": True,
        "recipient_updated_at": NOW - timedelta(minutes=1),
        "policy_version": DESTINATION_POLICY_VERSION,
        "available": True,
        "environment_state": DestinationPolicyState.ALLOWED,
        "region_state": DestinationPolicyState.ALLOWED,
        "number_kind": DestinationNumberKind.TEST,
        "test_number_state": DestinationPolicyState.ALLOWED,
        "real_destination_state": DestinationPolicyState.ALLOWED,
        "evaluated_at": NOW - timedelta(seconds=2),
        "valid_until": NOW + timedelta(seconds=20),
    }
    values.update(overrides)
    return SendTimeDestinationPolicyEvidenceRecord(**values)


def provider_record(**overrides):
    values = {
        "dispatch": dispatch(),
        "job_id": 10,
        "environment": "staging",
        "channel": "whatsapp",
        "message_type": "template",
        "provider": "meta",
        "provider_account_reference": "account-ref",
        "provider_route_key": "route-ref",
        "provider_template_id": "template-id",
        "provider_template_name": "appointment_reminder",
        "capability_version": PROVIDER_CAPABILITY_VERSION,
        "source_version": PROVIDER_READINESS_SOURCE_VERSION,
        "available": True,
        "supported_message_types": ("template",),
        "supported_languages": ("pt_BR",),
        "supported_rendering_versions": ("restricted-components-v1",),
        "supported_component_types": ("body",),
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
        "capability_evaluated_at": NOW - timedelta(seconds=2),
        "capability_valid_until": NOW + timedelta(seconds=20),
        "kill_switch_evaluated_at": NOW - timedelta(seconds=1),
        "kill_switch_valid_until": NOW + timedelta(seconds=4),
        "feature_evaluated_at": NOW - timedelta(seconds=1),
        "feature_valid_until": NOW + timedelta(seconds=4),
        "rate_evaluated_at": NOW - timedelta(seconds=1),
        "rate_valid_until": NOW + timedelta(seconds=8),
    }
    values.update(overrides)
    return SendTimeProviderCapabilityEvidenceRecord(**values)


def loaders(db, *, compliance=None, destination=None, provider=None):
    return SendTimeGuardEvidenceLoader(
        compliance_loader=SendTimeComplianceEvidenceLoader(
            db, source=StaticSource(compliance or compliance_record())
        ),
        destination_loader=SendTimeDestinationPolicyEvidenceLoader(
            db, source=StaticSource(destination or destination_record())
        ),
        provider_loader=SendTimeProviderCapabilityEvidenceLoader(
            db, source=StaticSource(provider or provider_record())
        ),
    )


def test_compliance_loader_returns_current_frozen_evidence(database):
    result = SendTimeComplianceEvidenceLoader(
        database, source=StaticSource(compliance_record())
    ).load(compliance_context(), NOW)

    assert result.decision is SendTimeEvidenceLoadDecision.PASSED
    assert result.valid_until == NOW + timedelta(seconds=4)
    assert result.evidence.opt_out_state is SendTimeComplianceState.ALLOWED
    with pytest.raises(FrozenInstanceError):
        result.evidence.purpose = "changed"


def test_destination_loader_evidence_is_compatible_with_send_guard(database):
    result = SendTimeDestinationPolicyEvidenceLoader(
        database, source=StaticSource(destination_record())
    ).load(destination_context(), NOW)
    evidence = result.evidence

    guard_result = DestinationGuard().evaluate(
        DestinationGuardContext(
            phase=DestinationGuardPhase.SEND,
            workspace_id=1,
            job_id=10,
            notification_recipient_id=11,
            channel="whatsapp",
            environment="staging",
            recipient_destination=DESTINATION,
            recipient_normalization_version="whatsapp-e164-v1",
            recipient_active=evidence.recipient_active,
            recipient_updated_at=evidence.recipient_updated_at,
            policy_evidence=evidence.policy_evidence,
            snapshot_destination=DESTINATION,
            snapshot_normalization_version="whatsapp-e164-v1",
            outbound_message_id=20,
            outbox_destination=DESTINATION,
            outbox_normalization_version="whatsapp-e164-v1",
        ),
        NOW,
    )

    assert result.decision is SendTimeEvidenceLoadDecision.PASSED
    assert guard_result.decision is DestinationGuardDecision.PASSED


def test_provider_loader_evidence_is_compatible_with_send_guard(database):
    result = SendTimeProviderCapabilityEvidenceLoader(
        database, source=StaticSource(provider_record())
    ).load(provider_context(), NOW)
    identity = ProviderBindingIdentity(
        workspace_id=1,
        environment="staging",
        channel="whatsapp",
        message_type="template",
        provider="meta",
        provider_account_reference="account-ref",
        provider_route_key="route-ref",
        provider_template_id="template-id",
        provider_template_name="appointment_reminder",
        template_language="pt_BR",
        rendering_version="restricted-components-v1",
        component_types=("body",),
    )
    guard_result = ProviderCapabilityGuard().evaluate(
        ProviderCapabilityGuardContext(
            phase=ProviderCapabilityGuardPhase.SEND,
            workspace_id=1,
            job_id=10,
            environment="staging",
            channel="whatsapp",
            message_type="template",
            provider="meta",
            provider_account_reference="account-ref",
            provider_route_key="route-ref",
            provider_template_id="template-id",
            provider_template_name="appointment_reminder",
            template_language="pt_BR",
            rendering_version="restricted-components-v1",
            component_types=("body",),
            capability_evidence=result.evidence,
            snapshot_identity=identity,
            outbound_message_id=20,
            outbox_identity=identity,
        ),
        NOW,
    )

    assert result.decision is SendTimeEvidenceLoadDecision.PASSED
    assert guard_result.decision is ProviderCapabilityGuardDecision.PASSED


def test_composed_loader_uses_shortest_freshness_and_calls_each_source_once(database):
    sources = (
        StaticSource(compliance_record()),
        StaticSource(destination_record()),
        StaticSource(provider_record()),
    )
    loader = SendTimeGuardEvidenceLoader(
        compliance_loader=SendTimeComplianceEvidenceLoader(database, source=sources[0]),
        destination_loader=SendTimeDestinationPolicyEvidenceLoader(database, source=sources[1]),
        provider_loader=SendTimeProviderCapabilityEvidenceLoader(database, source=sources[2]),
    )

    result = loader.load(evidence_context(), NOW)

    assert result.decision is SendTimeEvidenceLoadDecision.PASSED
    assert result.valid_until == NOW + timedelta(seconds=4)
    assert result.bundle.valid_until == result.valid_until
    assert [len(source.calls) for source in sources] == [1, 1, 1]


def test_composed_precedence_is_blocked_over_indeterminate(database):
    result = loaders(
        database,
        compliance=compliance_record(consent_state=SendTimeComplianceState.UNKNOWN),
        provider=provider_record(kill_switch_state=ProviderKillSwitchState.ACTIVE),
    ).load(evidence_context(), NOW)

    assert result.decision is SendTimeEvidenceLoadDecision.BLOCKED
    assert result.primary_reason is SendTimeEvidenceLoadReason.PROVIDER_CAPABILITY_BLOCKED
    assert result.reason_codes == (
        SendTimeEvidenceLoadReason.COMPLIANCE_UNAVAILABLE,
        SendTimeEvidenceLoadReason.DESTINATION_EVIDENCE_LOADED,
        SendTimeEvidenceLoadReason.PROVIDER_CAPABILITY_BLOCKED,
    )


@pytest.mark.parametrize(
    ("loader_factory", "context", "record", "reason"),
    (
        (
            SendTimeComplianceEvidenceLoader,
            compliance_context(),
            compliance_record(dispatch=dispatch(workspace_id=2)),
            SendTimeEvidenceLoadReason.COMPLIANCE_SCOPE_MISMATCH,
        ),
        (
            SendTimeDestinationPolicyEvidenceLoader,
            destination_context(),
            destination_record(environment="development"),
            SendTimeEvidenceLoadReason.DESTINATION_POLICY_SCOPE_MISMATCH,
        ),
        (
            SendTimeProviderCapabilityEvidenceLoader,
            provider_context(),
            provider_record(provider="other"),
            SendTimeEvidenceLoadReason.PROVIDER_CAPABILITY_SCOPE_MISMATCH,
        ),
    ),
)
def test_scope_mismatch_fails_closed_without_evidence(
    database, loader_factory, context, record, reason
):
    result = loader_factory(database, source=StaticSource(record)).load(context, NOW)

    assert result.decision is SendTimeEvidenceLoadDecision.INDETERMINATE
    assert result.primary_reason is reason
    assert result.evidence is None


@pytest.mark.parametrize(
    ("loader_factory", "context", "record", "reason"),
    (
        (
            SendTimeComplianceEvidenceLoader,
            compliance_context(),
            compliance_record(destination="+5511888880000"),
            SendTimeEvidenceLoadReason.COMPLIANCE_SOURCE_CONFLICT,
        ),
        (
            SendTimeDestinationPolicyEvidenceLoader,
            destination_context(),
            destination_record(normalization_version="future-v2"),
            SendTimeEvidenceLoadReason.DESTINATION_POLICY_SOURCE_CONFLICT,
        ),
        (
            SendTimeProviderCapabilityEvidenceLoader,
            provider_context(),
            provider_record(provider_route_key="other-route"),
            SendTimeEvidenceLoadReason.PROVIDER_CAPABILITY_SOURCE_CONFLICT,
        ),
    ),
)
def test_binding_conflict_is_sanitized(database, loader_factory, context, record, reason):
    result = loader_factory(database, source=StaticSource(record)).load(context, NOW)

    assert result.primary_reason is reason
    assert DESTINATION not in repr(result)
    assert "other-route" not in repr(result)


@pytest.mark.parametrize(
    ("loader_factory", "context", "reason"),
    (
        (
            SendTimeComplianceEvidenceLoader,
            compliance_context(),
            SendTimeEvidenceLoadReason.COMPLIANCE_MISSING,
        ),
        (
            SendTimeDestinationPolicyEvidenceLoader,
            destination_context(),
            SendTimeEvidenceLoadReason.DESTINATION_POLICY_MISSING,
        ),
        (
            SendTimeProviderCapabilityEvidenceLoader,
            provider_context(),
            SendTimeEvidenceLoadReason.PROVIDER_CAPABILITY_MISSING,
        ),
    ),
)
def test_missing_source_record_is_retryable_indeterminate(
    database, loader_factory, context, reason
):
    result = loader_factory(database, source=StaticSource()).load(context, NOW)

    assert result.decision is SendTimeEvidenceLoadDecision.INDETERMINATE
    assert result.primary_reason is reason
    assert result.retryable


@pytest.mark.parametrize(
    ("loader_factory", "context", "reason"),
    (
        (
            SendTimeComplianceEvidenceLoader,
            compliance_context(),
            SendTimeEvidenceLoadReason.COMPLIANCE_UNAVAILABLE,
        ),
        (
            SendTimeDestinationPolicyEvidenceLoader,
            destination_context(),
            SendTimeEvidenceLoadReason.DESTINATION_POLICY_UNAVAILABLE,
        ),
        (
            SendTimeProviderCapabilityEvidenceLoader,
            provider_context(),
            SendTimeEvidenceLoadReason.PROVIDER_CAPABILITY_UNAVAILABLE,
        ),
    ),
)
def test_source_exception_is_sanitized_and_retryable(database, loader_factory, context, reason):
    result = loader_factory(database, source=StaticSource(error=True)).load(context, NOW)

    assert result.primary_reason is reason
    assert result.retryable
    assert "source failure" not in repr(result)


@pytest.mark.parametrize(
    ("loader_factory", "context", "record", "reason"),
    (
        (
            SendTimeComplianceEvidenceLoader,
            compliance_context(),
            compliance_record(evaluated_at=NOW - timedelta(seconds=6)),
            SendTimeEvidenceLoadReason.COMPLIANCE_STALE,
        ),
        (
            SendTimeDestinationPolicyEvidenceLoader,
            destination_context(),
            destination_record(evaluated_at=NOW - timedelta(seconds=31)),
            SendTimeEvidenceLoadReason.DESTINATION_POLICY_STALE,
        ),
        (
            SendTimeProviderCapabilityEvidenceLoader,
            provider_context(),
            provider_record(kill_switch_evaluated_at=NOW - timedelta(seconds=6)),
            SendTimeEvidenceLoadReason.PROVIDER_CAPABILITY_STALE,
        ),
    ),
)
def test_stale_evidence_never_passes(database, loader_factory, context, record, reason):
    result = loader_factory(database, source=StaticSource(record)).load(context, NOW)

    assert result.decision is SendTimeEvidenceLoadDecision.INDETERMINATE
    assert result.primary_reason is reason


@pytest.mark.parametrize(
    ("record", "reason"),
    (
        (
            compliance_record(opt_out_state=SendTimeComplianceState.BLOCKED),
            SendTimeEvidenceLoadReason.OPT_OUT_BLOCKED,
        ),
        (
            compliance_record(consent_state=SendTimeComplianceState.BLOCKED),
            SendTimeEvidenceLoadReason.CONSENT_BLOCKED,
        ),
        (
            compliance_record(channel_policy_state=SendTimeComplianceState.BLOCKED),
            SendTimeEvidenceLoadReason.CHANNEL_POLICY_BLOCKED,
        ),
    ),
)
def test_explicit_compliance_denial_is_blocked(database, record, reason):
    result = SendTimeComplianceEvidenceLoader(database, source=StaticSource(record)).load(
        compliance_context(), NOW
    )

    assert result.decision is SendTimeEvidenceLoadDecision.BLOCKED
    assert result.primary_reason is reason


def test_unknown_provider_state_is_indeterminate_and_rate_limit_is_retryable_block(database):
    unknown = SendTimeProviderCapabilityEvidenceLoader(
        database,
        source=StaticSource(provider_record(route_state=ProviderReadinessState.UNKNOWN)),
    ).load(provider_context(), NOW)
    limited = SendTimeProviderCapabilityEvidenceLoader(
        database,
        source=StaticSource(provider_record(rate_state=ProviderRateState.LIMITED)),
    ).load(provider_context(), NOW)

    assert unknown.decision is SendTimeEvidenceLoadDecision.INDETERMINATE
    assert limited.decision is SendTimeEvidenceLoadDecision.BLOCKED
    assert limited.retryable


def test_dtos_hide_destination_references_and_dispatch_token():
    values = (
        dispatch(),
        compliance_context(),
        destination_context(),
        provider_context(),
        evidence_context(),
        compliance_record(),
        destination_record(),
        provider_record(),
    )

    for value in values:
        representation = repr(value)
        assert DESTINATION not in representation
        assert DISPATCH_TOKEN not in representation
        assert "account-ref" not in representation
        assert "route-ref" not in representation
        assert "template-id" not in representation

    with pytest.raises(FrozenInstanceError):
        dispatch().workspace_id = 2


def test_loaders_use_no_autoflush_and_preserve_unit_of_work(database):
    existing = Workspace(name="Existing", type="business")
    database.add(existing)
    database.commit()
    existing.name = "Dirty"
    pending = Workspace(name="Pending", type="business")
    database.add(pending)
    flushes = []

    def capture_flush(*_args):
        flushes.append(True)

    event.listen(database, "before_flush", capture_flush)
    try:
        result = SendTimeComplianceEvidenceLoader(
            database, source=StaticSource(compliance_record(), query=True)
        ).load(compliance_context(), NOW)
    finally:
        event.remove(database, "before_flush", capture_flush)

    assert result.decision is SendTimeEvidenceLoadDecision.PASSED
    assert flushes == []
    assert pending in database.new
    assert existing in database.dirty


@pytest.mark.parametrize(
    ("loader_factory", "context", "reason"),
    (
        (
            SendTimeComplianceEvidenceLoader,
            compliance_context(),
            SendTimeEvidenceLoadReason.COMPLIANCE_SOURCE_INVALID,
        ),
        (
            SendTimeDestinationPolicyEvidenceLoader,
            destination_context(),
            SendTimeEvidenceLoadReason.DESTINATION_POLICY_SOURCE_INVALID,
        ),
        (
            SendTimeProviderCapabilityEvidenceLoader,
            provider_context(),
            SendTimeEvidenceLoadReason.PROVIDER_CAPABILITY_SOURCE_INVALID,
        ),
    ),
)
def test_mutating_source_is_detected_fail_closed(database, loader_factory, context, reason):
    result = loader_factory(database, source=StaticSource(mutate=True)).load(context, NOW)

    assert result.decision is SendTimeEvidenceLoadDecision.INDETERMINATE
    assert result.primary_reason is reason
    assert not result.retryable


def test_naive_evaluated_at_fails_before_source_access(database):
    source = StaticSource(compliance_record())
    result = SendTimeComplianceEvidenceLoader(database, source=source).load(
        compliance_context(), NOW.replace(tzinfo=None)
    )

    assert result.primary_reason is SendTimeEvidenceLoadReason.COMPLIANCE_SOURCE_INVALID
    assert source.calls == []


def test_composed_invalid_attempt_context_fails_without_sources(database):
    sources = (StaticSource(), StaticSource(), StaticSource())
    loader = SendTimeGuardEvidenceLoader(
        compliance_loader=SendTimeComplianceEvidenceLoader(database, source=sources[0]),
        destination_loader=SendTimeDestinationPolicyEvidenceLoader(database, source=sources[1]),
        provider_loader=SendTimeProviderCapabilityEvidenceLoader(database, source=sources[2]),
    )

    result = loader.load(evidence_context(dispatch_token="invalid"), NOW)

    assert result.decision is SendTimeEvidenceLoadDecision.INDETERMINATE
    assert result.bundle is None
    assert [source.calls for source in sources] == [[], [], []]
