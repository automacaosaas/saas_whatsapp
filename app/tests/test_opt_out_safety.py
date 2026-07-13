from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

import app.models  # noqa: F401
from app.core.config import settings
from app.core.database import Base, get_db
from app.main import app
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
from app.schemas.reminder import ReminderCreate
from app.services.consent_log_service import ConsentLogService
from app.services.event_service import EventService
from app.services.notification_recipient_service import NotificationRecipientService
from app.services.opt_out_service import OptOutService, OptOutState
from app.services.parser_service import ParserService
from app.services.reminder_job_service import ReminderJobService
from app.services.reminder_rule_service import ReminderRuleService
from app.services.reminder_service import ReminderService
from app.services.scheduler_service import SchedulerService
from app.services.whatsapp_service import WhatsAppService
from app.utils.datetime_utils import now_utc


AS_OF = datetime(2026, 7, 12, 12, 0, tzinfo=timezone.utc)


def setup_db():
    engine = create_engine(
        "sqlite:///:memory:",
        future=True,
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    testing_session_local = sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)
    Base.metadata.create_all(bind=engine)
    return engine, testing_session_local


def _create_workspace(db: Session, name: str = "workspace-safety") -> Workspace:
    workspace = Workspace(name=name, type="personal")
    db.add(workspace)
    db.commit()
    db.refresh(workspace)
    return workspace


def _create_contact(db: Session, workspace: Workspace, phone: str = "+15550003001") -> Contact:
    contact = Contact(
        workspace_id=workspace.id,
        name="Safety Contact",
        phone=phone,
        email="safety@example.invalid",
        kind="client",
    )
    db.add(contact)
    db.commit()
    db.refresh(contact)
    return contact


def _create_user(db: Session, whatsapp_id: str = "+15550003999") -> User:
    user = User(whatsapp_id=whatsapp_id, phone_number=whatsapp_id, name="Safety User")
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def _create_job_dependencies(db: Session):
    workspace = _create_workspace(db)
    contact = _create_contact(db, workspace)
    event = EventService(db).create_event(
        workspace_id=workspace.id,
        type="appointment",
        status="scheduled",
        title="Safety event",
        starts_at=now_utc() + timedelta(hours=1),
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
        requires_consent=True,
        requires_opt_out_check=True,
    )
    return workspace, contact, event, recipient, rule, job


def _register_opt_out(service: OptOutService, workspace: Workspace, contact: Contact, **kwargs) -> OptOutLog:
    return service.register_opt_out(
        workspace_id=workspace.id,
        contact_id=contact.id,
        channel=kwargs.pop("channel", "whatsapp"),
        destination=kwargs.pop("destination", contact.phone),
        scope=kwargs.pop("scope", "reminder"),
        source=kwargs.pop("source", "manual"),
        **kwargs,
    )


def _register_resubscription(service: OptOutService, workspace: Workspace, contact: Contact, **kwargs) -> OptOutLog:
    return service.register_resubscription(
        workspace_id=workspace.id,
        contact_id=contact.id,
        channel=kwargs.pop("channel", "whatsapp"),
        destination=kwargs.pop("destination", contact.phone),
        scope=kwargs.pop("scope", "reminder"),
        source=kwargs.pop("source", "manual"),
        **kwargs,
    )


def _count(db: Session, model) -> int:
    return db.execute(select(func.count()).select_from(model)).scalar_one()


def _block_whatsapp_provider(monkeypatch) -> None:
    def fail_provider_call(*args, **kwargs):
        raise AssertionError("Opt-out safety tests must not call the WhatsApp provider.")

    monkeypatch.setattr(WhatsAppService, "send_text_message", fail_provider_call)
    monkeypatch.setattr(WhatsAppService, "send_template_message", fail_provider_call)


def _payload(message_id: str, body: str) -> dict:
    return {
        "object": "whatsapp_business_account",
        "entry": [
            {
                "changes": [
                    {
                        "value": {
                            "contacts": [{"wa_id": "+15550003999", "profile": {"name": "Safety User"}}],
                            "messages": [
                                {
                                    "id": message_id,
                                    "from": "+15550003999",
                                    "type": "text",
                                    "text": {"body": body},
                                }
                            ],
                        }
                    }
                ]
            }
        ],
    }


def test_opt_out_service_exposes_history_api_without_delivery_methods():
    public_methods = {
        name
        for name in dir(OptOutService)
        if not name.startswith("_") and callable(getattr(OptOutService, name))
    }

    assert {
        "register_opt_out",
        "register_resubscription",
        "get_opt_out_log_by_id",
        "get_opt_out_log_for_workspace",
        "list_opt_out_history",
        "get_latest_opt_out_log",
        "resolve_opt_out_state",
    }.issubset(public_methods)
    assert public_methods.isdisjoint(
        {
            "can_send",
            "is_blocked",
            "authorize_delivery",
            "delivery_allowed",
            "check_delivery",
            "create_outbox",
            "cancel_job",
            "reactivate_job",
        }
    )


def test_legacy_webhook_and_parser_do_not_require_opt_out(monkeypatch):
    engine, testing_session_local = setup_db()

    def fail_opt_out_access(*args, **kwargs):
        raise AssertionError("Legacy flow must not access OptOutService.")

    def override_get_db():
        db = testing_session_local()
        try:
            yield db
        finally:
            db.close()

    monkeypatch.setattr(OptOutService, "resolve_opt_out_state", fail_opt_out_access)
    original_scheduler_enabled = settings.scheduler_enabled
    settings.scheduler_enabled = False
    app.dependency_overrides[get_db] = override_get_db

    try:
        assert ParserService().parse("Me lembre amanha cedo de tomar agua").intent == "create_reminder"

        with TestClient(app) as client:
            first = client.post("/webhook", json=_payload("wamid-optout-safety-1", "Me lembre amanha cedo de tomar agua"))
            second = client.post("/webhook", json=_payload("wamid-optout-safety-2", "sim"))

            assert first.status_code == 200
            assert second.status_code == 200

        with testing_session_local() as db:
            assert _count(db, PendingReminder) == 1
            assert _count(db, Reminder) == 1
            assert _count(db, OptOutLog) == 0
    finally:
        app.dependency_overrides.clear()
        settings.scheduler_enabled = original_scheduler_enabled
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_legacy_scheduler_processes_due_reminder_without_resolving_opt_out(monkeypatch):
    engine, testing_session_local = setup_db()

    def fail_opt_out_access(*args, **kwargs):
        raise AssertionError("Legacy scheduler must not access OptOutService.")

    monkeypatch.setattr(OptOutService, "resolve_opt_out_state", fail_opt_out_access)

    try:
        with testing_session_local() as db:
            workspace = _create_workspace(db)
            contact = _create_contact(db, workspace)
            _register_opt_out(OptOutService(db), workspace, contact, captured_at=AS_OF, effective_at=AS_OF)
            user = _create_user(db)
            reminder = ReminderService(db).create_reminder(
                ReminderCreate(
                    user_id=user.id,
                    description="legacy safety reminder",
                    remind_at=now_utc() - timedelta(minutes=1),
                )
            )
            reminder_id = reminder.id

        monkeypatch.setattr(settings, "whatsapp_allow_freeform_outside_window", True)
        assert SchedulerService(session_factory=testing_session_local).process_due_reminders() == 1

        with testing_session_local() as db:
            reminder = db.get(Reminder, reminder_id)
            assert reminder.status == "sent"
            assert _count(db, OptOutLog) == 1
            assert _count(db, OutboundMessage) == 1
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_consent_and_opt_out_histories_remain_independent():
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace = _create_workspace(db)
            contact = _create_contact(db, workspace)
            consent_service = ConsentLogService(db)
            opt_out_service = OptOutService(db)
            consent = consent_service.register_consent(
                workspace_id=workspace.id,
                contact_id=contact.id,
                channel="whatsapp",
                destination=contact.phone,
                consent_type="reminder",
                source="manual",
                metadata={"approved": True},
            )
            opt_out = _register_opt_out(
                opt_out_service,
                workspace,
                contact,
                metadata={"approved": True, "note": "test-only"},
                captured_at=AS_OF,
                effective_at=AS_OF,
            )
            resubscription = _register_resubscription(
                opt_out_service,
                workspace,
                contact,
                captured_at=AS_OF + timedelta(hours=1),
                effective_at=AS_OF + timedelta(hours=1),
            )

            db.refresh(consent)
            assert consent.status == "granted"
            assert _count(db, ConsentLog) == 1
            assert _count(db, OptOutLog) == 2
            assert opt_out.id != resubscription.id
            assert opt_out.metadata_payload == {"approved": True, "note": "test-only"}
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_opt_out_history_does_not_change_existing_reminder_job_or_outbox(monkeypatch):
    _block_whatsapp_provider(monkeypatch)
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace, contact, _event, _recipient, _rule, job = _create_job_dependencies(db)
            user = _create_user(db)
            reminder = Reminder(
                user_id=user.id,
                description="outbox safety reminder",
                remind_at=now_utc() + timedelta(hours=1),
                status="scheduled",
            )
            db.add(reminder)
            db.commit()
            db.refresh(reminder)
            outbox = OutboundMessage(
                user_id=user.id,
                reminder_id=reminder.id,
                phone_number=user.phone_number,
                channel="whatsapp",
                message_type="text",
                body="test-only",
                status="pending",
                idempotency_key="optout-safety-existing-outbox",
            )
            db.add(outbox)
            db.commit()
            db.refresh(outbox)
            job_snapshot = (
                job.status,
                job.locked_at,
                job.locked_by,
                job.attempt_count,
                job.next_attempt_at,
                job.outbound_message_id,
            )
            outbox_snapshot = (outbox.status, outbox.attempt_count, outbox.next_attempt_at, outbox.idempotency_key)
            service = OptOutService(db)

            _register_opt_out(service, workspace, contact, captured_at=AS_OF, effective_at=AS_OF)
            _register_resubscription(
                service,
                workspace,
                contact,
                captured_at=AS_OF + timedelta(hours=1),
                effective_at=AS_OF + timedelta(hours=1),
            )
            assert service.resolve_opt_out_state(
                workspace_id=workspace.id,
                contact_id=contact.id,
                channel="whatsapp",
                destination=contact.phone,
                scope="reminder",
                as_of=AS_OF + timedelta(hours=1),
            ) == OptOutState.RESUBSCRIBED

            db.refresh(job)
            db.refresh(outbox)
            assert (
                job.status,
                job.locked_at,
                job.locked_by,
                job.attempt_count,
                job.next_attempt_at,
                job.outbound_message_id,
            ) == job_snapshot
            assert (outbox.status, outbox.attempt_count, outbox.next_attempt_at, outbox.idempotency_key) == outbox_snapshot
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


@pytest.mark.parametrize("channel", ["whatsapp", "sms", "email", "voice", "in_app"])
def test_every_supported_channel_records_history_without_provider_calls(monkeypatch, channel: str):
    _block_whatsapp_provider(monkeypatch)
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace = _create_workspace(db)
            contact = _create_contact(db, workspace)
            service = OptOutService(db)
            _register_opt_out(
                service,
                workspace,
                contact,
                channel=channel,
                destination=f"{channel}-destination",
                source="webhook",
                captured_at=AS_OF,
                effective_at=AS_OF,
            )

            assert _count(db, OptOutLog) == 1
            assert _count(db, OutboundMessage) == 0
            assert _count(db, ReminderJob) == 0
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_append_only_reads_and_resolution_preserve_audit_fields():
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace = _create_workspace(db)
            contact = _create_contact(db, workspace)
            service = OptOutService(db)
            first = _register_opt_out(
                service,
                workspace,
                contact,
                reason="first-test-reason",
                source_reference="message-fake-001",
                metadata={"note": "first"},
                captured_at=AS_OF - timedelta(hours=2),
                effective_at=AS_OF - timedelta(hours=2),
            )
            original_updated_at = first.updated_at
            second = _register_resubscription(
                service,
                workspace,
                contact,
                source_reference="message-fake-001",
                captured_at=AS_OF - timedelta(hours=1),
                effective_at=AS_OF - timedelta(hours=1),
            )
            third = _register_opt_out(
                service,
                workspace,
                contact,
                captured_at=AS_OF,
                effective_at=AS_OF,
            )

            history = service.list_opt_out_history(
                workspace_id=workspace.id,
                contact_id=contact.id,
                channel="whatsapp",
                destination=contact.phone,
                scope="reminder",
            )
            service.get_latest_opt_out_log(
                workspace_id=workspace.id,
                contact_id=contact.id,
                channel="whatsapp",
                destination=contact.phone,
                scope="reminder",
                as_of=AS_OF,
            )
            assert service.resolve_opt_out_state(
                workspace_id=workspace.id,
                contact_id=contact.id,
                channel="whatsapp",
                destination=contact.phone,
                scope="reminder",
                as_of=AS_OF,
            ) == OptOutState.OPTED_OUT

            db.refresh(first)
            assert history == [third, second, first]
            assert len({item.id for item in history}) == 3
            assert first.reason == "first-test-reason"
            assert first.source_reference == "message-fake-001"
            assert first.metadata_payload == {"note": "first"}
            assert first.updated_at == original_updated_at
            assert _count(db, OptOutLog) == 3
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_temporal_resolution_is_exact_scope_read_only_and_conservative_on_ties():
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace = _create_workspace(db)
            contact = _create_contact(db, workspace)
            service = OptOutService(db)
            _register_opt_out(service, workspace, contact, scope="all", captured_at=AS_OF, effective_at=AS_OF)
            _register_resubscription(
                service,
                workspace,
                contact,
                scope="reminder",
                captured_at=AS_OF,
                effective_at=AS_OF,
            )
            _register_opt_out(
                service,
                workspace,
                contact,
                scope="reminder",
                captured_at=AS_OF,
                effective_at=AS_OF,
            )
            _register_resubscription(
                service,
                workspace,
                contact,
                scope="marketing",
                captured_at=AS_OF + timedelta(hours=1),
                effective_at=AS_OF + timedelta(hours=1),
            )

            assert service.resolve_opt_out_state(
                workspace_id=workspace.id,
                contact_id=contact.id,
                channel="whatsapp",
                destination=contact.phone,
                scope="reminder",
                as_of=AS_OF,
            ) == OptOutState.OPTED_OUT
            assert service.resolve_opt_out_state(
                workspace_id=workspace.id,
                contact_id=contact.id,
                channel="whatsapp",
                destination=contact.phone,
                scope="marketing",
                as_of=AS_OF,
            ) == OptOutState.UNKNOWN
            assert service.resolve_opt_out_state(
                workspace_id=workspace.id,
                contact_id=contact.id,
                channel="whatsapp",
                destination=contact.phone,
                scope="all",
                as_of=AS_OF,
            ) == OptOutState.OPTED_OUT
            assert _count(db, OptOutLog) == 4
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_cross_workspace_history_and_known_ids_stay_isolated():
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace_a = _create_workspace(db, "workspace-safety-a")
            workspace_b = _create_workspace(db, "workspace-safety-b")
            contact_a = _create_contact(db, workspace_a, "+15550003001")
            contact_b = _create_contact(db, workspace_b, "+15550003001")
            service = OptOutService(db)
            log_a = _register_opt_out(service, workspace_a, contact_a, captured_at=AS_OF, effective_at=AS_OF)
            _register_opt_out(service, workspace_b, contact_b, captured_at=AS_OF, effective_at=AS_OF)

            assert service.get_opt_out_log_for_workspace(log_a.id, workspace_b.id) is None
            assert service.resolve_opt_out_state(
                workspace_id=workspace_a.id,
                contact_id=contact_a.id,
                channel="whatsapp",
                destination=contact_a.phone,
                scope="reminder",
                as_of=AS_OF,
            ) == OptOutState.OPTED_OUT
            assert service.resolve_opt_out_state(
                workspace_id=workspace_b.id,
                contact_id=contact_b.id,
                channel="whatsapp",
                destination=contact_b.phone,
                scope="reminder",
                as_of=AS_OF,
            ) == OptOutState.OPTED_OUT
            with pytest.raises(ValueError, match="Contact must belong to the opt-out workspace."):
                service.get_latest_opt_out_log(
                    workspace_id=workspace_b.id,
                    contact_id=contact_a.id,
                    channel="whatsapp",
                    destination=contact_a.phone,
                    scope="reminder",
                    as_of=AS_OF,
                )
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_unknown_all_and_delivery_like_values_do_not_create_authorization_artifacts(monkeypatch):
    _block_whatsapp_provider(monkeypatch)
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace = _create_workspace(db)
            contact = _create_contact(db, workspace)
            service = OptOutService(db)
            _register_opt_out(
                service,
                workspace,
                contact,
                scope="all",
                source="manual",
                metadata={"approved": True, "note": "test-only"},
                reason="approved",
                captured_at=AS_OF,
                effective_at=AS_OF,
            )

            assert service.resolve_opt_out_state(
                workspace_id=workspace.id,
                contact_id=contact.id,
                channel="whatsapp",
                destination=contact.phone,
                scope="reminder",
                as_of=AS_OF,
            ) == OptOutState.UNKNOWN
            assert _count(db, OutboundMessage) == 0
            assert _count(db, ReminderJob) == 0
            assert _count(db, ConsentLog) == 0
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()
