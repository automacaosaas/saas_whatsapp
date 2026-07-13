from datetime import timedelta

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
from app.models.pending_reminder import PendingReminder
from app.models.reminder import Reminder
from app.models.reminder_job import ReminderJob
from app.models.reminder_rule import ReminderRule
from app.models.user import User
from app.models.workspace import Workspace
from app.schemas.reminder import PendingReminderCreate, ReminderCreate
from app.services.consent_log_service import ConsentLogService
from app.services.event_service import EventService
from app.services.message_template_service import MessageTemplateService
from app.services.notification_recipient_service import NotificationRecipientService
from app.services.opt_out_service import OptOutService
from app.services.reminder_job_service import ReminderJobService
from app.services.reminder_rule_service import ReminderRuleService
from app.services.reminder_service import ReminderService
from app.services.whatsapp_service import WhatsAppService
from app.utils.datetime_utils import now_utc


def setup_db():
    engine = create_engine(
        "sqlite:///:memory:",
        future=True,
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    session_factory = sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)
    Base.metadata.create_all(bind=engine)
    return engine, session_factory


def create_workspace(db: Session, name: str) -> Workspace:
    workspace = Workspace(name=name, type="personal")
    db.add(workspace)
    db.commit()
    db.refresh(workspace)
    return workspace


def create_user(db: Session, whatsapp_id: str = "5511999999999") -> User:
    user = User(whatsapp_id=whatsapp_id, phone_number=whatsapp_id, name="Pessoa fictícia")
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def create_contact(db: Session, workspace: Workspace, phone: str = "550000000001") -> Contact:
    contact = Contact(
        workspace_id=workspace.id,
        name="Contato fictício",
        phone=phone,
        email="contact@example.test",
        kind="client",
    )
    db.add(contact)
    db.commit()
    db.refresh(contact)
    return contact


def create_job_dependencies(db: Session, workspace: Workspace):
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
        attempt_count=0,
        max_attempts=3,
        next_attempt_at=now_utc() + timedelta(minutes=15),
        requires_consent=True,
        requires_opt_out_check=True,
        requires_template_approval=True,
        template_key="appointment_reminder",
    )
    return event, recipient, rule, job


def create_outbox(db: Session, user: User) -> OutboundMessage:
    outbox = OutboundMessage(
        user_id=user.id,
        phone_number=user.phone_number,
        channel="whatsapp",
        message_type="text",
        body="Mensagem fictícia",
        status="pending",
        idempotency_key="template-safety-existing-outbox",
    )
    db.add(outbox)
    db.commit()
    db.refresh(outbox)
    return outbox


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
        "internal_status": "draft",
        "provider_status": "pending",
        "environment": "staging",
        "provider_account_reference": "meta-account-safety-a",
    }
    payload.update(overrides)
    return payload


def create_template(db: Session, workspace: Workspace, **overrides) -> MessageTemplate:
    template = MessageTemplateService(db).create_template(**template_payload(workspace.id, **overrides))
    db.commit()
    db.refresh(template)
    return template


def count(db: Session, model) -> int:
    return db.execute(select(func.count()).select_from(model)).scalar_one()


def delivery_counts(db: Session) -> dict[str, int]:
    return {
        "reminders": count(db, Reminder),
        "rules": count(db, ReminderRule),
        "jobs": count(db, ReminderJob),
        "outbox": count(db, OutboundMessage),
        "consent": count(db, ConsentLog),
        "opt_out": count(db, OptOutLog),
    }


def block_provider(monkeypatch) -> None:
    def fail_provider_call(*args, **kwargs):
        raise AssertionError("MessageTemplate safety tests must not call a provider.")

    monkeypatch.setattr(WhatsAppService, "send_text_message", fail_provider_call)
    monkeypatch.setattr(WhatsAppService, "send_template_message", fail_provider_call)


def test_legacy_reminders_do_not_create_templates_and_templates_do_not_change_reminders():
    engine, session_factory = setup_db()
    try:
        with session_factory() as db:
            user = create_user(db)
            legacy = ReminderService(db)
            pending = legacy.create_pending_reminder(
                PendingReminderCreate(
                    user_id=user.id,
                    description="Lembrete legado fictício",
                    pending_date=now_utc().date(),
                    pending_time="09:00",
                    state=ReminderService.STATE_AWAITING_CONFIRMATION,
                    original_message="Mensagem fictícia",
                )
            )
            reminder = legacy.create_reminder(
                ReminderCreate(user_id=user.id, description="Lembrete legado", remind_at=now_utc() + timedelta(hours=1))
            )
            assert count(db, MessageTemplate) == 0

            workspace = create_workspace(db, "Workspace legado")
            service = MessageTemplateService(db)
            template = service.create_template(
                **template_payload(workspace.id, internal_status="active", provider_status="approved")
            )
            service.update_internal_status(template.id, workspace.id, "paused")
            service.create_new_version(template.id, workspace.id, version=2)

            assert pending.status == "pending"
            assert reminder.status == "scheduled"
            assert count(db, PendingReminder) == 1
            assert count(db, Reminder) == 1
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_catalog_operations_leave_rules_jobs_outbox_and_policy_logs_unchanged(monkeypatch):
    block_provider(monkeypatch)
    engine, session_factory = setup_db()
    try:
        with session_factory() as db:
            workspace = create_workspace(db, "Workspace runtime")
            contact = create_contact(db, workspace)
            user = create_user(db)
            _, _, rule, job = create_job_dependencies(db, workspace)
            outbox = create_outbox(db, user)
            ConsentLogService(db).register_consent(
                workspace_id=workspace.id,
                contact_id=contact.id,
                channel="whatsapp",
                destination=contact.phone,
                consent_type="reminder",
                source="manual",
            )
            OptOutService(db).register_opt_out(
                workspace_id=workspace.id,
                contact_id=contact.id,
                channel="whatsapp",
                destination=contact.phone,
                scope="reminder",
                source="manual",
            )
            before = delivery_counts(db)
            job_state = (job.status, job.locked_at, job.attempt_count, job.next_attempt_at, job.outbound_message_id, job.template_key)
            rule_state = (rule.status, rule.template_key)
            outbox_state = (outbox.status, outbox.attempt_count, outbox.idempotency_key)

            service = MessageTemplateService(db)
            template = service.create_template(
                **template_payload(
                    workspace.id,
                    internal_status="active",
                    provider_status="approved",
                    environment="production",
                    provider_template_id="fake-provider-id",
                    provider_template_name="fake_provider_name",
                    variable_schema={"body": [{"name": "missing", "type": "string"}]},
                    components=[{"type": "body", "text": "{{missing}} https://example.invalid/media"}],
                    metadata={"approved": True, "send": True},
                )
            )
            service.update_internal_status(template.id, workspace.id, "disabled")
            service.record_provider_status(template.id, workspace.id, "approved")
            service.create_new_version(template.id, workspace.id, version=2, internal_status="draft", provider_status="pending")
            service.get_template_by_id(template.id)
            service.get_template_for_workspace(template.id, workspace.id)
            service.get_template_by_identity(**{key: template_payload(workspace.id)[key] for key in (
                "workspace_id", "channel", "provider", "template_key", "language", "version", "environment", "provider_account_reference"
            )})
            service.list_templates_for_workspace(workspace.id)
            service.list_template_versions(
                workspace_id=workspace.id,
                channel="whatsapp",
                provider="meta",
                template_key="appointment_reminder",
                language="pt-BR",
                environment="production",
                provider_account_reference="meta-account-safety-a",
            )
            service.list_active_templates(workspace.id)

            assert delivery_counts(db) == before
            assert (job.status, job.locked_at, job.attempt_count, job.next_attempt_at, job.outbound_message_id, job.template_key) == job_state
            assert (rule.status, rule.template_key) == rule_state
            assert (outbox.status, outbox.attempt_count, outbox.idempotency_key) == outbox_state
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


@pytest.mark.parametrize(
    ("operation", "expected_status"),
    [
        ("draft", "draft"),
        ("active", "active"),
        ("paused", "paused"),
        ("disabled", "disabled"),
        ("archived", "archived"),
    ],
)
def test_internal_statuses_are_catalog_facts_without_delivery_effects(monkeypatch, operation: str, expected_status: str):
    block_provider(monkeypatch)
    engine, session_factory = setup_db()
    try:
        with session_factory() as db:
            workspace = create_workspace(db, f"Workspace {operation}")
            _, _, rule, job = create_job_dependencies(db, workspace)
            template = create_template(db, workspace)
            before = delivery_counts(db)

            updated = MessageTemplateService(db).update_internal_status(template.id, workspace.id, operation)

            assert updated.internal_status == expected_status
            assert delivery_counts(db) == before
            assert rule.status == "active"
            assert job.status == "pending"
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


@pytest.mark.parametrize("provider_status", ["unknown", "pending", "approved", "rejected", "paused", "disabled", "deleted"])
def test_provider_statuses_are_local_observations_without_delivery_effects(monkeypatch, provider_status: str):
    block_provider(monkeypatch)
    engine, session_factory = setup_db()
    try:
        with session_factory() as db:
            workspace = create_workspace(db, f"Workspace provider {provider_status}")
            _, _, rule, job = create_job_dependencies(db, workspace)
            template = create_template(db, workspace, internal_status="active")
            before = delivery_counts(db)

            updated = MessageTemplateService(db).record_provider_status(
                template.id,
                workspace.id,
                provider_status,
                provider_template_id="fake-provider-id",
            )

            assert updated.provider_status == provider_status
            assert updated.internal_status == "active"
            assert updated.last_synced_at is not None
            assert delivery_counts(db) == before
            assert rule.status == "active"
            assert job.status == "pending"
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_workspace_identity_filters_and_known_ids_cannot_cross_template_boundaries():
    engine, session_factory = setup_db()
    try:
        with session_factory() as db:
            workspace_a = create_workspace(db, "Workspace template A")
            workspace_b = create_workspace(db, "Workspace template B")
            service = MessageTemplateService(db)
            template_a = create_template(db, workspace_a, internal_status="active")
            template_b = create_template(db, workspace_b, internal_status="active")

            assert service.get_template_for_workspace(template_a.id, workspace_b.id) is None
            assert service.update_internal_status(template_a.id, workspace_b.id, "paused") is None
            assert service.record_provider_status(template_a.id, workspace_b.id, "approved") is None
            assert service.list_templates_for_workspace(workspace_a.id) == [template_a]
            assert service.list_templates_for_workspace(workspace_b.id) == [template_b]
            assert service.get_template_by_identity(
                **{key: template_payload(workspace_b.id)[key] for key in (
                    "workspace_id", "channel", "provider", "template_key", "language", "version", "environment", "provider_account_reference"
                )}
            ) == template_b
            assert template_a.internal_status == "active"
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("language", "en"),
        ("environment", "production"),
        ("provider", "internal"),
        ("channel", "sms"),
        ("provider_account_reference", "meta-account-safety-b"),
        ("version", 2),
    ],
)
def test_logical_identity_never_falls_back_to_a_nearby_scope(field: str, value):
    engine, session_factory = setup_db()
    try:
        with session_factory() as db:
            workspace = create_workspace(db, f"Workspace scope {field}")
            create_template(db, workspace)
            variant = create_template(db, workspace, **{field: value})
            service = MessageTemplateService(db)
            identity = {
                key: template_payload(workspace.id, **{field: value})[key]
                for key in (
                    "workspace_id", "channel", "provider", "template_key", "language", "version", "environment", "provider_account_reference"
                )
            }

            assert service.get_template_by_identity(**identity) == variant
            versions = service.list_template_versions(
                workspace_id=workspace.id,
                channel=identity["channel"],
                provider=identity["provider"],
                template_key=identity["template_key"],
                language=identity["language"],
                environment=identity["environment"],
                provider_account_reference=identity["provider_account_reference"],
            )
            if field == "version":
                assert versions[0] == variant
                assert len(versions) == 2
            else:
                assert versions == [variant]
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_new_version_preserves_previous_record_and_never_rewrites_rules_or_jobs(monkeypatch):
    block_provider(monkeypatch)
    engine, session_factory = setup_db()
    try:
        with session_factory() as db:
            workspace = create_workspace(db, "Workspace versions")
            _, _, rule, job = create_job_dependencies(db, workspace)
            base = create_template(
                db,
                workspace,
                internal_status="active",
                provider_status="approved",
                content_fingerprint="fingerprint-v1",
                variable_schema={"body": [{"name": "date"}]},
                components=[{"type": "body", "text": "v1"}],
                metadata={"revision": 1},
                provider_template_id="fake-id-v1",
            )
            base_updated_at = base.updated_at
            before = delivery_counts(db)

            newer = MessageTemplateService(db).create_new_version(
                base.id,
                workspace.id,
                version=2,
                content_fingerprint="fingerprint-v2",
                variable_schema={"body": [{"name": "time"}]},
                components=[{"type": "body", "text": "v2"}],
                metadata={"revision": 2},
                provider_template_id="fake-id-v2",
                internal_status="draft",
                provider_status="pending",
            )

            assert newer.id != base.id
            assert base.content_fingerprint == "fingerprint-v1"
            assert base.variable_schema == {"body": [{"name": "date"}]}
            assert base.components == [{"type": "body", "text": "v1"}]
            assert base.metadata_payload == {"revision": 1}
            assert base.provider_template_id == "fake-id-v1"
            assert base.internal_status == "active"
            assert base.provider_status == "approved"
            assert base.updated_at == base_updated_at
            assert newer.internal_status == "draft"
            assert newer.provider_status == "pending"
            assert rule.template_key == "appointment_reminder"
            assert job.template_key == "appointment_reminder"
            assert delivery_counts(db) == before
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_consent_and_opt_out_are_independent_from_active_approved_template():
    engine, session_factory = setup_db()
    try:
        with session_factory() as db:
            workspace = create_workspace(db, "Workspace policy")
            contact = create_contact(db, workspace)
            template = create_template(db, workspace, internal_status="active", provider_status="approved")
            before = (template.internal_status, template.provider_status, template.purpose, template.metadata_payload)

            ConsentLogService(db).register_consent(
                workspace_id=workspace.id,
                contact_id=contact.id,
                channel="whatsapp",
                destination=contact.phone,
                consent_type="reminder",
                source="manual",
                metadata={"template_status": "ignored"},
            )
            ConsentLogService(db).register_revocation(
                workspace_id=workspace.id,
                contact_id=contact.id,
                channel="whatsapp",
                destination=contact.phone,
                consent_type="reminder",
                source="manual",
            )
            OptOutService(db).register_opt_out(
                workspace_id=workspace.id,
                contact_id=contact.id,
                channel="whatsapp",
                destination=contact.phone,
                scope="all",
                source="manual",
            )
            OptOutService(db).register_resubscription(
                workspace_id=workspace.id,
                contact_id=contact.id,
                channel="whatsapp",
                destination=contact.phone,
                scope="all",
                source="manual",
            )

            assert (template.internal_status, template.provider_status, template.purpose, template.metadata_payload) == before
            assert count(db, ConsentLog) == 2
            assert count(db, OptOutLog) == 2
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_catalog_public_api_has_no_delivery_renderer_or_sync_methods():
    forbidden_methods = {
        "can_send",
        "is_sendable",
        "is_approved_for_delivery",
        "authorize_delivery",
        "check_delivery",
        "render",
        "render_template",
        "send",
        "sync_with_meta",
        "create_outbox",
    }
    public_methods = {name for name in dir(MessageTemplateService) if not name.startswith("_")}

    assert not forbidden_methods.intersection(public_methods)


@pytest.mark.parametrize(
    "overrides",
    [
        {"template_key": "different_key"},
        {"provider_template_id": "fake-id"},
        {"provider_template_name": "fake_name"},
        {"content_fingerprint": "fingerprint"},
        {"environment": "production"},
        {"provider_account_reference": "meta-account-safety-production"},
        {"language": "en"},
        {"category": "utility"},
        {"purpose": "appointment_reminder"},
        {"internal_status": "active"},
        {"provider_status": "approved"},
        {"metadata": {"send": True}},
        {"valid_from": now_utc() - timedelta(minutes=1), "valid_until": now_utc() + timedelta(minutes=1)},
    ],
)
def test_catalog_fields_never_authorize_delivery_or_create_side_effects(monkeypatch, overrides):
    block_provider(monkeypatch)
    engine, session_factory = setup_db()
    try:
        with session_factory() as db:
            workspace = create_workspace(db, "Workspace authorization")
            before = delivery_counts(db)
            template = MessageTemplateService(db).create_template(**template_payload(workspace.id, **overrides))

            assert template.id is not None
            assert delivery_counts(db) == before
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()
