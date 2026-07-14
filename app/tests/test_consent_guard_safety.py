from dataclasses import FrozenInstanceError
from datetime import datetime, timedelta, timezone
import inspect

import pytest
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

import app.api.webhook as webhook_module
import app.models  # noqa: F401
from app.core.database import Base
from app.models.consent_log import ConsentLog
from app.models.contact import Contact
from app.models.event import Event
from app.models.notification_recipient import NotificationRecipient
from app.models.opt_out_log import OptOutLog
from app.models.outbound_message import OutboundMessage
from app.models.pending_reminder import PendingReminder
from app.models.reminder import Reminder
from app.models.reminder_job import ReminderJob
from app.models.reminder_rule import ReminderRule
from app.models.user import User
from app.models.workspace import Workspace
from app.services.consent_guard import (
    ConsentGuard,
    ConsentGuardContext,
    ConsentGuardDecision,
    ConsentGuardReason,
)
from app.services.consent_log_service import ConsentLogService, ConsentState
from app.services.event_service import EventService
from app.services.notification_recipient_service import NotificationRecipientService
from app.services.parser_service import ParserService
from app.services.reminder_job_service import ReminderJobService
from app.services.reminder_rule_service import ReminderRuleService
from app.services.reminder_service import ReminderService
from app.services.scheduler_service import SchedulerService


EVALUATED_AT = datetime(2099, 1, 1, 12, 0, tzinfo=timezone.utc)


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


def create_workspace(db: Session, name: str = "workspace-consent-safety-a") -> Workspace:
    workspace = Workspace(name=name, type="personal")
    db.add(workspace)
    db.commit()
    db.refresh(workspace)
    return workspace


def create_contact(db: Session, workspace: Workspace, phone: str = "+15550007001") -> Contact:
    contact = Contact(
        workspace_id=workspace.id,
        name="Consent safety contact",
        phone=phone,
        email="consent-safety@example.invalid",
        kind="client",
    )
    db.add(contact)
    db.commit()
    db.refresh(contact)
    return contact


def context_for(workspace: Workspace, contact: Contact, **overrides) -> ConsentGuardContext:
    payload = {
        "workspace_id": workspace.id,
        "contact_id": contact.id,
        "channel": "whatsapp",
        "destination": contact.phone,
        "consent_type": "reminder",
        "evaluated_at": EVALUATED_AT,
    }
    payload.update(overrides)
    return ConsentGuardContext(**payload)


def guard(db: Session) -> ConsentGuard:
    return ConsentGuard(ConsentLogService(db))


def register_consent(db: Session, workspace: Workspace, contact: Contact, **overrides) -> ConsentLog:
    payload = {
        "workspace_id": workspace.id,
        "contact_id": contact.id,
        "channel": "whatsapp",
        "destination": contact.phone,
        "consent_type": "reminder",
        "source": "manual",
        "source_reference": "fake-consent-source-reference",
        "captured_at": EVALUATED_AT - timedelta(minutes=1),
    }
    payload.update(overrides)
    return ConsentLogService(db).register_consent(**payload)


def register_revocation(db: Session, workspace: Workspace, contact: Contact, **overrides) -> ConsentLog:
    payload = {
        "workspace_id": workspace.id,
        "contact_id": contact.id,
        "channel": "whatsapp",
        "destination": contact.phone,
        "consent_type": "reminder",
        "source": "manual",
        "captured_at": EVALUATED_AT - timedelta(minutes=1),
        "revoked_at": EVALUATED_AT - timedelta(minutes=1),
    }
    payload.update(overrides)
    return ConsentLogService(db).register_revocation(**payload)


def count(db: Session, model) -> int:
    return db.execute(select(func.count()).select_from(model)).scalar_one()


def create_runtime_records(db: Session, workspace: Workspace, contact: Contact):
    user = User(whatsapp_id="+15550007002", phone_number="+15550007002", name="Safety user")
    db.add(user)
    db.flush()
    event = EventService(db).create_event(
        workspace_id=workspace.id,
        type="appointment",
        status="scheduled",
        title="Consent safety event",
        starts_at=EVALUATED_AT + timedelta(days=1),
    )
    recipient = NotificationRecipientService(db).create_recipient(
        workspace_id=workspace.id,
        event_id=event.id,
        contact_id=contact.id,
        role="patient",
        channel="whatsapp",
        status="active",
        requires_response=True,
        response_status="awaiting_response",
        destination=contact.phone,
    )
    rule = ReminderRuleService(db).create_rule(
        workspace_id=workspace.id,
        event_id=event.id,
        notification_recipient_id=recipient.id,
        type="before_event",
        status="active",
        channel="whatsapp",
        template_key="consent_safety_template",
    )
    job = ReminderJobService(db).create_job(
        workspace_id=workspace.id,
        event_id=event.id,
        notification_recipient_id=recipient.id,
        reminder_rule_id=rule.id,
        status="pending",
        channel="whatsapp",
        scheduled_for=EVALUATED_AT + timedelta(hours=1),
        attempt_count=1,
        max_attempts=3,
        next_attempt_at=EVALUATED_AT + timedelta(hours=2),
        idempotency_key="consent-guard-safety-job",
        template_key="consent_safety_template",
    )
    outbox = OutboundMessage(
        user_id=user.id,
        phone_number=user.phone_number,
        channel="whatsapp",
        message_type="text",
        body="Fictitious safety message",
        status="pending",
        idempotency_key="consent-guard-safety-outbox",
    )
    db.add(outbox)
    db.commit()
    return rule, job, outbox


def runtime_state(rule: ReminderRule, job: ReminderJob, outbox: OutboundMessage) -> tuple:
    return (
        (rule.status, rule.template_key, rule.updated_at),
        (
            job.status,
            job.locked_at,
            job.locked_by,
            job.attempt_count,
            job.next_attempt_at,
            job.outbound_message_id,
            job.template_key,
            job.updated_at,
        ),
        (outbox.status, outbox.attempt_count, outbox.next_attempt_at, outbox.updated_at),
    )


def test_legacy_paths_do_not_depend_on_consent_guard():
    for component in (ReminderService, SchedulerService, ParserService, webhook_module):
        assert "ConsentGuard" not in inspect.getsource(component)


def test_guard_public_api_and_dependencies_remain_limited():
    public_methods = {name for name in dir(ConsentGuard) if not name.startswith("_")}
    source = inspect.getsource(ConsentGuard)
    forbidden_methods = {
        "can_send",
        "authorize_delivery",
        "evaluate_delivery",
        "create_outbox",
        "cancel_job",
        "reactivate_job",
        "send",
        "grant_consent",
        "revoke_consent",
        "process_webhook",
    }
    forbidden_dependencies = (
        "OptOutGuard",
        "OptOutService",
        "TemplateGuard",
        "MessageTemplateService",
        "ReminderJobService",
        "OutboundMessage",
        "WhatsAppService",
    )

    assert public_methods == {"evaluate"}
    assert not public_methods.intersection(forbidden_methods)
    assert not any(dependency in source for dependency in forbidden_dependencies)


@pytest.mark.parametrize(
    ("history", "decision", "reason", "state"),
    [
        ("granted", ConsentGuardDecision.SATISFIED, ConsentGuardReason.CONSENT_GRANTED, ConsentState.GRANTED),
        ("revoked", ConsentGuardDecision.NOT_SATISFIED, ConsentGuardReason.CONSENT_REVOKED, ConsentState.REVOKED),
        ("expired", ConsentGuardDecision.NOT_SATISFIED, ConsentGuardReason.CONSENT_EXPIRED, ConsentState.EXPIRED),
        ("unknown", ConsentGuardDecision.NOT_SATISFIED, ConsentGuardReason.CONSENT_UNKNOWN, ConsentState.UNKNOWN),
    ],
)
def test_all_normal_decisions_leave_legacy_and_runtime_artifacts_unchanged(
    db: Session,
    history: str,
    decision: ConsentGuardDecision,
    reason: ConsentGuardReason,
    state: ConsentState,
):
    workspace = create_workspace(db)
    contact = create_contact(db, workspace)
    if history == "granted":
        consent = register_consent(db, workspace, contact)
    elif history == "revoked":
        consent = register_revocation(db, workspace, contact)
    elif history == "expired":
        consent = register_consent(db, workspace, contact, expires_at=EVALUATED_AT)
    else:
        consent = None
    rule, job, outbox = create_runtime_records(db, workspace, contact)
    counts_before = {
        model: count(db, model)
        for model in (ConsentLog, OptOutLog, PendingReminder, Reminder, ReminderRule, ReminderJob, OutboundMessage)
    }
    artifacts_before = runtime_state(rule, job, outbox)
    consent_before = None if consent is None else (
        consent.status,
        consent.captured_at,
        consent.revoked_at,
        consent.expires_at,
        consent.updated_at,
    )

    result = guard(db).evaluate(context_for(workspace, contact))
    if consent is not None:
        db.refresh(consent)

    assert (result.decision, result.reason, result.state) == (decision, reason, state)
    assert {model: count(db, model) for model in counts_before} == counts_before
    assert runtime_state(rule, job, outbox) == artifacts_before
    if consent is not None:
        assert (
            consent.status,
            consent.captured_at,
            consent.revoked_at,
            consent.expires_at,
            consent.updated_at,
        ) == consent_before


def test_service_is_called_once_with_the_exact_normalized_context():
    received = []

    class RecordingService:
        def resolve_consent_state(self, **kwargs):
            received.append(kwargs)
            return ConsentState.GRANTED

        def register_consent(self, **kwargs):
            raise AssertionError("evaluate must not register consent")

        def register_revocation(self, **kwargs):
            raise AssertionError("evaluate must not register revocation")

    context = ConsentGuardContext(7, 9, "whatsapp", " +15550007001 ", "reminder", EVALUATED_AT)

    result = ConsentGuard(RecordingService()).evaluate(context)

    assert result.decision == ConsentGuardDecision.SATISFIED
    assert received == [
        {
            "workspace_id": 7,
            "contact_id": 9,
            "channel": "whatsapp",
            "destination": "+15550007001",
            "consent_type": "reminder",
            "as_of": EVALUATED_AT,
        }
    ]


@pytest.mark.parametrize(
    ("registered_type", "requested_type"),
    [
        ("marketing", "reminder"),
        ("reminder", "marketing"),
        ("transactional", "reminder"),
        ("caregiver", "support"),
    ],
)
def test_consent_type_has_no_fallback(db: Session, registered_type: str, requested_type: str):
    workspace = create_workspace(db)
    contact = create_contact(db, workspace)
    register_consent(db, workspace, contact, consent_type=registered_type)

    result = guard(db).evaluate(context_for(workspace, contact, consent_type=requested_type))

    assert (result.decision, result.reason, result.state) == (
        ConsentGuardDecision.NOT_SATISFIED,
        ConsentGuardReason.CONSENT_UNKNOWN,
        ConsentState.UNKNOWN,
    )


@pytest.mark.parametrize(
    ("registered_channel", "registered_destination"),
    [
        ("sms", "+15550007001"),
        ("email", "+15550007001"),
        ("whatsapp", "+15550007002"),
    ],
)
def test_channel_and_destination_have_no_fallback(
    db: Session,
    registered_channel: str,
    registered_destination: str,
):
    workspace = create_workspace(db)
    contact = create_contact(db, workspace)
    register_consent(
        db,
        workspace,
        contact,
        channel=registered_channel,
        destination=registered_destination,
    )

    assert guard(db).evaluate(context_for(workspace, contact)).state == ConsentState.UNKNOWN


def test_contact_and_workspace_are_strictly_isolated(db: Session):
    workspace_a = create_workspace(db, "workspace-consent-safety-a")
    workspace_b = create_workspace(db, "workspace-consent-safety-b")
    contact_a = create_contact(db, workspace_a, "+15550007001")
    contact_b = create_contact(db, workspace_b, "+15550007001")
    register_consent(db, workspace_a, contact_a)

    assert guard(db).evaluate(context_for(workspace_b, contact_b)).state == ConsentState.UNKNOWN
    with pytest.raises(ValueError, match="Contact must belong"):
        guard(db).evaluate(context_for(workspace_b, contact_a))


@pytest.mark.parametrize(
    ("evaluated_at", "expected_state"),
    [
        (EVALUATED_AT - timedelta(seconds=1), ConsentState.GRANTED),
        (EVALUATED_AT, ConsentState.EXPIRED),
        (EVALUATED_AT + timedelta(seconds=1), ConsentState.EXPIRED),
    ],
)
def test_expiration_boundary_is_delegated_to_service(
    db: Session,
    evaluated_at: datetime,
    expected_state: ConsentState,
):
    workspace = create_workspace(db)
    contact = create_contact(db, workspace)
    register_consent(
        db,
        workspace,
        contact,
        captured_at=EVALUATED_AT - timedelta(days=1),
        expires_at=EVALUATED_AT,
    )

    result = guard(db).evaluate(context_for(workspace, contact, evaluated_at=evaluated_at))

    assert result.state == expected_state


def test_historical_and_future_facts_resolve_at_the_requested_instant(db: Session):
    workspace = create_workspace(db)
    contact = create_contact(db, workspace)
    granted_at = EVALUATED_AT - timedelta(hours=3)
    revoked_at = EVALUATED_AT - timedelta(hours=1)
    register_consent(db, workspace, contact, captured_at=granted_at)
    register_revocation(db, workspace, contact, captured_at=revoked_at, revoked_at=revoked_at)

    before_revocation = guard(db).evaluate(context_for(workspace, contact, evaluated_at=granted_at))
    after_revocation = guard(db).evaluate(context_for(workspace, contact, evaluated_at=revoked_at))
    before_grant = guard(db).evaluate(context_for(workspace, contact, evaluated_at=granted_at - timedelta(seconds=1)))

    assert before_revocation.state == ConsentState.GRANTED
    assert after_revocation.state == ConsentState.REVOKED
    assert before_grant.state == ConsentState.UNKNOWN


@pytest.mark.parametrize("reverse_order", [False, True])
def test_same_timestamp_revocation_wins_regardless_of_insert_order(db: Session, reverse_order: bool):
    workspace = create_workspace(db)
    contact = create_contact(db, workspace)
    tie_at = EVALUATED_AT - timedelta(minutes=1)
    actions = (
        (lambda: register_consent(db, workspace, contact, captured_at=tie_at)),
        (lambda: register_revocation(db, workspace, contact, captured_at=tie_at, revoked_at=tie_at)),
    )
    for action in reversed(actions) if reverse_order else actions:
        action()

    result = guard(db).evaluate(context_for(workspace, contact))

    assert (result.decision, result.reason, result.state) == (
        ConsentGuardDecision.NOT_SATISFIED,
        ConsentGuardReason.CONSENT_REVOKED,
        ConsentState.REVOKED,
    )


def test_result_is_minimized_immutable_and_deterministic(db: Session):
    workspace = create_workspace(db)
    contact = create_contact(db, workspace)
    register_consent(db, workspace, contact)
    context = context_for(workspace, contact)

    first = guard(db).evaluate(context)
    second = guard(db).evaluate(context)

    assert first == second
    assert tuple(first.__dict__) == ("decision", "reason", "evaluated_at", "consent_type", "state")
    assert contact.phone not in first.__dict__.values()
    assert contact.email not in first.__dict__.values()
    with pytest.raises(FrozenInstanceError):
        context.consent_type = "marketing"
    with pytest.raises(FrozenInstanceError):
        first.decision = ConsentGuardDecision.NOT_SATISFIED


def test_unexpected_state_is_indeterminate_and_never_permissive():
    class UnexpectedStateService:
        def resolve_consent_state(self, **kwargs):
            return object()

    result = ConsentGuard(UnexpectedStateService()).evaluate(
        ConsentGuardContext(1, 1, "whatsapp", "+15550007001", "reminder", EVALUATED_AT)
    )

    assert (result.decision, result.reason, result.state) == (
        ConsentGuardDecision.INDETERMINATE,
        ConsentGuardReason.STATE_INDETERMINATE,
        ConsentState.UNKNOWN,
    )
    assert result.decision is not ConsentGuardDecision.SATISFIED


def test_omitted_evaluated_at_uses_one_fixed_instant(monkeypatch):
    received = []

    class RecordingService:
        def resolve_consent_state(self, **kwargs):
            received.append(kwargs["as_of"])
            return ConsentState.UNKNOWN

    monkeypatch.setattr("app.services.consent_guard.now_utc", lambda: EVALUATED_AT)

    result = ConsentGuard(RecordingService()).evaluate(
        ConsentGuardContext(1, 1, "whatsapp", "+15550007001", "reminder")
    )

    assert result.evaluated_at == EVALUATED_AT
    assert received == [EVALUATED_AT]
