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
from app.models.outbound_message import OutboundMessage
from app.models.pending_reminder import PendingReminder
from app.models.reminder import Reminder
from app.models.reminder_job import ReminderJob
from app.models.reminder_rule import ReminderRule
from app.models.user import User
from app.models.workspace import Workspace
from app.schemas.reminder import ReminderCreate
from app.services.consent_log_service import ConsentLogService, ConsentState
from app.services.event_service import EventService
from app.services.notification_recipient_service import NotificationRecipientService
from app.services.reminder_job_service import ReminderJobService
from app.services.reminder_rule_service import ReminderRuleService
from app.services.reminder_service import ReminderService
from app.services.scheduler_service import SchedulerService
from app.services.whatsapp_service import WhatsAppService
from app.utils.datetime_utils import now_utc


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


def _create_workspace(db: Session, name: str = "Workspace pessoal") -> Workspace:
    workspace = Workspace(name=name, type="personal")
    db.add(workspace)
    db.commit()
    db.refresh(workspace)
    return workspace


def _create_contact(db: Session, workspace: Workspace, phone: str = "550000000001") -> Contact:
    contact = Contact(
        workspace_id=workspace.id,
        name="Contato de teste",
        phone=phone,
        email="contato@example.com",
        kind="client",
    )
    db.add(contact)
    db.commit()
    db.refresh(contact)
    return contact


def _create_user(db: Session, whatsapp_id: str = "5511999999999") -> User:
    user = User(whatsapp_id=whatsapp_id, phone_number=whatsapp_id, name="Maria")
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def _create_job_dependencies(db: Session):
    workspace = _create_workspace(db)
    event = EventService(db).create_event(
        workspace_id=workspace.id,
        type="appointment",
        status="scheduled",
        title="Consulta",
        starts_at=now_utc() + timedelta(hours=1),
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
        requires_template_approval=True,
    )
    return workspace, event, recipient, rule, job


def _count(db: Session, model) -> int:
    return db.execute(select(func.count()).select_from(model)).scalar_one()


def _register_consent(service: ConsentLogService, workspace: Workspace, contact: Contact, **kwargs) -> ConsentLog:
    return service.register_consent(
        workspace_id=workspace.id,
        contact_id=contact.id,
        channel=kwargs.pop("channel", "whatsapp"),
        destination=kwargs.pop("destination", contact.phone),
        consent_type=kwargs.pop("consent_type", "reminder"),
        source=kwargs.pop("source", "manual"),
        **kwargs,
    )


def _register_revocation(service: ConsentLogService, workspace: Workspace, contact: Contact, **kwargs) -> ConsentLog:
    return service.register_revocation(
        workspace_id=workspace.id,
        contact_id=contact.id,
        channel=kwargs.pop("channel", "whatsapp"),
        destination=kwargs.pop("destination", contact.phone),
        consent_type=kwargs.pop("consent_type", "reminder"),
        source=kwargs.pop("source", "manual"),
        **kwargs,
    )


def _block_whatsapp_provider(monkeypatch) -> None:
    def fail_provider_call(*args, **kwargs):
        raise AssertionError("ConsentLogService must not call the WhatsApp provider.")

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
                            "contacts": [{"wa_id": "5511999999999", "profile": {"name": "Maria"}}],
                            "messages": [
                                {
                                    "id": message_id,
                                    "from": "5511999999999",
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


def test_consent_operations_never_create_delivery_artifacts_or_call_provider(monkeypatch):
    _block_whatsapp_provider(monkeypatch)
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace = _create_workspace(db)
            contact = _create_contact(db, workspace)
            service = ConsentLogService(db)

            grant = _register_consent(
                service,
                workspace,
                contact,
                source="whatsapp_reply",
                source_reference="test-wa-message",
                metadata={"approved": True},
            )
            _register_revocation(service, workspace, contact, source="whatsapp_reply")
            service.get_consent_log_by_id(grant.id)
            service.get_consent_log_for_workspace(grant.id, workspace.id)
            service.list_consent_history(
                workspace_id=workspace.id,
                contact_id=contact.id,
                channel="whatsapp",
                destination=contact.phone,
            )
            service.get_latest_consent_log(
                workspace_id=workspace.id,
                contact_id=contact.id,
                channel="whatsapp",
                destination=contact.phone,
                consent_type="reminder",
            )
            assert service.resolve_consent_state(
                workspace_id=workspace.id,
                contact_id=contact.id,
                channel="whatsapp",
                destination=contact.phone,
                consent_type="reminder",
            ) == ConsentState.REVOKED

            assert _count(db, ConsentLog) == 2
            assert _count(db, Reminder) == 0
            assert _count(db, PendingReminder) == 0
            assert _count(db, ReminderJob) == 0
            assert _count(db, OutboundMessage) == 0
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


@pytest.mark.parametrize(
    ("channel", "destination", "consent_type", "source", "metadata"),
    [
        ("whatsapp", "550000000001", "reminder", "manual", {"approved": True}),
        ("sms", "550000000001", "transactional", "api", {"template_approved": True}),
        ("email", "contact@example.com", "confirmation", "web_form", {"delivery_allowed": True}),
    ],
)
def test_consent_values_are_audit_data_not_delivery_authorization(
    monkeypatch,
    channel: str,
    destination: str,
    consent_type: str,
    source: str,
    metadata: dict,
):
    _block_whatsapp_provider(monkeypatch)
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace = _create_workspace(db)
            contact = _create_contact(db, workspace)
            service = ConsentLogService(db)

            _register_consent(
                service,
                workspace,
                contact,
                channel=channel,
                destination=destination,
                consent_type=consent_type,
                source=source,
                source_reference="test-reference",
                metadata=metadata,
            )

            assert service.resolve_consent_state(
                workspace_id=workspace.id,
                contact_id=contact.id,
                channel=channel,
                destination=destination,
                consent_type=consent_type,
            ) == ConsentState.GRANTED
            assert _count(db, OutboundMessage) == 0
            assert _count(db, ReminderJob) == 0
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_consent_state_does_not_mutate_existing_reminder_job_or_outbox(monkeypatch):
    _block_whatsapp_provider(monkeypatch)
    engine, testing_session_local = setup_db()
    as_of = datetime(2026, 7, 11, 12, 0, tzinfo=timezone.utc)

    try:
        with testing_session_local() as db:
            workspace, _event, _recipient, _rule, job = _create_job_dependencies(db)
            contact = _create_contact(db, workspace)
            service = ConsentLogService(db)
            before = (job.status, job.attempt_count, job.locked_at, job.locked_by, job.outbound_message_id)

            _register_consent(service, workspace, contact, captured_at=as_of - timedelta(hours=2))
            _register_revocation(service, workspace, contact, captured_at=as_of - timedelta(hours=1))
            assert service.resolve_consent_state(
                workspace_id=workspace.id,
                contact_id=contact.id,
                channel="whatsapp",
                destination=contact.phone,
                consent_type="reminder",
                as_of=as_of,
            ) == ConsentState.REVOKED

            db.refresh(job)
            assert (job.status, job.attempt_count, job.locked_at, job.locked_by, job.outbound_message_id) == before
            assert _count(db, OutboundMessage) == 0
            assert _count(db, ReminderJob) == 1
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_history_is_append_only_and_queries_preserve_existing_metadata():
    engine, testing_session_local = setup_db()
    as_of = datetime(2026, 7, 11, 12, 0, tzinfo=timezone.utc)

    try:
        with testing_session_local() as db:
            workspace = _create_workspace(db)
            contact = _create_contact(db, workspace)
            service = ConsentLogService(db)
            first = _register_consent(
                service,
                workspace,
                contact,
                captured_at=as_of - timedelta(hours=3),
                metadata={"source": "first"},
            )
            second = _register_revocation(
                service,
                workspace,
                contact,
                captured_at=as_of - timedelta(hours=2),
                metadata={"source": "revoke"},
            )
            third = _register_consent(
                service,
                workspace,
                contact,
                captured_at=as_of - timedelta(hours=1),
                metadata={"source": "regrant"},
            )
            before_ids = [first.id, second.id, third.id]

            history = service.list_consent_history(
                workspace_id=workspace.id,
                contact_id=contact.id,
                channel="whatsapp",
                destination=contact.phone,
                consent_type="reminder",
            )
            service.get_latest_consent_log(
                workspace_id=workspace.id,
                contact_id=contact.id,
                channel="whatsapp",
                destination=contact.phone,
                consent_type="reminder",
                as_of=as_of,
            )
            assert service.resolve_consent_state(
                workspace_id=workspace.id,
                contact_id=contact.id,
                channel="whatsapp",
                destination=contact.phone,
                consent_type="reminder",
                as_of=as_of,
            ) == ConsentState.GRANTED

            assert [item.id for item in history] == [third.id, second.id, first.id]
            assert _count(db, ConsentLog) == 3
            assert db.get(ConsentLog, first.id).metadata_payload == {"source": "first"}
            assert [item.id for item in db.execute(select(ConsentLog).order_by(ConsentLog.id)).scalars()] == before_ids
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_expiration_is_derived_read_only_and_deterministic():
    engine, testing_session_local = setup_db()
    captured_at = datetime(2026, 7, 11, 10, 0, tzinfo=timezone.utc)
    expires_at = datetime(2026, 7, 11, 12, 0, tzinfo=timezone.utc)

    try:
        with testing_session_local() as db:
            workspace = _create_workspace(db)
            contact = _create_contact(db, workspace)
            service = ConsentLogService(db)
            consent_log = _register_consent(
                service,
                workspace,
                contact,
                captured_at=captured_at,
                expires_at=expires_at,
            )
            snapshot = (consent_log.status, consent_log.expires_at, consent_log.updated_at, _count(db, ConsentLog))

            assert service.resolve_consent_state(
                workspace_id=workspace.id,
                contact_id=contact.id,
                channel="whatsapp",
                destination=contact.phone,
                consent_type="reminder",
                as_of=expires_at - timedelta(seconds=1),
            ) == ConsentState.GRANTED
            assert service.resolve_consent_state(
                workspace_id=workspace.id,
                contact_id=contact.id,
                channel="whatsapp",
                destination=contact.phone,
                consent_type="reminder",
                as_of=expires_at,
            ) == ConsentState.EXPIRED

            db.refresh(consent_log)
            assert (consent_log.status, consent_log.expires_at, consent_log.updated_at, _count(db, ConsentLog)) == snapshot
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_temporal_resolution_handles_unknown_future_revocation_and_regrant():
    engine, testing_session_local = setup_db()
    t1 = datetime(2026, 7, 11, 9, 0, tzinfo=timezone.utc)
    t2 = datetime(2026, 7, 11, 10, 0, tzinfo=timezone.utc)
    t3 = datetime(2026, 7, 11, 11, 0, tzinfo=timezone.utc)

    try:
        with testing_session_local() as db:
            workspace = _create_workspace(db)
            contact = _create_contact(db, workspace)
            service = ConsentLogService(db)

            assert service.resolve_consent_state(
                workspace_id=workspace.id,
                contact_id=contact.id,
                channel="whatsapp",
                destination=contact.phone,
                consent_type="reminder",
                as_of=t1,
            ) == ConsentState.UNKNOWN

            _register_consent(service, workspace, contact, captured_at=t1)
            _register_revocation(service, workspace, contact, captured_at=t2)
            _register_consent(service, workspace, contact, captured_at=t3)

            assert service.resolve_consent_state(
                workspace_id=workspace.id,
                contact_id=contact.id,
                channel="whatsapp",
                destination=contact.phone,
                consent_type="reminder",
                as_of=t1 + timedelta(minutes=1),
            ) == ConsentState.GRANTED
            assert service.resolve_consent_state(
                workspace_id=workspace.id,
                contact_id=contact.id,
                channel="whatsapp",
                destination=contact.phone,
                consent_type="reminder",
                as_of=t2 + timedelta(minutes=1),
            ) == ConsentState.REVOKED
            assert service.resolve_consent_state(
                workspace_id=workspace.id,
                contact_id=contact.id,
                channel="whatsapp",
                destination=contact.phone,
                consent_type="reminder",
                as_of=t3 + timedelta(minutes=1),
            ) == ConsentState.GRANTED
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_same_timestamp_revocation_precedes_grant_without_writing_extra_history():
    engine, testing_session_local = setup_db()
    captured_at = datetime(2026, 7, 11, 12, 0, tzinfo=timezone.utc)

    try:
        with testing_session_local() as db:
            workspace = _create_workspace(db)
            contact = _create_contact(db, workspace)
            service = ConsentLogService(db)
            _register_consent(service, workspace, contact, captured_at=captured_at)
            _register_revocation(service, workspace, contact, captured_at=captured_at)

            assert service.resolve_consent_state(
                workspace_id=workspace.id,
                contact_id=contact.id,
                channel="whatsapp",
                destination=contact.phone,
                consent_type="reminder",
                as_of=captured_at,
            ) == ConsentState.REVOKED
            assert _count(db, ConsentLog) == 2
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_cross_workspace_reads_and_scope_resolution_never_leak_consent():
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace_a = _create_workspace(db, "Workspace A")
            workspace_b = _create_workspace(db, "Workspace B")
            contact_a = _create_contact(db, workspace_a, "550000000001")
            contact_b = _create_contact(db, workspace_b, "550000000001")
            service = ConsentLogService(db)
            granted_a = _register_consent(service, workspace_a, contact_a)
            _register_revocation(service, workspace_b, contact_b)

            assert service.get_consent_log_for_workspace(granted_a.id, workspace_b.id) is None
            assert service.list_consent_history(
                workspace_id=workspace_b.id,
                contact_id=contact_b.id,
                channel="whatsapp",
                destination=contact_b.phone,
            ) == [service.get_latest_consent_log(
                workspace_id=workspace_b.id,
                contact_id=contact_b.id,
                channel="whatsapp",
                destination=contact_b.phone,
                consent_type="reminder",
            )]
            assert service.resolve_consent_state(
                workspace_id=workspace_a.id,
                contact_id=contact_a.id,
                channel="whatsapp",
                destination=contact_a.phone,
                consent_type="reminder",
            ) == ConsentState.GRANTED

            with pytest.raises(ValueError, match="Contact must belong to the consent workspace."):
                service.get_latest_consent_log(
                    workspace_id=workspace_b.id,
                    contact_id=contact_a.id,
                    channel="whatsapp",
                    destination=contact_a.phone,
                    consent_type="reminder",
                )
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


@pytest.mark.parametrize(
    ("channel", "destination", "consent_type"),
    [
        ("sms", "550000000001", "reminder"),
        ("whatsapp", "550000000099", "reminder"),
        ("whatsapp", "550000000001", "marketing"),
    ],
)
def test_revocations_in_other_scopes_do_not_change_target_scope(
    channel: str,
    destination: str,
    consent_type: str,
):
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace = _create_workspace(db)
            contact = _create_contact(db, workspace)
            service = ConsentLogService(db)
            _register_consent(service, workspace, contact)
            _register_revocation(
                service,
                workspace,
                contact,
                channel=channel,
                destination=destination,
                consent_type=consent_type,
            )

            assert service.resolve_consent_state(
                workspace_id=workspace.id,
                contact_id=contact.id,
                channel="whatsapp",
                destination=contact.phone,
                consent_type="reminder",
            ) == ConsentState.GRANTED
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_legacy_reminder_and_pending_confirmation_do_not_create_consent_logs():
    engine, testing_session_local = setup_db()

    def override_get_db():
        db = testing_session_local()
        try:
            yield db
        finally:
            db.close()

    original_scheduler_enabled = settings.scheduler_enabled
    settings.scheduler_enabled = False
    app.dependency_overrides[get_db] = override_get_db

    try:
        with TestClient(app) as client:
            first = client.post("/webhook", json=_payload("wamid-consent-safety-1", "Me lembre amanha cedo de tomar o remedio"))
            second = client.post("/webhook", json=_payload("wamid-consent-safety-2", "sim"))

            assert first.status_code == 200
            assert second.status_code == 200

        with testing_session_local() as db:
            assert _count(db, PendingReminder) == 1
            assert _count(db, Reminder) == 1
            assert _count(db, ConsentLog) == 0
    finally:
        app.dependency_overrides.clear()
        settings.scheduler_enabled = original_scheduler_enabled
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_legacy_scheduler_ignores_consent_history_and_processes_due_reminder(monkeypatch):
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace = _create_workspace(db)
            contact = _create_contact(db, workspace)
            _register_revocation(ConsentLogService(db), workspace, contact)
            user = _create_user(db)
            reminder = ReminderService(db).create_reminder(
                ReminderCreate(
                    user_id=user.id,
                    description="tomar remedio",
                    remind_at=now_utc() - timedelta(minutes=1),
                )
            )
            reminder_id = reminder.id

        monkeypatch.setattr(settings, "whatsapp_allow_freeform_outside_window", True)
        assert SchedulerService(session_factory=testing_session_local).process_due_reminders() == 1

        with testing_session_local() as db:
            reminder = db.get(Reminder, reminder_id)
            assert reminder.status == "sent"
            assert _count(db, ConsentLog) == 1
            assert _count(db, OutboundMessage) == 1
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()
