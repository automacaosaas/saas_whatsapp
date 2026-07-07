from datetime import timedelta

import pytest
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

import app.models  # noqa: F401
from app.core.config import settings
from app.core.database import Base
from app.models.contact import Contact
from app.models.event import Event
from app.models.notification_recipient import NotificationRecipient
from app.models.outbound_message import OutboundMessage
from app.models.pending_reminder import PendingReminder
from app.models.reminder import Reminder
from app.models.user import User
from app.models.workspace import Workspace
from app.schemas.reminder import PendingReminderCreate, ReminderCreate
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


def _create_contact(db: Session, workspace: Workspace, phone: str = "5511999999999") -> Contact:
    contact = Contact(
        workspace_id=workspace.id,
        name="Maria",
        phone=phone,
        kind="self",
    )
    db.add(contact)
    db.commit()
    db.refresh(contact)
    return contact


def _create_user(db: Session, whatsapp_id: str = "5511888888888") -> User:
    user = User(whatsapp_id=whatsapp_id, phone_number=whatsapp_id, name="Maria")
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def _create_event(db: Session, workspace: Workspace, **kwargs) -> Event:
    return EventService(db).create_event(
        workspace_id=workspace.id,
        type=kwargs.pop("type", "appointment"),
        status=kwargs.pop("status", "scheduled"),
        title=kwargs.pop("title", "Consulta"),
        starts_at=kwargs.pop("starts_at", now_utc() + timedelta(hours=1)),
        **kwargs,
    )


def _create_recipient(
    service: NotificationRecipientService,
    workspace: Workspace,
    event: Event,
    **kwargs,
) -> NotificationRecipient:
    return service.create_recipient(
        workspace_id=workspace.id,
        event_id=event.id,
        role=kwargs.pop("role", "patient"),
        channel=kwargs.pop("channel", "whatsapp"),
        status=kwargs.pop("status", "active"),
        requires_response=kwargs.pop("requires_response", True),
        response_status=kwargs.pop("response_status", "awaiting_response"),
        **kwargs,
    )


def _count(db: Session, model) -> int:
    return db.execute(select(func.count()).select_from(model)).scalar_one()


def test_create_minimum_recipient_with_service():
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace = _create_workspace(db)
            event = _create_event(db, workspace)
            service = NotificationRecipientService(db)

            recipient = _create_recipient(service, workspace, event)

            assert recipient.id is not None
            assert recipient.workspace_id == workspace.id
            assert recipient.event_id == event.id
            assert recipient.role == "patient"
            assert recipient.channel == "whatsapp"
            assert recipient.status == "active"
            assert recipient.requires_response is True
            assert recipient.response_status == "awaiting_response"
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_create_recipient_with_contact_in_same_workspace():
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace = _create_workspace(db)
            event = _create_event(db, workspace)
            contact = _create_contact(db, workspace)
            service = NotificationRecipientService(db)

            recipient = _create_recipient(service, workspace, event, contact_id=contact.id)

            assert recipient.contact_id == contact.id
            assert recipient.contact.workspace_id == workspace.id
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_create_recipient_rejects_event_from_another_workspace():
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace_a = _create_workspace(db, "Workspace A")
            workspace_b = _create_workspace(db, "Workspace B")
            event_a = _create_event(db, workspace_a)
            service = NotificationRecipientService(db)

            with pytest.raises(ValueError, match="Event must belong"):
                _create_recipient(service, workspace_b, event_a)

            assert _count(db, NotificationRecipient) == 0
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_create_recipient_rejects_contact_from_another_workspace():
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace_a = _create_workspace(db, "Workspace A")
            workspace_b = _create_workspace(db, "Workspace B")
            event_a = _create_event(db, workspace_a)
            contact_b = _create_contact(db, workspace_b)
            service = NotificationRecipientService(db)

            with pytest.raises(ValueError, match="Contact must belong"):
                _create_recipient(service, workspace_a, event_a, contact_id=contact_b.id)

            assert _count(db, NotificationRecipient) == 0
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_get_recipient_for_workspace_enforces_workspace_isolation():
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace_a = _create_workspace(db, "Workspace A")
            workspace_b = _create_workspace(db, "Workspace B")
            event_a = _create_event(db, workspace_a)
            service = NotificationRecipientService(db)
            recipient = _create_recipient(service, workspace_a, event_a)

            assert service.get_recipient_by_id(recipient.id).id == recipient.id
            assert service.get_recipient_for_workspace(recipient.id, workspace_a.id).id == recipient.id
            assert service.get_recipient_for_workspace(recipient.id, workspace_b.id) is None
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_list_recipients_for_event_returns_only_event_recipients():
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace = _create_workspace(db)
            event_a = _create_event(db, workspace, title="Evento A")
            event_b = _create_event(db, workspace, title="Evento B")
            service = NotificationRecipientService(db)
            recipient_a = _create_recipient(service, workspace, event_a, role="patient")
            _create_recipient(service, workspace, event_b, role="reception")

            recipients = service.list_recipients_for_event(workspace.id, event_a.id)

            assert [recipient.id for recipient in recipients] == [recipient_a.id]
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_list_recipients_for_event_rejects_event_from_another_workspace():
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace_a = _create_workspace(db, "Workspace A")
            workspace_b = _create_workspace(db, "Workspace B")
            event_a = _create_event(db, workspace_a)
            service = NotificationRecipientService(db)

            with pytest.raises(ValueError, match="Event must belong"):
                service.list_recipients_for_event(workspace_b.id, event_a.id)
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_list_recipients_for_workspace_returns_only_workspace_recipients():
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace_a = _create_workspace(db, "Workspace A")
            workspace_b = _create_workspace(db, "Workspace B")
            event_a = _create_event(db, workspace_a)
            event_b = _create_event(db, workspace_b)
            service = NotificationRecipientService(db)
            recipient_a = _create_recipient(service, workspace_a, event_a)
            _create_recipient(service, workspace_b, event_b)

            recipients = service.list_recipients_for_workspace(workspace_a.id)

            assert [recipient.id for recipient in recipients] == [recipient_a.id]
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_list_active_recipients_for_event_filters_non_active_statuses():
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace = _create_workspace(db)
            event = _create_event(db, workspace)
            service = NotificationRecipientService(db)
            active = _create_recipient(service, workspace, event, role="patient", status="active", priority=1)
            _create_recipient(service, workspace, event, role="reception", status="paused", priority=2)
            _create_recipient(service, workspace, event, role="responsible", status="cancelled", priority=3)

            recipients = service.list_active_recipients_for_event(workspace.id, event.id)

            assert [recipient.id for recipient in recipients] == [active.id]
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_update_recipient_status_within_workspace_only():
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace_a = _create_workspace(db, "Workspace A")
            workspace_b = _create_workspace(db, "Workspace B")
            event_a = _create_event(db, workspace_a)
            service = NotificationRecipientService(db)
            recipient = _create_recipient(service, workspace_a, event_a)

            wrong_workspace_result = service.update_recipient_status(recipient.id, workspace_b.id, "cancelled")
            updated = service.update_recipient_status(recipient.id, workspace_a.id, "paused")

            assert wrong_workspace_result is None
            assert updated is not None
            assert updated.status == "paused"
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_update_recipient_response_status_within_workspace_only():
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace_a = _create_workspace(db, "Workspace A")
            workspace_b = _create_workspace(db, "Workspace B")
            event_a = _create_event(db, workspace_a)
            service = NotificationRecipientService(db)
            recipient = _create_recipient(service, workspace_a, event_a)

            wrong_workspace_result = service.update_recipient_response_status(recipient.id, workspace_b.id, "confirmed")
            updated = service.update_recipient_response_status(recipient.id, workspace_a.id, "confirmed")

            assert wrong_workspace_result is None
            assert updated is not None
            assert updated.response_status == "confirmed"
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


@pytest.mark.parametrize(
    ("field", "value", "match"),
    [
        ("role", "invalid", "Invalid notification recipient role"),
        ("channel", "push", "Invalid notification recipient channel"),
        ("status", "scheduled", "Invalid notification recipient status"),
        ("response_status", "maybe", "Invalid notification recipient response status"),
    ],
)
def test_create_recipient_rejects_invalid_values(field: str, value: str, match: str):
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace = _create_workspace(db)
            event = _create_event(db, workspace)
            service = NotificationRecipientService(db)
            values = {
                "role": "patient",
                "channel": "whatsapp",
                "status": "active",
                "response_status": "awaiting_response",
            }
            values[field] = value

            with pytest.raises(ValueError, match=match):
                _create_recipient(service, workspace, event, **values)

            assert _count(db, NotificationRecipient) == 0
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_update_recipient_status_rejects_invalid_status():
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace = _create_workspace(db)
            event = _create_event(db, workspace)
            service = NotificationRecipientService(db)
            recipient = _create_recipient(service, workspace, event)

            with pytest.raises(ValueError, match="Invalid notification recipient status"):
                service.update_recipient_status(recipient.id, workspace.id, "scheduled")
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_update_recipient_response_status_rejects_invalid_response_status():
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace = _create_workspace(db)
            event = _create_event(db, workspace)
            service = NotificationRecipientService(db)
            recipient = _create_recipient(service, workspace, event)

            with pytest.raises(ValueError, match="Invalid notification recipient response status"):
                service.update_recipient_response_status(recipient.id, workspace.id, "maybe")
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_destination_does_not_create_outbox_or_call_provider():
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace = _create_workspace(db)
            event = _create_event(db, workspace)
            service = NotificationRecipientService(db)

            recipient = _create_recipient(service, workspace, event, destination="5511999999999")

            assert recipient.destination == "5511999999999"
            assert _count(db, OutboundMessage) == 0
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_recipient_service_does_not_create_legacy_reminder():
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace = _create_workspace(db)
            event = _create_event(db, workspace)
            service = NotificationRecipientService(db)

            _create_recipient(service, workspace, event)

            assert _count(db, NotificationRecipient) == 1
            assert _count(db, Reminder) == 0
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_legacy_reminder_creation_does_not_create_notification_recipient():
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            user = _create_user(db)

            ReminderService(db).create_reminder(
                ReminderCreate(
                    user_id=user.id,
                    description="pagar conta",
                    remind_at=now_utc() + timedelta(days=1),
                )
            )

            assert _count(db, Reminder) == 1
            assert _count(db, NotificationRecipient) == 0
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_pending_confirmation_does_not_create_notification_recipient():
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            user = _create_user(db)
            reminder_service = ReminderService(db)
            pending = reminder_service.create_pending_reminder(
                PendingReminderCreate(
                    user_id=user.id,
                    description="tomar remedio",
                    pending_date=now_utc().date(),
                    pending_time="09:00",
                    state=ReminderService.STATE_AWAITING_CONFIRMATION,
                    original_message="Me lembre hoje as 9h de tomar remedio",
                )
            )

            reminder_service.confirm_pending_reminder(pending)

            assert _count(db, PendingReminder) == 1
            assert _count(db, Reminder) == 1
            assert _count(db, NotificationRecipient) == 0
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_scheduler_ignores_notification_recipient_service_records(monkeypatch):
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace = _create_workspace(db)
            event = _create_event(db, workspace, starts_at=now_utc() - timedelta(minutes=5))
            service = NotificationRecipientService(db)
            _create_recipient(service, workspace, event)

        monkeypatch.setattr(settings, "whatsapp_allow_freeform_outside_window", True)
        processed = SchedulerService(session_factory=testing_session_local).process_due_reminders()

        with testing_session_local() as db:
            assert processed == 0
            assert _count(db, NotificationRecipient) == 1
            assert _count(db, Reminder) == 0
            assert _count(db, OutboundMessage) == 0
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()
