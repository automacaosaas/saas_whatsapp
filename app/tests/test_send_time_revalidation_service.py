from dataclasses import FrozenInstanceError, replace
from datetime import timedelta
from uuid import uuid4

import pytest
from sqlalchemy import create_engine, event, select, update
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import app.models  # noqa: F401
from app.core.database import Base
from app.models.contact import Contact
from app.models.outbound_dispatch_attempt import OutboundDispatchAttempt
from app.models.outbound_message import OutboundMessage
from app.services.provider_capability_guard import ProviderKillSwitchState
from app.services.send_time_guard_evidence_loader import SendTimeComplianceState
from app.services.send_time_revalidation_service import (
    FencedSendTimeRevalidationService,
    SendTimeRevalidationDecision,
    SendTimeRevalidationDisposition,
    SendTimeRevalidationReason,
    SendTimeRevalidationService,
)
from app.tests.test_delivery_preparation_schema_foundation import (
    canonical_outbound_values,
    create_graph,
    create_job,
)
from app.tests.test_send_time_guard_evidence_loader import (
    NOW,
    compliance_record,
    destination_record,
    dispatch,
    evidence_context,
    loaders,
    provider_record,
)


@pytest.fixture
def database():
    engine = create_engine(
        "sqlite:///:memory:",
        future=True,
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    @event.listens_for(engine, "connect")
    def enable_foreign_keys(dbapi_connection, _connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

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


def evidence_result(db, *, context=None, compliance=None, destination=None, provider=None):
    context = context or evidence_context()
    return loaders(
        db,
        compliance=compliance,
        destination=destination,
        provider=provider,
    ).load(context, NOW)


def test_pure_service_passes_with_shortest_freshness(database):
    context = evidence_context()
    result = SendTimeRevalidationService().evaluate(
        context,
        evidence_result(database, context=context),
        NOW,
    )

    assert result.decision is SendTimeRevalidationDecision.PASSED
    assert result.primary_reason == SendTimeRevalidationReason.PASSED.value
    assert result.reason_codes == (SendTimeRevalidationReason.PASSED.value,)
    assert result.valid_until == NOW + timedelta(seconds=4)
    assert not result.retryable


@pytest.mark.parametrize(
    ("field", "reason"),
    (
        ("opt_out_state", SendTimeRevalidationReason.OPT_OUT_ACTIVE.value),
        ("consent_state", SendTimeRevalidationReason.CONSENT_REVOKED.value),
        ("channel_policy_state", SendTimeRevalidationReason.CHANNEL_POLICY_DENIED.value),
    ),
)
def test_compliance_blockers_are_terminal(database, field, reason):
    context = evidence_context()
    record = compliance_record(**{field: SendTimeComplianceState.BLOCKED})

    result = SendTimeRevalidationService().evaluate(
        context,
        evidence_result(database, context=context, compliance=record),
        NOW,
    )

    assert result.decision is SendTimeRevalidationDecision.BLOCKED
    assert reason in result.reason_codes
    assert not result.retryable


def test_blocked_precedes_indeterminate_and_reasons_are_ordered(database):
    context = evidence_context()
    bundle = evidence_result(
        database,
        context=context,
        compliance=compliance_record(consent_state=SendTimeComplianceState.UNKNOWN),
        provider=provider_record(kill_switch_state=ProviderKillSwitchState.ACTIVE),
    )

    result = SendTimeRevalidationService().evaluate(context, bundle, NOW)

    assert result.decision is SendTimeRevalidationDecision.BLOCKED
    assert result.primary_reason == "provider_kill_switch_active"
    assert "compliance_state_conflict" not in result.reason_codes
    assert result.reason_codes[0] == "provider_kill_switch_active"


def test_destination_and_provider_guard_fail_closed(database):
    context = evidence_context(destination="invalid-destination")
    destination_result = SendTimeRevalidationService().evaluate(
        context,
        evidence_result(database),
        NOW,
    )
    provider_result = SendTimeRevalidationService().evaluate(
        evidence_context(),
        evidence_result(
            database,
            provider=provider_record(kill_switch_state=ProviderKillSwitchState.ACTIVE),
        ),
        NOW,
    )

    assert destination_result.decision is SendTimeRevalidationDecision.BLOCKED
    assert "destination_format_invalid" in destination_result.reason_codes
    assert provider_result.decision is SendTimeRevalidationDecision.BLOCKED
    assert "provider_kill_switch_active" in provider_result.reason_codes


def test_evaluated_at_and_bundle_mismatch_is_indeterminate(database):
    context = evidence_context()
    bundle = evidence_result(database, context=context)

    result = SendTimeRevalidationService().evaluate(
        context,
        replace(bundle, evaluated_at=NOW + timedelta(seconds=1)),
        NOW,
    )

    assert result.decision is SendTimeRevalidationDecision.INDETERMINATE
    assert result.primary_reason == SendTimeRevalidationReason.EVIDENCE_CONFLICT.value
    assert not result.retryable


def test_result_dtos_are_frozen_and_pii_safe(database):
    context = evidence_context()
    result = SendTimeRevalidationService().evaluate(
        context,
        evidence_result(database, context=context),
        NOW,
    )
    serialized = repr(result)

    assert context.destination not in serialized
    assert context.dispatch_token not in serialized
    assert context.provider_account_reference not in serialized
    assert context.provider_route_key not in serialized
    with pytest.raises(FrozenInstanceError):
        result.retryable = True


def create_dispatch_graph(
    db,
    suffix="101",
    *,
    lease_seconds=30,
    current_time=NOW,
    **attempt_overrides,
):
    workspace, event_model, recipient, rule = create_graph(db, suffix)
    contact = Contact(
        workspace_id=workspace.id,
        name=f"Contact {suffix}",
        phone=f"+5511999{suffix}",
        kind="patient",
    )
    db.add(contact)
    db.flush()
    recipient.contact_id = contact.id
    recipient.destination = f"+55119990{suffix}"
    recipient.destination_normalization_version = "whatsapp-e164-v1"
    job = create_job(
        db,
        workspace,
        event_model,
        recipient,
        rule,
        status="sent_to_outbox",
        environment="staging",
        purpose="appointment_reminder",
        provider="meta",
        provider_account_reference="account-ref",
        provider_route_key="route-ref",
    )
    outbound = OutboundMessage(
        **canonical_outbound_values(
            job,
            f"revalidation:{suffix}",
            destination=recipient.destination,
            recipient_role=recipient.role,
            destination_normalization_version="whatsapp-e164-v1",
            provider_account_reference="account-ref",
            provider_route_key="route-ref",
            message_type="template",
            body=None,
            template_name="appointment_reminder",
            template_language="pt_BR",
            provider_template_id="template-id",
            rendering_version="restricted-components-v1",
            rendered_components_fingerprint="a" * 64,
            template_components=[{"type": "body", "parameters": []}],
            status="sending",
        )
    )
    db.add(outbound)
    db.flush()
    values = {
        "workspace_id": workspace.id,
        "outbound_message_id": outbound.id,
        "attempt_id": str(uuid4()),
        "provider_request_id": f"provider-request:{suffix}",
        "dispatch_owner": f"worker:{suffix}",
        "dispatch_token": str(uuid4()),
        "dispatch_locked_at": current_time - timedelta(seconds=10),
        "dispatch_lock_expires_at": current_time + timedelta(seconds=lease_seconds),
        "claim_status": "active",
        "provider_outcome": "not_started",
    }
    values.update(attempt_overrides)
    attempt = OutboundDispatchAttempt(**values)
    db.add(attempt)
    db.commit()
    return outbound, job, recipient, contact, attempt


def dispatch_context(outbound, job, recipient, contact, attempt):
    return evidence_context(
        workspace_id=outbound.workspace_id,
        job_id=job.id,
        outbound_message_id=outbound.id,
        dispatch_attempt_id=attempt.id,
        attempt_id=attempt.attempt_id,
        dispatch_token=attempt.dispatch_token,
        notification_recipient_id=recipient.id,
        contact_id=contact.id,
        purpose=outbound.purpose,
        recipient_role=outbound.recipient_role,
        destination=outbound.destination,
        destination_normalization_version=outbound.destination_normalization_version,
        provider_account_reference=outbound.provider_account_reference,
        provider_route_key=outbound.provider_route_key,
        provider_template_id=outbound.provider_template_id,
        provider_template_name=outbound.template_name,
        template_language=outbound.template_language,
        rendering_version=outbound.rendering_version,
        component_types=("body",),
    )


def dispatch_evidence(db, context, evaluated_at=NOW):
    identity = dispatch(
        workspace_id=context.workspace_id,
        outbound_message_id=context.outbound_message_id,
        dispatch_attempt_id=context.dispatch_attempt_id,
        attempt_id=context.attempt_id,
        dispatch_token=context.dispatch_token,
    )
    shift = evaluated_at - NOW
    compliance = compliance_record(
        dispatch=identity,
        job_id=context.job_id,
        notification_recipient_id=context.notification_recipient_id,
        contact_id=context.contact_id,
        purpose=context.purpose,
        recipient_role=context.recipient_role,
        destination=context.destination,
    )
    compliance = replace(
        compliance,
        evaluated_at=compliance.evaluated_at + shift,
        valid_until=compliance.valid_until + shift,
    )
    destination = destination_record(
        dispatch=identity,
        job_id=context.job_id,
        notification_recipient_id=context.notification_recipient_id,
        destination=context.destination,
        normalization_version=context.destination_normalization_version,
    )
    destination = replace(
        destination,
        recipient_updated_at=destination.recipient_updated_at + shift,
        evaluated_at=destination.evaluated_at + shift,
        valid_until=destination.valid_until + shift,
    )
    provider = provider_record(
        dispatch=identity,
        job_id=context.job_id,
        provider_account_reference=context.provider_account_reference,
        provider_route_key=context.provider_route_key,
        provider_template_id=context.provider_template_id,
        provider_template_name=context.provider_template_name,
    )
    provider = replace(
        provider,
        capability_evaluated_at=provider.capability_evaluated_at + shift,
        capability_valid_until=provider.capability_valid_until + shift,
        kill_switch_evaluated_at=provider.kill_switch_evaluated_at + shift,
        kill_switch_valid_until=provider.kill_switch_valid_until + shift,
        feature_evaluated_at=provider.feature_evaluated_at + shift,
        feature_valid_until=provider.feature_valid_until + shift,
        rate_evaluated_at=provider.rate_evaluated_at + shift,
        rate_valid_until=provider.rate_valid_until + shift,
    )
    return loaders(
        db,
        compliance=compliance,
        destination=destination,
        provider=provider,
    ).load(context, evaluated_at)


def test_fenced_service_records_once_and_caller_controls_rollback(database):
    outbound, job, recipient, contact, attempt = create_dispatch_graph(database)
    context = dispatch_context(outbound, job, recipient, contact, attempt)
    result = FencedSendTimeRevalidationService(
        database,
        sqlite_clock=lambda: NOW,
    ).evaluate_and_record(
        context=context,
        evidence_result=dispatch_evidence(database, context),
        evaluated_at=NOW,
        dispatch_owner=attempt.dispatch_owner,
    )

    assert result.recorded
    assert result.decision.decision is SendTimeRevalidationDecision.PASSED
    assert database.scalar(
        select(OutboundDispatchAttempt.revalidation_decision).where(
            OutboundDispatchAttempt.id == attempt.id
        )
    ) == "passed"
    database.rollback()
    assert database.scalar(
        select(OutboundDispatchAttempt.revalidation_decision).where(
            OutboundDispatchAttempt.id == attempt.id
        )
    ) is None


def test_fenced_service_caps_decision_by_attempt_lease(database):
    outbound, job, recipient, contact, attempt = create_dispatch_graph(
        database,
        "102",
        lease_seconds=3,
    )
    context = dispatch_context(outbound, job, recipient, contact, attempt)

    result = FencedSendTimeRevalidationService(
        database,
        sqlite_clock=lambda: NOW,
    ).evaluate_and_record(
        context=context,
        evidence_result=dispatch_evidence(database, context),
        evaluated_at=NOW,
        dispatch_owner=attempt.dispatch_owner,
    )

    assert result.recorded
    assert result.decision.valid_until == attempt.dispatch_lock_expires_at


@pytest.mark.parametrize(
    ("mutation", "disposition"),
    (
        (lambda context, attempt: replace(context, dispatch_token=str(uuid4())), SendTimeRevalidationDisposition.OWNERSHIP_LOST),
        (lambda context, attempt: replace(context, attempt_id=str(uuid4())), SendTimeRevalidationDisposition.OWNERSHIP_LOST),
        (lambda context, attempt: replace(context, workspace_id=context.workspace_id + 1), SendTimeRevalidationDisposition.ATTEMPT_NOT_FOUND),
        (lambda context, attempt: replace(context, outbound_message_id=context.outbound_message_id + 1), SendTimeRevalidationDisposition.ATTEMPT_NOT_FOUND),
    ),
)
def test_fenced_service_rejects_identity_mismatch(database, mutation, disposition):
    outbound, job, recipient, contact, attempt = create_dispatch_graph(
        database,
        str(110 + len(database.identity_map)),
    )
    context = mutation(dispatch_context(outbound, job, recipient, contact, attempt), attempt)

    result = FencedSendTimeRevalidationService(
        database,
        sqlite_clock=lambda: NOW,
    ).evaluate_and_record(
        context=context,
        evidence_result=dispatch_evidence(database, dispatch_context(outbound, job, recipient, contact, attempt)),
        evaluated_at=NOW,
        dispatch_owner=attempt.dispatch_owner,
    )

    assert result.disposition is disposition
    assert attempt.revalidation_decision is None


def test_fenced_service_rejects_expired_inactive_terminal_and_bound_mismatch(database):
    expired = create_dispatch_graph(database, "121", lease_seconds=-1)
    expired_context = dispatch_context(*expired)
    expired_result = FencedSendTimeRevalidationService(
        database,
        sqlite_clock=lambda: NOW,
    ).evaluate_and_record(
        context=expired_context,
        evidence_result=dispatch_evidence(database, expired_context),
        evaluated_at=NOW,
        dispatch_owner=expired[-1].dispatch_owner,
    )

    terminal = create_dispatch_graph(database, "122")
    terminal[0].status = "sent"
    database.commit()
    terminal_context = dispatch_context(*terminal)
    terminal_result = FencedSendTimeRevalidationService(
        database,
        sqlite_clock=lambda: NOW,
    ).evaluate_and_record(
        context=terminal_context,
        evidence_result=dispatch_evidence(database, terminal_context),
        evaluated_at=NOW,
        dispatch_owner=terminal[-1].dispatch_owner,
    )

    mismatch = create_dispatch_graph(database, "123")
    mismatch_context = replace(dispatch_context(*mismatch), purpose="follow_up")
    mismatch_result = FencedSendTimeRevalidationService(
        database,
        sqlite_clock=lambda: NOW,
    ).evaluate_and_record(
        context=mismatch_context,
        evidence_result=dispatch_evidence(database, dispatch_context(*mismatch)),
        evaluated_at=NOW,
        dispatch_owner=mismatch[-1].dispatch_owner,
    )

    assert expired_result.disposition is SendTimeRevalidationDisposition.LEASE_EXPIRED
    assert terminal_result.disposition is SendTimeRevalidationDisposition.OUTBOX_NOT_DISPATCHABLE
    assert mismatch_result.disposition is SendTimeRevalidationDisposition.OUTBOX_BINDING_MISMATCH


def test_existing_decision_is_never_overwritten(database):
    outbound, job, recipient, contact, attempt = create_dispatch_graph(database, "124")
    attempt.revalidation_decision = "blocked"
    attempt.revalidation_primary_reason = "opt_out_active"
    attempt.revalidation_reason_codes = ["opt_out_active"]
    attempt.revalidation_evaluated_at = NOW - timedelta(seconds=1)
    attempt.revalidation_valid_until = NOW + timedelta(seconds=2)
    attempt.revalidation_retryable = False
    database.commit()
    context = dispatch_context(outbound, job, recipient, contact, attempt)

    result = FencedSendTimeRevalidationService(
        database,
        sqlite_clock=lambda: NOW,
    ).evaluate_and_record(
        context=context,
        evidence_result=dispatch_evidence(database, context),
        evaluated_at=NOW,
        dispatch_owner=attempt.dispatch_owner,
    )

    assert result.disposition is SendTimeRevalidationDisposition.DECISION_ALREADY_RECORDED
    assert attempt.revalidation_decision == "blocked"
    assert attempt.revalidation_primary_reason == "opt_out_active"


def test_inactive_claim_and_started_provider_are_rejected(database):
    inactive = create_dispatch_graph(database, "127")
    inactive_attempt = inactive[-1]
    inactive_attempt.claim_status = "released"
    inactive_attempt.claim_ended_at = NOW
    inactive_attempt.claim_end_reason = "released_by_owner"
    database.commit()
    inactive_context = dispatch_context(*inactive)
    inactive_result = FencedSendTimeRevalidationService(
        database,
        sqlite_clock=lambda: NOW,
    ).evaluate_and_record(
        context=inactive_context,
        evidence_result=dispatch_evidence(database, inactive_context),
        evaluated_at=NOW,
        dispatch_owner=inactive_attempt.dispatch_owner,
    )

    invoked = create_dispatch_graph(database, "128")
    invoked_attempt = invoked[-1]
    invoked_attempt.revalidation_decision = "passed"
    invoked_attempt.revalidation_primary_reason = "send_time_revalidation_passed"
    invoked_attempt.revalidation_reason_codes = ["send_time_revalidation_passed"]
    invoked_attempt.revalidation_evaluated_at = NOW - timedelta(seconds=1)
    invoked_attempt.revalidation_valid_until = NOW + timedelta(seconds=2)
    invoked_attempt.revalidation_retryable = False
    invoked_attempt.provider_outcome = "in_flight"
    invoked_attempt.provider_invoked_at = NOW
    database.commit()
    invoked_context = dispatch_context(*invoked)
    invoked_result = FencedSendTimeRevalidationService(
        database,
        sqlite_clock=lambda: NOW,
    ).evaluate_and_record(
        context=invoked_context,
        evidence_result=dispatch_evidence(database, invoked_context),
        evaluated_at=NOW,
        dispatch_owner=invoked_attempt.dispatch_owner,
    )

    assert inactive_result.disposition is SendTimeRevalidationDisposition.CLAIM_INACTIVE
    assert invoked_result.disposition is SendTimeRevalidationDisposition.PROVIDER_ALREADY_INVOKED


def test_final_conditional_write_detects_stale_worker(database):
    outbound, job, recipient, contact, attempt = create_dispatch_graph(database, "125")
    context = dispatch_context(outbound, job, recipient, contact, attempt)
    replacement_token = str(uuid4())

    class StealingEvaluator:
        def evaluate(self, inner_context, evidence, evaluated_at):
            database.execute(
                update(OutboundDispatchAttempt)
                .where(OutboundDispatchAttempt.id == attempt.id)
                .values(dispatch_token=replacement_token)
            )
            return SendTimeRevalidationService().evaluate(
                inner_context,
                evidence,
                evaluated_at,
            )

    result = FencedSendTimeRevalidationService(
        database,
        evaluator=StealingEvaluator(),
        sqlite_clock=lambda: NOW,
    ).evaluate_and_record(
        context=context,
        evidence_result=dispatch_evidence(database, context),
        evaluated_at=NOW,
        dispatch_owner=attempt.dispatch_owner,
    )

    assert result.disposition is SendTimeRevalidationDisposition.FENCE_LOST
    assert database.scalar(
        select(OutboundDispatchAttempt.revalidation_decision).where(
            OutboundDispatchAttempt.id == attempt.id
        )
    ) is None


def test_persisted_audit_contains_only_sanitized_decision_metadata(database):
    outbound, job, recipient, contact, attempt = create_dispatch_graph(database, "126")
    context = dispatch_context(outbound, job, recipient, contact, attempt)
    FencedSendTimeRevalidationService(
        database,
        sqlite_clock=lambda: NOW,
    ).evaluate_and_record(
        context=context,
        evidence_result=dispatch_evidence(database, context),
        evaluated_at=NOW,
        dispatch_owner=attempt.dispatch_owner,
    )
    persisted = database.execute(
        select(
            OutboundDispatchAttempt.revalidation_primary_reason,
            OutboundDispatchAttempt.revalidation_reason_codes,
        ).where(OutboundDispatchAttempt.id == attempt.id)
    ).one()
    serialized = repr(persisted)

    assert context.destination not in serialized
    assert context.dispatch_token not in serialized
    assert context.provider_account_reference not in serialized
    assert context.provider_route_key not in serialized
