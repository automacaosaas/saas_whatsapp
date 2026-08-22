from dataclasses import FrozenInstanceError, replace
from datetime import timedelta
from uuid import uuid4

import pytest
from sqlalchemy import create_engine, select, update
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.database import Base
from app.models.outbound_dispatch_attempt import OutboundDispatchAttempt
from app.models.outbound_message import OutboundMessage
from app.services.provider_capability_guard import ProviderReadinessState
from app.services.send_time_guard_evidence_loader import (
    SendTimeComplianceState,
    SendTimeEvidenceLoadDecision,
)
from app.services.send_time_revalidation_integration import (
    SendTimeRevalidationIntegrationService,
)
from app.services.send_time_revalidation_service import (
    FencedSendTimeRevalidationService,
    SendTimeRevalidationDecision,
    SendTimeRevalidationDisposition,
)
from app.tests.test_send_time_guard_evidence_loader import (
    NOW,
    compliance_record,
    destination_record,
    dispatch,
    loaders,
    provider_record,
)
from app.tests.test_send_time_revalidation_service import (
    create_dispatch_graph,
    dispatch_context,
)


@pytest.fixture
def database():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
        future=True,
    )
    session_local = sessionmaker(
        bind=engine,
        autoflush=False,
        expire_on_commit=False,
        future=True,
    )
    Base.metadata.create_all(bind=engine)
    try:
        with session_local() as db:
            yield db
    finally:
        engine.dispose()


def evidence_records(
    context,
    evaluated_at=NOW,
    *,
    compliance=None,
    destination=None,
    provider=None,
):
    identity = dispatch(
        workspace_id=context.workspace_id,
        outbound_message_id=context.outbound_message_id,
        dispatch_attempt_id=context.dispatch_attempt_id,
        attempt_id=context.attempt_id,
        dispatch_token=context.dispatch_token,
    )
    shift = evaluated_at - NOW
    compliance_values = {
        "dispatch": identity,
        "job_id": context.job_id,
        "notification_recipient_id": context.notification_recipient_id,
        "contact_id": context.contact_id,
        "purpose": context.purpose,
        "recipient_role": context.recipient_role,
        "destination": context.destination,
    }
    compliance_values.update(compliance or {})
    compliance_evidence = compliance_record(**compliance_values)
    compliance_evidence = replace(
        compliance_evidence,
        evaluated_at=compliance_evidence.evaluated_at + shift,
        valid_until=compliance_evidence.valid_until + shift,
    )

    destination_values = {
        "dispatch": identity,
        "job_id": context.job_id,
        "notification_recipient_id": context.notification_recipient_id,
        "destination": context.destination,
        "normalization_version": context.destination_normalization_version,
    }
    destination_values.update(destination or {})
    destination_evidence = destination_record(**destination_values)
    destination_evidence = replace(
        destination_evidence,
        recipient_updated_at=destination_evidence.recipient_updated_at + shift,
        evaluated_at=destination_evidence.evaluated_at + shift,
        valid_until=destination_evidence.valid_until + shift,
    )

    provider_values = {
        "dispatch": identity,
        "job_id": context.job_id,
        "provider_account_reference": context.provider_account_reference,
        "provider_route_key": context.provider_route_key,
        "provider_template_id": context.provider_template_id,
        "provider_template_name": context.provider_template_name,
    }
    provider_values.update(provider or {})
    provider_evidence = provider_record(**provider_values)
    provider_evidence = replace(
        provider_evidence,
        capability_evaluated_at=provider_evidence.capability_evaluated_at + shift,
        capability_valid_until=provider_evidence.capability_valid_until + shift,
        kill_switch_evaluated_at=provider_evidence.kill_switch_evaluated_at + shift,
        kill_switch_valid_until=provider_evidence.kill_switch_valid_until + shift,
        feature_evaluated_at=provider_evidence.feature_evaluated_at + shift,
        feature_valid_until=provider_evidence.feature_valid_until + shift,
        rate_evaluated_at=provider_evidence.rate_evaluated_at + shift,
        rate_valid_until=provider_evidence.rate_valid_until + shift,
    )
    return compliance_evidence, destination_evidence, provider_evidence


def integration_service(
    db,
    context,
    *,
    evaluated_at=NOW,
    clock=None,
    compliance=None,
    destination=None,
    provider=None,
):
    records = evidence_records(
        context,
        evaluated_at,
        compliance=compliance,
        destination=destination,
        provider=provider,
    )
    return SendTimeRevalidationIntegrationService(
        evidence_loader=loaders(
            db,
            compliance=records[0],
            destination=records[1],
            provider=records[2],
        ),
        fenced_revalidation=FencedSendTimeRevalidationService(
            db,
            sqlite_clock=clock or (lambda: evaluated_at),
        ),
    )


def graph(db, suffix="1401", **kwargs):
    values = create_dispatch_graph(db, suffix, current_time=NOW, **kwargs)
    return values, dispatch_context(*values)


def test_real_components_record_passed_decision_and_validate_same_fence(database):
    values, context = graph(database)
    service = integration_service(database, context)

    result = service.evaluate_and_record(
        context=context,
        evaluated_at=NOW,
        dispatch_owner=values[-1].dispatch_owner,
    )
    continuation = service.validate_continuation(
        context=context,
        dispatch_owner=values[-1].dispatch_owner,
    )

    assert result.recorded
    assert result.evidence_decision is SendTimeEvidenceLoadDecision.PASSED
    assert result.fenced_result.decision.decision is SendTimeRevalidationDecision.PASSED
    assert continuation.eligible
    assert continuation.decision_valid_until == NOW + timedelta(seconds=4)


def test_blocked_precedes_indeterminate_across_real_components(database):
    values, context = graph(database, "1402")
    service = integration_service(
        database,
        context,
        compliance={"opt_out_state": SendTimeComplianceState.BLOCKED},
        provider={"route_state": ProviderReadinessState.UNKNOWN},
    )

    result = service.evaluate_and_record(
        context=context,
        evaluated_at=NOW,
        dispatch_owner=values[-1].dispatch_owner,
    )
    continuation = service.validate_continuation(
        context=context,
        dispatch_owner=values[-1].dispatch_owner,
    )

    assert result.evidence_decision is SendTimeEvidenceLoadDecision.BLOCKED
    assert result.fenced_result.decision.decision is SendTimeRevalidationDecision.BLOCKED
    assert continuation.disposition is SendTimeRevalidationDisposition.DECISION_NOT_PASSED


def test_stale_token_cannot_record_or_validate_a_decision(database):
    values, context = graph(database, "1403")
    stale_context = replace(context, dispatch_token=str(uuid4()))
    stale_service = integration_service(database, stale_context)

    stale_result = stale_service.evaluate_and_record(
        context=stale_context,
        evaluated_at=NOW,
        dispatch_owner=values[-1].dispatch_owner,
    )

    assert stale_result.fenced_result.disposition is SendTimeRevalidationDisposition.OWNERSHIP_LOST
    assert database.scalar(
        select(OutboundDispatchAttempt.revalidation_decision).where(
            OutboundDispatchAttempt.id == values[-1].id
        )
    ) is None

    current_service = integration_service(database, context)
    assert current_service.evaluate_and_record(
        context=context,
        evaluated_at=NOW,
        dispatch_owner=values[-1].dispatch_owner,
    ).recorded
    database.execute(
        update(OutboundDispatchAttempt)
        .where(OutboundDispatchAttempt.id == values[-1].id)
        .values(dispatch_token=str(uuid4()))
    )

    continuation = current_service.validate_continuation(
        context=context,
        dispatch_owner=values[-1].dispatch_owner,
    )
    assert continuation.disposition is SendTimeRevalidationDisposition.OWNERSHIP_LOST


def test_expired_lease_blocks_before_evidence_can_be_persisted(database):
    values, context = graph(database, "1404", lease_seconds=1)
    service = integration_service(database, context, clock=lambda: NOW + timedelta(seconds=2))

    result = service.evaluate_and_record(
        context=context,
        evaluated_at=NOW,
        dispatch_owner=values[-1].dispatch_owner,
    )

    assert result.fenced_result.disposition is SendTimeRevalidationDisposition.LEASE_EXPIRED
    assert database.get(OutboundDispatchAttempt, values[-1].id).revalidation_decision is None


def test_passed_decision_expiration_blocks_future_continuation(database):
    values, context = graph(database, "1405")
    clock = [NOW]
    service = integration_service(database, context, clock=lambda: clock[0])
    assert service.evaluate_and_record(
        context=context,
        evaluated_at=NOW,
        dispatch_owner=values[-1].dispatch_owner,
    ).recorded

    clock[0] = NOW + timedelta(seconds=5)
    continuation = service.validate_continuation(
        context=context,
        dispatch_owner=values[-1].dispatch_owner,
    )

    assert continuation.disposition is SendTimeRevalidationDisposition.DECISION_EXPIRED
    assert not continuation.eligible


@pytest.mark.parametrize(
    ("provider_outcome", "suffix"),
    [("in_flight", "1406"), ("unknown", "1407")],
)
def test_incompatible_provider_outcome_invalidates_continuation(
    database,
    provider_outcome,
    suffix,
):
    values, context = graph(database, suffix)
    service = integration_service(database, context)
    assert service.evaluate_and_record(
        context=context,
        evaluated_at=NOW,
        dispatch_owner=values[-1].dispatch_owner,
    ).recorded
    outcome_values = {
        "provider_outcome": provider_outcome,
        "provider_invoked_at": NOW + timedelta(seconds=1),
    }
    if provider_outcome == "unknown":
        outcome_values.update(
            provider_outcome_recorded_at=NOW + timedelta(seconds=1),
            provider_reason_code="provider_outcome_unknown",
        )
    database.execute(
        update(OutboundDispatchAttempt)
        .where(OutboundDispatchAttempt.id == values[-1].id)
        .values(**outcome_values)
    )

    continuation = service.validate_continuation(
        context=context,
        dispatch_owner=values[-1].dispatch_owner,
    )
    repeated = service.evaluate_and_record(
        context=context,
        evaluated_at=NOW,
        dispatch_owner=values[-1].dispatch_owner,
    )
    assert continuation.disposition is SendTimeRevalidationDisposition.PROVIDER_ALREADY_INVOKED
    assert (
        repeated.fenced_result.disposition
        is SendTimeRevalidationDisposition.PROVIDER_ALREADY_INVOKED
    )


def test_terminal_outbox_after_revalidation_fails_closed(database):
    values, context = graph(database, "1408")
    service = integration_service(database, context)
    assert service.evaluate_and_record(
        context=context,
        evaluated_at=NOW,
        dispatch_owner=values[-1].dispatch_owner,
    ).recorded
    database.execute(
        update(OutboundMessage)
        .where(OutboundMessage.id == values[0].id)
        .values(status="cancelled")
    )

    continuation = service.validate_continuation(
        context=context,
        dispatch_owner=values[-1].dispatch_owner,
    )
    assert continuation.disposition is SendTimeRevalidationDisposition.OUTBOX_NOT_DISPATCHABLE


def test_outbox_binding_mismatch_never_records(database):
    values, context = graph(database, "1409")
    mismatched_context = replace(context, destination="+5511999990000")
    service = integration_service(database, mismatched_context)

    result = service.evaluate_and_record(
        context=mismatched_context,
        evaluated_at=NOW,
        dispatch_owner=values[-1].dispatch_owner,
    )

    assert (
        result.fenced_result.disposition
        is SendTimeRevalidationDisposition.OUTBOX_BINDING_MISMATCH
    )
    assert database.get(OutboundDispatchAttempt, values[-1].id).revalidation_decision is None


def test_caller_rollback_removes_integrated_decision(database):
    values, context = graph(database, "1410")
    service = integration_service(database, context)
    assert service.evaluate_and_record(
        context=context,
        evaluated_at=NOW,
        dispatch_owner=values[-1].dispatch_owner,
    ).recorded

    database.rollback()

    continuation = service.validate_continuation(
        context=context,
        dispatch_owner=values[-1].dispatch_owner,
    )
    assert continuation.disposition is SendTimeRevalidationDisposition.DECISION_MISSING


def test_integration_results_are_frozen_and_hide_sensitive_values(database):
    values, context = graph(database, "1411")
    service = integration_service(database, context)
    result = service.evaluate_and_record(
        context=context,
        evaluated_at=NOW,
        dispatch_owner=values[-1].dispatch_owner,
    )
    continuation = service.validate_continuation(
        context=context,
        dispatch_owner=values[-1].dispatch_owner,
    )

    serialized = f"{result!r} {continuation!r}"
    assert context.destination not in serialized
    assert context.dispatch_token not in serialized
    assert context.provider_account_reference not in serialized
    assert context.provider_route_key not in serialized
    with pytest.raises(FrozenInstanceError):
        result.attempt_id = "changed"
    with pytest.raises(FrozenInstanceError):
        continuation.attempt_id = "changed"
