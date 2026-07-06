from datetime import timedelta

import pytest
from sqlalchemy import create_engine, func, inspect, select
from sqlalchemy.exc import IntegrityError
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


def _create_user(db: Session) -> User:
    user = User(whatsapp_id="5511999999999", phone_number="5511999999999", name="Maria")
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def _create_workspace(db: Session) -> Workspace:
    workspace = Workspace(name="Workspace pessoal", type="personal")
    db.add(workspace)
    db.commit()
    db.refresh(workspace)
    return workspace


def _create_contact(db: Session, workspace: Workspace) -> Contact:
    contact = Contact(
        workspace_id=workspace.id,
        name="Maria",
        phone="5511999999999",
        kind="self",
    )
    db.add(contact)
    db.commit()
    db.refresh(contact)
    return contact


def _create_event(db: Session, workspace: Workspace, **kwargs) -> Event:
    event = Event(
        workspace_id=workspace.id,
        type=kwargs.pop("type", "personal_reminder"),
        status=kwargs.pop("status", "scheduled"),
        title=kwargs.pop("title", "Tomar remedio"),
        starts_at=kwargs.pop("starts_at", now_utc() + timedelta(hours=1)),
        **kwargs,
    )
    db.add(event)
    db.commit()
    db.refresh(event)
    return event


def _count(db: Session, model) -> int:
    return db.execute(select(func.count()).select_from(model)).scalar_one()


def test_event_table_has_minimum_foundation_columns():
    columns = {column.name for column in inspect(Event).columns}

    assert {
        "id",
        "workspace_id",
        "created_by_user_id",
        "primary_contact_id",
        "type",
        "status",
        "title",
        "description",
        "starts_at",
        "ends_at",
        "timezone",
        "source_type",
        "source_id",
        "created_at",
        "updated_at",
    }.issubset(columns)


def test_create_minimum_event_with_workspace_relationship():
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace = _create_workspace(db)

            event = _create_event(db, workspace)

            saved_event = db.execute(select(Event).where(Event.id == event.id)).scalar_one()
            assert saved_event.workspace_id == workspace.id
            assert saved_event.workspace.id == workspace.id
            assert saved_event.workspace.events[0].id == event.id
            assert saved_event.type == "personal_reminder"
            assert saved_event.status == "scheduled"
            assert saved_event.title == "Tomar remedio"
            assert saved_event.created_at is not None
            assert saved_event.updated_at is not None
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_event_requires_workspace_id():
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            event = Event(
                type="personal_reminder",
                status="scheduled",
                title="Sem workspace",
                starts_at=now_utc() + timedelta(hours=1),
            )
            db.add(event)

            with pytest.raises(IntegrityError):
                db.commit()
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_event_can_exist_without_primary_contact():
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace = _create_workspace(db)

            event = _create_event(db, workspace)

            assert event.primary_contact_id is None
            assert event.primary_contact is None
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_event_can_reference_existing_primary_contact():
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace = _create_workspace(db)
            contact = _create_contact(db, workspace)

            event = _create_event(db, workspace, primary_contact_id=contact.id)

            assert event.primary_contact_id == contact.id
            assert event.primary_contact.id == contact.id
            assert contact.primary_events[0].id == event.id
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


@pytest.mark.parametrize(
    ("event_type", "status"),
    [
        ("personal_reminder", "draft"),
        ("appointment", "scheduled"),
        ("follow_up", "awaiting_confirmation"),
        ("task", "confirmed"),
        ("payment_due", "reschedule_requested"),
        ("medication", "completed"),
        ("custom", "failed"),
    ],
)
def test_expected_event_types_and_statuses_are_accepted(event_type: str, status: str):
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace = _create_workspace(db)

            event = _create_event(db, workspace, type=event_type, status=status)

            assert event.type == event_type
            assert event.status == status
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_invalid_event_type_or_status_fails_check_constraints():
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace = _create_workspace(db)
            event = Event(
                workspace_id=workspace.id,
                type="invalid",
                status="scheduled",
                title="Tipo invalido",
                starts_at=now_utc() + timedelta(hours=1),
            )
            db.add(event)

            with pytest.raises(IntegrityError):
                db.commit()
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_source_fields_are_optional_and_can_reference_legacy_reminder_identity():
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace = _create_workspace(db)

            without_source = _create_event(db, workspace)
            with_source = _create_event(
                db,
                workspace,
                title="Evento com origem",
                source_type="reminder",
                source_id=123,
            )

            assert without_source.source_type is None
            assert without_source.source_id is None
            assert with_source.source_type == "reminder"
            assert with_source.source_id == 123
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_event_foundation_does_not_change_legacy_reminder_flow():
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            user = _create_user(db)
            workspace = _create_workspace(db)

            _create_event(db, workspace)
            reminder = ReminderService(db).create_reminder(
                ReminderCreate(
                    user_id=user.id,
                    description="pagar boleto",
                    remind_at=now_utc() + timedelta(days=1),
                )
            )

            assert reminder.id is not None
            assert reminder.status == "scheduled"
            assert _count(db, Reminder) == 1
            assert _count(db, Event) == 1
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_creating_legacy_reminder_does_not_create_event_automatically():
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            user = _create_user(db)

            ReminderService(db).create_reminder(
                ReminderCreate(
                    user_id=user.id,
                    description="tomar agua",
                    remind_at=now_utc() + timedelta(days=1),
                )
            )

            assert _count(db, Reminder) == 1
            assert _count(db, Event) == 0
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()
