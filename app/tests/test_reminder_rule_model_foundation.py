from datetime import timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, func, inspect, select
from sqlalchemy.exc import IntegrityError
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


def _create_rule(db: Session, workspace: Workspace, event: Event, **kwargs) -> ReminderRule:
    rule = ReminderRule(
        workspace_id=workspace.id,
        event_id=event.id,
        type=kwargs.pop("type", "before_event"),
        status=kwargs.pop("status", "active"),
        channel=kwargs.pop("channel", "whatsapp"),
        **kwargs,
    )
    db.add(rule)
    db.commit()
    db.refresh(rule)
    return rule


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


def test_reminder_rule_table_has_foundation_columns():
    columns = {column.name for column in inspect(ReminderRule).columns}

    assert {
        "id",
        "workspace_id",
        "event_id",
        "notification_recipient_id",
        "type",
        "status",
        "channel",
        "offset_minutes",
        "condition",
        "requires_response",
        "template_key",
        "max_attempts",
        "priority",
        "created_at",
        "updated_at",
    }.issubset(columns)


def test_create_minimum_reminder_rule():
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace = _create_workspace(db)
            event = _create_event(db, workspace)

            rule = _create_rule(db, workspace, event)

            saved = db.execute(select(ReminderRule).where(ReminderRule.id == rule.id)).scalar_one()
            assert saved.workspace_id == workspace.id
            assert saved.event_id == event.id
            assert saved.notification_recipient_id is None
            assert saved.type == "before_event"
            assert saved.status == "active"
            assert saved.channel == "whatsapp"
            assert saved.created_at is not None
            assert saved.updated_at is not None
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


@pytest.mark.parametrize("missing_field", ["workspace_id", "event_id", "type", "status", "channel"])
def test_required_reminder_rule_fields_are_enforced(missing_field: str):
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace = _create_workspace(db)
            event = _create_event(db, workspace)
            values = {
                "workspace_id": workspace.id,
                "event_id": event.id,
                "type": "before_event",
                "status": "active",
                "channel": "whatsapp",
            }
            values[missing_field] = None
            rule = ReminderRule(**values)
            db.add(rule)

            with pytest.raises(IntegrityError):
                db.commit()
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_notification_recipient_is_optional_for_reminder_rule():
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace = _create_workspace(db)
            event = _create_event(db, workspace)

            rule = _create_rule(db, workspace, event)

            assert rule.notification_recipient_id is None
            assert rule.notification_recipient is None
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_reminder_rule_can_reference_notification_recipient():
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace = _create_workspace(db)
            event = _create_event(db, workspace)
            recipient = _create_recipient(db, workspace, event)

            rule = _create_rule(db, workspace, event, notification_recipient_id=recipient.id)

            assert rule.notification_recipient_id == recipient.id
            assert rule.notification_recipient.id == recipient.id
            assert rule.workspace.id == workspace.id
            assert rule.event.id == event.id
            assert rule in workspace.reminder_rules
            assert rule in event.reminder_rules
            assert rule in recipient.reminder_rules
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_event_can_have_multiple_reminder_rules():
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace = _create_workspace(db)
            event = _create_event(db, workspace)

            first = _create_rule(db, workspace, event, offset_minutes=-1440, priority=1)
            second = _create_rule(db, workspace, event, offset_minutes=-120, priority=2)
            third = _create_rule(db, workspace, event, type="at_event_time", offset_minutes=0, priority=3)

            rules = db.execute(select(ReminderRule).where(ReminderRule.event_id == event.id).order_by(ReminderRule.priority)).scalars().all()
            assert [rule.id for rule in rules] == [first.id, second.id, third.id]
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


@pytest.mark.parametrize("offset", [-1440, -120, 0, 30])
def test_reminder_rule_accepts_offset_minutes(offset: int):
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace = _create_workspace(db)
            event = _create_event(db, workspace)

            rule = _create_rule(db, workspace, event, offset_minutes=offset)

            assert rule.offset_minutes == offset
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


@pytest.mark.parametrize(
    "rule_type",
    [
        "before_event",
        "at_event_time",
        "after_event",
        "if_no_response",
        "if_confirmed",
        "if_cancelled",
        "if_reschedule_requested",
        "custom",
    ],
)
def test_reminder_rule_accepts_valid_types(rule_type: str):
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace = _create_workspace(db)
            event = _create_event(db, workspace)

            rule = _create_rule(db, workspace, event, type=rule_type)

            assert rule.type == rule_type
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


@pytest.mark.parametrize("status", ["active", "paused", "cancelled", "completed", "failed"])
def test_reminder_rule_accepts_valid_statuses(status: str):
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace = _create_workspace(db)
            event = _create_event(db, workspace)

            rule = _create_rule(db, workspace, event, status=status)

            assert rule.status == status
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


@pytest.mark.parametrize("channel", ["whatsapp", "sms", "email", "voice", "in_app"])
def test_reminder_rule_accepts_valid_channels(channel: str):
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace = _create_workspace(db)
            event = _create_event(db, workspace)

            rule = _create_rule(db, workspace, event, channel=channel)

            assert rule.channel == channel
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("type", "invalid_type"),
        ("status", "invalid_status"),
        ("channel", "invalid_channel"),
    ],
)
def test_reminder_rule_check_constraints_reject_invalid_values(field: str, value: str):
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace = _create_workspace(db)
            event = _create_event(db, workspace)
            values = {
                "workspace_id": workspace.id,
                "event_id": event.id,
                "type": "before_event",
                "status": "active",
                "channel": "whatsapp",
            }
            values[field] = value
            db.add(ReminderRule(**values))

            with pytest.raises(IntegrityError):
                db.commit()
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_template_key_is_optional_and_does_not_create_outbox():
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace = _create_workspace(db)
            event = _create_event(db, workspace)
            without_template = _create_rule(db, workspace, event)
            with_template = _create_rule(db, workspace, event, template_key="appointment_reminder_24h")

            assert without_template.template_key is None
            assert with_template.template_key == "appointment_reminder_24h"
            assert _count(db, OutboundMessage) == 0
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


@pytest.mark.parametrize("requires_response", [True, False])
def test_requires_response_is_optional_and_has_no_webhook_side_effect(requires_response: bool):
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace = _create_workspace(db)
            event = _create_event(db, workspace)

            rule = _create_rule(db, workspace, event, requires_response=requires_response)

            assert rule.requires_response is requires_response
            assert _count(db, PendingReminder) == 0
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_reminder_rule_creation_does_not_create_reminder_or_outbox():
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace = _create_workspace(db)
            event = _create_event(db, workspace)
            real_send_enabled = settings.whatsapp_real_send_enabled

            _create_rule(db, workspace, event, channel="whatsapp", template_key="appointment_reminder_24h")

            assert _count(db, ReminderRule) == 1
            assert _count(db, Reminder) == 0
            assert _count(db, OutboundMessage) == 0
            assert settings.whatsapp_real_send_enabled is real_send_enabled
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_legacy_reminder_creation_does_not_create_reminder_rule():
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


def test_pending_confirmation_does_not_create_reminder_rule():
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

            service.confirm_pending_reminder(pending)

            assert _count(db, Reminder) == 1
            assert _count(db, PendingReminder) == 1
            assert _count(db, ReminderRule) == 0
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_scheduler_ignores_reminder_rule(monkeypatch):
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace = _create_workspace(db)
            event = _create_event(db, workspace, starts_at=now_utc() - timedelta(minutes=10))
            _create_rule(db, workspace, event, type="at_event_time", offset_minutes=0)

        monkeypatch.setattr(settings, "whatsapp_allow_freeform_outside_window", True)
        processed = SchedulerService(session_factory=testing_session_local).process_due_reminders()

        with testing_session_local() as db:
            rule = db.execute(select(ReminderRule)).scalar_one()
            assert processed == 0
            assert rule.status == "active"
            assert _count(db, OutboundMessage) == 0
            assert _count(db, Reminder) == 0
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_webhook_confirmation_flow_does_not_create_reminder_rule():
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
            first = client.post("/webhook", json=_payload("wamid-rule-safety-1", "Me lembre amanha cedo de tomar o remedio"))
            second = client.post("/webhook", json=_payload("wamid-rule-safety-2", "sim"))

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
