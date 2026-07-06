from datetime import timedelta

import pytest
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

import app.models  # noqa: F401
from app.core.database import Base
from app.models.contact import Contact
from app.models.event import Event
from app.models.reminder import Reminder
from app.models.user import User
from app.models.workspace import Workspace
from app.schemas.reminder import ReminderCreate
from app.services.event_service import EventService
from app.services.reminder_service import ReminderService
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


def _create_user(db: Session) -> User:
    user = User(whatsapp_id="5511888888888", phone_number="5511888888888", name="Maria")
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def _create_minimum_event(service: EventService, workspace: Workspace, **kwargs) -> Event:
    return service.create_event(
        workspace_id=workspace.id,
        type=kwargs.pop("type", "personal_reminder"),
        status=kwargs.pop("status", "scheduled"),
        title=kwargs.pop("title", "Tomar remedio"),
        starts_at=kwargs.pop("starts_at", now_utc() + timedelta(hours=1)),
        **kwargs,
    )


def _count(db: Session, model) -> int:
    return db.execute(select(func.count()).select_from(model)).scalar_one()


def test_create_minimum_event():
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace = _create_workspace(db)
            service = EventService(db)

            event = _create_minimum_event(service, workspace)

            assert event.id is not None
            assert event.workspace_id == workspace.id
            assert event.type == "personal_reminder"
            assert event.status == "scheduled"
            assert event.title == "Tomar remedio"
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_create_event_with_contact_in_same_workspace():
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace = _create_workspace(db)
            contact = _create_contact(db, workspace)
            service = EventService(db)

            event = _create_minimum_event(service, workspace, primary_contact_id=contact.id)

            assert event.primary_contact_id == contact.id
            assert event.primary_contact.id == contact.id
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_create_event_rejects_contact_from_another_workspace():
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace_a = _create_workspace(db, "Workspace A")
            workspace_b = _create_workspace(db, "Workspace B")
            contact_b = _create_contact(db, workspace_b)
            service = EventService(db)

            with pytest.raises(ValueError, match="Primary contact must belong"):
                _create_minimum_event(service, workspace_a, primary_contact_id=contact_b.id)

            assert _count(db, Event) == 0
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_get_event_for_workspace_enforces_workspace_isolation():
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace_a = _create_workspace(db, "Workspace A")
            workspace_b = _create_workspace(db, "Workspace B")
            service = EventService(db)
            event = _create_minimum_event(service, workspace_a)

            assert service.get_event_for_workspace(event.id, workspace_a.id).id == event.id
            assert service.get_event_for_workspace(event.id, workspace_b.id) is None
            assert service.get_event_by_id(event.id).id == event.id
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_list_events_for_workspace_returns_only_workspace_events():
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace_a = _create_workspace(db, "Workspace A")
            workspace_b = _create_workspace(db, "Workspace B")
            service = EventService(db)
            event_a = _create_minimum_event(service, workspace_a, title="A")
            _create_minimum_event(service, workspace_b, title="B")

            events = service.list_events_for_workspace(workspace_a.id)

            assert [event.id for event in events] == [event_a.id]
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_list_upcoming_events_for_workspace_filters_past_and_orders_by_starts_at():
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace = _create_workspace(db)
            service = EventService(db)
            _create_minimum_event(service, workspace, title="Passado", starts_at=now_utc() - timedelta(days=1))
            later = _create_minimum_event(service, workspace, title="Depois", starts_at=now_utc() + timedelta(days=2))
            sooner = _create_minimum_event(service, workspace, title="Antes", starts_at=now_utc() + timedelta(hours=1))

            events = service.list_upcoming_events_for_workspace(workspace.id)
            limited = service.list_upcoming_events_for_workspace(workspace.id, limit=1)

            assert [event.id for event in events] == [sooner.id, later.id]
            assert [event.id for event in limited] == [sooner.id]
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_update_event_status_within_workspace_only():
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace_a = _create_workspace(db, "Workspace A")
            workspace_b = _create_workspace(db, "Workspace B")
            service = EventService(db)
            event = _create_minimum_event(service, workspace_a, status="scheduled")

            wrong_workspace_result = service.update_event_status(event.id, workspace_b.id, "cancelled")
            updated = service.update_event_status(event.id, workspace_a.id, "confirmed")

            assert wrong_workspace_result is None
            assert updated is not None
            assert updated.status == "confirmed"
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_invalid_event_type_or_status_is_rejected_by_service():
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace = _create_workspace(db)
            service = EventService(db)

            with pytest.raises(ValueError, match="Invalid event type"):
                _create_minimum_event(service, workspace, type="invalid")

            with pytest.raises(ValueError, match="Invalid event status"):
                _create_minimum_event(service, workspace, status="invalid")

            with pytest.raises(ValueError, match="Invalid event status"):
                service.update_event_status(1, workspace.id, "invalid")
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_source_fields_are_optional_and_do_not_link_reminder_automatically():
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace = _create_workspace(db)
            user = _create_user(db)
            reminder = ReminderService(db).create_reminder(
                ReminderCreate(
                    user_id=user.id,
                    description="tomar agua",
                    remind_at=now_utc() + timedelta(days=1),
                )
            )
            service = EventService(db)

            no_source = _create_minimum_event(service, workspace)
            with_source = _create_minimum_event(
                service,
                workspace,
                title="Evento com origem",
                source_type="reminder",
                source_id=reminder.id,
            )

            assert no_source.source_type is None
            assert no_source.source_id is None
            assert with_source.source_type == "reminder"
            assert with_source.source_id == reminder.id
            assert _count(db, Reminder) == 1
            assert _count(db, Event) == 2
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_event_service_does_not_change_legacy_reminder_flow():
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace = _create_workspace(db)
            user = _create_user(db)
            service = EventService(db)

            _create_minimum_event(service, workspace)
            reminder = ReminderService(db).create_reminder(
                ReminderCreate(
                    user_id=user.id,
                    description="pagar boleto",
                    remind_at=now_utc() + timedelta(days=1),
                )
            )

            assert reminder.id is not None
            assert reminder.status == "scheduled"
            assert _count(db, Event) == 1
            assert _count(db, Reminder) == 1
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_creating_legacy_reminder_still_does_not_create_event():
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            user = _create_user(db)

            ReminderService(db).create_reminder(
                ReminderCreate(
                    user_id=user.id,
                    description="tomar remedio",
                    remind_at=now_utc() + timedelta(days=1),
                )
            )

            assert _count(db, Reminder) == 1
            assert _count(db, Event) == 0
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()
