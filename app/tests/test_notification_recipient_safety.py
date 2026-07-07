from datetime import timedelta

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

import app.models  # noqa: F401
from app.core.config import settings
from app.core.database import Base, get_db
from app.main import app
from app.models.event import Event
from app.models.notification_recipient import NotificationRecipient
from app.models.outbound_message import OutboundMessage
from app.models.pending_reminder import PendingReminder
from app.models.reminder import Reminder
from app.models.user import User
from app.models.workspace import Workspace
from app.schemas.reminder import ReminderCreate
from app.services.event_service import EventService
from app.services.notification_recipient_service import NotificationRecipientService
from app.services.reminder_service import ReminderService
from app.services.scheduler_service import SchedulerService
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


def _create_event(db: Session, workspace: Workspace, **kwargs) -> Event:
    return EventService(db).create_event(
        workspace_id=workspace.id,
        type=kwargs.pop("type", "appointment"),
        status=kwargs.pop("status", "scheduled"),
        title=kwargs.pop("title", "Consulta"),
        starts_at=kwargs.pop("starts_at", now_utc() + timedelta(hours=1)),
        **kwargs,
    )


def _create_user(db: Session, whatsapp_id: str = "5511999999999") -> User:
    user = User(whatsapp_id=whatsapp_id, phone_number=whatsapp_id, name="Maria")
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def _create_recipient(
    db: Session,
    workspace: Workspace,
    event: Event,
    **kwargs,
) -> NotificationRecipient:
    recipient = NotificationRecipientService(db).create_recipient(
        workspace_id=workspace.id,
        event_id=event.id,
        role=kwargs.pop("role", "patient"),
        channel=kwargs.pop("channel", "whatsapp"),
        status=kwargs.pop("status", "active"),
        requires_response=kwargs.pop("requires_response", True),
        response_status=kwargs.pop("response_status", "awaiting_response"),
        **kwargs,
    )
    return recipient


def _payload(message_id: str, body: str, wa_id: str = "5511999999999") -> dict:
    return {
        "object": "whatsapp_business_account",
        "entry": [
            {
                "changes": [
                    {
                        "value": {
                            "contacts": [{"wa_id": wa_id, "profile": {"name": "Maria"}}],
                            "messages": [
                                {
                                    "id": message_id,
                                    "from": wa_id,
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


def _count(db: Session, model) -> int:
    return db.execute(select(func.count()).select_from(model)).scalar_one()


def test_recipient_creation_and_updates_do_not_create_outbox_or_reminder():
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace = _create_workspace(db)
            event = _create_event(db, workspace)
            service = NotificationRecipientService(db)

            recipient = _create_recipient(db, workspace, event, destination="5511999999999")
            service.update_recipient_status(recipient.id, workspace.id, "paused")
            service.update_recipient_response_status(recipient.id, workspace.id, "confirmed")

            assert _count(db, NotificationRecipient) == 1
            assert _count(db, OutboundMessage) == 0
            assert _count(db, Reminder) == 0
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_scheduler_processes_due_reminder_but_ignores_active_recipient(monkeypatch):
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace = _create_workspace(db)
            event = _create_event(db, workspace, starts_at=now_utc() - timedelta(minutes=10))
            recipient = _create_recipient(db, workspace, event, destination="5511999999999")
            user = _create_user(db)
            reminder = ReminderService(db).create_reminder(
                ReminderCreate(
                    user_id=user.id,
                    description="tomar remedio",
                    remind_at=now_utc() - timedelta(minutes=1),
                )
            )
            recipient_id = recipient.id
            reminder_id = reminder.id

        monkeypatch.setattr(settings, "whatsapp_allow_freeform_outside_window", True)
        processed = SchedulerService(session_factory=testing_session_local).process_due_reminders()

        with testing_session_local() as db:
            saved_recipient = db.execute(select(NotificationRecipient).where(NotificationRecipient.id == recipient_id)).scalar_one()
            saved_reminder = db.execute(select(Reminder).where(Reminder.id == reminder_id)).scalar_one()
            outbox = db.execute(select(OutboundMessage)).scalar_one()

            assert processed == 1
            assert saved_recipient.status == "active"
            assert saved_recipient.last_notified_at is None
            assert saved_reminder.status == "sent"
            assert outbox.reminder_id == reminder_id
            assert _count(db, OutboundMessage) == 1
            assert _count(db, NotificationRecipient) == 1
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_webhook_confirmation_flow_ignores_existing_recipient_and_does_not_create_new_one():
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
        with testing_session_local() as db:
            workspace = _create_workspace(db)
            event = _create_event(db, workspace)
            _create_recipient(db, workspace, event, destination="5511999999999")

        with TestClient(app) as client:
            first = client.post("/webhook", json=_payload("wamid-recipient-safety-1", "Me lembre amanha cedo de tomar o remedio"))
            second = client.post("/webhook", json=_payload("wamid-recipient-safety-2", "sim"))

            assert first.status_code == 200
            assert second.status_code == 200
            assert first.json()["handled"] == 1
            assert second.json()["handled"] == 1

        with testing_session_local() as db:
            assert _count(db, NotificationRecipient) == 1
            assert _count(db, PendingReminder) == 1
            assert _count(db, Reminder) == 1
    finally:
        app.dependency_overrides.clear()
        settings.scheduler_enabled = original_scheduler_enabled
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_webhook_negative_confirmation_does_not_create_recipient():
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
            first = client.post("/webhook", json=_payload("wamid-recipient-safety-3", "Me lembre amanha cedo de tomar o remedio"))
            second = client.post("/webhook", json=_payload("wamid-recipient-safety-4", "nao"))

            assert first.status_code == 200
            assert second.status_code == 200

        with testing_session_local() as db:
            pending = db.execute(select(PendingReminder)).scalar_one()
            assert pending.status == "cancelled"
            assert _count(db, NotificationRecipient) == 0
            assert _count(db, Reminder) == 0
    finally:
        app.dependency_overrides.clear()
        settings.scheduler_enabled = original_scheduler_enabled
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_event_updates_do_not_create_or_mutate_recipients_or_outbox():
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace = _create_workspace(db)
            event_service = EventService(db)
            event = _create_event(db, workspace)
            recipient = _create_recipient(db, workspace, event, destination="5511999999999")

            updated_event = event_service.update_event_status(event.id, workspace.id, "confirmed")
            saved_recipient = db.execute(select(NotificationRecipient).where(NotificationRecipient.id == recipient.id)).scalar_one()

            assert updated_event.status == "confirmed"
            assert saved_recipient.status == "active"
            assert saved_recipient.response_status == "awaiting_response"
            assert saved_recipient.last_notified_at is None
            assert _count(db, OutboundMessage) == 0
            assert _count(db, Reminder) == 0
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_cross_workspace_safety_keeps_recipient_reads_and_updates_scoped():
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace_a = _create_workspace(db, "Workspace A")
            workspace_b = _create_workspace(db, "Workspace B")
            event_a = _create_event(db, workspace_a, title="Evento A")
            event_b = _create_event(db, workspace_b, title="Evento B")
            service = NotificationRecipientService(db)
            recipient_a = _create_recipient(db, workspace_a, event_a, destination="5511111111111")
            recipient_b = _create_recipient(db, workspace_b, event_b, destination="5522222222222")

            assert [recipient.id for recipient in service.list_recipients_for_workspace(workspace_a.id)] == [recipient_a.id]
            assert [recipient.id for recipient in service.list_active_recipients_for_event(workspace_a.id, event_a.id)] == [recipient_a.id]
            assert service.get_recipient_for_workspace(recipient_b.id, workspace_a.id) is None
            assert service.update_recipient_status(recipient_b.id, workspace_a.id, "paused") is None
            assert service.update_recipient_response_status(recipient_b.id, workspace_a.id, "declined") is None

            db.refresh(recipient_b)
            assert recipient_b.status == "active"
            assert recipient_b.response_status == "awaiting_response"
            assert _count(db, OutboundMessage) == 0
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()
