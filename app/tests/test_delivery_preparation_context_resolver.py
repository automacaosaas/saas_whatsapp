from dataclasses import FrozenInstanceError
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest
from sqlalchemy import create_engine, event, func, select, update
from sqlalchemy.orm import Session, attributes, sessionmaker
from sqlalchemy.pool import StaticPool

import app.models  # noqa: F401
from app.core.database import Base
from app.models.contact import Contact
from app.models.event import Event
from app.models.message_template import MessageTemplate
from app.models.notification_recipient import NotificationRecipient
from app.models.outbound_message import OutboundMessage
from app.models.reminder_job import ReminderJob
from app.models.reminder_rule import ReminderRule
from app.models.workspace import Workspace
from app.services.delivery_preparation_context_resolver import (
    DeliveryPreparationContextResolutionError,
    DeliveryPreparationContextResolutionReason,
    DeliveryPreparationContextResolver,
)
from app.utils.datetime_utils import UTC


EVALUATED_AT = datetime(2026, 7, 22, 15, 0, tzinfo=UTC)
DESTINATION = "+5511999999999"
ACCOUNT_REFERENCE = "meta-account-staging"
ROUTE_KEY = "meta-staging-primary"
FINGERPRINT = "a" * 64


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

    session_local = sessionmaker(bind=engine, autoflush=True, expire_on_commit=False, future=True)
    Base.metadata.create_all(bind=engine)
    try:
        with session_local() as db:
            yield SimpleNamespace(engine=engine, session_local=session_local, db=db)
    finally:
        engine.dispose()


def create_resolvable_graph(
    db: Session,
    suffix: str = "a",
    *,
    purpose: str = "appointment_reminder",
    category: str | None = None,
    environment: str = "staging",
    channel: str = "whatsapp",
    destination: str = DESTINATION,
    template_overrides: dict | None = None,
):
    category = category or ("marketing" if purpose == "marketing_campaign" else "utility")
    workspace = Workspace(name=f"Workspace {suffix}", type="business")
    db.add(workspace)
    db.flush()
    contact = Contact(
        workspace_id=workspace.id,
        name=f"Contact {suffix}",
        phone=destination if channel != "email" else f"+5511888{suffix}",
        email=destination if channel == "email" else f"contact-{suffix}@example.test",
        kind="client",
    )
    db.add(contact)
    db.flush()
    event_model = Event(
        workspace_id=workspace.id,
        primary_contact_id=contact.id,
        type="appointment",
        status="scheduled",
        title=f"Consulta {suffix}",
        starts_at=EVALUATED_AT + timedelta(hours=2),
    )
    db.add(event_model)
    db.flush()
    recipient = NotificationRecipient(
        workspace_id=workspace.id,
        event_id=event_model.id,
        contact_id=contact.id,
        role="client",
        channel=channel,
        destination=destination,
        destination_normalization_version=(
            "whatsapp-e164-v1" if channel == "whatsapp" else None
        ),
        status="active",
        requires_response=True,
        response_status="awaiting_response",
        created_at=EVALUATED_AT - timedelta(days=1),
        updated_at=EVALUATED_AT - timedelta(minutes=1),
    )
    db.add(recipient)
    db.flush()
    template_key = f"appointment-{suffix}"
    rule = ReminderRule(
        workspace_id=workspace.id,
        event_id=event_model.id,
        notification_recipient_id=recipient.id,
        type="before_event",
        status="active",
        channel=channel,
        template_key=template_key,
        max_attempts=3,
    )
    db.add(rule)
    db.flush()
    values = {
        "workspace_id": workspace.id,
        "channel": channel,
        "provider": "meta",
        "template_key": template_key,
        "provider_template_id": f"provider-id-{suffix}",
        "provider_template_name": f"provider_name_{suffix}",
        "language": "pt_BR",
        "category": category,
        "purpose": purpose,
        "version": 1,
        "internal_status": "active",
        "provider_status": "approved",
        "environment": environment,
        "provider_account_reference": ACCOUNT_REFERENCE,
        "content_fingerprint": FINGERPRINT,
        "rendering_version": "restricted-components-v1",
        "variable_schema": {},
        "components": [
            {
                "type": "body",
                "parameters": [{"position": 1, "value_template": "Lembrete"}],
            }
        ],
        "valid_from": EVALUATED_AT - timedelta(days=1),
        "valid_until": EVALUATED_AT + timedelta(days=1),
    }
    values.update(template_overrides or {})
    template = MessageTemplate(**values)
    db.add(template)
    db.flush()
    job = ReminderJob(
        workspace_id=workspace.id,
        event_id=event_model.id,
        notification_recipient_id=recipient.id,
        reminder_rule_id=rule.id,
        status="locked",
        channel=channel,
        scheduled_for=EVALUATED_AT - timedelta(minutes=5),
        environment=environment,
        purpose=purpose,
        message_template_id=template.id,
        provider="meta",
        provider_account_reference=ACCOUNT_REFERENCE,
        provider_route_key=ROUTE_KEY,
        idempotency_key=f"job:{suffix}",
        template_key=template_key,
    )
    db.add(job)
    db.commit()
    return SimpleNamespace(
        workspace=workspace,
        contact=contact,
        event=event_model,
        recipient=recipient,
        rule=rule,
        template=template,
        job=job,
    )


def resolve(db: Session, graph, **overrides):
    arguments = {
        "job": graph.job,
        "workspace_id": graph.workspace.id,
        "environment": graph.job.environment,
        "evaluated_at": EVALUATED_AT,
    }
    arguments.update(overrides)
    return DeliveryPreparationContextResolver(db).resolve(**arguments)


def assert_reason(error, reason):
    assert error.value.reason is reason
    assert error.value.args == (f"Delivery preparation context resolution failed: {reason.value}.",)
    assert DESTINATION not in repr(error.value)
    assert ACCOUNT_REFERENCE not in repr(error.value)


def test_resolves_exact_immutable_context_without_exposing_pii(database):
    graph = create_resolvable_graph(database.db)

    context = resolve(database.db, graph)

    assert context.workspace_id == graph.workspace.id
    assert context.job_id == graph.job.id
    assert context.event_id == graph.event.id
    assert context.reminder_rule_id == graph.rule.id
    assert context.notification_recipient_id == graph.recipient.id
    assert context.contact_id == graph.contact.id
    assert context.destination == DESTINATION
    assert context.purpose == "appointment_reminder"
    assert context.recipient_role == "client"
    assert context.message_template_id == graph.template.id
    assert context.template_version == 1
    assert context.template_content_fingerprint == FINGERPRINT
    assert context.provider_template_id == graph.template.provider_template_id
    assert context.destination_normalization_version == "whatsapp-e164-v1"
    assert context.rendering_version == "restricted-components-v1"
    assert context.template_variable_schema == {}
    assert context.template_component_definitions[0]["type"] == "body"
    assert context.provider_route_key == ROUTE_KEY
    assert context.job_idempotency_key == graph.job.idempotency_key
    assert context.evaluated_at is EVALUATED_AT
    assert context.recipient_active is True
    assert context.recipient_updated_at == EVALUATED_AT - timedelta(minutes=1)
    assert DESTINATION not in repr(context)
    assert ACCOUNT_REFERENCE not in repr(context)
    assert FINGERPRINT not in repr(context)
    assert graph.job.idempotency_key not in repr(context)
    with pytest.raises(FrozenInstanceError):
        context.purpose = "follow_up"


@pytest.mark.parametrize(
    ("purpose", "category"),
    (
        ("appointment_reminder", "utility"),
        ("appointment_confirmation", "utility"),
        ("reschedule", "utility"),
        ("follow_up", "utility"),
        ("marketing_campaign", "marketing"),
    ),
)
def test_resolves_all_approved_purposes(database, purpose, category):
    graph = create_resolvable_graph(database.db, purpose=purpose, category=category)
    assert resolve(database.db, graph).purpose == purpose


def test_executes_five_tenant_queries_without_reselecting_or_locking_job(database):
    graph = create_resolvable_graph(database.db)
    statements = []

    @event.listens_for(database.engine, "before_cursor_execute")
    def capture(_connection, _cursor, statement, _parameters, _context, _executemany):
        statements.append(statement.lower())

    try:
        context = resolve(database.db, graph)
    finally:
        event.remove(database.engine, "before_cursor_execute", capture)

    selects = [statement for statement in statements if statement.lstrip().startswith("select")]
    assert context.job_id == graph.job.id
    assert len(selects) == 5
    assert not any("reminder_jobs" in statement for statement in selects)
    assert not any("for update" in statement or "for share" in statement for statement in selects)
    assert all("workspace_id" in statement for statement in selects)


@pytest.mark.parametrize(
    ("overrides", "reason"),
    (
        ({"workspace_id": 999}, DeliveryPreparationContextResolutionReason.WORKSPACE_MISMATCH),
        ({"environment": "production"}, DeliveryPreparationContextResolutionReason.ENVIRONMENT_MISMATCH),
        ({"environment": "STAGING"}, DeliveryPreparationContextResolutionReason.ENVIRONMENT_MISMATCH),
        ({"evaluated_at": datetime(2026, 7, 22, 15, 0)}, DeliveryPreparationContextResolutionReason.EVALUATED_AT_INVALID),
        (
            {"evaluated_at": datetime(2026, 7, 22, 12, 0, tzinfo=timezone(timedelta(hours=-3)))},
            DeliveryPreparationContextResolutionReason.EVALUATED_AT_INVALID,
        ),
    ),
)
def test_rejects_invalid_operation_inputs_before_queries(database, overrides, reason):
    graph = create_resolvable_graph(database.db)
    statements = []

    def capture(*_args):
        statements.append(True)

    event.listen(database.engine, "before_cursor_execute", capture)
    try:
        with pytest.raises(DeliveryPreparationContextResolutionError) as error:
            resolve(database.db, graph, **overrides)
    finally:
        event.remove(database.engine, "before_cursor_execute", capture)
    assert_reason(error, reason)
    assert statements == []


@pytest.mark.parametrize(
    ("attribute", "other_attribute", "reason"),
    (
        ("event_id", "event", DeliveryPreparationContextResolutionReason.EVENT_NOT_FOUND_OR_OUT_OF_SCOPE),
        ("reminder_rule_id", "rule", DeliveryPreparationContextResolutionReason.RULE_NOT_FOUND_OR_OUT_OF_SCOPE),
        (
            "message_template_id",
            "template",
            DeliveryPreparationContextResolutionReason.TEMPLATE_NOT_FOUND_OR_OUT_OF_SCOPE,
        ),
    ),
)
def test_related_entities_are_tenant_scoped(database, attribute, other_attribute, reason):
    graph = create_resolvable_graph(database.db, "a")
    other = create_resolvable_graph(database.db, "b")
    attributes.set_committed_value(graph.job, attribute, getattr(other, other_attribute).id)

    with pytest.raises(DeliveryPreparationContextResolutionError) as error:
        resolve(database.db, graph)

    assert_reason(error, reason)


def test_recipient_is_tenant_scoped_after_rule_cross_check(database):
    graph = create_resolvable_graph(database.db, "a")
    other = create_resolvable_graph(database.db, "b")
    database.db.execute(
        update(ReminderRule)
        .where(ReminderRule.id == graph.rule.id)
        .values(notification_recipient_id=other.recipient.id)
    )
    database.db.commit()
    attributes.set_committed_value(graph.job, "notification_recipient_id", other.recipient.id)

    with pytest.raises(DeliveryPreparationContextResolutionError) as error:
        resolve(database.db, graph)

    assert_reason(error, DeliveryPreparationContextResolutionReason.RECIPIENT_NOT_FOUND_OR_OUT_OF_SCOPE)


def test_contact_is_tenant_scoped(database):
    graph = create_resolvable_graph(database.db, "a")
    other = create_resolvable_graph(database.db, "b")
    database.db.execute(
        update(NotificationRecipient)
        .where(NotificationRecipient.id == graph.recipient.id)
        .values(contact_id=other.contact.id)
    )
    database.db.commit()

    with pytest.raises(DeliveryPreparationContextResolutionError) as error:
        resolve(database.db, graph)

    assert_reason(error, DeliveryPreparationContextResolutionReason.CONTACT_NOT_FOUND_OR_OUT_OF_SCOPE)


def test_missing_destination_never_falls_back_to_contact(database):
    graph = create_resolvable_graph(database.db)
    canary = graph.contact.phone
    database.db.execute(
        update(NotificationRecipient)
        .where(NotificationRecipient.id == graph.recipient.id)
        .values(destination=None, destination_normalization_version=None)
    )
    database.db.commit()

    with pytest.raises(DeliveryPreparationContextResolutionError) as error:
        resolve(database.db, graph)

    assert_reason(error, DeliveryPreparationContextResolutionReason.DESTINATION_UNAVAILABLE)
    assert canary not in repr(error.value)


def test_contact_destination_is_only_an_exact_trimmed_cross_check(database):
    graph = create_resolvable_graph(database.db)
    database.db.execute(update(Contact).where(Contact.id == graph.contact.id).values(phone="+5511000000000"))
    database.db.commit()

    with pytest.raises(DeliveryPreparationContextResolutionError) as error:
        resolve(database.db, graph)

    assert_reason(error, DeliveryPreparationContextResolutionReason.DESTINATION_MISMATCH)


@pytest.mark.parametrize(
    ("purpose", "reason"),
    (
        (None, DeliveryPreparationContextResolutionReason.PURPOSE_UNAVAILABLE),
        ("authentication", DeliveryPreparationContextResolutionReason.PURPOSE_UNSUPPORTED),
        ("unknown", DeliveryPreparationContextResolutionReason.PURPOSE_UNSUPPORTED),
    ),
)
def test_purpose_comes_only_from_job(database, purpose, reason):
    graph = create_resolvable_graph(database.db)
    attributes.set_committed_value(graph.job, "purpose", purpose)

    with pytest.raises(DeliveryPreparationContextResolutionError) as error:
        resolve(database.db, graph)

    assert_reason(error, reason)


@pytest.mark.parametrize(
    ("route_values", "reason"),
    (
        ((None, None, None), DeliveryPreparationContextResolutionReason.PROVIDER_ROUTE_BINDING_MISSING),
        (("meta", None, ROUTE_KEY), DeliveryPreparationContextResolutionReason.PROVIDER_ROUTE_BINDING_INVALID),
        (("unknown", ACCOUNT_REFERENCE, ROUTE_KEY), DeliveryPreparationContextResolutionReason.PROVIDER_ROUTE_BINDING_INVALID),
    ),
)
def test_route_comes_only_from_complete_job_binding(database, route_values, reason):
    graph = create_resolvable_graph(database.db)
    for attribute, value in zip(
        ("provider", "provider_account_reference", "provider_route_key"),
        route_values,
        strict=True,
    ):
        attributes.set_committed_value(graph.job, attribute, value)

    with pytest.raises(DeliveryPreparationContextResolutionError) as error:
        resolve(database.db, graph)

    assert_reason(error, reason)


def test_template_is_loaded_by_exact_bound_id_not_key_or_order(database):
    graph = create_resolvable_graph(database.db)
    alternative = MessageTemplate(
        workspace_id=graph.workspace.id,
        channel="whatsapp",
        provider="meta",
        template_key=graph.template.template_key,
        provider_template_id="alternative-id",
        provider_template_name="alternative_name",
        language="pt_BR",
        category="utility",
        purpose="appointment_reminder",
        version=2,
        internal_status="active",
        provider_status="approved",
        environment="staging",
        provider_account_reference=ACCOUNT_REFERENCE,
        content_fingerprint="alternative-fingerprint",
    )
    database.db.add(alternative)
    database.db.commit()

    context = resolve(database.db, graph)

    assert context.message_template_id == graph.template.id
    assert context.template_version == 1
    assert context.template_content_fingerprint == FINGERPRINT


@pytest.mark.parametrize(
    "template_updates",
    (
        {"internal_status": "paused"},
        {"provider_status": "pending"},
        {"content_fingerprint": None},
        {"valid_from": EVALUATED_AT + timedelta(minutes=1)},
        {"valid_until": EVALUATED_AT - timedelta(minutes=1)},
    ),
)
def test_unusable_template_fails_closed(database, template_updates):
    graph = create_resolvable_graph(database.db)
    database.db.execute(
        update(MessageTemplate).where(MessageTemplate.id == graph.template.id).values(**template_updates)
    )
    database.db.commit()

    with pytest.raises(DeliveryPreparationContextResolutionError) as error:
        resolve(database.db, graph)

    assert_reason(error, DeliveryPreparationContextResolutionReason.TEMPLATE_NOT_USABLE)
    assert error.value.retryable is True


@pytest.mark.parametrize(
    ("template_updates", "reason"),
    (
        ({"channel": "sms"}, DeliveryPreparationContextResolutionReason.TEMPLATE_CHANNEL_MISMATCH),
        ({"purpose": "follow_up"}, DeliveryPreparationContextResolutionReason.TEMPLATE_PURPOSE_MISMATCH),
        ({"environment": "development"}, DeliveryPreparationContextResolutionReason.TEMPLATE_MISMATCH),
        ({"provider": "twilio"}, DeliveryPreparationContextResolutionReason.TEMPLATE_MISMATCH),
        ({"provider_account_reference": "other-account"}, DeliveryPreparationContextResolutionReason.TEMPLATE_MISMATCH),
    ),
)
def test_template_must_match_job_bindings(database, template_updates, reason):
    graph = create_resolvable_graph(database.db)
    database.db.execute(
        update(MessageTemplate).where(MessageTemplate.id == graph.template.id).values(**template_updates)
    )
    database.db.commit()

    with pytest.raises(DeliveryPreparationContextResolutionError) as error:
        resolve(database.db, graph)

    assert_reason(error, reason)


def test_no_autoflush_and_no_mutation_of_pending_caller_state(database):
    graph = create_resolvable_graph(database.db)
    pending = Workspace(name="Pending", type="business")
    database.db.add(pending)
    graph.contact.phone = "+5511777777777"
    flushes = []

    def capture_flush(*_args):
        flushes.append(True)

    event.listen(database.db, "before_flush", capture_flush)
    try:
        context = resolve(database.db, graph)
    finally:
        event.remove(database.db, "before_flush", capture_flush)

    assert context.destination == DESTINATION
    assert flushes == []
    assert pending in database.db.new
    assert graph.contact in database.db.dirty
    with database.db.no_autoflush:
        assert database.db.scalar(select(func.count()).select_from(OutboundMessage)) == 0


def test_repeated_resolution_is_deterministic(database):
    graph = create_resolvable_graph(database.db)
    first = resolve(database.db, graph)
    second = resolve(database.db, graph)
    assert first == second


def test_detached_or_dirty_job_is_rejected_without_queries(database):
    graph = create_resolvable_graph(database.db)
    graph.job.channel = "sms"

    with pytest.raises(DeliveryPreparationContextResolutionError) as error:
        resolve(database.db, graph)

    assert_reason(error, DeliveryPreparationContextResolutionReason.JOB_NOT_ATTACHED_OR_INVALID)


def test_infrastructure_errors_propagate(database, monkeypatch):
    graph = create_resolvable_graph(database.db)

    def fail_execute(*_args, **_kwargs):
        raise RuntimeError("database unavailable")

    monkeypatch.setattr(database.db, "execute", fail_execute)
    with pytest.raises(RuntimeError, match="database unavailable"):
        resolve(database.db, graph)


def test_reason_catalog_and_errors_are_sanitized():
    assert len({reason.value for reason in DeliveryPreparationContextResolutionReason}) == len(
        DeliveryPreparationContextResolutionReason
    )
    for reason in DeliveryPreparationContextResolutionReason:
        error = DeliveryPreparationContextResolutionError(reason, retryable=False)
        rendered = repr(error)
        assert DESTINATION not in rendered
        assert ACCOUNT_REFERENCE not in rendered
        assert "template content" not in rendered.lower()
