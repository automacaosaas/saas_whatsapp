from __future__ import annotations

from dataclasses import replace
from datetime import timedelta
from types import SimpleNamespace

import pytest
from sqlalchemy import func, select

from app.models.outbound_message import OutboundMessage
from app.services.delivery_preparation_service import (
    DeliveryPreparationDecision,
    DeliveryPreparationGuardEvidence,
    DeliveryPreparationReason,
    DeliveryPreparationRollbackRequired,
)
from app.services.destination_guard import (
    DestinationGuardDecision,
    DestinationGuardPhase,
)
from app.services.provider_capability_guard import (
    ProviderCapabilityGuardDecision,
    ProviderCapabilityGuardPhase,
)
from app.tests.test_delivery_preparation_service import (
    DESTINATION,
    EVALUATED_AT,
    StubDeliveryGuard,
    StubDestinationGuard,
    StubGuardEvidenceResolver,
    StubProviderCapabilityGuard,
    build_service,
    create_claimed_job,
    database,
    prepare,
)


def _destination_result(**overrides):
    result = StubDestinationGuard().evaluate(
        SimpleNamespace(
            workspace_id=1,
            job_id=1,
            notification_recipient_id=1,
            channel="whatsapp",
            environment="staging",
        ),
        EVALUATED_AT,
    )
    return replace(result, **overrides)


def _provider_result(**overrides):
    result = StubProviderCapabilityGuard().evaluate(
        SimpleNamespace(
            workspace_id=1,
            job_id=1,
            channel="whatsapp",
            environment="staging",
            provider="meta",
        ),
        EVALUATED_AT,
    )
    return replace(result, **overrides)


@pytest.mark.parametrize(
    ("guard_name", "decision", "reason"),
    [
        (
            "destination",
            DestinationGuardDecision.BLOCKED,
            DeliveryPreparationReason.DESTINATION_GUARD_BLOCKED,
        ),
        (
            "provider",
            ProviderCapabilityGuardDecision.BLOCKED,
            DeliveryPreparationReason.PROVIDER_CAPABILITY_GUARD_BLOCKED,
        ),
    ],
)
def test_blocked_guards_stop_before_rendering_snapshot_and_outbox(
    database,
    guard_name,
    decision,
    reason,
):
    db = database.db
    _, contact, job = create_claimed_job(db, suffix=f"blocked-{guard_name}")
    destination_guard = StubDestinationGuard(
        decision if guard_name == "destination" else DestinationGuardDecision.PASSED
    )
    provider_guard = StubProviderCapabilityGuard(
        decision if guard_name == "provider" else ProviderCapabilityGuardDecision.PASSED
    )
    service, *_ = build_service(
        db,
        contact.id,
        destination_guard=destination_guard,
        provider_guard=provider_guard,
    )

    result = prepare(service, job)

    assert result.disposition is DeliveryPreparationDecision.BLOCKED
    assert result.primary_reason is reason
    assert service._template_rendering_pipeline.calls == []
    assert service._snapshot_builder.contexts == []
    assert db.scalar(select(func.count()).select_from(OutboundMessage)) == 0
    assert db.commit_calls == db.rollback_calls == 0


@pytest.mark.parametrize(
    ("guard_name", "decision", "reason"),
    [
        (
            "destination",
            DestinationGuardDecision.INDETERMINATE,
            DeliveryPreparationReason.DESTINATION_GUARD_INDETERMINATE,
        ),
        (
            "provider",
            ProviderCapabilityGuardDecision.INDETERMINATE,
            DeliveryPreparationReason.PROVIDER_CAPABILITY_GUARD_INDETERMINATE,
        ),
    ],
)
def test_indeterminate_guards_require_full_retryable_rollback_without_pii(
    database,
    guard_name,
    decision,
    reason,
):
    db = database.db
    _, contact, job = create_claimed_job(db, suffix=f"indeterminate-{guard_name}")
    destination_guard = StubDestinationGuard(
        decision if guard_name == "destination" else DestinationGuardDecision.PASSED
    )
    provider_guard = StubProviderCapabilityGuard(
        decision if guard_name == "provider" else ProviderCapabilityGuardDecision.PASSED
    )
    service, *_ = build_service(
        db,
        contact.id,
        destination_guard=destination_guard,
        provider_guard=provider_guard,
    )

    with pytest.raises(DeliveryPreparationRollbackRequired) as error:
        prepare(service, job)

    assert error.value.result.disposition is DeliveryPreparationDecision.INDETERMINATE
    assert error.value.result.primary_reason is reason
    assert error.value.result.retryable is True
    assert DESTINATION not in repr(error.value)
    assert service._template_rendering_pipeline.calls == []
    assert service._snapshot_builder.contexts == []
    assert db.scalar(select(func.count()).select_from(OutboundMessage)) == 0
    assert db.commit_calls == db.rollback_calls == 0


@pytest.mark.parametrize("case", ["missing", "wrong_type", "naive_time", "different_time"])
def test_evidence_bundle_failures_are_retryable_and_stop_before_guards(database, case):
    db = database.db
    _, contact, job = create_claimed_job(db, suffix=f"evidence-{case}")
    evidence_resolver = StubGuardEvidenceResolver()
    if case == "missing":
        evidence_resolver.return_none = True
        expected_reason = DeliveryPreparationReason.GUARD_EVIDENCE_UNAVAILABLE
    elif case == "wrong_type":
        evidence_resolver.override_result = object()
        expected_reason = DeliveryPreparationReason.GUARD_EVIDENCE_INVALID
    else:
        timestamp = (
            EVALUATED_AT.replace(tzinfo=None)
            if case == "naive_time"
            else EVALUATED_AT + timedelta(seconds=1)
        )
        evidence_resolver.override_result = DeliveryPreparationGuardEvidence(
            evaluated_at=timestamp,
            destination_policy_evidence=object(),
            provider_capability_evidence=object(),
        )
        expected_reason = DeliveryPreparationReason.GUARD_EVIDENCE_INVALID
    destination_guard = StubDestinationGuard()
    provider_guard = StubProviderCapabilityGuard()
    service, *_ = build_service(
        db,
        contact.id,
        destination_guard=destination_guard,
        provider_guard=provider_guard,
        evidence_resolver=evidence_resolver,
    )

    with pytest.raises(DeliveryPreparationRollbackRequired) as error:
        prepare(service, job)

    assert error.value.result.disposition is DeliveryPreparationDecision.INDETERMINATE
    assert error.value.result.primary_reason is expected_reason
    assert error.value.result.retryable is True
    assert destination_guard.calls == provider_guard.calls == []
    assert service._template_rendering_pipeline.calls == []
    assert db.scalar(select(func.count()).select_from(OutboundMessage)) == 0


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("phase", DestinationGuardPhase.SEND),
        ("workspace_id", 999),
        ("job_id", 999),
        ("notification_recipient_id", 999),
        ("outbound_message_id", 999),
        ("channel", "sms"),
        ("environment", "development"),
        ("evaluated_at", EVALUATED_AT + timedelta(seconds=1)),
    ],
)
def test_destination_result_scope_mismatch_rolls_back(database, field, value):
    db = database.db
    _, contact, job = create_claimed_job(db, suffix=f"destination-result-{field}")
    guard = StubDestinationGuard()
    overrides = {
        "workspace_id": job.workspace_id,
        "job_id": job.id,
        "notification_recipient_id": job.notification_recipient_id,
    }
    overrides[field] = value
    guard.override_result = _destination_result(**overrides)
    service, *_ = build_service(db, contact.id, destination_guard=guard)

    with pytest.raises(DeliveryPreparationRollbackRequired) as error:
        prepare(service, job)

    assert error.value.result.disposition is DeliveryPreparationDecision.INVALID_STATE
    assert error.value.result.primary_reason is DeliveryPreparationReason.DEPENDENCY_RESULT_INVALID
    assert service._template_rendering_pipeline.calls == []
    assert db.scalar(select(func.count()).select_from(OutboundMessage)) == 0


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("phase", ProviderCapabilityGuardPhase.SEND),
        ("workspace_id", 999),
        ("job_id", 999),
        ("outbound_message_id", 999),
        ("channel", "sms"),
        ("environment", "development"),
        ("provider", "other"),
        ("evaluated_at", EVALUATED_AT + timedelta(seconds=1)),
    ],
)
def test_provider_result_scope_mismatch_rolls_back(database, field, value):
    db = database.db
    _, contact, job = create_claimed_job(db, suffix=f"provider-result-{field}")
    guard = StubProviderCapabilityGuard()
    overrides = {"workspace_id": job.workspace_id, "job_id": job.id}
    overrides[field] = value
    guard.override_result = _provider_result(**overrides)
    service, *_ = build_service(db, contact.id, provider_guard=guard)

    with pytest.raises(DeliveryPreparationRollbackRequired) as error:
        prepare(service, job)

    assert error.value.result.disposition is DeliveryPreparationDecision.INVALID_STATE
    assert error.value.result.primary_reason is DeliveryPreparationReason.DEPENDENCY_RESULT_INVALID
    assert service._template_rendering_pipeline.calls == []
    assert db.scalar(select(func.count()).select_from(OutboundMessage)) == 0


def test_guard_evidence_contract_is_frozen_and_masks_payloads():
    opaque_destination_evidence = {"destination": DESTINATION}
    opaque_provider_evidence = {"reference": "opaque-provider-reference"}
    evidence = DeliveryPreparationGuardEvidence(
        evaluated_at=EVALUATED_AT,
        destination_policy_evidence=opaque_destination_evidence,
        provider_capability_evidence=opaque_provider_evidence,
    )

    with pytest.raises(AttributeError):
        evidence.evaluated_at = EVALUATED_AT + timedelta(seconds=1)

    assert DESTINATION not in repr(evidence)
    assert "opaque-provider-reference" not in repr(evidence)


def test_delivery_guard_scope_mismatch_still_fails_closed_before_new_guards(database):
    db = database.db
    _, contact, job = create_claimed_job(db, suffix="delivery-guard-scope")
    guard = StubDeliveryGuard()
    valid_result = guard.evaluate(
        SimpleNamespace(
            workspace_id=job.workspace_id,
            reminder_job_id=job.id,
            channel=job.channel,
            environment=job.environment,
            evaluated_at=EVALUATED_AT,
        )
    )
    guard.override_result = replace(valid_result, workspace_id=999)
    destination_guard = StubDestinationGuard()
    service, *_ = build_service(
        db,
        contact.id,
        guard=guard,
        destination_guard=destination_guard,
    )

    with pytest.raises(DeliveryPreparationRollbackRequired) as error:
        prepare(service, job)

    assert error.value.result.primary_reason is DeliveryPreparationReason.DEPENDENCY_RESULT_INVALID
    assert destination_guard.calls == []
    assert service._template_rendering_pipeline.calls == []
    assert db.scalar(select(func.count()).select_from(OutboundMessage)) == 0


@pytest.mark.parametrize("dependency", ["evidence", "destination", "provider"])
def test_guard_dependency_exceptions_are_sanitized_and_fail_closed(database, dependency):
    db = database.db
    _, contact, job = create_claimed_job(db, suffix=f"exception-{dependency}")
    evidence_resolver = StubGuardEvidenceResolver()
    destination_guard = StubDestinationGuard()
    provider_guard = StubProviderCapabilityGuard()
    target = {
        "evidence": evidence_resolver,
        "destination": destination_guard,
        "provider": provider_guard,
    }[dependency]
    target.error = RuntimeError(
        f"destination={DESTINATION}; provider=opaque-provider-reference"
    )
    service, *_ = build_service(
        db,
        contact.id,
        destination_guard=destination_guard,
        provider_guard=provider_guard,
        evidence_resolver=evidence_resolver,
    )

    with pytest.raises(DeliveryPreparationRollbackRequired) as error:
        prepare(service, job)

    assert error.value.result.primary_reason in {
        DeliveryPreparationReason.GUARD_EVIDENCE_UNAVAILABLE,
        DeliveryPreparationReason.DEPENDENCY_RESULT_INVALID,
    }
    assert DESTINATION not in repr(error.value)
    assert "opaque-provider-reference" not in repr(error.value)
    assert error.value.__suppress_context__ is True
    assert service._template_rendering_pipeline.calls == []
    assert db.scalar(select(func.count()).select_from(OutboundMessage)) == 0
