from datetime import timedelta

from sqlalchemy import create_engine
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import sessionmaker

import app.models  # noqa: F401
from app.core.database import Base
from app.models.outbound_message import OutboundMessage
from app.models.user import User
from app.repositories.outbound_message_repository import OutboundMessageRepository
from app.services.reminder_service import OutboundDispatchPlan
from app.services.outbound_message_service import OutboundMessageService
from app.utils.datetime_utils import now_utc


def setup_db():
    engine = create_engine("sqlite:///:memory:", future=True, connect_args={"check_same_thread": False})
    TestingSessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)
    Base.metadata.create_all(bind=engine)
    return TestingSessionLocal()


def _user(db):
    user = User(whatsapp_id="5511999999999", phone_number="5511999999999")
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def test_create_outbound_message_pending():
    db = setup_db()
    user = _user(db)
    repository = OutboundMessageRepository(db)
    message = OutboundMessage(
        user_id=user.id,
        phone_number=user.phone_number,
        channel="whatsapp",
        message_type="text",
        body="Ola",
        status="pending",
        attempt_count=0,
        max_attempts=3,
        next_attempt_at=now_utc(),
        idempotency_key="test:pending:1",
    )

    created = repository.create(message)

    assert created.id is not None
    assert created.status == "pending"
    assert created.idempotency_key == "test:pending:1"


def test_outbound_message_idempotency_key_is_unique():
    db = setup_db()
    user = _user(db)
    repository = OutboundMessageRepository(db)

    repository.create(
        OutboundMessage(
            user_id=user.id,
            phone_number=user.phone_number,
            channel="whatsapp",
            message_type="text",
            body="Primeira",
            status="pending",
            attempt_count=0,
            max_attempts=3,
            next_attempt_at=now_utc(),
            idempotency_key="test:unique:1",
        )
    )

    try:
        repository.create(
            OutboundMessage(
                user_id=user.id,
                phone_number=user.phone_number,
                channel="whatsapp",
                message_type="text",
                body="Segunda",
                status="pending",
                attempt_count=0,
                max_attempts=3,
                next_attempt_at=now_utc(),
                idempotency_key="test:unique:1",
            )
        )
    except IntegrityError:
        db.rollback()
    else:
        raise AssertionError("Expected unique constraint on idempotency_key")


def test_repository_lists_messages_by_status():
    db = setup_db()
    user = _user(db)
    repository = OutboundMessageRepository(db)

    for index, status in enumerate(["pending", "sent", "pending"], start=1):
        repository.create(
            OutboundMessage(
                user_id=user.id,
                phone_number=user.phone_number,
                channel="whatsapp",
                message_type="text",
                body=f"Mensagem {index}",
                status=status,
                attempt_count=0,
                max_attempts=3,
                next_attempt_at=now_utc(),
                idempotency_key=f"test:list:{index}",
            ),
            commit=False,
        )
    db.commit()

    pending_messages = repository.list_by_status("pending")

    assert len(pending_messages) == 2
    assert all(message.status == "pending" for message in pending_messages)


def test_mark_outbound_message_as_sent():
    db = setup_db()
    user = _user(db)
    service = OutboundMessageService(db)
    message = OutboundMessage(
        user_id=user.id,
        phone_number=user.phone_number,
        channel="whatsapp",
        message_type="text",
        body="Ola",
        status="pending",
        attempt_count=0,
        max_attempts=3,
        next_attempt_at=now_utc(),
        idempotency_key="test:sent:1",
    )
    db.add(message)
    db.commit()
    db.refresh(message)

    service.mark_sending(message)
    service.mark_sent(message, provider_message_id="wamid-provider-1")

    assert message.status == "sent"
    assert message.provider_message_id == "wamid-provider-1"
    assert message.attempt_count == 1


def test_mark_outbound_message_as_failed_increments_attempt_and_saves_error():
    db = setup_db()
    user = _user(db)
    service = OutboundMessageService(db)
    message = OutboundMessage(
        user_id=user.id,
        phone_number=user.phone_number,
        channel="whatsapp",
        message_type="text",
        body="Ola",
        status="pending",
        attempt_count=0,
        max_attempts=3,
        next_attempt_at=now_utc() - timedelta(minutes=1),
        idempotency_key="test:failed:1",
    )
    db.add(message)
    db.commit()
    db.refresh(message)

    service.mark_failed(message, error="network timeout")

    assert message.status == "failed"
    assert message.attempt_count == 1
    assert message.last_error == "network timeout"


def test_get_or_create_due_message_reuses_existing_idempotency_key():
    db = setup_db()
    user = _user(db)
    service = OutboundMessageService(db)
    plan = OutboundDispatchPlan(delivery_mode="text", window_open=True)
    reminder_stub = type(
        "ReminderStub",
        (),
        {
            "id": 10,
            "user_id": user.id,
            "user": user,
        },
    )()

    first = service.get_or_create_due_message(reminder_stub, body="Lembrete", plan=plan)
    second = service.get_or_create_due_message(reminder_stub, body="Lembrete", plan=plan)

    assert first.id == second.id
    assert first.idempotency_key == "reminder:10:due"
