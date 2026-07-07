from datetime import timedelta

import pytest
from sqlalchemy import create_engine, func, inspect, select
from sqlalchemy.exc import IntegrityError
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
    event = EventService(db).create_event(
        workspace_id=workspace.id,
        type=kwargs.pop("type", "appointment"),
        status=kwargs.pop("status", "scheduled"),
        title=kwargs.pop("title", "Consulta"),
        starts_at=kwargs.pop("starts_at", now_utc() + timedelta(hours=1)),
        **kwargs,
    )
    return event


def _create_recipient(db: Session, workspace: Workspace, event: Event, **kwargs) -> NotificationRecipient:
    recipient = NotificationRecipient(
        workspace_id=workspace.id,
        event_id=event.id,
        role=kwargs.pop("role", "patient"),
        channel=kwargs.pop("channel", "whatsapp"),
        status=kwargs.pop("status", "active"),
        requires_response=kwargs.pop("requires_response", True),
        response_status=kwargs.pop("response_status", "awaiting_response"),
        **kwargs,
    )
    db.add(recipient)
    db.commit()
    db.refresh(recipient)
    return recipient


def _count(db: Session, model) -> int:
    return db.execute(select(func.count()).select_from(model)).scalar_one()


def test_notification_recipient_table_has_foundation_columns():
    columns = {column.name for column in inspect(NotificationRecipient).columns}

    assert {
        "id",
        "workspace_id",
        "event_id",
        "contact_id",
        "role",
        "channel",
        "destination",
        "status",
        "priority",
        "requires_response",
        "response_status",
        "last_notified_at",
        "created_at",
        "updated_at",
    }.issubset(columns)


def test_create_minimum_notification_recipient():
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace = _create_workspace(db)
            event = _create_event(db, workspace)

            recipient = _create_recipient(db, workspace, event)

            saved = db.execute(select(NotificationRecipient).where(NotificationRecipient.id == recipient.id)).scalar_one()
            assert saved.workspace_id == workspace.id
            assert saved.event_id == event.id
            assert saved.role == "patient"
            assert saved.channel == "whatsapp"
            assert saved.status == "active"
            assert saved.requires_response is True
            assert saved.response_status == "awaiting_response"
            assert saved.destination is None
            assert saved.created_at is not None
            assert saved.updated_at is not None
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


@pytest.mark.parametrize("missing_field", ["workspace_id", "event_id", "role", "channel", "status", "requires_response", "response_status"])
def test_required_notification_recipient_fields_are_enforced(missing_field: str):
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace = _create_workspace(db)
            event = _create_event(db, workspace)
            values = {
                "workspace_id": workspace.id,
                "event_id": event.id,
                "role": "patient",
                "channel": "whatsapp",
                "status": "active",
                "requires_response": True,
                "response_status": "awaiting_response",
            }
            values[missing_field] = None
            recipient = NotificationRecipient(**values)
            db.add(recipient)

            with pytest.raises(IntegrityError):
                db.commit()
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_contact_is_optional_for_notification_recipient():
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace = _create_workspace(db)
            event = _create_event(db, workspace)

            recipient = _create_recipient(db, workspace, event)

            assert recipient.contact_id is None
            assert recipient.contact is None
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_notification_recipient_can_reference_contact_in_same_workspace():
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace = _create_workspace(db)
            event = _create_event(db, workspace)
            contact = _create_contact(db, workspace)

            recipient = _create_recipient(db, workspace, event, contact_id=contact.id)

            assert recipient.contact_id == contact.id
            assert recipient.contact.id == contact.id
            assert recipient.workspace.id == workspace.id
            assert recipient.event.id == event.id
            assert recipient in contact.notification_recipients
            assert recipient in workspace.notification_recipients
            assert recipient in event.notification_recipients
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_event_can_have_multiple_notification_recipients():
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace = _create_workspace(db)
            event = _create_event(db, workspace)

            patient = _create_recipient(db, workspace, event, role="patient", priority=1)
            reception = _create_recipient(db, workspace, event, role="reception", priority=2, requires_response=False, response_status="not_required")
            responsible = _create_recipient(db, workspace, event, role="responsible", priority=3)

            recipients = db.execute(
                select(NotificationRecipient).where(NotificationRecipient.event_id == event.id).order_by(NotificationRecipient.priority)
            ).scalars().all()
            assert [recipient.id for recipient in recipients] == [patient.id, reception.id, responsible.id]
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_notification_recipient_workspace_relationships_remain_scoped():
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace_a = _create_workspace(db, "Workspace A")
            workspace_b = _create_workspace(db, "Workspace B")
            event_a = _create_event(db, workspace_a, title="Evento A")
            event_b = _create_event(db, workspace_b, title="Evento B")
            recipient_a = _create_recipient(db, workspace_a, event_a)
            _create_recipient(db, workspace_b, event_b, role="reception")

            recipients_a = db.execute(
                select(NotificationRecipient).where(NotificationRecipient.workspace_id == workspace_a.id)
            ).scalars().all()

            assert [recipient.id for recipient in recipients_a] == [recipient_a.id]
            assert recipient_a.workspace_id == recipient_a.event.workspace_id
            assert recipient_a.workspace_id == workspace_a.id
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


@pytest.mark.parametrize(
    ("role", "channel", "status", "response_status"),
    [
        ("primary", "whatsapp", "active", "awaiting_response"),
        ("self", "sms", "paused", "not_required"),
        ("patient", "email", "cancelled", "confirmed"),
        ("client", "voice", "completed", "declined"),
        ("reception", "in_app", "failed", "reschedule_requested"),
        ("caregiver", "whatsapp", "active", "no_response"),
        ("family", "whatsapp", "active", "unknown"),
        ("responsible", "whatsapp", "active", "awaiting_response"),
        ("staff", "whatsapp", "active", "not_required"),
        ("admin", "whatsapp", "active", "not_required"),
        ("observer", "whatsapp", "active", "not_required"),
    ],
)
def test_expected_roles_channels_statuses_and_response_statuses_are_accepted(
    role: str,
    channel: str,
    status: str,
    response_status: str,
):
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace = _create_workspace(db)
            event = _create_event(db, workspace)

            recipient = _create_recipient(
                db,
                workspace,
                event,
                role=role,
                channel=channel,
                status=status,
                requires_response=response_status != "not_required",
                response_status=response_status,
            )

            assert recipient.role == role
            assert recipient.channel == channel
            assert recipient.status == status
            assert recipient.response_status == response_status
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("role", "invalid"),
        ("channel", "push"),
        ("status", "scheduled"),
        ("response_status", "maybe"),
    ],
)
def test_invalid_notification_recipient_values_fail_check_constraints(field: str, value: str):
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace = _create_workspace(db)
            event = _create_event(db, workspace)
            values = {
                "workspace_id": workspace.id,
                "event_id": event.id,
                "role": "patient",
                "channel": "whatsapp",
                "status": "active",
                "requires_response": True,
                "response_status": "awaiting_response",
            }
            values[field] = value
            recipient = NotificationRecipient(**values)
            db.add(recipient)

            with pytest.raises(IntegrityError):
                db.commit()
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_destination_is_optional_and_does_not_create_outbox():
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace = _create_workspace(db)
            event = _create_event(db, workspace)
            without_destination = _create_recipient(db, workspace, event)
            with_destination = _create_recipient(
                db,
                workspace,
                event,
                role="reception",
                destination="5511999999999",
                requires_response=False,
                response_status="not_required",
            )

            assert without_destination.destination is None
            assert with_destination.destination == "5511999999999"
            assert _count(db, OutboundMessage) == 0
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_notification_recipient_foundation_does_not_change_legacy_reminder_flow():
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace = _create_workspace(db)
            event = _create_event(db, workspace)
            _create_recipient(db, workspace, event)
            user = _create_user(db)

            reminder = ReminderService(db).create_reminder(
                ReminderCreate(
                    user_id=user.id,
                    description="tomar agua",
                    remind_at=now_utc() + timedelta(hours=1),
                )
            )

            assert reminder.id is not None
            assert reminder.status == "scheduled"
            assert _count(db, NotificationRecipient) == 1
            assert _count(db, Reminder) == 1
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
            service = ReminderService(db)
            pending = service.create_pending_reminder(
                PendingReminderCreate(
                    user_id=user.id,
                    description="tomar remedio",
                    pending_date=now_utc().date(),
                    pending_time="09:00",
                    state=ReminderService.STATE_AWAITING_CONFIRMATION,
                    original_message="Me lembre hoje as 9h de tomar remedio",
                )
            )

            reminder = service.confirm_pending_reminder(pending)

            assert reminder.id is not None
            assert _count(db, PendingReminder) == 1
            assert _count(db, Reminder) == 1
            assert _count(db, NotificationRecipient) == 0
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_scheduler_ignores_notification_recipient_and_does_not_create_outbox(monkeypatch):
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace = _create_workspace(db)
            event = _create_event(db, workspace, starts_at=now_utc() - timedelta(minutes=5))
            _create_recipient(db, workspace, event)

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
