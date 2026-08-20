from dataclasses import FrozenInstanceError
from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import create_engine, event, func, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import app.models  # noqa: F401
from app.core.database import Base
from app.models.workspace import Workspace
from app.services.delivery_preparation_service import DeliveryPreparationContext
from app.services.destination_guard import (
    DESTINATION_POLICY_VERSION,
    WHATSAPP_NORMALIZATION_VERSION,
    DestinationGuard,
    DestinationGuardContext,
    DestinationGuardDecision,
    DestinationGuardPhase,
    DestinationNumberKind,
    DestinationPolicyState,
)
from app.services.preparation_guard_evidence_loader import (
    DeliveryPreparationGuardEvidenceLoader,
    DestinationPolicyEvidenceLoader,
    DestinationPolicyEvidenceRecord,
    DestinationPolicyLoadContext,
    PreparationEvidenceLoadDecision,
    PreparationEvidenceLoadReason,
    ProviderCapabilityEvidenceLoader,
    ProviderCapabilityEvidenceRecord,
    ProviderCapabilityLoadContext,
)
from app.services.provider_capability_guard import (
    META_PROVIDER,
    PROVIDER_CAPABILITY_VERSION,
    PROVIDER_FEATURE_FLAG_VERSION,
    PROVIDER_KILL_SWITCH_VERSION,
    PROVIDER_RATE_STATE_VERSION,
    PROVIDER_READINESS_SOURCE_VERSION,
    SUPPORTED_LANGUAGE,
    SUPPORTED_RENDERING_VERSION,
    TEMPLATE_MESSAGE_TYPE,
    ProviderCapabilityGuard,
    ProviderCapabilityGuardContext,
    ProviderCapabilityGuardDecision,
    ProviderCapabilityGuardPhase,
    ProviderFeatureState,
    ProviderKillSwitchState,
    ProviderRateState,
    ProviderReadinessState,
)


NOW = datetime(2026, 8, 20, 12, 0, tzinfo=timezone.utc)
DESTINATION = "+5511999999999"
ACCOUNT_REFERENCE = "sensitive-account-reference"
ROUTE_KEY = "sensitive-route-reference"
TEMPLATE_ID = "sensitive-template-id"
TEMPLATE_NAME = "sensitive-template-name"


@pytest.fixture
def database():
    engine = create_engine(
        "sqlite:///:memory:",
        future=True,
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    session_local = sessionmaker(bind=engine, autoflush=True, expire_on_commit=False, future=True)
    try:
        with session_local() as db:
            yield db
    finally:
        engine.dispose()


class StaticSource:
    def __init__(self, value=None, *, error: Exception | None = None, query=False, mutate=False):
        self.value = value
        self.error = error
        self.query = query
        self.mutate = mutate
        self.calls = []

    def load(self, *, db, context, evaluated_at):
        self.calls.append((db, context, evaluated_at))
        if self.query:
            db.scalar(select(func.count(Workspace.id)))
        if self.mutate:
            db.add(Workspace(name="Unexpected", type="business"))
        if self.error is not None:
            raise self.error
        return self.value


def destination_context(**overrides):
    values = {
        "workspace_id": 7,
        "notification_recipient_id": 11,
        "environment": "staging",
        "channel": "whatsapp",
        "destination": DESTINATION,
        "normalization_version": WHATSAPP_NORMALIZATION_VERSION,
    }
    values.update(overrides)
    return DestinationPolicyLoadContext(**values)


def destination_record(**overrides):
    values = {
        "workspace_id": 7,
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
        "real_destination_state": DestinationPolicyState.ALLOWED,
        "evaluated_at": NOW - timedelta(seconds=5),
        "valid_until": NOW + timedelta(minutes=1),
    }
    values.update(overrides)
    return DestinationPolicyEvidenceRecord(**values)


def provider_context(**overrides):
    values = {
        "workspace_id": 7,
        "job_id": 13,
        "environment": "staging",
        "channel": "whatsapp",
        "message_type": TEMPLATE_MESSAGE_TYPE,
        "provider": META_PROVIDER,
        "provider_account_reference": ACCOUNT_REFERENCE,
        "provider_route_key": ROUTE_KEY,
        "provider_template_id": TEMPLATE_ID,
        "provider_template_name": TEMPLATE_NAME,
        "template_language": SUPPORTED_LANGUAGE,
        "rendering_version": SUPPORTED_RENDERING_VERSION,
        "component_types": ("body",),
    }
    values.update(overrides)
    return ProviderCapabilityLoadContext(**values)


def provider_record(**overrides):
    values = {
        "workspace_id": 7,
        "environment": "staging",
        "channel": "whatsapp",
        "message_type": TEMPLATE_MESSAGE_TYPE,
        "provider": META_PROVIDER,
        "provider_account_reference": ACCOUNT_REFERENCE,
        "provider_route_key": ROUTE_KEY,
        "provider_template_id": TEMPLATE_ID,
        "provider_template_name": TEMPLATE_NAME,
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
        "capability_evaluated_at": NOW - timedelta(seconds=5),
        "capability_valid_until": NOW + timedelta(minutes=1),
        "kill_switch_evaluated_at": NOW - timedelta(seconds=5),
        "kill_switch_valid_until": NOW + timedelta(seconds=20),
        "feature_evaluated_at": NOW - timedelta(seconds=5),
        "feature_valid_until": NOW + timedelta(seconds=20),
        "rate_evaluated_at": NOW - timedelta(seconds=5),
        "rate_valid_until": NOW + timedelta(seconds=20),
    }
    values.update(overrides)
    return ProviderCapabilityEvidenceRecord(**values)


def preparation_context(**overrides):
    values = {
        "workspace_id": 7,
        "job_id": 13,
        "event_id": 17,
        "notification_recipient_id": 11,
        "reminder_rule_id": 19,
        "contact_id": 23,
        "channel": "whatsapp",
        "destination": DESTINATION,
        "purpose": "appointment_reminder",
        "recipient_role": "primary",
        "environment": "staging",
        "template_provider": META_PROVIDER,
        "template_key": "appointment-reminder",
        "template_language": SUPPORTED_LANGUAGE,
        "template_version": 1,
        "template_category": "utility",
        "provider_account_reference": ACCOUNT_REFERENCE,
        "provider_route_key": ROUTE_KEY,
        "evaluated_at": NOW,
        "message_template_id": 29,
        "provider_template_id": TEMPLATE_ID,
        "provider_template_name": TEMPLATE_NAME,
        "destination_normalization_version": WHATSAPP_NORMALIZATION_VERSION,
        "template_component_definitions": ({"type": "body"},),
        "rendering_version": SUPPORTED_RENDERING_VERSION,
        "recipient_active": True,
        "recipient_updated_at": NOW - timedelta(minutes=1),
    }
    values.update(overrides)
    return DeliveryPreparationContext(**values)


def test_destination_loader_builds_guard_compatible_evidence(database):
    source = StaticSource(destination_record())
    result = DestinationPolicyEvidenceLoader(database, source=source).load(destination_context(), NOW)

    assert result.decision is PreparationEvidenceLoadDecision.PASSED
    assert result.reason_codes == (PreparationEvidenceLoadReason.DESTINATION_EVIDENCE_LOADED,)
    assert len(source.calls) == 1
    guard_result = DestinationGuard().evaluate(
        DestinationGuardContext(
            phase=DestinationGuardPhase.PREPARATION,
            workspace_id=7,
            job_id=13,
            notification_recipient_id=11,
            channel="whatsapp",
            environment="staging",
            recipient_destination=DESTINATION,
            recipient_normalization_version=WHATSAPP_NORMALIZATION_VERSION,
            recipient_active=True,
            recipient_updated_at=NOW - timedelta(minutes=1),
            policy_evidence=result.evidence,
        ),
        NOW,
    )
    assert guard_result.decision is DestinationGuardDecision.PASSED


def test_provider_loader_builds_guard_compatible_evidence(database):
    source = StaticSource(provider_record())
    result = ProviderCapabilityEvidenceLoader(database, source=source).load(provider_context(), NOW)

    assert result.decision is PreparationEvidenceLoadDecision.PASSED
    assert result.reason_codes == (PreparationEvidenceLoadReason.PROVIDER_EVIDENCE_LOADED,)
    assert len(source.calls) == 1
    guard_result = ProviderCapabilityGuard().evaluate(
        ProviderCapabilityGuardContext(
            phase=ProviderCapabilityGuardPhase.PREPARATION,
            workspace_id=7,
            job_id=13,
            environment="staging",
            channel="whatsapp",
            message_type=TEMPLATE_MESSAGE_TYPE,
            provider=META_PROVIDER,
            provider_account_reference=ACCOUNT_REFERENCE,
            provider_route_key=ROUTE_KEY,
            provider_template_id=TEMPLATE_ID,
            provider_template_name=TEMPLATE_NAME,
            template_language=SUPPORTED_LANGUAGE,
            rendering_version=SUPPORTED_RENDERING_VERSION,
            component_types=("body",),
            capability_evidence=result.evidence,
        ),
        NOW,
    )
    assert guard_result.decision is ProviderCapabilityGuardDecision.PASSED


@pytest.mark.parametrize(
    "overrides",
    [
        {"environment_state": DestinationPolicyState.BLOCKED},
        {"region_state": DestinationPolicyState.BLOCKED},
        {"test_number_state": DestinationPolicyState.BLOCKED},
        {"real_destination_state": DestinationPolicyState.BLOCKED},
    ],
)
def test_destination_explicit_denial_is_blocked_with_evidence(database, overrides):
    result = DestinationPolicyEvidenceLoader(
        database,
        source=StaticSource(destination_record(**overrides)),
    ).load(destination_context(), NOW)

    assert result.decision is PreparationEvidenceLoadDecision.BLOCKED
    assert result.evidence is not None


@pytest.mark.parametrize(
    "record",
    [
        destination_record(environment_state=DestinationPolicyState.UNKNOWN),
        destination_record(evaluated_at=NOW - timedelta(minutes=6)),
        destination_record(available=False),
        destination_record(policy_version="destination-policy-v2"),
    ],
)
def test_destination_unknown_stale_unavailable_or_versioned_fails_closed(database, record):
    result = DestinationPolicyEvidenceLoader(database, source=StaticSource(record)).load(
        destination_context(), NOW
    )

    assert result.decision is PreparationEvidenceLoadDecision.INDETERMINATE
    assert result.evidence is not None


@pytest.mark.parametrize(
    "source,reason",
    [
        (StaticSource(None), PreparationEvidenceLoadReason.DESTINATION_POLICY_MISSING),
        (
            StaticSource(error=RuntimeError(f"failure {DESTINATION}")),
            PreparationEvidenceLoadReason.DESTINATION_POLICY_UNAVAILABLE,
        ),
    ],
)
def test_destination_missing_or_source_error_is_sanitized(database, source, reason):
    result = DestinationPolicyEvidenceLoader(database, source=source).load(destination_context(), NOW)

    assert result.primary_reason is reason
    assert result.evidence is None
    assert DESTINATION not in repr(result)


def test_destination_scope_and_binding_mismatch_do_not_leak_evidence(database):
    for record in (
        destination_record(workspace_id=999),
        destination_record(destination="+5511888888888"),
    ):
        result = DestinationPolicyEvidenceLoader(database, source=StaticSource(record)).load(
            destination_context(), NOW
        )
        assert result.decision is PreparationEvidenceLoadDecision.INDETERMINATE
        assert result.evidence is None


@pytest.mark.parametrize(
    "overrides",
    [
        {"account_state": ProviderReadinessState.BLOCKED},
        {"route_state": ProviderReadinessState.BLOCKED},
        {"template_state": ProviderReadinessState.BLOCKED},
        {"kill_switch_state": ProviderKillSwitchState.ACTIVE},
        {"feature_state": ProviderFeatureState.DISABLED},
        {"rate_state": ProviderRateState.LIMITED},
    ],
)
def test_provider_explicit_denial_is_blocked_with_evidence(database, overrides):
    result = ProviderCapabilityEvidenceLoader(
        database,
        source=StaticSource(provider_record(**overrides)),
    ).load(provider_context(), NOW)

    assert result.decision is PreparationEvidenceLoadDecision.BLOCKED
    assert result.evidence is not None


@pytest.mark.parametrize(
    "record",
    [
        provider_record(account_state=ProviderReadinessState.UNKNOWN),
        provider_record(capability_evaluated_at=NOW - timedelta(minutes=6)),
        provider_record(kill_switch_evaluated_at=NOW - timedelta(seconds=31)),
        provider_record(rate_evaluated_at=NOW - timedelta(seconds=31)),
        provider_record(available=False),
        provider_record(capability_version="meta-whatsapp-template-v2"),
    ],
)
def test_provider_unknown_stale_unavailable_or_versioned_fails_closed(database, record):
    result = ProviderCapabilityEvidenceLoader(database, source=StaticSource(record)).load(
        provider_context(), NOW
    )

    assert result.decision is PreparationEvidenceLoadDecision.INDETERMINATE
    assert result.evidence is not None


def test_provider_scope_and_binding_mismatch_do_not_leak_references(database):
    for record in (
        provider_record(workspace_id=999),
        provider_record(provider_route_key="different-sensitive-route"),
    ):
        result = ProviderCapabilityEvidenceLoader(database, source=StaticSource(record)).load(
            provider_context(), NOW
        )
        assert result.decision is PreparationEvidenceLoadDecision.INDETERMINATE
        assert result.evidence is None
        assert ACCOUNT_REFERENCE not in repr(result)
        assert ROUTE_KEY not in repr(result)


def test_provider_missing_and_source_exception_are_retryable(database):
    for source in (StaticSource(None), StaticSource(error=RuntimeError(ACCOUNT_REFERENCE))):
        result = ProviderCapabilityEvidenceLoader(database, source=source).load(provider_context(), NOW)
        assert result.decision is PreparationEvidenceLoadDecision.INDETERMINATE
        assert result.retryable is True
        assert result.evidence is None
        assert ACCOUNT_REFERENCE not in repr(result)


def test_dtos_are_frozen_and_sensitive_values_are_not_repr_exposed():
    destination = destination_context()
    provider = provider_context()
    destination_source = destination_record()
    provider_source = provider_record()

    for value, attribute in (
        (destination, "workspace_id"),
        (provider, "workspace_id"),
        (destination_source, "workspace_id"),
        (provider_source, "workspace_id"),
    ):
        with pytest.raises(FrozenInstanceError):
            setattr(value, attribute, 99)

    assert DESTINATION not in repr(destination)
    assert DESTINATION not in repr(destination_source)
    assert ACCOUNT_REFERENCE not in repr(provider)
    assert ROUTE_KEY not in repr(provider_source)


def test_loaders_use_no_autoflush_and_preserve_existing_unit_of_work(database):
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
        result = DestinationPolicyEvidenceLoader(
            database,
            source=StaticSource(destination_record(), query=True),
        ).load(destination_context(), NOW)
    finally:
        event.remove(database, "before_flush", capture_flush)

    assert result.decision is PreparationEvidenceLoadDecision.PASSED
    assert flushes == []
    assert pending in database.new
    assert existing in database.dirty


def test_source_session_mutation_is_detected_fail_closed(database):
    result = DestinationPolicyEvidenceLoader(
        database,
        source=StaticSource(destination_record(), mutate=True),
    ).load(destination_context(), NOW)

    assert result.decision is PreparationEvidenceLoadDecision.INDETERMINATE
    assert result.primary_reason is PreparationEvidenceLoadReason.DESTINATION_POLICY_SOURCE_INVALID
    assert result.evidence is None


def test_composed_resolver_returns_exact_guard_bundle(database):
    destination_source = StaticSource(destination_record())
    provider_source = StaticSource(provider_record())
    resolver = DeliveryPreparationGuardEvidenceLoader(
        destination_loader=DestinationPolicyEvidenceLoader(database, source=destination_source),
        provider_loader=ProviderCapabilityEvidenceLoader(database, source=provider_source),
    )

    result = resolver.resolve(context=preparation_context(), evaluated_at=NOW)

    assert result.evaluated_at == NOW
    assert result.destination_policy_evidence.destination == DESTINATION
    assert result.provider_capability_evidence.provider_route_key == ROUTE_KEY
    assert len(destination_source.calls) == 1
    assert len(provider_source.calls) == 1


def test_composed_resolver_preserves_blocked_evidence_for_canonical_guards(database):
    resolver = DeliveryPreparationGuardEvidenceLoader(
        destination_loader=DestinationPolicyEvidenceLoader(
            database,
            source=StaticSource(
                destination_record(environment_state=DestinationPolicyState.BLOCKED)
            ),
        ),
        provider_loader=ProviderCapabilityEvidenceLoader(
            database,
            source=StaticSource(provider_record(kill_switch_state=ProviderKillSwitchState.ACTIVE)),
        ),
    )

    result = resolver.resolve(context=preparation_context(), evaluated_at=NOW)

    assert result is not None
    assert result.destination_policy_evidence.environment_state is DestinationPolicyState.BLOCKED
    assert result.provider_capability_evidence.kill_switch_state is ProviderKillSwitchState.ACTIVE


def test_composed_resolver_returns_none_when_evidence_cannot_be_built(database):
    resolver = DeliveryPreparationGuardEvidenceLoader(
        destination_loader=DestinationPolicyEvidenceLoader(database, source=StaticSource(None)),
        provider_loader=ProviderCapabilityEvidenceLoader(database, source=StaticSource(provider_record())),
    )

    assert resolver.resolve(context=preparation_context(), evaluated_at=NOW) is None
    assert resolver.resolve(
        context=preparation_context(evaluated_at=NOW - timedelta(seconds=1)),
        evaluated_at=NOW,
    ) is None


def test_invalid_contexts_fail_closed_without_calling_sources(database):
    destination_source = StaticSource(destination_record())
    provider_source = StaticSource(provider_record())

    destination_result = DestinationPolicyEvidenceLoader(
        database, source=destination_source
    ).load(destination_context(workspace_id=0), NOW)
    provider_result = ProviderCapabilityEvidenceLoader(database, source=provider_source).load(
        provider_context(component_types=()), NOW
    )

    assert destination_result.decision is PreparationEvidenceLoadDecision.INDETERMINATE
    assert provider_result.decision is PreparationEvidenceLoadDecision.INDETERMINATE
    assert destination_source.calls == []
    assert provider_source.calls == []


def test_naive_evaluated_at_fails_closed_without_source_access(database):
    source = StaticSource(destination_record())
    result = DestinationPolicyEvidenceLoader(database, source=source).load(
        destination_context(), NOW.replace(tzinfo=None)
    )

    assert result.decision is PreparationEvidenceLoadDecision.INDETERMINATE
    assert source.calls == []
