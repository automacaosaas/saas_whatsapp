from dataclasses import FrozenInstanceError, replace
from datetime import datetime, timedelta, timezone
import inspect

import pytest
from sqlalchemy import create_engine, event, select
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

import app.models  # noqa: F401
from app.core.database import Base
from app.models.contact import Contact
from app.models.event import Event
from app.models.notification_recipient import NotificationRecipient
from app.models.outbound_message import OutboundMessage
from app.models.reminder_job import ReminderJob
from app.models.reminder_rule import ReminderRule
from app.models.workspace import Workspace
from app.services.delivery_eligibility_service import (
    DeliveryEligibilityDecision,
    DeliveryEligibilityReason,
    DeliveryEligibilityResult,
    GuardDecisionSummary,
)
from app.services.delivery_guard import (
    DeliveryEligibilityEvidence,
    DeliveryGuard,
    DeliveryGuardCheck,
    DeliveryGuardCheckDecision,
    DeliveryGuardContext,
    DeliveryGuardDecision,
    DeliveryGuardReason,
)


EVALUATED_AT = datetime(2099, 1, 1, 12, 0, tzinfo=timezone.utc)
DESTINATION = "+15550130001"


@pytest.fixture()
def db():
    engine = create_engine(
        "sqlite:///:memory:",
        future=True,
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    session = sessionmaker(bind=engine, future=True)()
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(engine)
        engine.dispose()


def eligibility_result(**overrides) -> DeliveryEligibilityResult:
    positive = GuardDecisionSummary("positive", "positive")
    payload = {
        "decision": DeliveryEligibilityDecision.ELIGIBLE,
        "primary_reason": DeliveryEligibilityReason.ALL_REQUIRED_GUARDRAILS_SATISFIED,
        "reason_codes": (DeliveryEligibilityReason.ALL_REQUIRED_GUARDRAILS_SATISFIED,),
        "evaluated_at": EVALUATED_AT,
        "workspace_id": 1,
        "channel": "whatsapp",
        "purpose": "appointment_reminder",
        "recipient_role": "patient",
        "environment": "staging",
        "opt_out_summary": positive,
        "consent_summary": positive,
        "channel_policy_summary": positive,
        "template_summary": positive,
    }
    payload.update(overrides)
    return DeliveryEligibilityResult(**payload)


def evidence_for(workspace_id: int, **overrides) -> DeliveryEligibilityEvidence:
    payload = {
        "result": eligibility_result(workspace_id=workspace_id),
        "destination": DESTINATION,
        "produced_at": EVALUATED_AT,
    }
    payload.update(overrides)
    return DeliveryEligibilityEvidence(**payload)


def context_for(workspace_id: int, job_id: int, **overrides) -> DeliveryGuardContext:
    payload = {
        "workspace_id": workspace_id,
        "reminder_job_id": job_id,
        "evaluated_at": EVALUATED_AT,
        "environment": "staging",
        "channel": "whatsapp",
        "destination": DESTINATION,
        "purpose": "appointment_reminder",
        "recipient_role": "patient",
        "provider_route": "meta-staging-primary",
        "eligibility_evidence": evidence_for(workspace_id),
    }
    payload.update(overrides)
    return DeliveryGuardContext(**payload)


def create_claimed_job(
    db: Session,
    *,
    workspace_name: str = "Delivery guard workspace",
    destination: str = DESTINATION,
    environment: str = "staging",
    channel: str = "whatsapp",
    status: str = "locked",
) -> tuple[Workspace, ReminderJob]:
    workspace = Workspace(name=workspace_name, type="personal")
    db.add(workspace)
    db.flush()
    contact = Contact(
        workspace_id=workspace.id,
        name="Delivery guard contact",
        phone=destination,
        email="delivery-guard@example.invalid",
        kind="client",
    )
    db.add(contact)
    db.flush()
    event_record = Event(
        workspace_id=workspace.id,
        primary_contact_id=contact.id,
        type="appointment",
        status="scheduled",
        title="Delivery guard event",
        starts_at=EVALUATED_AT + timedelta(days=1),
    )
    db.add(event_record)
    db.flush()
    recipient = NotificationRecipient(
        workspace_id=workspace.id,
        event_id=event_record.id,
        contact_id=contact.id,
        role="patient",
        channel=channel,
        destination=destination,
        status="active",
        requires_response=False,
        response_status="not_required",
    )
    db.add(recipient)
    db.flush()
    rule = ReminderRule(
        workspace_id=workspace.id,
        event_id=event_record.id,
        notification_recipient_id=recipient.id,
        type="before_event",
        status="active",
        channel=channel,
        template_key="appointment_reminder",
    )
    db.add(rule)
    db.flush()
    job = ReminderJob(
        workspace_id=workspace.id,
        event_id=event_record.id,
        notification_recipient_id=recipient.id,
        reminder_rule_id=rule.id,
        status=status,
        channel=channel,
        scheduled_for=EVALUATED_AT - timedelta(minutes=1),
        environment=environment,
        locked_at=EVALUATED_AT - timedelta(minutes=2) if status == "locked" else None,
        locked_by="worker-delivery-guard" if status == "locked" else None,
        lock_token="11111111-1111-4111-8111-111111111111" if status == "locked" else None,
        lock_expires_at=EVALUATED_AT + timedelta(minutes=2) if status == "locked" else None,
        attempt_count=1,
        max_attempts=3,
        last_attempt_at=EVALUATED_AT - timedelta(minutes=2),
        next_attempt_at=EVALUATED_AT,
        idempotency_key=f"delivery-guard-{workspace.id}",
        template_key="appointment_reminder",
    )
    db.add(job)
    db.commit()
    db.refresh(job)
    return workspace, job


def guard(db: Session) -> DeliveryGuard:
    return DeliveryGuard(db, eligibility_max_age=timedelta(minutes=5))


def check_map(result) -> dict[DeliveryGuardCheck, DeliveryGuardCheckDecision]:
    return {summary.check: summary.decision for summary in result.checks}


def test_public_contract_is_closed_stable_and_minimized():
    assert [decision.value for decision in DeliveryGuardDecision] == [
        "passed",
        "blocked",
        "indeterminate",
    ]
    assert DeliveryGuardReason.ALL_OPERATIONAL_CHECKS_PASSED.value == "all_operational_checks_passed"
    assert DeliveryGuardReason.PRODUCTION_NOT_AUTHORIZED.value == "production_not_authorized"
    assert DeliveryGuardReason.ELIGIBILITY_RESULT_INVALID.value == "eligibility_result_invalid"
    assert {
        "destination",
        "provider_route",
        "eligibility_evidence",
        "lock_token",
    }.isdisjoint(DeliveryGuardResultFields())


def DeliveryGuardResultFields() -> set[str]:
    from app.services.delivery_guard import DeliveryGuardResult

    return set(DeliveryGuardResult.__dataclass_fields__)


def test_guard_has_only_evaluate_public_api_and_no_operational_dependencies():
    public_methods = {
        name for name, member in inspect.getmembers(DeliveryGuard, inspect.isfunction) if not name.startswith("_")
    }
    source = inspect.getsource(DeliveryGuard)

    assert public_methods == {"evaluate"}
    assert not any(
        forbidden in source
        for forbidden in (
            "session.add",
            "session.delete",
            ".flush(",
            ".commit(",
            ".rollback(",
            "WhatsAppService",
            "requests",
            "httpx",
            "DeliveryPreparationService",
        )
    )


@pytest.mark.parametrize("environment", ["development", "staging"])
def test_complete_claimed_context_passes_without_authorizing_send(db: Session, environment: str):
    workspace, job = create_claimed_job(db, environment=environment)

    result = guard(db).evaluate(
        context_for(
            workspace.id,
            job.id,
            environment=environment,
            eligibility_evidence=evidence_for(
                workspace.id,
                result=eligibility_result(workspace_id=workspace.id, environment=environment),
            ),
        )
    )

    assert result.decision is DeliveryGuardDecision.PASSED
    assert result.reason_codes == (DeliveryGuardReason.ALL_OPERATIONAL_CHECKS_PASSED,)
    assert all(summary.decision is DeliveryGuardCheckDecision.PASSED for summary in result.checks)


def test_negative_eligibility_blocks_and_preserves_other_check_results(db: Session):
    workspace, job = create_claimed_job(db)
    negative = eligibility_result(
        workspace_id=workspace.id,
        decision=DeliveryEligibilityDecision.NOT_ELIGIBLE,
        primary_reason=DeliveryEligibilityReason.OPT_OUT_BLOCKED,
        reason_codes=(DeliveryEligibilityReason.OPT_OUT_BLOCKED,),
    )

    result = guard(db).evaluate(
        context_for(
            workspace.id,
            job.id,
            eligibility_evidence=evidence_for(workspace.id, result=negative),
        )
    )

    assert result.decision is DeliveryGuardDecision.BLOCKED
    assert result.primary_reason is DeliveryGuardReason.ELIGIBILITY_NOT_ELIGIBLE
    assert check_map(result)[DeliveryGuardCheck.JOB_STATE] is DeliveryGuardCheckDecision.PASSED


def test_indeterminate_eligibility_remains_indeterminate(db: Session):
    workspace, job = create_claimed_job(db)
    uncertain = eligibility_result(
        workspace_id=workspace.id,
        decision=DeliveryEligibilityDecision.INDETERMINATE,
        primary_reason=DeliveryEligibilityReason.TEMPLATE_INDETERMINATE,
        reason_codes=(DeliveryEligibilityReason.TEMPLATE_INDETERMINATE,),
    )

    result = guard(db).evaluate(
        context_for(
            workspace.id,
            job.id,
            eligibility_evidence=evidence_for(workspace.id, result=uncertain),
        )
    )

    assert result.decision is DeliveryGuardDecision.INDETERMINATE
    assert result.reason_codes == (DeliveryGuardReason.ELIGIBILITY_INDETERMINATE,)


@pytest.mark.parametrize("invalid_evidence", [None, True, {}, object()])
def test_missing_or_malformed_eligibility_is_indeterminate(db: Session, invalid_evidence):
    workspace, job = create_claimed_job(db)

    result = guard(db).evaluate(
        context_for(workspace.id, job.id, eligibility_evidence=invalid_evidence)
    )

    assert result.decision is DeliveryGuardDecision.INDETERMINATE
    assert result.primary_reason is DeliveryGuardReason.ELIGIBILITY_RESULT_INVALID


def test_malformed_structured_eligibility_is_indeterminate(db: Session):
    workspace, job = create_claimed_job(db)
    malformed = eligibility_result(
        workspace_id=workspace.id,
        decision=DeliveryEligibilityDecision.ELIGIBLE,
        primary_reason=DeliveryEligibilityReason.OPT_OUT_BLOCKED,
        reason_codes=(DeliveryEligibilityReason.OPT_OUT_BLOCKED,),
    )

    result = guard(db).evaluate(
        context_for(
            workspace.id,
            job.id,
            eligibility_evidence=evidence_for(workspace.id, result=malformed),
        )
    )

    assert result.primary_reason is DeliveryGuardReason.ELIGIBILITY_RESULT_INVALID


def test_stale_eligibility_is_indeterminate(db: Session):
    workspace, job = create_claimed_job(db)
    old_time = EVALUATED_AT - timedelta(minutes=6)
    stale = eligibility_result(workspace_id=workspace.id, evaluated_at=old_time)

    result = guard(db).evaluate(
        context_for(
            workspace.id,
            job.id,
            eligibility_evidence=evidence_for(
                workspace.id,
                result=stale,
                produced_at=old_time,
            ),
        )
    )

    assert result.primary_reason is DeliveryGuardReason.ELIGIBILITY_STALE


def test_evaluated_at_divergence_is_indeterminate(db: Session):
    workspace, job = create_claimed_job(db)
    different = EVALUATED_AT - timedelta(seconds=1)
    result_at_different_time = eligibility_result(
        workspace_id=workspace.id,
        evaluated_at=different,
    )

    result = guard(db).evaluate(
        context_for(
            workspace.id,
            job.id,
            eligibility_evidence=evidence_for(
                workspace.id,
                result=result_at_different_time,
                produced_at=different,
            ),
        )
    )

    assert result.primary_reason is DeliveryGuardReason.EVALUATED_AT_MISMATCH


@pytest.mark.parametrize(
    "result_override",
    [
        {"workspace_id": 999},
        {"channel": "sms"},
        {"purpose": "follow_up"},
        {"recipient_role": "caregiver"},
        {"environment": "development"},
    ],
)
def test_eligibility_dimension_mismatch_is_indeterminate(db: Session, result_override):
    workspace, job = create_claimed_job(db)
    payload = {"workspace_id": workspace.id}
    payload.update(result_override)
    mismatched = eligibility_result(**payload)

    result = guard(db).evaluate(
        context_for(
            workspace.id,
            job.id,
            eligibility_evidence=evidence_for(workspace.id, result=mismatched),
        )
    )

    assert result.primary_reason is DeliveryGuardReason.ELIGIBILITY_CONTEXT_MISMATCH


def test_eligibility_destination_mismatch_is_indeterminate(db: Session):
    workspace, job = create_claimed_job(db)

    result = guard(db).evaluate(
        context_for(
            workspace.id,
            job.id,
            eligibility_evidence=evidence_for(workspace.id, destination="+15550139999"),
        )
    )

    assert result.primary_reason is DeliveryGuardReason.ELIGIBILITY_CONTEXT_MISMATCH


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("workspace_id", 0),
        ("workspace_id", True),
        ("reminder_job_id", 0),
        ("environment", "unknown"),
        ("environment", ""),
        ("channel", "all"),
        ("channel", "push"),
        ("destination", ""),
        ("destination", " destination "),
        ("purpose", "authentication"),
        ("purpose", "unknown"),
        ("recipient_role", "all"),
        ("recipient_role", "unknown"),
        ("provider_route", ""),
        ("provider_route", " route "),
        ("evaluated_at", datetime(2099, 1, 1, 12, 0)),
        ("evaluated_at", datetime(2099, 1, 1, 9, 0, tzinfo=timezone(timedelta(hours=-3)))),
    ],
)
def test_invalid_context_is_rejected_before_queries(db: Session, field: str, value, monkeypatch):
    workspace, job = create_claimed_job(db)
    context = context_for(workspace.id, job.id)
    calls = []
    original_execute = db.execute

    def recording_execute(*args, **kwargs):
        calls.append(True)
        return original_execute(*args, **kwargs)

    monkeypatch.setattr(db, "execute", recording_execute)
    with pytest.raises(ValueError):
        guard(db).evaluate(replace(context, **{field: value}))

    assert calls == []


@pytest.mark.parametrize(
    ("status", "reason"),
    [
        ("pending", DeliveryGuardReason.JOB_STATUS_NOT_PROCESSABLE),
        ("sent_to_outbox", DeliveryGuardReason.JOB_TERMINAL),
        ("sent", DeliveryGuardReason.JOB_TERMINAL),
        ("skipped", DeliveryGuardReason.JOB_TERMINAL),
        ("cancelled", DeliveryGuardReason.JOB_CANCELLED),
        ("expired", DeliveryGuardReason.JOB_TERMINAL),
        ("ready", DeliveryGuardReason.JOB_STATE_INDETERMINATE),
        ("failed", DeliveryGuardReason.JOB_STATE_INDETERMINATE),
    ],
)
def test_job_status_matrix_is_fail_closed(db: Session, status: str, reason: DeliveryGuardReason):
    workspace, job = create_claimed_job(db, status=status)

    result = guard(db).evaluate(context_for(workspace.id, job.id))

    assert reason in result.reason_codes
    if reason is DeliveryGuardReason.JOB_STATE_INDETERMINATE:
        assert result.decision is DeliveryGuardDecision.INDETERMINATE
    else:
        assert result.decision is DeliveryGuardDecision.BLOCKED


def test_job_not_due_and_retry_not_due_are_both_reported_in_order(db: Session):
    workspace, job = create_claimed_job(db)
    job.scheduled_for = EVALUATED_AT + timedelta(minutes=5)
    job.next_attempt_at = EVALUATED_AT + timedelta(minutes=10)
    db.commit()

    result = guard(db).evaluate(context_for(workspace.id, job.id))

    assert result.decision is DeliveryGuardDecision.BLOCKED
    assert result.reason_codes[:2] == (
        DeliveryGuardReason.JOB_NOT_DUE,
        DeliveryGuardReason.RETRY_NOT_DUE,
    )


@pytest.mark.parametrize(
    ("attempt_count", "max_attempts", "reason", "decision"),
    [
        (3, 3, DeliveryGuardReason.ATTEMPT_LIMIT_REACHED, DeliveryGuardDecision.BLOCKED),
        (4, 3, DeliveryGuardReason.ATTEMPT_STATE_INDETERMINATE, DeliveryGuardDecision.INDETERMINATE),
        (None, 3, DeliveryGuardReason.ATTEMPT_STATE_INDETERMINATE, DeliveryGuardDecision.INDETERMINATE),
        (1, None, DeliveryGuardReason.ATTEMPT_STATE_INDETERMINATE, DeliveryGuardDecision.INDETERMINATE),
    ],
)
def test_attempt_invariants_are_fail_closed(
    db: Session,
    attempt_count,
    max_attempts,
    reason: DeliveryGuardReason,
    decision: DeliveryGuardDecision,
):
    workspace, job = create_claimed_job(db)
    job.attempt_count = attempt_count
    job.max_attempts = max_attempts
    db.commit()

    result = guard(db).evaluate(context_for(workspace.id, job.id))

    assert result.decision is decision
    assert reason in result.reason_codes


def test_expired_or_partial_lease_is_indeterminate(db: Session):
    workspace, job = create_claimed_job(db)
    job.lock_expires_at = EVALUATED_AT
    db.commit()

    expired = guard(db).evaluate(context_for(workspace.id, job.id))
    job.lock_token = None
    job.lock_expires_at = None
    db.commit()
    partial = guard(db).evaluate(context_for(workspace.id, job.id))

    assert DeliveryGuardReason.LOCK_STATE_INDETERMINATE in expired.reason_codes
    assert DeliveryGuardReason.LOCK_STATE_INDETERMINATE in partial.reason_codes


def test_existing_canonical_outbox_blocks(db: Session):
    workspace, job = create_claimed_job(db)
    outbox = OutboundMessage(
        workspace_id=workspace.id,
        reminder_job_id=job.id,
        destination=DESTINATION,
        channel="whatsapp",
        environment="staging",
        purpose="appointment_reminder",
        provider="meta",
        provider_account_reference="meta-test",
        provider_route_key="meta-staging-primary",
        eligibility_evaluated_at=EVALUATED_AT,
        message_type="text",
        body="test",
        status="pending",
        attempt_count=0,
        max_attempts=3,
        next_attempt_at=EVALUATED_AT,
        idempotency_key="delivery-guard-existing-outbox",
    )
    db.add(outbox)
    db.commit()

    result = guard(db).evaluate(context_for(workspace.id, job.id))

    assert result.decision is DeliveryGuardDecision.BLOCKED
    assert DeliveryGuardReason.OUTBOX_ALREADY_LINKED in result.reason_codes


def test_dual_link_divergence_blocks_as_conflict(db: Session):
    workspace, job = create_claimed_job(db)
    canonical = OutboundMessage(
        workspace_id=workspace.id,
        reminder_job_id=job.id,
        destination=DESTINATION,
        channel="whatsapp",
        message_type="text",
        body="canonical",
        status="pending",
        idempotency_key="delivery-guard-canonical",
    )
    legacy = OutboundMessage(
        destination=DESTINATION,
        channel="whatsapp",
        message_type="text",
        body="legacy",
        status="pending",
        idempotency_key="delivery-guard-legacy",
    )
    db.add_all((canonical, legacy))
    db.flush()
    job.outbound_message_id = legacy.id
    db.commit()

    result = guard(db).evaluate(context_for(workspace.id, job.id))

    assert result.decision is DeliveryGuardDecision.BLOCKED
    assert DeliveryGuardReason.OUTBOX_CONFLICT in result.reason_codes


def test_environment_channel_and_destination_mismatches_block(db: Session):
    workspace, job = create_claimed_job(db)
    job.environment = "development"
    job.channel = "sms"
    job.notification_recipient.destination = "+15550139999"
    db.commit()

    result = guard(db).evaluate(context_for(workspace.id, job.id))

    assert result.decision is DeliveryGuardDecision.BLOCKED
    assert DeliveryGuardReason.ENVIRONMENT_MISMATCH in result.reason_codes
    assert DeliveryGuardReason.CHANNEL_MISMATCH in result.reason_codes
    assert DeliveryGuardReason.DESTINATION_MISMATCH in result.reason_codes


def test_missing_destination_binding_is_indeterminate(db: Session):
    workspace, job = create_claimed_job(db)
    job.notification_recipient.contact_id = None
    job.notification_recipient.destination = None
    db.commit()

    result = guard(db).evaluate(context_for(workspace.id, job.id))

    assert result.decision is DeliveryGuardDecision.INDETERMINATE
    assert DeliveryGuardReason.DESTINATION_VALIDATION_UNAVAILABLE in result.reason_codes


def test_production_is_explicitly_blocked_without_credentials_or_provider(db: Session):
    workspace, job = create_claimed_job(db, environment="production")
    production_eligibility = eligibility_result(
        workspace_id=workspace.id,
        environment="production",
    )

    result = guard(db).evaluate(
        context_for(
            workspace.id,
            job.id,
            environment="production",
            eligibility_evidence=evidence_for(
                workspace.id,
                result=production_eligibility,
            ),
        )
    )

    assert result.decision is DeliveryGuardDecision.BLOCKED
    assert DeliveryGuardReason.PRODUCTION_NOT_AUTHORIZED in result.reason_codes


def test_explicit_block_precedes_indeterminate_and_preserves_both(db: Session):
    workspace, job = create_claimed_job(db, environment="production")
    malformed = eligibility_result(
        workspace_id=workspace.id,
        environment="production",
        decision=DeliveryEligibilityDecision.ELIGIBLE,
        primary_reason=DeliveryEligibilityReason.OPT_OUT_BLOCKED,
        reason_codes=(DeliveryEligibilityReason.OPT_OUT_BLOCKED,),
    )

    result = guard(db).evaluate(
        context_for(
            workspace.id,
            job.id,
            environment="production",
            eligibility_evidence=evidence_for(workspace.id, result=malformed),
        )
    )

    assert result.decision is DeliveryGuardDecision.BLOCKED
    assert result.reason_codes == (
        DeliveryGuardReason.PRODUCTION_NOT_AUTHORIZED,
        DeliveryGuardReason.ELIGIBILITY_RESULT_INVALID,
    )


def test_cross_workspace_job_is_not_visible_and_does_not_leak_state(db: Session):
    workspace_a, _ = create_claimed_job(db, workspace_name="Guard tenant A")
    workspace_b, job_b = create_claimed_job(
        db,
        workspace_name="Guard tenant B",
        destination="+15550130002",
    )

    result = guard(db).evaluate(
        context_for(
            workspace_a.id,
            job_b.id,
            eligibility_evidence=evidence_for(workspace_a.id),
        )
    )

    assert result.decision is DeliveryGuardDecision.INDETERMINATE
    assert result.primary_reason is DeliveryGuardReason.JOB_NOT_FOUND_OR_OUT_OF_SCOPE
    assert workspace_b.name not in repr(result)
    assert "+15550130002" not in repr(result)


def test_result_and_inputs_are_immutable_and_deterministic(db: Session):
    workspace, job = create_claimed_job(db)
    context = context_for(workspace.id, job.id)

    first = guard(db).evaluate(context)
    second = guard(db).evaluate(context)

    assert first == second
    with pytest.raises(FrozenInstanceError):
        context.environment = "development"
    with pytest.raises(FrozenInstanceError):
        context.eligibility_evidence.destination = "+15550139999"
    with pytest.raises(FrozenInstanceError):
        first.decision = DeliveryGuardDecision.BLOCKED
    with pytest.raises(TypeError):
        first.reason_codes[0] = DeliveryGuardReason.JOB_TERMINAL


def test_guard_is_strictly_read_only_and_does_not_flush_commit_or_rollback(db: Session):
    workspace, job = create_claimed_job(db)
    before = db.execute(select(ReminderJob).where(ReminderJob.id == job.id)).scalar_one()
    snapshot = (
        before.status,
        before.attempt_count,
        before.locked_at,
        before.locked_by,
        before.lock_token,
        before.lock_expires_at,
        before.outbound_message_id,
        before.updated_at,
    )
    events: list[str] = []
    event.listen(db, "before_flush", lambda *args: events.append("flush"))
    event.listen(db, "after_commit", lambda *args: events.append("commit"))
    event.listen(db, "after_rollback", lambda *args: events.append("rollback"))

    result = guard(db).evaluate(context_for(workspace.id, job.id))

    after = db.execute(select(ReminderJob).where(ReminderJob.id == job.id)).scalar_one()
    assert result.decision is DeliveryGuardDecision.PASSED
    assert events == []
    assert not db.new and not db.dirty and not db.deleted
    assert (
        after.status,
        after.attempt_count,
        after.locked_at,
        after.locked_by,
        after.lock_token,
        after.lock_expires_at,
        after.outbound_message_id,
        after.updated_at,
    ) == snapshot
    assert db.execute(select(OutboundMessage).where(OutboundMessage.reminder_job_id == job.id)).all() == []


def test_unexpected_database_failure_propagates(db: Session, monkeypatch):
    workspace, job = create_claimed_job(db)

    def fail_execute(*args, **kwargs):
        raise RuntimeError("database read failure")

    monkeypatch.setattr(db, "execute", fail_execute)
    with pytest.raises(RuntimeError, match="database read failure"):
        guard(db).evaluate(context_for(workspace.id, job.id))


def test_constructor_requires_session_and_explicit_positive_freshness(db: Session):
    with pytest.raises(ValueError, match="session"):
        DeliveryGuard(None, eligibility_max_age=timedelta(minutes=5))
    for invalid in (timedelta(0), timedelta(seconds=-1), "five minutes"):
        with pytest.raises(ValueError, match="max age"):
            DeliveryGuard(db, eligibility_max_age=invalid)
