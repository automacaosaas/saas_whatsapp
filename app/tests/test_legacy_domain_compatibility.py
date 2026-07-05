from datetime import timedelta

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, inspect, select
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

import app.models  # noqa: F401
from app.core.config import settings
from app.core.database import Base, get_db
from app.main import app
from app.models.contact import Contact
from app.models.outbound_message import OutboundMessage
from app.models.pending_reminder import PendingReminder
from app.models.reminder import Reminder
from app.models.user import User
from app.models.workspace import Workspace
from app.schemas.reminder import PendingReminderCreate, ReminderCreate
from app.services.domain_backfill_service import DomainBackfillService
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


def test_reminder_table_stays_independent_from_domain_foundation():
    columns = {column.name for column in inspect(Reminder).columns}

    assert "user_id" in columns
    assert "workspace_id" not in columns
    assert "contact_id" not in columns
    assert "event_id" not in columns


def test_pending_confirmation_creates_reminder_without_workspace_or_contact():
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
            assert reminder.user_id == user.id
            assert reminder.description == "tomar remedio"
            assert db.execute(select(Workspace)).scalars().all() == []
            assert db.execute(select(Contact)).scalars().all() == []
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_webhook_legacy_flow_does_not_require_workspace_or_contact():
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
            first = client.post("/webhook", json=_payload("wamid-legacy-domain-1", "Me lembre amanha cedo de tomar o remedio"))
            second = client.post("/webhook", json=_payload("wamid-legacy-domain-2", "sim"))

            assert first.status_code == 200
            assert second.status_code == 200
            assert first.json()["handled"] == 1
            assert second.json()["handled"] == 1

        with testing_session_local() as db:
            assert len(db.execute(select(Reminder)).scalars().all()) == 1
            assert len(db.execute(select(PendingReminder)).scalars().all()) == 1
            assert db.execute(select(Workspace)).scalars().all() == []
            assert db.execute(select(Contact)).scalars().all() == []
    finally:
        app.dependency_overrides.clear()
        settings.scheduler_enabled = original_scheduler_enabled
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_scheduler_processes_legacy_reminder_when_domain_data_exists(monkeypatch):
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            user = _create_user(db)
            DomainBackfillService(db).backfill_personal_workspaces_and_self_contacts()
            ReminderService(db).create_reminder(
                ReminderCreate(
                    user_id=user.id,
                    description="ligar para a filha",
                    remind_at=now_utc() - timedelta(minutes=1),
                )
            )

        monkeypatch.setattr(settings, "whatsapp_allow_freeform_outside_window", True)
        scheduler = SchedulerService(session_factory=testing_session_local)
        processed = scheduler.process_due_reminders()

        with testing_session_local() as db:
            reminder = db.execute(select(Reminder)).scalar_one()
            outbox = db.execute(select(OutboundMessage)).scalar_one()
            assert processed == 1
            assert reminder.status == "sent"
            assert outbox.status == "sent"
            assert db.execute(select(Workspace)).scalar_one().type == "personal"
            assert db.execute(select(Contact)).scalar_one().kind == "self"
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()
