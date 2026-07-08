from datetime import timedelta
import importlib.util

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
from app.models.reminder_rule import ReminderRule
from app.models.user import User
from app.models.workspace import Workspace
from app.schemas.reminder import ReminderCreate
from app.services.event_service import EventService
from app.services.notification_recipient_service import NotificationRecipientService
from app.services.reminder_rule_service import ReminderRuleService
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


def _create_recipient(db: Session, workspace: Workspace, event: Event, **kwargs) -> NotificationRecipient:
    return NotificationRecipientService(db).create_recipient(
        workspace_id=workspace.id,
        event_id=event.id,
        role=kwargs.pop("role", "patient"),
        channel=kwargs.pop("channel", "whatsapp"),
        status=kwargs.pop("status", "active"),
        requires_response=kwargs.pop("requires_response", True),
        response_status=kwargs.pop("response_status", "awaiting_response"),
        **kwargs,
    )


def _create_user(db: Session, whatsapp_id: str = "5511999999999") -> User:
    user = User(whatsapp_id=whatsapp_id, phone_number=whatsapp_id, name="Maria")
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def _create_rule(
    service: ReminderRuleService,
    workspace: Workspace,
    event: Event,
    **kwargs,
) -> ReminderRule:
    return service.create_rule(
        workspace_id=workspace.id,
        event_id=event.id,
        type=kwargs.pop("type", "before_event"),
        status=kwargs.pop("status", "active"),
        channel=kwargs.pop("channel", "whatsapp"),
        **kwargs,
    )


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


def _assert_no_reminder_job_foundation():
    assert "reminder_jobs" not in Base.metadata.tables
    assert importlib.util.find_spec("app.models.reminder_job") is None


def test_rule_create_and_update_do_not_create_runtime_artifacts():
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace = _create_workspace(db)
            event = _create_event(db, workspace)
            recipient = _create_recipient(db, workspace, event)
            service = ReminderRuleService(db)

            rule = _create_rule(
                service,
                workspace,
                event,
                notification_recipient_id=recipient.id,
                offset_minutes=-60,
                requires_response=True,
                template_key="appointment_reminder_1h",
                max_attempts=2,
                priority=1,
            )
            service.update_rule_status(rule.id, workspace.id, "paused")
            service.update_rule(
                rule.id,
                workspace.id,
                offset_minutes=-30,
                condition="if_confirmed",
                requires_response=True,
                template_key="appointment_reminder_30m",
                max_attempts=3,
                priority=2,
            )

            assert _count(db, ReminderRule) == 1
            assert _count(db, Reminder) == 0
            assert _count(db, PendingReminder) == 0
            assert _count(db, OutboundMessage) == 0
            _assert_no_reminder_job_foundation()
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_scheduler_processes_due_reminder_but_ignores_due_rule(monkeypatch):
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace = _create_workspace(db)
            event = _create_event(db, workspace, starts_at=now_utc() - timedelta(minutes=30))
            service = ReminderRuleService(db)
            _create_rule(service, workspace, event, type="at_event_time", offset_minutes=0, template_key="appointment_reminder_now")

            user = _create_user(db)
            ReminderService(db).create_reminder(
                ReminderCreate(
                    user_id=user.id,
                    description="tomar remedio",
                    remind_at=now_utc() - timedelta(minutes=1),
                )
            )

        monkeypatch.setattr(settings, "whatsapp_allow_freeform_outside_window", True)
        processed = SchedulerService(session_factory=testing_session_local).process_due_reminders()

        with testing_session_local() as db:
            rule = db.execute(select(ReminderRule)).scalar_one()
            reminder = db.execute(select(Reminder)).scalar_one()
            outbox = db.execute(select(OutboundMessage)).scalar_one()

            assert processed == 1
            assert rule.status == "active"
            assert reminder.status == "sent"
            assert outbox.reminder_id == reminder.id
            assert _count(db, ReminderRule) == 1
            assert _count(db, Reminder) == 1
            assert _count(db, OutboundMessage) == 1
            _assert_no_reminder_job_foundation()
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_webhook_positive_confirmation_does_not_create_or_mutate_rules():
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
            _create_rule(ReminderRuleService(db), workspace, event, template_key="appointment_reminder_24h")

        with TestClient(app) as client:
            first = client.post("/webhook", json=_payload("wamid-rule-safety-1", "Me lembre amanha cedo de tomar o remedio"))
            second = client.post("/webhook", json=_payload("wamid-rule-safety-2", "sim"))

            assert first.status_code == 200
            assert second.status_code == 200

        with testing_session_local() as db:
            rule = db.execute(select(ReminderRule)).scalar_one()
            assert rule.template_key == "appointment_reminder_24h"
            assert rule.status == "active"
            assert _count(db, ReminderRule) == 1
            assert _count(db, PendingReminder) == 1
            assert _count(db, Reminder) == 1
    finally:
        app.dependency_overrides.clear()
        settings.scheduler_enabled = original_scheduler_enabled
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_webhook_negative_confirmation_does_not_create_rule_or_reminder():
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
            first = client.post("/webhook", json=_payload("wamid-rule-cancel-1", "Me lembre amanha cedo de tomar o remedio"))
            second = client.post("/webhook", json=_payload("wamid-rule-cancel-2", "nao"))

            assert first.status_code == 200
            assert second.status_code == 200

        with testing_session_local() as db:
            pending = db.execute(select(PendingReminder)).scalar_one()
            assert pending.status == "cancelled"
            assert _count(db, ReminderRule) == 0
            assert _count(db, Reminder) == 0
    finally:
        app.dependency_overrides.clear()
        settings.scheduler_enabled = original_scheduler_enabled
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_workspace_isolation_combines_reads_updates_and_runtime_safety():
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace_a = _create_workspace(db, "Workspace A")
            workspace_b = _create_workspace(db, "Workspace B")
            event_a = _create_event(db, workspace_a, title="Evento A")
            event_b = _create_event(db, workspace_b, title="Evento B")
            service = ReminderRuleService(db)
            rule_a = _create_rule(service, workspace_a, event_a, priority=1)
            rule_b = _create_rule(service, workspace_b, event_b, priority=2)

            assert service.get_rule_for_workspace(rule_b.id, workspace_a.id) is None
            assert service.update_rule_status(rule_b.id, workspace_a.id, "paused") is None
            assert service.update_rule(rule_b.id, workspace_a.id, offset_minutes=-15) is None
            assert service.list_rules_for_workspace(workspace_a.id) == [rule_a]
            assert service.list_active_rules_for_event(workspace_a.id, event_a.id) == [rule_a]

            db.refresh(rule_b)
            assert rule_b.status == "active"
            assert rule_b.offset_minutes is None
            assert _count(db, ReminderRule) == 2
            assert _count(db, OutboundMessage) == 0
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_event_and_recipient_services_do_not_create_or_execute_rules():
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace = _create_workspace(db)
            event_service = EventService(db)
            event = event_service.create_event(
                workspace_id=workspace.id,
                type="appointment",
                status="scheduled",
                title="Consulta",
                starts_at=now_utc() + timedelta(hours=1),
            )
            recipient_service = NotificationRecipientService(db)
            recipient = recipient_service.create_recipient(
                workspace_id=workspace.id,
                event_id=event.id,
                role="patient",
                channel="whatsapp",
                status="active",
                requires_response=True,
                response_status="awaiting_response",
            )

            assert _count(db, ReminderRule) == 0

            rule = _create_rule(ReminderRuleService(db), workspace, event, notification_recipient_id=recipient.id)
            event_service.update_event_status(event.id, workspace.id, "confirmed")
            recipient_service.update_recipient_response_status(recipient.id, workspace.id, "confirmed")

            db.refresh(rule)
            assert rule.status == "active"
            assert rule.notification_recipient_id == recipient.id
            assert _count(db, ReminderRule) == 1
            assert _count(db, OutboundMessage) == 0
            assert _count(db, Reminder) == 0
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_rule_execution_flags_are_persisted_only_as_design_metadata():
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace = _create_workspace(db)
            event = _create_event(db, workspace)
            recipient = _create_recipient(db, workspace, event)
            real_send_enabled = settings.whatsapp_real_send_enabled

            rule = _create_rule(
                ReminderRuleService(db),
                workspace,
                event,
                notification_recipient_id=recipient.id,
                channel="whatsapp",
                requires_response=True,
                template_key="appointment_reminder_24h",
                max_attempts=5,
            )

            db.refresh(recipient)
            assert rule.channel == "whatsapp"
            assert rule.requires_response is True
            assert rule.template_key == "appointment_reminder_24h"
            assert rule.max_attempts == 5
            assert settings.whatsapp_real_send_enabled is real_send_enabled
            assert recipient.response_status == "awaiting_response"
            assert _count(db, PendingReminder) == 0
            assert _count(db, OutboundMessage) == 0
            _assert_no_reminder_job_foundation()
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()
