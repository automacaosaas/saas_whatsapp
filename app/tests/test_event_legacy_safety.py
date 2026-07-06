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
from app.models.outbound_message import OutboundMessage
from app.models.pending_reminder import PendingReminder
from app.models.reminder import Reminder
from app.models.user import User
from app.models.workspace import Workspace
from app.schemas.reminder import PendingReminderCreate, ReminderCreate
from app.services.event_service import EventService
from app.services.reminder_event_compatibility_service import ReminderEventCompatibilityService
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


def _create_user(db: Session, whatsapp_id: str = "5511999999999") -> User:
    user = User(whatsapp_id=whatsapp_id, phone_number=whatsapp_id, name="Maria")
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def _create_workspace(db: Session, name: str = "Workspace pessoal") -> Workspace:
    workspace = Workspace(name=name, type="personal")
    db.add(workspace)
    db.commit()
    db.refresh(workspace)
    return workspace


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


def test_pending_confirmation_does_not_create_event():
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
            assert _count(db, Reminder) == 1
            assert _count(db, PendingReminder) == 1
            assert _count(db, Event) == 0
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_webhook_confirmation_flow_does_not_create_event():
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
            first = client.post("/webhook", json=_payload("wamid-event-safety-1", "Me lembre amanha cedo de tomar o remedio"))
            second = client.post("/webhook", json=_payload("wamid-event-safety-2", "sim"))

            assert first.status_code == 200
            assert second.status_code == 200
            assert first.json()["handled"] == 1
            assert second.json()["handled"] == 1

        with testing_session_local() as db:
            assert _count(db, Reminder) == 1
            assert _count(db, PendingReminder) == 1
            assert _count(db, Event) == 0
    finally:
        app.dependency_overrides.clear()
        settings.scheduler_enabled = original_scheduler_enabled
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_scheduler_processes_due_reminder_but_ignores_due_event(monkeypatch):
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            user = _create_user(db)
            workspace = _create_workspace(db)
            due_event = EventService(db).create_event(
                workspace_id=workspace.id,
                type="personal_reminder",
                status="scheduled",
                title="Evento paralelo vencido",
                starts_at=now_utc() - timedelta(minutes=5),
            )
            reminder = ReminderService(db).create_reminder(
                ReminderCreate(
                    user_id=user.id,
                    description="ligar para a filha",
                    remind_at=now_utc() - timedelta(minutes=1),
                )
            )
            due_event_id = due_event.id
            reminder_id = reminder.id

        monkeypatch.setattr(settings, "whatsapp_allow_freeform_outside_window", True)
        scheduler = SchedulerService(session_factory=testing_session_local)
        processed = scheduler.process_due_reminders()

        with testing_session_local() as db:
            saved_event = db.execute(select(Event).where(Event.id == due_event_id)).scalar_one()
            saved_reminder = db.execute(select(Reminder).where(Reminder.id == reminder_id)).scalar_one()
            outbox = db.execute(select(OutboundMessage)).scalar_one()

            assert processed == 1
            assert saved_event.status == "scheduled"
            assert saved_reminder.status == "sent"
            assert outbox.reminder_id == reminder_id
            assert _count(db, Event) == 1
            assert _count(db, OutboundMessage) == 1
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_event_source_fields_do_not_trigger_outbox_or_reminder_changes(monkeypatch):
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            user = _create_user(db)
            workspace = _create_workspace(db)
            reminder = ReminderService(db).create_reminder(
                ReminderCreate(
                    user_id=user.id,
                    description="tomar agua",
                    remind_at=now_utc() + timedelta(hours=1),
                )
            )
            EventService(db).create_event(
                workspace_id=workspace.id,
                type="personal_reminder",
                status="scheduled",
                title="Evento com origem em reminder",
                starts_at=now_utc() - timedelta(minutes=5),
                source_type="reminder",
                source_id=reminder.id,
            )

        monkeypatch.setattr(settings, "whatsapp_allow_freeform_outside_window", True)
        processed = SchedulerService(session_factory=testing_session_local).process_due_reminders()

        with testing_session_local() as db:
            saved_reminder = db.execute(select(Reminder)).scalar_one()

            assert processed == 0
            assert saved_reminder.status == "scheduled"
            assert _count(db, Event) == 1
            assert _count(db, OutboundMessage) == 0
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_compatibility_view_does_not_create_event_row():
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            user = _create_user(db)
            reminder = ReminderService(db).create_reminder(
                ReminderCreate(
                    user_id=user.id,
                    description="pagar conta",
                    remind_at=now_utc() + timedelta(days=1),
                )
            )

            event_view = ReminderEventCompatibilityService().from_reminder(reminder)

            assert event_view.source_type == "reminder"
            assert event_view.source_id == reminder.id
            assert _count(db, Reminder) == 1
            assert _count(db, Event) == 0
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_event_service_upcoming_and_status_update_are_workspace_scoped():
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace_a = _create_workspace(db, "Workspace A")
            workspace_b = _create_workspace(db, "Workspace B")
            service = EventService(db)
            event_a = service.create_event(
                workspace_id=workspace_a.id,
                type="appointment",
                status="scheduled",
                title="Consulta A",
                starts_at=now_utc() + timedelta(hours=1),
            )
            event_b = service.create_event(
                workspace_id=workspace_b.id,
                type="appointment",
                status="scheduled",
                title="Consulta B",
                starts_at=now_utc() + timedelta(minutes=30),
            )

            upcoming_a = service.list_upcoming_events_for_workspace(workspace_a.id)
            wrong_workspace_update = service.update_event_status(event_b.id, workspace_a.id, "cancelled")

            db.refresh(event_b)
            assert [event.id for event in upcoming_a] == [event_a.id]
            assert wrong_workspace_update is None
            assert event_b.status == "scheduled"
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()
