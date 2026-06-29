import logging
from datetime import timedelta

from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

import app.models  # noqa: F401
from app.core.config import settings
from app.core.database import Base
from app.models.message_log import MessageLog
from app.models.outbound_message import OutboundMessage
from app.models.reminder import Reminder
from app.models.user import User
from app.services.outbound_message_service import OutboundMessageService
from app.services.reminder_service import OutboundDispatchPlan
from app.schemas.reminder import ReminderCreate
from app.services.reminder_service import ReminderService
from app.services.scheduler_service import SchedulerService
from app.utils.datetime_utils import now_utc


def setup_db():
    engine = create_engine("sqlite:///:memory:", future=True, connect_args={"check_same_thread": False})
    TestingSessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)
    Base.metadata.create_all(bind=engine)
    return TestingSessionLocal()


def test_create_reminder():
    db = setup_db()
    user = User(whatsapp_id="5511999999999", phone_number="5511999999999")
    db.add(user)
    db.commit()
    db.refresh(user)

    service = ReminderService(db)
    reminder = service.create_reminder(
        ReminderCreate(
            user_id=user.id,
            description="tomar remédio",
            remind_at=now_utc() + timedelta(hours=1),
        )
    )

    assert reminder.id is not None
    assert reminder.status == "scheduled"


def test_scheduler_process_due_reminder(monkeypatch):
    db = setup_db()
    user = User(whatsapp_id="5511888888888", phone_number="5511888888888")
    db.add(user)
    db.commit()
    db.refresh(user)

    service = ReminderService(db)
    service.create_reminder(
        ReminderCreate(
            user_id=user.id,
            description="pagar conta",
            remind_at=now_utc() - timedelta(minutes=1),
        )
    )

    monkeypatch.setattr(settings, "whatsapp_allow_freeform_outside_window", True)
    scheduler = SchedulerService(session_factory=lambda: db)
    processed = scheduler.process_due_reminders()

    outbound_messages = db.execute(select(OutboundMessage)).scalars().all()

    assert processed == 1
    assert len(outbound_messages) == 1
    assert outbound_messages[0].status == OutboundMessageService.STATUS_SENT
    assert outbound_messages[0].idempotency_key == "reminder:1:due"


def test_scheduler_logs_and_marks_failed_when_outbound_send_fails(caplog, monkeypatch):
    db = setup_db()
    user = User(whatsapp_id="5511777777777", phone_number="5511777777777")
    db.add(user)
    db.commit()
    db.refresh(user)

    service = ReminderService(db)
    reminder = service.create_reminder(
        ReminderCreate(
            user_id=user.id,
            description="renovar receita",
            remind_at=now_utc() - timedelta(minutes=1),
        )
    )

    class FailingWhatsAppClient:
        def send_text_message(self, to: str, body: str):
            raise RuntimeError("simulated scheduler outbound failure")

    monkeypatch.setattr(settings, "whatsapp_allow_freeform_outside_window", True)
    caplog.set_level(logging.INFO)
    scheduler = SchedulerService(
        session_factory=lambda: db,
        whatsapp_client=FailingWhatsAppClient(),
    )

    processed = scheduler.process_due_reminders()

    assert processed == 0

    failed_reminder = db.execute(select(Reminder).where(Reminder.id == reminder.id)).scalar_one()
    outbound_logs = (
        db.execute(select(MessageLog).where(MessageLog.direction == "outbound").order_by(MessageLog.id))
        .scalars()
        .all()
    )
    outbound_messages = db.execute(select(OutboundMessage)).scalars().all()

    assert failed_reminder.status == "failed"
    assert len(outbound_logs) == 1
    assert len(outbound_messages) == 1
    assert outbound_messages[0].status == OutboundMessageService.STATUS_FAILED
    assert outbound_messages[0].attempt_count == 1
    assert "simulated scheduler outbound failure" in (outbound_messages[0].last_error or "")
    assert outbound_logs[0].raw_payload is not None
    assert outbound_logs[0].raw_payload["event"] == "outbound_failed"
    assert outbound_logs[0].raw_payload["source"] == "scheduler"
    assert outbound_logs[0].raw_payload["kind"] == "reminder"
    assert outbound_logs[0].raw_payload["reminder_id"] == reminder.id
    assert "simulated scheduler outbound failure" in outbound_logs[0].raw_payload["error"]
    assert any("Failed to send due reminder" in record.message for record in caplog.records)


def test_plan_outbound_delivery_uses_template_outside_window_when_configured(monkeypatch):
    db = setup_db()
    user = User(whatsapp_id="5511666666666", phone_number="5511666666666")
    db.add(user)
    db.commit()
    db.refresh(user)

    service = ReminderService(db)
    monkeypatch.setattr(settings, "whatsapp_allow_freeform_outside_window", False)
    monkeypatch.setattr(settings, "whatsapp_template_reminder_name", "reminder_due")
    monkeypatch.setattr(settings, "whatsapp_template_language", "pt_BR")

    plan = service.plan_outbound_delivery(
        user.id,
        template_components=[{"type": "body", "parameters": [{"type": "text", "text": "consulta"}]}],
    )

    assert plan.delivery_mode == "template"
    assert plan.window_open is False
    assert plan.template_name == "reminder_due"
    assert plan.language_code == "pt_BR"


def test_plan_outbound_delivery_blocks_freeform_outside_window_without_template(monkeypatch):
    db = setup_db()
    user = User(whatsapp_id="5511555555555", phone_number="5511555555555")
    db.add(user)
    db.commit()
    db.refresh(user)

    service = ReminderService(db)
    monkeypatch.setattr(settings, "whatsapp_allow_freeform_outside_window", False)
    monkeypatch.setattr(settings, "whatsapp_template_reminder_name", "")

    try:
        service.plan_outbound_delivery(user.id)
    except RuntimeError as exc:
        assert "customer service window is closed" in str(exc)
    else:
        raise AssertionError("Expected RuntimeError when outside the customer service window without template")


def test_scheduler_uses_template_outside_customer_service_window(monkeypatch):
    db = setup_db()
    user = User(whatsapp_id="5511444444444", phone_number="5511444444444")
    db.add(user)
    db.commit()
    db.refresh(user)

    service = ReminderService(db)
    reminder = service.create_reminder(
        ReminderCreate(
            user_id=user.id,
            description="tomar remedio",
            remind_at=now_utc() - timedelta(minutes=1),
        )
    )

    class TemplateWhatsAppClient:
        def __init__(self) -> None:
            self.template_calls: list[dict] = []

        def send_text_message(self, to: str, body: str):
            raise AssertionError("Text send should not be used outside the customer service window")

        def send_template_message(self, to: str, template_name: str, language_code: str, components=None):
            payload = {
                "mock": True,
                "to": to,
                "message_type": "template",
                "template_name": template_name,
                "language_code": language_code,
                "components": components or [],
            }
            self.template_calls.append(payload)
            return payload

    monkeypatch.setattr(settings, "whatsapp_allow_freeform_outside_window", False)
    monkeypatch.setattr(settings, "whatsapp_template_reminder_name", "reminder_due")
    monkeypatch.setattr(settings, "whatsapp_template_language", "pt_BR")

    whatsapp_client = TemplateWhatsAppClient()
    scheduler = SchedulerService(session_factory=lambda: db, whatsapp_client=whatsapp_client)

    processed = scheduler.process_due_reminders()

    assert processed == 1
    assert len(whatsapp_client.template_calls) == 1
    assert whatsapp_client.template_calls[0]["template_name"] == "reminder_due"
    assert whatsapp_client.template_calls[0]["components"][0]["parameters"][0]["text"] == "tomar remedio"

    saved_reminder = db.execute(select(Reminder).where(Reminder.id == reminder.id)).scalar_one()
    outbound_logs = (
        db.execute(select(MessageLog).where(MessageLog.direction == "outbound").order_by(MessageLog.id))
        .scalars()
        .all()
    )
    outbound_messages = db.execute(select(OutboundMessage)).scalars().all()

    assert saved_reminder.status == "sent"
    assert outbound_messages[0].status == OutboundMessageService.STATUS_SENT
    assert outbound_messages[0].message_type == "template"
    assert outbound_logs[0].message_type == "template"
    assert outbound_logs[0].raw_payload["delivery_mode"] == "template"


def test_scheduler_does_not_create_duplicate_outbox_for_same_reminder(monkeypatch):
    db = setup_db()
    user = User(whatsapp_id="5511333333333", phone_number="5511333333333")
    db.add(user)
    db.commit()
    db.refresh(user)

    service = ReminderService(db)
    reminder = service.create_reminder(
        ReminderCreate(
            user_id=user.id,
            description="pagar boleto",
            remind_at=now_utc() - timedelta(minutes=1),
        )
    )

    monkeypatch.setattr(settings, "whatsapp_allow_freeform_outside_window", True)
    scheduler = SchedulerService(session_factory=lambda: db)

    first_processed = scheduler.process_due_reminders()
    reminder.status = "scheduled"
    db.commit()
    second_processed = scheduler.process_due_reminders()

    outbound_messages = db.execute(select(OutboundMessage).where(OutboundMessage.reminder_id == reminder.id)).scalars().all()
    refreshed_reminder = db.execute(select(Reminder).where(Reminder.id == reminder.id)).scalar_one()

    assert first_processed == 1
    assert second_processed == 0
    assert len(outbound_messages) == 1
    assert outbound_messages[0].status == OutboundMessageService.STATUS_SENT
    assert refreshed_reminder.status == "sent"


def test_scheduler_does_not_resend_when_outbox_is_already_sent(monkeypatch):
    db = setup_db()
    user = User(whatsapp_id="5511222222222", phone_number="5511222222222")
    db.add(user)
    db.commit()
    db.refresh(user)

    reminder_service = ReminderService(db)
    reminder = reminder_service.create_reminder(
        ReminderCreate(
            user_id=user.id,
            description="tomar agua",
            remind_at=now_utc() - timedelta(minutes=1),
        )
    )

    class GuardWhatsAppClient:
        def send_text_message(self, to: str, body: str):
            raise AssertionError("Scheduler should not resend when outbox is already sent")

        def send_template_message(self, to: str, template_name: str, language_code: str, components=None):
            raise AssertionError("Scheduler should not resend when outbox is already sent")

    outbox_service = OutboundMessageService(db)
    monkeypatch.setattr(settings, "whatsapp_allow_freeform_outside_window", True)
    plan = OutboundDispatchPlan(delivery_mode="text", window_open=True)
    outbox_message = outbox_service.get_or_create_due_message(
        reminder,
        body=reminder_service.build_due_message(reminder),
        plan=plan,
    )
    outbox_service.mark_sent(outbox_message, provider_message_id="wamid-existing")

    scheduler = SchedulerService(session_factory=lambda: db, whatsapp_client=GuardWhatsAppClient())
    processed = scheduler.process_due_reminders()

    refreshed_reminder = db.execute(select(Reminder).where(Reminder.id == reminder.id)).scalar_one()

    assert processed == 0
    assert refreshed_reminder.status == "sent"
