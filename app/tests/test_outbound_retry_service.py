from datetime import timedelta

from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

import app.models  # noqa: F401
from app.core.database import Base
from app.models.message_log import MessageLog
from app.models.outbound_message import OutboundMessage
from app.models.reminder import Reminder
from app.models.user import User
from app.schemas.reminder import ReminderCreate
from app.services.outbound_message_service import OutboundMessageService
from app.services.reminder_service import ReminderService
from app.services.scheduler_service import SchedulerService
from app.utils.datetime_utils import now_utc


def setup_db():
    engine = create_engine("sqlite:///:memory:", future=True, connect_args={"check_same_thread": False})
    TestingSessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)
    Base.metadata.create_all(bind=engine)
    return TestingSessionLocal()


def _user(db, suffix: str = "1") -> User:
    user = User(whatsapp_id=f"55119999999{suffix}", phone_number=f"55119999999{suffix}")
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def _reminder(db, user: User, *, status: str = "scheduled") -> Reminder:
    service = ReminderService(db)
    reminder = service.create_reminder(
        ReminderCreate(
            user_id=user.id,
            description="tomar remedio",
            remind_at=now_utc() - timedelta(minutes=5),
        )
    )
    if status != "scheduled":
        reminder.status = status
        db.commit()
        db.refresh(reminder)
    return reminder


def _outbox(
    db,
    user: User,
    *,
    reminder: Reminder | None = None,
    status: str = "failed",
    attempt_count: int = 1,
    max_attempts: int = 3,
    next_attempt_at=None,
    message_type: str = "text",
    index: str = "1",
) -> OutboundMessage:
    message = OutboundMessage(
        user_id=user.id,
        reminder_id=reminder.id if reminder is not None else None,
        phone_number=user.phone_number,
        channel="whatsapp",
        message_type=message_type,
        body="Lembrete de teste" if message_type == "text" else None,
        template_name="reminder_due" if message_type == "template" else None,
        template_language="pt_BR" if message_type == "template" else None,
        template_components=[{"type": "body", "parameters": [{"type": "text", "text": "Lembrete"}]}]
        if message_type == "template"
        else None,
        status=status,
        attempt_count=attempt_count,
        max_attempts=max_attempts,
        next_attempt_at=next_attempt_at if next_attempt_at is not None else now_utc() - timedelta(minutes=1),
        idempotency_key=f"retry:test:{index}",
    )
    db.add(message)
    db.commit()
    db.refresh(message)
    return message


def _set_updated_at(db, message: OutboundMessage, updated_at):
    message.updated_at = updated_at
    db.commit()
    db.refresh(message)
    return message


def test_mark_failed_schedules_first_retry_in_one_minute():
    db = setup_db()
    user = _user(db, "11")
    service = OutboundMessageService(db)
    reference_time = now_utc()
    message = _outbox(
        db,
        user,
        status="pending",
        attempt_count=0,
        next_attempt_at=reference_time,
        index="backoff-1",
    )

    service.mark_failed(message, error="temporary failure", failed_at=reference_time)

    assert message.status == OutboundMessageService.STATUS_FAILED
    assert message.attempt_count == 1
    assert message.next_attempt_at == reference_time + timedelta(minutes=1)


def test_mark_failed_schedules_second_retry_in_five_minutes():
    db = setup_db()
    user = _user(db, "12")
    service = OutboundMessageService(db)
    reference_time = now_utc()
    message = _outbox(db, user, attempt_count=1, index="backoff-2")

    service.mark_sending(message, commit=False)
    service.mark_failed(message, error="temporary failure", failed_at=reference_time)

    assert message.status == OutboundMessageService.STATUS_FAILED
    assert message.attempt_count == 2
    assert message.next_attempt_at == reference_time + timedelta(minutes=5)


def test_mark_failed_stops_scheduling_after_max_attempts():
    db = setup_db()
    user = _user(db, "13")
    service = OutboundMessageService(db)
    reference_time = now_utc()
    message = _outbox(db, user, attempt_count=2, index="backoff-3")

    service.mark_sending(message, commit=False)
    service.mark_failed(message, error="permanent failure", failed_at=reference_time)

    assert message.status == OutboundMessageService.STATUS_FAILED
    assert message.attempt_count == 3
    assert message.next_attempt_at == reference_time


def test_retry_eligibility_matrix():
    db = setup_db()
    user = _user(db, "14")
    reminder = _reminder(db, user, status="failed")
    service = OutboundMessageService(db)
    reference_time = now_utc()

    eligible = _outbox(db, user, reminder=reminder, status="failed", attempt_count=1, next_attempt_at=reference_time, index="eligible")
    future = _outbox(
        db,
        user,
        reminder=reminder,
        status="failed",
        attempt_count=1,
        next_attempt_at=reference_time + timedelta(minutes=5),
        index="future",
    )
    sent = _outbox(db, user, reminder=reminder, status="sent", attempt_count=1, next_attempt_at=reference_time, index="sent")
    sending = _outbox(db, user, reminder=reminder, status="sending", attempt_count=1, next_attempt_at=reference_time, index="sending")
    cancelled = _outbox(
        db,
        user,
        reminder=reminder,
        status="cancelled",
        attempt_count=1,
        next_attempt_at=reference_time,
        index="cancelled",
    )
    exhausted = _outbox(
        db,
        user,
        reminder=reminder,
        status="failed",
        attempt_count=3,
        max_attempts=3,
        next_attempt_at=reference_time,
        index="exhausted",
    )

    assert service.should_send(eligible, current_time=reference_time) is True
    assert service.should_send(future, current_time=reference_time) is False
    assert service.should_send(sent, current_time=reference_time) is False
    assert service.should_send(sending, current_time=reference_time) is False
    assert service.should_send(cancelled, current_time=reference_time) is False
    assert service.should_send(exhausted, current_time=reference_time) is False


def test_process_due_retries_marks_sent_and_persists_provider_message_id():
    db = setup_db()
    user = _user(db, "15")
    reminder = _reminder(db, user, status="failed")
    service = OutboundMessageService(db)
    reference_time = now_utc()
    message = _outbox(db, user, reminder=reminder, attempt_count=1, next_attempt_at=reference_time, index="retry-success")

    class SuccessClient:
        def __init__(self) -> None:
            self.calls = 0

        def send_text_message(self, to: str, body: str):
            self.calls += 1
            return {"messages": [{"id": "wamid-retry-success"}], "to": to, "body": body}

    client = SuccessClient()
    processed = service.process_due_retries(whatsapp_client=client, now=reference_time)

    refreshed_message = db.execute(select(OutboundMessage).where(OutboundMessage.id == message.id)).scalar_one()
    refreshed_reminder = db.execute(select(Reminder).where(Reminder.id == reminder.id)).scalar_one()
    outbound_logs = (
        db.execute(select(MessageLog).where(MessageLog.direction == "outbound").order_by(MessageLog.id))
        .scalars()
        .all()
    )

    assert processed == 1
    assert client.calls == 1
    assert refreshed_message.status == OutboundMessageService.STATUS_SENT
    assert refreshed_message.attempt_count == 2
    assert refreshed_message.provider_message_id == "wamid-retry-success"
    assert refreshed_message.next_attempt_at is not None
    assert refreshed_reminder.status == "sent"
    assert outbound_logs[-1].raw_payload["event"] == "outbound_retry_sent"
    assert outbound_logs[-1].raw_payload["outbox_id"] == refreshed_message.id


def test_process_due_retries_marks_failed_and_schedules_next_attempt():
    db = setup_db()
    user = _user(db, "16")
    reminder = _reminder(db, user, status="failed")
    service = OutboundMessageService(db)
    reference_time = now_utc()
    message = _outbox(db, user, reminder=reminder, attempt_count=1, next_attempt_at=reference_time, index="retry-failure")

    class FailingClient:
        def send_text_message(self, to: str, body: str):
            raise RuntimeError("retry send failed")

    processed = service.process_due_retries(whatsapp_client=FailingClient(), now=reference_time)

    refreshed_message = db.execute(select(OutboundMessage).where(OutboundMessage.id == message.id)).scalar_one()
    refreshed_reminder = db.execute(select(Reminder).where(Reminder.id == reminder.id)).scalar_one()
    outbound_logs = (
        db.execute(select(MessageLog).where(MessageLog.direction == "outbound").order_by(MessageLog.id))
        .scalars()
        .all()
    )

    assert processed == 0
    assert refreshed_message.status == OutboundMessageService.STATUS_FAILED
    assert refreshed_message.attempt_count == 2
    assert refreshed_message.last_error == "retry send failed"
    assert refreshed_message.next_attempt_at == reference_time + timedelta(minutes=5)
    assert refreshed_reminder.status == "failed"
    assert outbound_logs[-1].raw_payload["event"] == "outbound_retry_failed"


def test_process_due_retries_does_not_resend_sent_message():
    db = setup_db()
    user = _user(db, "17")
    reminder = _reminder(db, user, status="sent")
    service = OutboundMessageService(db)
    message = _outbox(db, user, reminder=reminder, status="sent", attempt_count=2, index="retry-sent")

    class GuardClient:
        def send_text_message(self, to: str, body: str):
            raise AssertionError("Sent outbox should not be retried")

    processed = service.process_due_retries(whatsapp_client=GuardClient(), now=now_utc())
    refreshed_message = db.execute(select(OutboundMessage).where(OutboundMessage.id == message.id)).scalar_one()

    assert processed == 0
    assert refreshed_message.status == OutboundMessageService.STATUS_SENT


def test_process_due_retries_cancels_outbox_for_cancelled_reminder():
    db = setup_db()
    user = _user(db, "18")
    reminder = _reminder(db, user, status="cancelled")
    service = OutboundMessageService(db)
    message = _outbox(db, user, reminder=reminder, attempt_count=1, index="retry-cancelled")

    class GuardClient:
        def send_text_message(self, to: str, body: str):
            raise AssertionError("Cancelled reminder should not be retried")

    processed = service.process_due_retries(whatsapp_client=GuardClient(), now=now_utc())
    refreshed_message = db.execute(select(OutboundMessage).where(OutboundMessage.id == message.id)).scalar_one()

    assert processed == 0
    assert refreshed_message.status == OutboundMessageService.STATUS_CANCELLED
    assert refreshed_message.next_attempt_at is not None
    assert "cancelled" in (refreshed_message.last_error or "").lower()


def test_process_due_retries_cancels_outbox_for_sent_reminder():
    db = setup_db()
    user = _user(db, "19")
    reminder = _reminder(db, user, status="sent")
    service = OutboundMessageService(db)
    message = _outbox(db, user, reminder=reminder, attempt_count=1, index="retry-reminder-sent")

    class GuardClient:
        def send_text_message(self, to: str, body: str):
            raise AssertionError("Sent reminder should not be retried")

    processed = service.process_due_retries(whatsapp_client=GuardClient(), now=now_utc())
    refreshed_message = db.execute(select(OutboundMessage).where(OutboundMessage.id == message.id)).scalar_one()

    assert processed == 0
    assert refreshed_message.status == OutboundMessageService.STATUS_CANCELLED
    assert refreshed_message.next_attempt_at is not None
    assert "already sent" in (refreshed_message.last_error or "").lower()


def test_scheduler_process_due_reminders_also_processes_eligible_retries():
    db = setup_db()
    user = _user(db, "20")
    reminder = _reminder(db, user, status="failed")
    outbox = _outbox(db, user, reminder=reminder, attempt_count=1, index="scheduler-retry")
    outbox_id = outbox.id
    reminder_id = reminder.id

    class SuccessClient:
        def __init__(self) -> None:
            self.calls = 0

        def send_text_message(self, to: str, body: str):
            self.calls += 1
            return {"messages": [{"id": "wamid-scheduler-retry"}]}

    client = SuccessClient()
    scheduler = SchedulerService(session_factory=lambda: db, whatsapp_client=client)

    processed_due = scheduler.process_due_reminders()

    refreshed_outbox = db.execute(select(OutboundMessage).where(OutboundMessage.id == outbox_id)).scalar_one()
    refreshed_reminder = db.execute(select(Reminder).where(Reminder.id == reminder_id)).scalar_one()

    assert processed_due == 0
    assert client.calls == 1
    assert refreshed_outbox.status == OutboundMessageService.STATUS_SENT
    assert refreshed_reminder.status == "sent"


def test_recover_stale_sending_keeps_recent_message_untouched():
    db = setup_db()
    user = _user(db, "21")
    service = OutboundMessageService(db)
    reference_time = now_utc()
    message = _outbox(db, user, status="sending", attempt_count=1, next_attempt_at=reference_time, index="stale-recent")
    _set_updated_at(db, message, reference_time - timedelta(minutes=5))

    recovered = service.recover_stale_sending(now=reference_time, stale_after_minutes=15)
    refreshed_message = db.execute(select(OutboundMessage).where(OutboundMessage.id == message.id)).scalar_one()

    assert recovered == 0
    assert refreshed_message.status == OutboundMessageService.STATUS_SENDING


def test_recover_stale_sending_marks_old_message_as_failed_conservatively():
    db = setup_db()
    user = _user(db, "22")
    reminder = _reminder(db, user, status="scheduled")
    service = OutboundMessageService(db)
    reference_time = now_utc()
    message = _outbox(db, user, reminder=reminder, status="sending", attempt_count=1, next_attempt_at=reference_time, index="stale-old")
    _set_updated_at(db, message, reference_time - timedelta(minutes=20))

    recovered = service.recover_stale_sending(now=reference_time, stale_after_minutes=15)
    refreshed_message = db.execute(select(OutboundMessage).where(OutboundMessage.id == message.id)).scalar_one()
    refreshed_reminder = db.execute(select(Reminder).where(Reminder.id == reminder.id)).scalar_one()

    assert recovered == 1
    assert refreshed_message.status == OutboundMessageService.STATUS_FAILED
    assert refreshed_message.attempt_count == 1
    assert refreshed_message.last_error == OutboundMessageService.STALE_SENDING_ERROR
    assert refreshed_message.next_attempt_at == reference_time + timedelta(minutes=1)
    assert refreshed_reminder.status == "failed"


def test_recover_stale_sending_does_not_change_old_sent_message():
    db = setup_db()
    user = _user(db, "23")
    service = OutboundMessageService(db)
    reference_time = now_utc()
    message = _outbox(db, user, status="sent", attempt_count=1, next_attempt_at=reference_time, index="stale-sent")
    _set_updated_at(db, message, reference_time - timedelta(minutes=30))

    recovered = service.recover_stale_sending(now=reference_time, stale_after_minutes=15)
    refreshed_message = db.execute(select(OutboundMessage).where(OutboundMessage.id == message.id)).scalar_one()

    assert recovered == 0
    assert refreshed_message.status == OutboundMessageService.STATUS_SENT


def test_recover_stale_sending_does_not_change_old_cancelled_message():
    db = setup_db()
    user = _user(db, "24")
    service = OutboundMessageService(db)
    reference_time = now_utc()
    message = _outbox(db, user, status="cancelled", attempt_count=1, next_attempt_at=reference_time, index="stale-cancelled")
    _set_updated_at(db, message, reference_time - timedelta(minutes=30))

    recovered = service.recover_stale_sending(now=reference_time, stale_after_minutes=15)
    refreshed_message = db.execute(select(OutboundMessage).where(OutboundMessage.id == message.id)).scalar_one()

    assert recovered == 0
    assert refreshed_message.status == OutboundMessageService.STATUS_CANCELLED


def test_recover_stale_sending_ignores_failed_message():
    db = setup_db()
    user = _user(db, "25")
    service = OutboundMessageService(db)
    reference_time = now_utc()
    message = _outbox(db, user, status="failed", attempt_count=1, next_attempt_at=reference_time, index="stale-failed")
    _set_updated_at(db, message, reference_time - timedelta(minutes=30))

    recovered = service.recover_stale_sending(now=reference_time, stale_after_minutes=15)
    refreshed_message = db.execute(select(OutboundMessage).where(OutboundMessage.id == message.id)).scalar_one()

    assert recovered == 0
    assert refreshed_message.status == OutboundMessageService.STATUS_FAILED


def test_recover_stale_sending_respects_max_attempts():
    db = setup_db()
    user = _user(db, "26")
    service = OutboundMessageService(db)
    reference_time = now_utc()
    message = _outbox(
        db,
        user,
        status="sending",
        attempt_count=3,
        max_attempts=3,
        next_attempt_at=reference_time,
        index="stale-max",
    )
    _set_updated_at(db, message, reference_time - timedelta(minutes=30))

    recovered = service.recover_stale_sending(now=reference_time, stale_after_minutes=15)
    refreshed_message = db.execute(select(OutboundMessage).where(OutboundMessage.id == message.id)).scalar_one()

    assert recovered == 1
    assert refreshed_message.status == OutboundMessageService.STATUS_FAILED
    assert refreshed_message.attempt_count == 3
    assert refreshed_message.next_attempt_at == reference_time


def test_recover_stale_sending_never_calls_send():
    db = setup_db()
    user = _user(db, "27")
    service = OutboundMessageService(db)
    reference_time = now_utc()
    message = _outbox(db, user, status="sending", attempt_count=1, next_attempt_at=reference_time, index="stale-no-send")
    _set_updated_at(db, message, reference_time - timedelta(minutes=30))

    original_send_message = service.send_message

    def fail_if_called(*args, **kwargs):
        raise AssertionError("recover_stale_sending must not call send_message")

    service.send_message = fail_if_called
    try:
        recovered = service.recover_stale_sending(now=reference_time, stale_after_minutes=15)
    finally:
        service.send_message = original_send_message

    refreshed_message = db.execute(select(OutboundMessage).where(OutboundMessage.id == message.id)).scalar_one()
    assert recovered == 1
    assert refreshed_message.status == OutboundMessageService.STATUS_FAILED


def test_scheduler_recovers_stale_sending_before_retrying():
    db = setup_db()
    user = _user(db, "28")
    reminder = _reminder(db, user, status="scheduled")
    reference_time = now_utc()
    message = _outbox(db, user, reminder=reminder, status="sending", attempt_count=1, next_attempt_at=reference_time, index="scheduler-stale")
    _set_updated_at(db, message, reference_time - timedelta(minutes=20))

    class GuardClient:
        def __init__(self) -> None:
            self.calls = 0

        def send_text_message(self, to: str, body: str):
            self.calls += 1
            raise AssertionError("Stale recovery must not resend immediately")

    client = GuardClient()
    scheduler = SchedulerService(session_factory=lambda: db, whatsapp_client=client)

    processed = scheduler.process_outbox_retries(now=reference_time)

    refreshed_message = db.execute(select(OutboundMessage).where(OutboundMessage.id == message.id)).scalar_one()
    refreshed_reminder = db.execute(select(Reminder).where(Reminder.id == reminder.id)).scalar_one()

    assert processed == 0
    assert client.calls == 0
    assert refreshed_message.status == OutboundMessageService.STATUS_FAILED
    assert refreshed_message.next_attempt_at == reference_time + timedelta(minutes=1)
    assert refreshed_reminder.status == "failed"
