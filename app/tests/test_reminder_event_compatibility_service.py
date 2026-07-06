from datetime import timedelta

from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

import app.models  # noqa: F401
from app.core.database import Base
from app.models.contact import Contact
from app.models.outbound_message import OutboundMessage
from app.models.reminder import Reminder
from app.models.user import User
from app.models.workspace import Workspace
from app.schemas.reminder import ReminderCreate
from app.services.reminder_event_compatibility_service import (
    LEGACY_EVENT_SOURCE_TYPE_REMINDER,
    LegacyEventType,
    ReminderEventCompatibilityService,
)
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


def _create_reminder(db: Session, user: User) -> Reminder:
    reminder = ReminderService(db).create_reminder(
        ReminderCreate(
            user_id=user.id,
            description="tomar remedio",
            remind_at=now_utc() + timedelta(hours=1),
            original_message="Me lembre daqui uma hora de tomar remedio",
        )
    )
    reminder.title = "Remedio"
    reminder.recurrence_rule = "once"
    db.commit()
    db.refresh(reminder)
    return reminder


def _count(db: Session, model) -> int:
    return db.execute(select(func.count()).select_from(model)).scalar_one()


def test_from_reminder_creates_legacy_event_view_with_preserved_fields():
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            user = _create_user(db)
            reminder = _create_reminder(db, user)

            event_view = ReminderEventCompatibilityService().from_reminder(reminder)

            assert event_view.source_type == LEGACY_EVENT_SOURCE_TYPE_REMINDER
            assert event_view.source_id == reminder.id
            assert event_view.event_type == LegacyEventType.PERSONAL_REMINDER
            assert event_view.title == reminder.title
            assert event_view.description == reminder.description
            assert event_view.scheduled_at == reminder.remind_at
            assert event_view.status == reminder.status
            assert event_view.created_at == reminder.created_at
            assert event_view.updated_at == reminder.updated_at
            assert event_view.workspace_id is None
            assert event_view.contact_id is None
            assert event_view.metadata["user_id"] == user.id
            assert event_view.metadata["source_type"] == reminder.source_type
            assert event_view.metadata["original_message"] == reminder.original_message
            assert event_view.metadata["recurrence_rule"] == reminder.recurrence_rule
            assert event_view.metadata["sent_at"] == reminder.sent_at
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_conversion_does_not_mutate_reminder_or_create_domain_side_effects():
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            user = _create_user(db)
            reminder = _create_reminder(db, user)
            original_values = {
                "title": reminder.title,
                "description": reminder.description,
                "remind_at": reminder.remind_at,
                "status": reminder.status,
                "updated_at": reminder.updated_at,
            }
            counts_before = {
                Reminder: _count(db, Reminder),
                Workspace: _count(db, Workspace),
                Contact: _count(db, Contact),
                OutboundMessage: _count(db, OutboundMessage),
            }

            ReminderEventCompatibilityService().from_reminder(reminder)

            db.refresh(reminder)
            counts_after = {
                Reminder: _count(db, Reminder),
                Workspace: _count(db, Workspace),
                Contact: _count(db, Contact),
                OutboundMessage: _count(db, OutboundMessage),
            }
            assert counts_after == counts_before
            assert reminder.title == original_values["title"]
            assert reminder.description == original_values["description"]
            assert reminder.remind_at == original_values["remind_at"]
            assert reminder.status == original_values["status"]
            assert reminder.updated_at == original_values["updated_at"]
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_source_identity_helpers_identify_legacy_personal_reminder():
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            user = _create_user(db)
            reminder = _create_reminder(db, user)
            service = ReminderEventCompatibilityService()
            event_view = service.from_reminder(reminder)

            assert service.is_legacy_personal_reminder(event_view) is True
            assert service.get_source_identity(event_view) == (
                LEGACY_EVENT_SOURCE_TYPE_REMINDER,
                reminder.id,
            )
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_legacy_reminder_creation_still_works_before_compatibility_conversion():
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

            assert reminder.id is not None
            assert reminder.status == "scheduled"
            assert event_view.source_id == reminder.id
            assert event_view.description == "pagar conta"
            assert _count(db, Workspace) == 0
            assert _count(db, Contact) == 0
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()
