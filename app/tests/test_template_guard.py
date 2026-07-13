from datetime import datetime, timedelta, timezone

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
from app.services.event_service import EventService
from app.services.message_template_service import MessageTemplateService
from app.services.notification_recipient_service import NotificationRecipientService
from app.services.reminder_job_service import ReminderJobService
from app.services.reminder_rule_service import ReminderRuleService
from app.services.template_guard import (
    TemplateGuard,
    TemplateGuardContext,
    TemplateGuardDecision,
    TemplateGuardReason,
)
from app.services.whatsapp_service import WhatsAppService
from app.utils.datetime_utils import now_utc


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


def create_workspace(db: Session, name: str = "Workspace guard") -> Workspace:
    workspace = Workspace(name=name, type="personal")
    db.add(workspace)
    db.commit()
    db.refresh(workspace)
    return workspace


def template_payload(workspace_id: int, **overrides):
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
        "provider_account_reference": "meta-account-guard-test",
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
        "provider_account_reference": "meta-account-guard-test",
        "variables": {},
        "evaluated_at": EVALUATED_AT,
    }
    payload.update(overrides)
    return TemplateGuardContext(**payload)


def guard(db: Session, max_age: timedelta = timedelta(minutes=5)) -> TemplateGuard:
    return TemplateGuard(MessageTemplateService(db), provider_status_max_age=max_age)


def count(db: Session, model) -> int:
    return db.execute(select(func.count()).select_from(model)).scalar_one()


@pytest.mark.parametrize("age", [timedelta(0), timedelta(seconds=-1), "five minutes"])
def test_guard_requires_positive_explicit_freshness(db: Session, age):
    with pytest.raises(ValueError):
        TemplateGuard(MessageTemplateService(db), provider_status_max_age=age)


def test_guard_uses_catalog_only_and_exposes_single_evaluate_operation(db: Session):
    instance = guard(db)
    forbidden = {
        "send",
        "render",
        "render_template",
        "create_outbox",
        "authorize_delivery",
        "evaluate_delivery",
        "sync",
        "sync_with_meta",
        "update_template",
        "record_provider_status",
    }
    assert not forbidden.intersection(name for name in dir(instance) if not name.startswith("_"))


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("workspace_id", 0),
        ("channel", "invalid"),
        ("provider", "invalid"),
        ("template_key", "  "),
        ("language", ""),
        ("version", 0),
        ("category", "invalid"),
        ("purpose", "invalid"),
        ("environment", "invalid"),
        ("provider_account_reference", ""),
        ("variables", ["not-a-mapping"]),
        ("evaluated_at", datetime(2099, 1, 1, 12, 0)),
    ],
)
def test_guard_rejects_invalid_context(db: Session, field: str, value):
    workspace = create_workspace(db)
    workspace_id = value if field == "workspace_id" else workspace.id
    overrides = {} if field == "workspace_id" else {field: value}
    with pytest.raises(ValueError):
        guard(db).evaluate(context_for(workspace_id, **overrides))


def test_exact_eligible_template_returns_template_level_result(db: Session):
    workspace = create_workspace(db)
    template = create_template(db, workspace)

    result = guard(db).evaluate(context_for(workspace.id))

    assert result.decision == TemplateGuardDecision.ELIGIBLE
    assert result.reason == TemplateGuardReason.TEMPLATE_ELIGIBLE
    assert result.template_id == template.id
    assert result.template_version == 1
    assert result.evaluated_at == EVALUATED_AT
    assert result.details == {"scope": "template"}


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("workspace_id", 999),
        ("channel", "sms"),
        ("provider", "internal"),
        ("template_key", "other_key"),
        ("language", "en"),
        ("version", 2),
        ("environment", "production"),
        ("provider_account_reference", "other-account"),
    ],
)
def test_missing_exact_identity_never_falls_back(db: Session, field: str, value):
    workspace = create_workspace(db)
    create_template(db, workspace)
    workspace_id = value if field == "workspace_id" else workspace.id
    overrides = {} if field == "workspace_id" else {field: value}

    result = guard(db).evaluate(context_for(workspace_id, **overrides))

    assert result.decision == TemplateGuardDecision.INELIGIBLE
    assert result.reason == TemplateGuardReason.TEMPLATE_NOT_FOUND
    assert result.template_id is None


@pytest.mark.parametrize(
    ("internal_status", "reason"),
    [
        ("draft", TemplateGuardReason.TEMPLATE_DRAFT),
        ("paused", TemplateGuardReason.TEMPLATE_PAUSED),
        ("disabled", TemplateGuardReason.TEMPLATE_DISABLED),
        ("archived", TemplateGuardReason.TEMPLATE_ARCHIVED),
    ],
)
def test_non_active_internal_statuses_are_ineligible(db: Session, internal_status: str, reason: TemplateGuardReason):
    workspace = create_workspace(db)
    create_template(db, workspace, internal_status=internal_status, provider_status="rejected", last_synced_at=None)

    result = guard(db).evaluate(context_for(workspace.id))

    assert result.decision == TemplateGuardDecision.INELIGIBLE
    assert result.reason == reason


@pytest.mark.parametrize(
    ("provider_status", "decision", "reason"),
    [
        ("unknown", TemplateGuardDecision.INDETERMINATE, TemplateGuardReason.PROVIDER_STATUS_UNKNOWN),
        ("pending", TemplateGuardDecision.INDETERMINATE, TemplateGuardReason.PROVIDER_STATUS_PENDING),
        ("rejected", TemplateGuardDecision.INELIGIBLE, TemplateGuardReason.PROVIDER_STATUS_REJECTED),
        ("paused", TemplateGuardDecision.INELIGIBLE, TemplateGuardReason.PROVIDER_STATUS_PAUSED),
        ("disabled", TemplateGuardDecision.INELIGIBLE, TemplateGuardReason.PROVIDER_STATUS_DISABLED),
        ("deleted", TemplateGuardDecision.INELIGIBLE, TemplateGuardReason.PROVIDER_STATUS_DELETED),
    ],
)
def test_non_approved_provider_statuses_stop_before_freshness(
    db: Session,
    provider_status: str,
    decision: TemplateGuardDecision,
    reason: TemplateGuardReason,
):
    workspace = create_workspace(db)
    create_template(db, workspace, provider_status=provider_status, last_synced_at=None)

    result = guard(db).evaluate(context_for(workspace.id))

    assert result.decision == decision
    assert result.reason == reason


def test_provider_freshness_is_required_and_inclusive_at_limit(db: Session):
    workspace = create_workspace(db)
    template = create_template(db, workspace, last_synced_at=None)
    instance = guard(db, timedelta(minutes=5))

    never_synced = instance.evaluate(context_for(workspace.id))
    assert never_synced.reason == TemplateGuardReason.PROVIDER_STATUS_NEVER_SYNCED

    template.last_synced_at = EVALUATED_AT - timedelta(minutes=5)
    db.commit()
    at_limit = instance.evaluate(context_for(workspace.id))
    assert at_limit.decision == TemplateGuardDecision.ELIGIBLE

    template.last_synced_at = EVALUATED_AT - timedelta(minutes=5, seconds=1)
    db.commit()
    stale = instance.evaluate(context_for(workspace.id))
    assert stale.decision == TemplateGuardDecision.INDETERMINATE
    assert stale.reason == TemplateGuardReason.PROVIDER_STATUS_STALE


@pytest.mark.parametrize(
    ("valid_from", "valid_until", "reason"),
    [
        (EVALUATED_AT + timedelta(seconds=1), None, TemplateGuardReason.TEMPLATE_NOT_YET_VALID),
        (None, EVALUATED_AT - timedelta(seconds=1), TemplateGuardReason.TEMPLATE_EXPIRED),
    ],
)
def test_template_validity_rejects_only_outside_inclusive_boundaries(
    db: Session,
    valid_from: datetime | None,
    valid_until: datetime | None,
    reason: TemplateGuardReason,
):
    workspace = create_workspace(db)
    create_template(db, workspace, valid_from=valid_from, valid_until=valid_until)

    result = guard(db).evaluate(context_for(workspace.id))

    assert result.decision == TemplateGuardDecision.INELIGIBLE
    assert result.reason == reason


def test_template_validity_accepts_exact_boundaries(db: Session):
    workspace = create_workspace(db)
    create_template(db, workspace, valid_from=EVALUATED_AT, valid_until=EVALUATED_AT)

    result = guard(db).evaluate(context_for(workspace.id))

    assert result.decision == TemplateGuardDecision.ELIGIBLE


def test_category_precedes_purpose_and_purpose_precedes_variables(db: Session):
    workspace = create_workspace(db)
    create_template(
        db,
        workspace,
        variable_schema={"body": [{"name": "appointment_date", "required": True}]},
    )
    instance = guard(db)

    category = instance.evaluate(context_for(workspace.id, category="marketing", purpose="follow_up"))
    purpose = instance.evaluate(context_for(workspace.id, purpose="follow_up"))
    variables = instance.evaluate(context_for(workspace.id))

    assert category.reason == TemplateGuardReason.CATEGORY_MISMATCH
    assert purpose.reason == TemplateGuardReason.PURPOSE_MISMATCH
    assert variables.reason == TemplateGuardReason.REQUIRED_VARIABLE_MISSING


def test_variable_schema_validates_names_only_without_rendering_or_values(db: Session, monkeypatch):
    workspace = create_workspace(db)
    create_template(
        db,
        workspace,
        variable_schema={"body": [{"name": "appointment_date", "type": "string", "required": True}]},
    )

    def fail_provider_call(*args, **kwargs):
        raise AssertionError("Template guard must not call a provider.")

    monkeypatch.setattr(WhatsAppService, "send_text_message", fail_provider_call)
    monkeypatch.setattr(WhatsAppService, "send_template_message", fail_provider_call)
    result = guard(db).evaluate(
        context_for(workspace.id, variables={"appointment_date": "2099-01-01", "url": "https://example.invalid/media"})
    )

    assert result.decision == TemplateGuardDecision.INELIGIBLE
    assert result.reason == TemplateGuardReason.UNEXPECTED_VARIABLE
    assert result.details == {"unexpected_variable_names": ("url",)}


@pytest.mark.parametrize(
    ("schema", "reason"),
    [
        (None, TemplateGuardReason.UNEXPECTED_VARIABLES),
        ({}, TemplateGuardReason.UNEXPECTED_VARIABLES),
        ({"body": {"name": "not-a-list"}}, TemplateGuardReason.VARIABLE_SCHEMA_INVALID),
        ({"body": ["not-a-dict"]}, TemplateGuardReason.VARIABLE_SCHEMA_INVALID),
        ({"body": [{"required": True}]}, TemplateGuardReason.VARIABLE_SCHEMA_INVALID),
        ({"body": [{"name": "  "}]}, TemplateGuardReason.VARIABLE_SCHEMA_INVALID),
        ({"body": [{"name": "x", "required": "yes"}]}, TemplateGuardReason.VARIABLE_SCHEMA_INVALID),
        ({"body": [{"name": "x"}, {"name": "x"}]}, TemplateGuardReason.VARIABLE_SCHEMA_INVALID),
    ],
)
def test_variable_schema_handles_empty_unexpected_and_invalid_shapes(
    db: Session,
    schema,
    reason: TemplateGuardReason,
):
    workspace = create_workspace(db)
    if schema in (None, {}):
        create_template(db, workspace, variable_schema=schema)
    else:
        template = MessageTemplate(**template_payload(workspace.id, variable_schema=schema))
        db.add(template)
        db.commit()

    result = guard(db).evaluate(context_for(workspace.id, variables={"unexpected": "value"}))

    assert result.reason == reason
    assert result.decision in {TemplateGuardDecision.INELIGIBLE, TemplateGuardDecision.INDETERMINATE}


def test_variable_schema_optional_and_required_names_are_structural_only(db: Session):
    workspace = create_workspace(db)
    create_template(
        db,
        workspace,
        variable_schema={
            "header": [{"name": "optional_name", "required": False}],
            "body": [{"name": "required_name", "type": "string", "required": True}],
        },
    )
    instance = guard(db)

    assert instance.evaluate(context_for(workspace.id, variables={"required_name": object()})).decision == TemplateGuardDecision.ELIGIBLE
    assert instance.evaluate(context_for(workspace.id)).reason == TemplateGuardReason.REQUIRED_VARIABLE_MISSING


def test_evaluation_is_read_only_for_template_and_runtime_entities(db: Session):
    workspace = create_workspace(db)
    template = create_template(db, workspace, provider_template_id="fake-id", provider_template_name="fake-name")
    user = User(whatsapp_id="5511888888888", phone_number="5511888888888", name="Pessoa fictícia")
    db.add(user)
    db.commit()
    event = EventService(db).create_event(
        workspace_id=workspace.id,
        type="appointment",
        status="scheduled",
        title="Evento fictício",
        starts_at=now_utc() + timedelta(hours=2),
    )
    recipient = NotificationRecipientService(db).create_recipient(
        workspace_id=workspace.id,
        event_id=event.id,
        role="patient",
        channel="whatsapp",
        status="active",
        requires_response=True,
        response_status="awaiting_response",
        destination="550000000001",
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
        scheduled_for=now_utc() + timedelta(hours=1),
        idempotency_key="template-guard-read-only-job",
        template_key="appointment_reminder",
    )
    counts_before = {model: count(db, model) for model in (MessageTemplate, ReminderRule, ReminderJob, OutboundMessage, ConsentLog, OptOutLog)}
    template_state = (template.updated_at, template.last_synced_at, template.internal_status, template.provider_status, template.version)
    rule_state = (rule.status, rule.template_key)
    job_state = (job.status, job.attempt_count, job.next_attempt_at, job.outbound_message_id, job.template_key)

    result = guard(db).evaluate(context_for(workspace.id))

    assert result.decision == TemplateGuardDecision.ELIGIBLE
    assert {model: count(db, model) for model in counts_before} == counts_before
    assert (template.updated_at, template.last_synced_at, template.internal_status, template.provider_status, template.version) == template_state
    assert (rule.status, rule.template_key) == rule_state
    assert (job.status, job.attempt_count, job.next_attempt_at, job.outbound_message_id, job.template_key) == job_state


def test_precedence_is_deterministic_from_template_to_variables(db: Session):
    workspace = create_workspace(db)
    missing = guard(db).evaluate(context_for(workspace.id))
    assert missing.reason == TemplateGuardReason.TEMPLATE_NOT_FOUND

    create_template(
        db,
        workspace,
        internal_status="disabled",
        provider_status="rejected",
        last_synced_at=None,
        valid_until=EVALUATED_AT - timedelta(days=1),
        variable_schema={"body": [{"name": "required", "required": True}]},
    )
    result = guard(db).evaluate(context_for(workspace.id, category="marketing", purpose="follow_up"))
    assert result.reason == TemplateGuardReason.TEMPLATE_DISABLED

    template = db.execute(select(MessageTemplate)).scalar_one()
    template.internal_status = "active"
    db.commit()
    assert guard(db).evaluate(context_for(workspace.id)).reason == TemplateGuardReason.PROVIDER_STATUS_REJECTED

    template.provider_status = "approved"
    template.last_synced_at = EVALUATED_AT - timedelta(days=1)
    db.commit()
    assert guard(db).evaluate(context_for(workspace.id)).reason == TemplateGuardReason.PROVIDER_STATUS_STALE

    template.last_synced_at = EVALUATED_AT
    db.commit()
    assert guard(db).evaluate(context_for(workspace.id)).reason == TemplateGuardReason.TEMPLATE_EXPIRED


def test_evaluated_at_defaults_to_utc_now_when_omitted(db: Session):
    workspace = create_workspace(db)
    create_template(db, workspace, last_synced_at=now_utc())

    result = guard(db).evaluate(context_for(workspace.id, evaluated_at=None))

    assert result.evaluated_at.tzinfo is not None
