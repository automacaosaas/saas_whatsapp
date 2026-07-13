from datetime import datetime, timedelta, timezone
import inspect

import pytest
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

import app.models  # noqa: F401
from app.core.database import Base
from app.models.consent_log import ConsentLog
from app.models.contact import Contact
from app.models.event import Event
from app.models.notification_recipient import NotificationRecipient
from app.models.opt_out_log import OptOutLog
from app.models.outbound_message import OutboundMessage
from app.models.reminder import Reminder
from app.models.reminder_job import ReminderJob
from app.models.reminder_rule import ReminderRule
from app.models.user import User
from app.models.workspace import Workspace
from app.services.event_service import EventService
from app.services.notification_recipient_service import NotificationRecipientService
from app.services.opt_out_guard import (
    OptOutGuard,
    OptOutGuardContext,
    OptOutGuardDecision,
    OptOutGuardReason,
)
from app.services.opt_out_service import OptOutService, OptOutState
from app.services.parser_service import ParserService
from app.services.reminder_job_service import ReminderJobService
from app.services.reminder_rule_service import ReminderRuleService
from app.services.reminder_service import ReminderService
from app.services.scheduler_service import SchedulerService
from app.services.whatsapp_service import WhatsAppService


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


def create_workspace(db: Session, name: str = "workspace-optout-safety-a") -> Workspace:
    workspace = Workspace(name=name, type="personal")
    db.add(workspace)
    db.commit()
    db.refresh(workspace)
    return workspace


def create_contact(db: Session, workspace: Workspace, phone: str = "+15550005001") -> Contact:
    contact = Contact(
        workspace_id=workspace.id,
        name="Safety contact",
        phone=phone,
        email="optout-safety@example.invalid",
        kind="client",
    )
    db.add(contact)
    db.commit()
    db.refresh(contact)
    return contact


def context_for(workspace: Workspace, contact: Contact, **overrides) -> OptOutGuardContext:
    payload = {
        "workspace_id": workspace.id,
        "contact_id": contact.id,
        "channel": "whatsapp",
        "destination": contact.phone,
        "scope": "reminder",
        "evaluated_at": EVALUATED_AT,
    }
    payload.update(overrides)
    return OptOutGuardContext(**payload)


def register_opt_out(db: Session, workspace: Workspace, contact: Contact, **overrides) -> OptOutLog:
    payload = {
        "workspace_id": workspace.id,
        "contact_id": contact.id,
        "channel": "whatsapp",
        "destination": contact.phone,
        "scope": "reminder",
        "source": "manual",
        "captured_at": EVALUATED_AT - timedelta(minutes=1),
        "effective_at": EVALUATED_AT - timedelta(minutes=1),
    }
    payload.update(overrides)
    return OptOutService(db).register_opt_out(**payload)


def register_resubscription(db: Session, workspace: Workspace, contact: Contact, **overrides) -> OptOutLog:
    payload = {
        "workspace_id": workspace.id,
        "contact_id": contact.id,
        "channel": "whatsapp",
        "destination": contact.phone,
        "scope": "reminder",
        "source": "manual",
        "captured_at": EVALUATED_AT - timedelta(minutes=1),
        "effective_at": EVALUATED_AT - timedelta(minutes=1),
    }
    payload.update(overrides)
    return OptOutService(db).register_resubscription(**payload)


def count(db: Session, model) -> int:
    return db.execute(select(func.count()).select_from(model)).scalar_one()


def create_runtime_records(db: Session, workspace: Workspace, contact: Contact):
    user = User(whatsapp_id="+15550005002", phone_number="+15550005002", name="Safety user")
    db.add(user)
    db.flush()
    event = EventService(db).create_event(
        workspace_id=workspace.id,
        type="appointment",
        status="scheduled",
        title="Safety event",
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
        template_key="appointment_reminder",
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
        idempotency_key="opt-out-guard-safety-job",
        template_key="appointment_reminder",
    )
    outbox = OutboundMessage(
        user_id=user.id,
        phone_number=user.phone_number,
        channel="whatsapp",
        message_type="text",
        body="Fictitious message",
        status="pending",
        idempotency_key="opt-out-guard-safety-outbox",
    )
    db.add(outbox)
    db.commit()
    return rule, job, outbox


def test_legacy_services_remain_independent_from_opt_out_guard():
    for service in (ReminderService, SchedulerService, ParserService):
        assert "OptOutGuard" not in inspect.getsource(service)


@pytest.mark.parametrize(
    ("history", "decision", "reason"),
    [
        ("exact_opted_out", OptOutGuardDecision.BLOCKED, OptOutGuardReason.EXACT_SCOPE_OPTED_OUT),
        ("all_opted_out", OptOutGuardDecision.BLOCKED, OptOutGuardReason.ALL_SCOPE_OPTED_OUT),
        ("exact_resubscribed", OptOutGuardDecision.NOT_BLOCKED, OptOutGuardReason.EXACT_SCOPE_RESUBSCRIBED),
        ("no_history", OptOutGuardDecision.NOT_BLOCKED, OptOutGuardReason.NO_ACTIVE_OPT_OUT),
    ],
)
def test_every_normal_decision_leaves_runtime_artifacts_unchanged(
    db: Session,
    history: str,
    decision: OptOutGuardDecision,
    reason: OptOutGuardReason,
):
    workspace = create_workspace(db)
    contact = create_contact(db, workspace)
    if history == "exact_opted_out":
        register_opt_out(db, workspace, contact)
    elif history == "all_opted_out":
        register_opt_out(db, workspace, contact, scope="all")
    elif history == "exact_resubscribed":
        register_resubscription(db, workspace, contact)
    rule, job, outbox = create_runtime_records(db, workspace, contact)
    counts_before = {
        model: count(db, model)
        for model in (OptOutLog, ConsentLog, Reminder, ReminderRule, ReminderJob, OutboundMessage)
    }
    rule_state = (rule.status, rule.template_key, rule.updated_at)
    job_state = (
        job.status,
        job.locked_at,
        job.locked_by,
        job.attempt_count,
        job.next_attempt_at,
        job.outbound_message_id,
        job.template_key,
        job.updated_at,
    )
    outbox_state = (outbox.status, outbox.attempt_count, outbox.next_attempt_at, outbox.updated_at)

    result = OptOutGuard(OptOutService(db)).evaluate(context_for(workspace, contact))

    assert (result.decision, result.reason) == (decision, reason)
    assert {model: count(db, model) for model in counts_before} == counts_before
    assert (rule.status, rule.template_key, rule.updated_at) == rule_state
    assert (
        job.status,
        job.locked_at,
        job.locked_by,
        job.attempt_count,
        job.next_attempt_at,
        job.outbound_message_id,
        job.template_key,
        job.updated_at,
    ) == job_state
    assert (outbox.status, outbox.attempt_count, outbox.next_attempt_at, outbox.updated_at) == outbox_state


@pytest.mark.parametrize(
    ("scope", "opted_out_scope", "expected"),
    [
        ("reminder", "reminder", True),
        ("marketing", "marketing", True),
        ("transactional", "transactional", True),
        ("reminder", "marketing", False),
        ("marketing", "transactional", False),
        ("transactional", "reminder", False),
    ],
)
def test_specific_scopes_do_not_mix(db: Session, scope: str, opted_out_scope: str, expected: bool):
    workspace = create_workspace(db)
    contact = create_contact(db, workspace)
    register_opt_out(db, workspace, contact, scope=opted_out_scope)

    result = OptOutGuard(OptOutService(db)).evaluate(context_for(workspace, contact, scope=scope))

    assert (result.decision == OptOutGuardDecision.BLOCKED) is expected
    if expected:
        assert result.reason == OptOutGuardReason.EXACT_SCOPE_OPTED_OUT
    else:
        assert result.reason == OptOutGuardReason.NO_ACTIVE_OPT_OUT


@pytest.mark.parametrize(
    ("exact_action", "all_action", "reason"),
    [
        ("resubscribe", "opt_out", OptOutGuardReason.ALL_SCOPE_OPTED_OUT),
        ("opt_out", "resubscribe", OptOutGuardReason.EXACT_SCOPE_OPTED_OUT),
        ("opt_out", "opt_out", OptOutGuardReason.EXACT_SCOPE_OPTED_OUT),
        ("resubscribe", "resubscribe", OptOutGuardReason.EXACT_SCOPE_RESUBSCRIBED),
        (None, "resubscribe", OptOutGuardReason.ALL_SCOPE_RESUBSCRIBED),
    ],
)
def test_scope_precedence_is_independent_of_insert_order(
    db: Session,
    exact_action: str | None,
    all_action: str | None,
    reason: OptOutGuardReason,
):
    workspace = create_workspace(db)
    contact = create_contact(db, workspace)
    if all_action == "opt_out":
        register_opt_out(db, workspace, contact, scope="all")
    elif all_action == "resubscribe":
        register_resubscription(db, workspace, contact, scope="all")
    if exact_action == "opt_out":
        register_opt_out(db, workspace, contact)
    elif exact_action == "resubscribe":
        register_resubscription(db, workspace, contact)

    first = OptOutGuard(OptOutService(db)).evaluate(context_for(workspace, contact))
    second = OptOutGuard(OptOutService(db)).evaluate(context_for(workspace, contact))

    assert first == second
    assert first.reason == reason
    if "opted_out" in reason.value:
        assert first.decision == OptOutGuardDecision.BLOCKED


def test_all_scope_uses_one_read_only_query_and_never_registers_history(db: Session, monkeypatch):
    workspace = create_workspace(db)
    contact = create_contact(db, workspace)
    service = OptOutService(db)
    instance = OptOutGuard(service)
    calls = []
    original = service.resolve_opt_out_state

    def track_read(**kwargs):
        calls.append((kwargs["scope"], kwargs["as_of"]))
        return original(**kwargs)

    def fail_write(*args, **kwargs):
        raise AssertionError("OptOutGuard must not register opt-out history.")

    monkeypatch.setattr(service, "resolve_opt_out_state", track_read)
    monkeypatch.setattr(service, "register_opt_out", fail_write)
    monkeypatch.setattr(service, "register_resubscription", fail_write)

    result = instance.evaluate(context_for(workspace, contact, scope="all"))

    assert result.reason == OptOutGuardReason.NO_ACTIVE_OPT_OUT
    assert calls == [("all", EVALUATED_AT)]


def test_cross_workspace_facts_and_reentry_never_change_target_context(db: Session):
    workspace_a = create_workspace(db, "workspace-optout-safety-a")
    workspace_b = create_workspace(db, "workspace-optout-safety-b")
    contact_a = create_contact(db, workspace_a, "+15550005001")
    contact_b = create_contact(db, workspace_b, "+15550005001")
    register_opt_out(db, workspace_a, contact_a, scope="all")
    register_resubscription(db, workspace_a, contact_a, scope="reminder")

    result_b = OptOutGuard(OptOutService(db)).evaluate(context_for(workspace_b, contact_b))

    assert result_b.reason == OptOutGuardReason.NO_ACTIVE_OPT_OUT
    assert result_b.exact_scope_state == OptOutState.UNKNOWN
    assert result_b.all_scope_state == OptOutState.UNKNOWN


def test_temporal_history_and_ties_are_interpreted_only_by_service(db: Session):
    workspace = create_workspace(db)
    contact = create_contact(db, workspace)
    register_opt_out(db, workspace, contact, effective_at=EVALUATED_AT - timedelta(days=2))
    register_resubscription(db, workspace, contact, effective_at=EVALUATED_AT - timedelta(days=1))
    historical = OptOutGuard(OptOutService(db)).evaluate(
        context_for(workspace, contact, evaluated_at=EVALUATED_AT - timedelta(days=1, seconds=1))
    )
    current = OptOutGuard(OptOutService(db)).evaluate(context_for(workspace, contact))
    register_resubscription(db, workspace, contact, scope="all", effective_at=EVALUATED_AT)
    register_opt_out(db, workspace, contact, scope="all", effective_at=EVALUATED_AT)
    tied_all = OptOutGuard(OptOutService(db)).evaluate(context_for(workspace, contact))

    assert historical.reason == OptOutGuardReason.EXACT_SCOPE_OPTED_OUT
    assert current.reason == OptOutGuardReason.EXACT_SCOPE_RESUBSCRIBED
    assert tied_all.reason == OptOutGuardReason.ALL_SCOPE_OPTED_OUT


def test_result_is_minimized_and_does_not_expose_history_or_destination(db: Session):
    workspace = create_workspace(db)
    contact = create_contact(db, workspace)
    register_opt_out(
        db,
        workspace,
        contact,
        source_reference="fake-source-reference",
        reason="private free text",
        metadata={"email": "optout-safety@example.invalid"},
    )

    result = OptOutGuard(OptOutService(db)).evaluate(context_for(workspace, contact))

    assert set(result.__dataclass_fields__) == {
        "decision",
        "reason",
        "evaluated_at",
        "exact_scope",
        "exact_scope_state",
        "all_scope_state",
    }
    serialized = repr(result)
    for value in (contact.phone, contact.email, "fake-source-reference", "private free text"):
        assert value not in serialized


def test_guard_never_calls_provider_for_any_decision(db: Session, monkeypatch):
    workspace = create_workspace(db)
    contact = create_contact(db, workspace)
    register_opt_out(db, workspace, contact)

    def fail_provider(*args, **kwargs):
        raise AssertionError("OptOutGuard must not call the WhatsApp provider.")

    monkeypatch.setattr(WhatsAppService, "send_text_message", fail_provider)
    monkeypatch.setattr(WhatsAppService, "send_template_message", fail_provider)

    assert OptOutGuard(OptOutService(db)).evaluate(context_for(workspace, contact)).decision == OptOutGuardDecision.BLOCKED


def test_indeterminate_remains_non_operational_and_non_permissive(db: Session, monkeypatch):
    workspace = create_workspace(db)
    contact = create_contact(db, workspace)
    rule, job, outbox = create_runtime_records(db, workspace, contact)
    service = OptOutService(db)
    monkeypatch.setattr(service, "resolve_opt_out_state", lambda **kwargs: "unexpected")
    state_before = (rule.status, job.status, job.attempt_count, outbox.status)

    result = OptOutGuard(service).evaluate(context_for(workspace, contact, scope="all"))

    assert (result.decision, result.reason) == (
        OptOutGuardDecision.INDETERMINATE,
        OptOutGuardReason.STATE_INDETERMINATE,
    )
    assert (rule.status, job.status, job.attempt_count, outbox.status) == state_before


def test_guard_has_no_dangerous_public_operations_or_dependencies():
    public_methods = {name for name in dir(OptOutGuard) if not name.startswith("_")}
    forbidden = {
        "can_send",
        "authorize_delivery",
        "create_outbox",
        "cancel_job",
        "reactivate_job",
        "send",
        "process_webhook",
        "register_opt_out",
        "register_resubscription",
        "evaluate_delivery",
    }
    source = inspect.getsource(OptOutGuard)
    forbidden_dependencies = ("OutboundMessage", "ReminderJob", "WhatsAppService", "ConsentLogService", "TemplateGuard")

    assert public_methods == {"evaluate"}
    assert not public_methods.intersection(forbidden)
    assert not any(dependency in source for dependency in forbidden_dependencies)
