from dataclasses import FrozenInstanceError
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
from app.models.message_template import MessageTemplate
from app.models.notification_recipient import NotificationRecipient
from app.models.opt_out_log import OptOutLog
from app.models.outbound_message import OutboundMessage
from app.models.reminder_job import ReminderJob
from app.models.reminder_rule import ReminderRule
from app.models.user import User
from app.models.workspace import Workspace
from app.services.consent_log_service import ConsentLogService
from app.services.event_service import EventService
from app.services.message_template_service import MessageTemplateService
from app.services.notification_recipient_service import NotificationRecipientService
from app.services.opt_out_service import OptOutService
from app.services.reminder_job_service import ReminderJobService
from app.services.reminder_rule_service import ReminderRuleService
from app.services.template_guard import (
    TemplateGuard,
    TemplateGuardContext,
    TemplateGuardDecision,
    TemplateGuardReason,
)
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


def create_workspace(db: Session, name: str = "Template guard safety") -> Workspace:
    workspace = Workspace(name=name, type="personal")
    db.add(workspace)
    db.commit()
    db.refresh(workspace)
    return workspace


def template_payload(workspace_id: int, **overrides) -> dict[str, object]:
    payload = {
        "workspace_id": workspace_id,
        "channel": "whatsapp",
        "provider": "meta",
        "template_key": "appointment_reminder",
        "language": "pt-BR",
        "category": "utility",
        "purpose": "appointment_reminder",
        "version": 1,
        "internal_status": "active",
        "provider_status": "approved",
        "environment": "staging",
        "provider_account_reference": "meta-account-template-safety",
        "last_synced_at": EVALUATED_AT - timedelta(minutes=1),
    }
    payload.update(overrides)
    return payload


def create_template(db: Session, workspace: Workspace, **overrides) -> MessageTemplate:
    template = MessageTemplateService(db).create_template(**template_payload(workspace.id, **overrides))
    db.commit()
    db.refresh(template)
    return template


def context_for(workspace_id: int, **overrides) -> TemplateGuardContext:
    payload = {
        "workspace_id": workspace_id,
        "channel": "whatsapp",
        "provider": "meta",
        "template_key": "appointment_reminder",
        "language": "pt-BR",
        "version": 1,
        "category": "utility",
        "purpose": "appointment_reminder",
        "environment": "staging",
        "provider_account_reference": "meta-account-template-safety",
        "variables": {},
        "evaluated_at": EVALUATED_AT,
    }
    payload.update(overrides)
    return TemplateGuardContext(**payload)


def guard(db: Session, max_age: timedelta = timedelta(minutes=5)) -> TemplateGuard:
    return TemplateGuard(MessageTemplateService(db), provider_status_max_age=max_age)


def count(db: Session, model) -> int:
    return db.execute(select(func.count()).select_from(model)).scalar_one()


def create_runtime_records(db: Session, workspace: Workspace):
    user = User(whatsapp_id="550000000001", phone_number="550000000001", name="Pessoa ficticia")
    contact = Contact(
        workspace_id=workspace.id,
        name="Contato ficticio",
        phone="550000000002",
        email="contact@example.test",
        kind="client",
    )
    db.add_all([user, contact])
    db.flush()

    event = EventService(db).create_event(
        workspace_id=workspace.id,
        type="appointment",
        status="scheduled",
        title="Evento ficticio",
        starts_at=EVALUATED_AT + timedelta(days=1),
    )
    recipient = NotificationRecipientService(db).create_recipient(
        workspace_id=workspace.id,
        event_id=event.id,
        role="patient",
        channel="whatsapp",
        status="active",
        requires_response=True,
        response_status="awaiting_response",
        destination="550000000002",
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
        idempotency_key="template-guard-safety-job",
        template_key="appointment_reminder",
    )
    outbox = OutboundMessage(
        user_id=user.id,
        phone_number=user.phone_number,
        channel="whatsapp",
        message_type="text",
        body="Mensagem ficticia",
        status="pending",
        idempotency_key="template-guard-safety-outbox",
    )
    consent = ConsentLog(
        workspace_id=workspace.id,
        contact_id=contact.id,
        channel="whatsapp",
        destination=contact.phone,
        consent_type="reminder",
        status="granted",
        source="manual",
        captured_at=EVALUATED_AT,
    )
    opt_out = OptOutLog(
        workspace_id=workspace.id,
        contact_id=contact.id,
        channel="whatsapp",
        destination=contact.phone,
        scope="reminder",
        action="opted_out",
        source="manual",
        captured_at=EVALUATED_AT,
        effective_at=EVALUATED_AT,
    )
    db.add_all([outbox, consent, opt_out])
    db.commit()
    return user, contact, event, recipient, rule, job, outbox, consent, opt_out


def test_guard_evaluation_is_read_only_across_delivery_domain(db: Session):
    workspace = create_workspace(db)
    template = create_template(
        db,
        workspace,
        metadata={"safe": "metadata"},
        provider_template_id="meta-template-fake-id",
    )
    _, _, _, _, rule, job, outbox, consent, opt_out = create_runtime_records(db, workspace)
    counts_before = {
        model: count(db, model)
        for model in (MessageTemplate, ReminderRule, ReminderJob, OutboundMessage, ConsentLog, OptOutLog)
    }
    template_state = (
        template.updated_at,
        template.last_synced_at,
        template.internal_status,
        template.provider_status,
        template.version,
        template.metadata_payload,
    )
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
    policy_state = ((consent.status, consent.updated_at), (opt_out.action, opt_out.updated_at))

    result = guard(db).evaluate(context_for(workspace.id))

    assert result.decision == TemplateGuardDecision.ELIGIBLE
    assert {model: count(db, model) for model in counts_before} == counts_before
    assert (
        template.updated_at,
        template.last_synced_at,
        template.internal_status,
        template.provider_status,
        template.version,
        template.metadata_payload,
    ) == template_state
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
    assert ((consent.status, consent.updated_at), (opt_out.action, opt_out.updated_at)) == policy_state


@pytest.mark.parametrize(
    ("overrides", "decision", "reason"),
    [
        ({"internal_status": "draft"}, TemplateGuardDecision.INELIGIBLE, TemplateGuardReason.TEMPLATE_DRAFT),
        ({"internal_status": "paused"}, TemplateGuardDecision.INELIGIBLE, TemplateGuardReason.TEMPLATE_PAUSED),
        ({"provider_status": "pending"}, TemplateGuardDecision.INDETERMINATE, TemplateGuardReason.PROVIDER_STATUS_PENDING),
        ({"provider_status": "rejected"}, TemplateGuardDecision.INELIGIBLE, TemplateGuardReason.PROVIDER_STATUS_REJECTED),
        ({"last_synced_at": None}, TemplateGuardDecision.INDETERMINATE, TemplateGuardReason.PROVIDER_STATUS_NEVER_SYNCED),
        ({"last_synced_at": EVALUATED_AT - timedelta(minutes=6)}, TemplateGuardDecision.INDETERMINATE, TemplateGuardReason.PROVIDER_STATUS_STALE),
        ({"valid_from": EVALUATED_AT + timedelta(seconds=1)}, TemplateGuardDecision.INELIGIBLE, TemplateGuardReason.TEMPLATE_NOT_YET_VALID),
        ({"valid_until": EVALUATED_AT - timedelta(seconds=1)}, TemplateGuardDecision.INELIGIBLE, TemplateGuardReason.TEMPLATE_EXPIRED),
    ],
)
def test_non_eligible_decisions_do_not_operate_on_runtime_records(
    db: Session,
    overrides: dict[str, object],
    decision: TemplateGuardDecision,
    reason: TemplateGuardReason,
):
    workspace = create_workspace(db)
    create_template(db, workspace, **overrides)
    _, _, _, _, rule, job, outbox, _, _ = create_runtime_records(db, workspace)
    state_before = (rule.status, job.status, job.attempt_count, outbox.status, count(db, OutboundMessage))

    result = guard(db).evaluate(context_for(workspace.id))

    assert (result.decision, result.reason) == (decision, reason)
    assert (rule.status, job.status, job.attempt_count, outbox.status, count(db, OutboundMessage)) == state_before


def test_guard_does_not_call_provider_or_policy_services(db: Session, monkeypatch):
    workspace = create_workspace(db)
    create_template(db, workspace)

    def fail(*args, **kwargs):
        raise AssertionError("TemplateGuard must not use an external or policy service.")

    monkeypatch.setattr(WhatsAppService, "send_text_message", fail)
    monkeypatch.setattr(WhatsAppService, "send_template_message", fail)
    monkeypatch.setattr(ConsentLogService, "resolve_consent_state", fail)
    monkeypatch.setattr(OptOutService, "resolve_opt_out_state", fail)

    assert guard(db).evaluate(context_for(workspace.id)).reason == TemplateGuardReason.TEMPLATE_ELIGIBLE


def test_guard_uses_exact_identity_without_catalog_fallback(db: Session, monkeypatch):
    workspace = create_workspace(db)
    create_template(db, workspace, version=2)
    service = MessageTemplateService(db)
    instance = TemplateGuard(service, provider_status_max_age=timedelta(minutes=5))

    def fail(*args, **kwargs):
        raise AssertionError("TemplateGuard must not list or select a nearby template identity.")

    monkeypatch.setattr(service, "list_templates_for_workspace", fail)
    monkeypatch.setattr(service, "list_template_versions", fail)

    result = instance.evaluate(context_for(workspace.id, version=1))

    assert (result.decision, result.reason, result.template_id) == (
        TemplateGuardDecision.INELIGIBLE,
        TemplateGuardReason.TEMPLATE_NOT_FOUND,
        None,
    )


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("workspace_id", 999),
        ("channel", "sms"),
        ("provider", "internal"),
        ("template_key", "appointment_reminder_v2"),
        ("language", "en"),
        ("version", 2),
        ("environment", "production"),
        ("provider_account_reference", "other-account"),
    ],
)
def test_nearby_identity_is_never_used_for_another_scope(db: Session, field: str, value):
    workspace = create_workspace(db)
    create_template(db, workspace)
    workspace_id = value if field == "workspace_id" else workspace.id
    overrides = {} if field == "workspace_id" else {field: value}

    result = guard(db).evaluate(context_for(workspace_id, **overrides))

    assert (result.decision, result.reason, result.template_id) == (
        TemplateGuardDecision.INELIGIBLE,
        TemplateGuardReason.TEMPLATE_NOT_FOUND,
        None,
    )


def test_precedence_is_stable_and_earlier_reason_wins(db: Session):
    workspace = create_workspace(db)
    template = create_template(
        db,
        workspace,
        internal_status="disabled",
        provider_status="rejected",
        last_synced_at=None,
        valid_until=EVALUATED_AT - timedelta(days=1),
        variable_schema={"body": [{"name": "appointment_date", "required": True}]},
    )
    mismatch_context = context_for(workspace.id, category="marketing", purpose="follow_up")

    assert guard(db).evaluate(mismatch_context).reason == TemplateGuardReason.TEMPLATE_DISABLED
    template.internal_status = "active"
    db.commit()
    assert guard(db).evaluate(mismatch_context).reason == TemplateGuardReason.PROVIDER_STATUS_REJECTED
    template.provider_status = "approved"
    template.last_synced_at = EVALUATED_AT - timedelta(minutes=6)
    db.commit()
    assert guard(db).evaluate(mismatch_context).reason == TemplateGuardReason.PROVIDER_STATUS_STALE
    template.last_synced_at = EVALUATED_AT
    db.commit()
    assert guard(db).evaluate(mismatch_context).reason == TemplateGuardReason.TEMPLATE_EXPIRED


@pytest.mark.parametrize(
    ("schema", "variables", "decision", "reason"),
    [
        ({}, {}, TemplateGuardDecision.ELIGIBLE, TemplateGuardReason.TEMPLATE_ELIGIBLE),
        ({}, {"unexpected": "value"}, TemplateGuardDecision.INELIGIBLE, TemplateGuardReason.UNEXPECTED_VARIABLES),
        ({"body": [{"name": "appointment_date", "required": True}]}, {}, TemplateGuardDecision.INELIGIBLE, TemplateGuardReason.REQUIRED_VARIABLE_MISSING),
        ({"body": [{"name": "appointment_date", "required": False}]}, {}, TemplateGuardDecision.ELIGIBLE, TemplateGuardReason.TEMPLATE_ELIGIBLE),
        ({"body": [{"name": "appointment_date", "required": True}]}, {"other": "value"}, TemplateGuardDecision.INELIGIBLE, TemplateGuardReason.REQUIRED_VARIABLE_MISSING),
        ({"body": [{"name": "appointment_date", "required": True}]}, {"appointment_date": "2099-01-01", "other": "value"}, TemplateGuardDecision.INELIGIBLE, TemplateGuardReason.UNEXPECTED_VARIABLE),
        ({"body": [{"name": "appointment_date", "required": "yes"}]}, {}, TemplateGuardDecision.INDETERMINATE, TemplateGuardReason.VARIABLE_SCHEMA_INVALID),
    ],
)
def test_variable_validation_is_structural_and_never_renders_values(
    db: Session,
    schema: dict[str, object],
    variables: dict[str, object],
    decision: TemplateGuardDecision,
    reason: TemplateGuardReason,
):
    workspace = create_workspace(db)
    create_template(db, workspace, variable_schema=schema)

    result = guard(db).evaluate(context_for(workspace.id, variables=variables))

    assert (result.decision, result.reason) == (decision, reason)
    assert "2099-01-01" not in repr(result.details)
    assert "value" not in repr(result.details)


def test_deterministic_result_preserves_input_and_exposes_only_safe_details(db: Session):
    workspace = create_workspace(db)
    create_template(
        db,
        workspace,
        variable_schema={"body": [{"name": "appointment_date", "required": True}]},
        provider_template_id="meta-template-fake-id",
        components=[{"text": "Conteudo que nao deve sair"}],
        metadata={"token_like_value": "not-exposed"},
    )
    variables = {"appointment_date": "2099-01-01"}
    context = context_for(workspace.id, variables=variables)

    first = guard(db).evaluate(context)
    second = guard(db).evaluate(context)

    assert first == second
    assert first.decision == TemplateGuardDecision.ELIGIBLE
    assert first.details == {"scope": "template"}
    assert variables == {"appointment_date": "2099-01-01"}
    assert "2099-01-01" not in repr(first.details)
    assert "meta-template-fake-id" not in repr(first.details)
    with pytest.raises(TypeError):
        first.details["scope"] = "delivery"


def test_context_and_result_are_immutable_and_evaluation_accumulates_no_state(db: Session):
    workspace = create_workspace(db)
    create_template(db, workspace)
    context = context_for(workspace.id)
    instance = guard(db)

    result = instance.evaluate(context)

    with pytest.raises(FrozenInstanceError):
        context.template_key = "other"
    with pytest.raises(FrozenInstanceError):
        result.reason = TemplateGuardReason.TEMPLATE_EXPIRED
    assert instance.evaluate(context) == result


def test_guard_public_api_and_dependencies_exclude_delivery_operations():
    public_methods = {name for name in dir(TemplateGuard) if not name.startswith("_")}
    forbidden_methods = {
        "send",
        "render",
        "create_outbox",
        "authorize_delivery",
        "evaluate_delivery",
        "sync",
        "sync_with_meta",
        "record_provider_status",
        "update_template",
        "cancel_job",
    }
    source = inspect.getsource(TemplateGuard)
    forbidden_dependencies = ("OutboundMessage", "ReminderJob", "ConsentLog", "OptOutLog", "WhatsAppService")

    assert not public_methods.intersection(forbidden_methods)
    assert not any(dependency in source for dependency in forbidden_dependencies)
