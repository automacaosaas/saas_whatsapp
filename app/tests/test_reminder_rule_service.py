from datetime import timedelta

import pytest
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
from app.schemas.reminder import PendingReminderCreate, ReminderCreate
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


def _create_recipient(
    db: Session,
    workspace: Workspace,
    event: Event,
    **kwargs,
) -> NotificationRecipient:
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


def _count(db: Session, model) -> int:
    return db.execute(select(func.count()).select_from(model)).scalar_one()


def test_create_minimum_rule_with_service():
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace = _create_workspace(db)
            event = _create_event(db, workspace)
            service = ReminderRuleService(db)

            rule = _create_rule(service, workspace, event)

            assert rule.id is not None
            assert rule.workspace_id == workspace.id
            assert rule.event_id == event.id
            assert rule.notification_recipient_id is None
            assert rule.type == "before_event"
            assert rule.status == "active"
            assert rule.channel == "whatsapp"
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_create_rule_with_notification_recipient_in_same_workspace_and_event():
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace = _create_workspace(db)
            event = _create_event(db, workspace)
            recipient = _create_recipient(db, workspace, event)
            service = ReminderRuleService(db)

            rule = _create_rule(service, workspace, event, notification_recipient_id=recipient.id)

            assert rule.notification_recipient_id == recipient.id
            assert rule.notification_recipient.workspace_id == workspace.id
            assert rule.notification_recipient.event_id == event.id
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_create_rule_rejects_event_from_another_workspace():
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace_a = _create_workspace(db, "Workspace A")
            workspace_b = _create_workspace(db, "Workspace B")
            event_a = _create_event(db, workspace_a)
            service = ReminderRuleService(db)

            with pytest.raises(ValueError, match="Event must belong"):
                service.create_rule(
                    workspace_id=workspace_b.id,
                    event_id=event_a.id,
                    type="before_event",
                    status="active",
                    channel="whatsapp",
                )

            assert _count(db, ReminderRule) == 0
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_create_rule_rejects_recipient_from_another_workspace():
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace_a = _create_workspace(db, "Workspace A")
            workspace_b = _create_workspace(db, "Workspace B")
            event_a = _create_event(db, workspace_a)
            event_b = _create_event(db, workspace_b)
            recipient_b = _create_recipient(db, workspace_b, event_b)
            service = ReminderRuleService(db)

            with pytest.raises(ValueError, match="recipient must belong to the rule workspace"):
                _create_rule(service, workspace_a, event_a, notification_recipient_id=recipient_b.id)

            assert _count(db, ReminderRule) == 0
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_create_rule_rejects_recipient_from_another_event():
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace = _create_workspace(db)
            event_a = _create_event(db, workspace, title="Evento A")
            event_b = _create_event(db, workspace, title="Evento B")
            recipient_b = _create_recipient(db, workspace, event_b)
            service = ReminderRuleService(db)

            with pytest.raises(ValueError, match="recipient must belong to the rule event"):
                _create_rule(service, workspace, event_a, notification_recipient_id=recipient_b.id)

            assert _count(db, ReminderRule) == 0
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_get_rule_for_workspace_enforces_workspace_isolation():
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace_a = _create_workspace(db, "Workspace A")
            workspace_b = _create_workspace(db, "Workspace B")
            event_a = _create_event(db, workspace_a)
            service = ReminderRuleService(db)
            rule = _create_rule(service, workspace_a, event_a)

            assert service.get_rule_by_id(rule.id).id == rule.id
            assert service.get_rule_for_workspace(rule.id, workspace_a.id).id == rule.id
            assert service.get_rule_for_workspace(rule.id, workspace_b.id) is None
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_list_rules_for_event_returns_only_event_rules():
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace = _create_workspace(db)
            event_a = _create_event(db, workspace, title="Evento A")
            event_b = _create_event(db, workspace, title="Evento B")
            service = ReminderRuleService(db)
            rule_a = _create_rule(service, workspace, event_a, priority=1)
            _create_rule(service, workspace, event_b, priority=2)

            rules = service.list_rules_for_event(workspace.id, event_a.id)

            assert [rule.id for rule in rules] == [rule_a.id]
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_list_rules_for_workspace_returns_only_workspace_rules():
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace_a = _create_workspace(db, "Workspace A")
            workspace_b = _create_workspace(db, "Workspace B")
            event_a = _create_event(db, workspace_a)
            event_b = _create_event(db, workspace_b)
            service = ReminderRuleService(db)
            rule_a = _create_rule(service, workspace_a, event_a)
            _create_rule(service, workspace_b, event_b)

            rules = service.list_rules_for_workspace(workspace_a.id)

            assert [rule.id for rule in rules] == [rule_a.id]
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_list_active_rules_for_event_filters_non_active_statuses():
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace = _create_workspace(db)
            event = _create_event(db, workspace)
            service = ReminderRuleService(db)
            active = _create_rule(service, workspace, event, status="active", priority=1)
            _create_rule(service, workspace, event, status="paused", priority=2)
            _create_rule(service, workspace, event, status="cancelled", priority=3)

            rules = service.list_active_rules_for_event(workspace.id, event.id)

            assert [rule.id for rule in rules] == [active.id]
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_update_rule_status_is_workspace_scoped():
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace_a = _create_workspace(db, "Workspace A")
            workspace_b = _create_workspace(db, "Workspace B")
            event_a = _create_event(db, workspace_a)
            service = ReminderRuleService(db)
            rule = _create_rule(service, workspace_a, event_a)

            assert service.update_rule_status(rule.id, workspace_b.id, "paused") is None
            updated = service.update_rule_status(rule.id, workspace_a.id, "paused")

            assert updated.status == "paused"
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_update_rule_status_rejects_invalid_status():
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace = _create_workspace(db)
            event = _create_event(db, workspace)
            service = ReminderRuleService(db)
            rule = _create_rule(service, workspace, event)

            with pytest.raises(ValueError, match="Invalid reminder rule status"):
                service.update_rule_status(rule.id, workspace.id, "invalid")
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_update_rule_changes_only_safe_fields_inside_workspace():
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace = _create_workspace(db)
            event = _create_event(db, workspace)
            service = ReminderRuleService(db)
            rule = _create_rule(service, workspace, event)

            updated = service.update_rule(
                rule.id,
                workspace.id,
                offset_minutes=-120,
                condition="no_response",
                requires_response=True,
                template_key="appointment_reminder_2h",
                max_attempts=2,
                priority=5,
            )

            assert updated.workspace_id == workspace.id
            assert updated.event_id == event.id
            assert updated.offset_minutes == -120
            assert updated.condition == "no_response"
            assert updated.requires_response is True
            assert updated.template_key == "appointment_reminder_2h"
            assert updated.max_attempts == 2
            assert updated.priority == 5
            assert _count(db, OutboundMessage) == 0
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_update_rule_does_not_update_cross_workspace_rule():
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace_a = _create_workspace(db, "Workspace A")
            workspace_b = _create_workspace(db, "Workspace B")
            event_a = _create_event(db, workspace_a)
            service = ReminderRuleService(db)
            rule = _create_rule(service, workspace_a, event_a, offset_minutes=-1440)

            assert service.update_rule(rule.id, workspace_b.id, offset_minutes=30) is None

            db.refresh(rule)
            assert rule.offset_minutes == -1440
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


@pytest.mark.parametrize("offset", [-1440, -120, 0, 30])
def test_service_accepts_offset_minutes_without_scheduling(offset: int):
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace = _create_workspace(db)
            event = _create_event(db, workspace)
            service = ReminderRuleService(db)

            rule = _create_rule(service, workspace, event, offset_minutes=offset)

            assert rule.offset_minutes == offset
            assert _count(db, OutboundMessage) == 0
            assert _count(db, Reminder) == 0
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_template_key_does_not_generate_outbox_or_provider_call():
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace = _create_workspace(db)
            event = _create_event(db, workspace)
            service = ReminderRuleService(db)

            rule = _create_rule(service, workspace, event, template_key="appointment_reminder_24h")

            assert rule.template_key == "appointment_reminder_24h"
            assert _count(db, OutboundMessage) == 0
            assert _count(db, Reminder) == 0
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_whatsapp_channel_does_not_generate_outbox_or_enable_real_send():
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace = _create_workspace(db)
            event = _create_event(db, workspace)
            service = ReminderRuleService(db)
            real_send_enabled = settings.whatsapp_real_send_enabled

            rule = _create_rule(service, workspace, event, channel="whatsapp")

            assert rule.channel == "whatsapp"
            assert settings.whatsapp_real_send_enabled is real_send_enabled
            assert _count(db, OutboundMessage) == 0
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_requires_response_does_not_create_pending_flow_or_mutate_recipient():
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace = _create_workspace(db)
            event = _create_event(db, workspace)
            recipient = _create_recipient(db, workspace, event, response_status="awaiting_response")
            service = ReminderRuleService(db)

            rule = _create_rule(service, workspace, event, notification_recipient_id=recipient.id, requires_response=True)

            db.refresh(recipient)
            assert rule.requires_response is True
            assert recipient.response_status == "awaiting_response"
            assert _count(db, PendingReminder) == 0
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_create_rule_via_service_does_not_create_reminder_or_outbox():
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace = _create_workspace(db)
            event = _create_event(db, workspace)
            service = ReminderRuleService(db)

            _create_rule(service, workspace, event, template_key="appointment_reminder_24h")

            assert _count(db, ReminderRule) == 1
            assert _count(db, Reminder) == 0
            assert _count(db, OutboundMessage) == 0
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_legacy_reminder_creation_does_not_create_service_rule():
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            user = _create_user(db)

            ReminderService(db).create_reminder(
                ReminderCreate(
                    user_id=user.id,
                    description="tomar remedio",
                    remind_at=now_utc() + timedelta(hours=1),
                )
            )

            assert _count(db, Reminder) == 1
            assert _count(db, ReminderRule) == 0
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_pending_confirmation_does_not_create_service_rule():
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

            assert _count(db, Reminder) == 1
            assert _count(db, PendingReminder) == 1
            assert _count(db, ReminderRule) == 0
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_scheduler_ignores_service_created_rule(monkeypatch):
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace = _create_workspace(db)
            event = _create_event(db, workspace, starts_at=now_utc() - timedelta(minutes=10))
            service = ReminderRuleService(db)
            _create_rule(service, workspace, event, type="at_event_time", offset_minutes=0)

        monkeypatch.setattr(settings, "whatsapp_allow_freeform_outside_window", True)
        processed = SchedulerService(session_factory=testing_session_local).process_due_reminders()

        with testing_session_local() as db:
            rule = db.execute(select(ReminderRule)).scalar_one()
            assert processed == 0
            assert rule.status == "active"
            assert _count(db, OutboundMessage) == 0
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_webhook_confirmation_flow_does_not_depend_on_reminder_rule_service():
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
            first = client.post("/webhook", json=_payload("wamid-rule-service-1", "Me lembre amanha cedo de tomar o remedio"))
            second = client.post("/webhook", json=_payload("wamid-rule-service-2", "sim"))

            assert first.status_code == 200
            assert second.status_code == 200

        with testing_session_local() as db:
            assert _count(db, Reminder) == 1
            assert _count(db, PendingReminder) == 1
            assert _count(db, ReminderRule) == 0
    finally:
        app.dependency_overrides.clear()
        settings.scheduler_enabled = original_scheduler_enabled
        Base.metadata.drop_all(bind=engine)
        engine.dispose()
