import logging
import hmac
import json
from collections.abc import Generator
from datetime import timedelta
from hashlib import sha256

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker

import app.models  # noqa: F401
from app.core.config import settings
from app.core.database import Base, get_db
from app.main import app
from app.models.message_log import MessageLog
from app.models.outbound_message import OutboundMessage
from app.models.pending_reminder import PendingReminder
from app.models.reminder import Reminder
from app.models.user import User
from app.repositories.message_log_repository import MessageLogRepository
from app.schemas.reminder import PendingReminderCreate, ReminderCreate
from app.services.reminder_service import ReminderService
from app.services.scheduler_service import SchedulerService
from app.utils.datetime_utils import now_utc
from app.utils.text_utils import normalize_text


class FakeWhatsAppService:
    def __init__(self) -> None:
        self.sent_messages: list[dict[str, str | bool]] = []

    def send_text_message(self, to: str, body: str) -> dict[str, str | bool]:
        payload = {"mock": True, "to": to, "message_type": "text", "body": body}
        self.sent_messages.append(payload)
        return payload

    def send_template_message(self, to: str, template_name: str, language_code: str, components=None) -> dict[str, str | bool]:
        payload = {
            "mock": True,
            "to": to,
            "message_type": "template",
            "template_name": template_name,
            "language_code": language_code,
        }
        self.sent_messages.append(payload)
        return payload


def _build_test_context(tmp_path):
    database_path = tmp_path / "integration.db"
    engine = create_engine(
        f"sqlite:///{database_path}",
        future=True,
        connect_args={"check_same_thread": False},
    )
    testing_session_local = sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)
    Base.metadata.create_all(bind=engine)

    def override_get_db() -> Generator[Session, None, None]:
        db = testing_session_local()
        try:
            yield db
        finally:
            db.close()

    original_scheduler_enabled = settings.scheduler_enabled
    settings.scheduler_enabled = False
    app.dependency_overrides[get_db] = override_get_db

    return engine, testing_session_local, original_scheduler_enabled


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


def _status_payload(
    status: str,
    *,
    status_id: str = "wamid-status-1",
    recipient_id: str = "5511999999999",
    timestamp: str = "1718123456",
    errors: list[dict] | None = None,
    conversation: dict | None = None,
    pricing: dict | None = None,
) -> dict:
    status_event: dict[str, object] = {
        "id": status_id,
        "status": status,
        "recipient_id": recipient_id,
        "timestamp": timestamp,
    }
    if errors is not None:
        status_event["errors"] = errors
    if conversation is not None:
        status_event["conversation"] = conversation
    if pricing is not None:
        status_event["pricing"] = pricing
    return {
        "object": "whatsapp_business_account",
        "entry": [
            {
                "changes": [
                    {
                        "value": {
                            "statuses": [status_event],
                        }
                    }
                ]
            }
        ],
    }


def _payload_with_statuses(message_id: str, body: str, status_event: dict, wa_id: str = "5511999999999") -> dict:
    payload = _payload(message_id, body, wa_id=wa_id)
    payload["entry"][0]["changes"][0]["value"]["statuses"] = [status_event]
    return payload


def _payload_bytes(payload: dict) -> bytes:
    return json.dumps(payload, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def _signature_for(raw_body: bytes, app_secret: str) -> str:
    digest = hmac.new(app_secret.encode("utf-8"), raw_body, sha256).hexdigest()
    return f"sha256={digest}"


def _outbound_logs(db: Session) -> list[MessageLog]:
    return (
        db.execute(select(MessageLog).where(MessageLog.direction == "outbound").order_by(MessageLog.id))
        .scalars()
        .all()
    )


def _status_logs(db: Session) -> list[MessageLog]:
    return (
        db.execute(select(MessageLog).where(MessageLog.message_type == "status").order_by(MessageLog.id))
        .scalars()
        .all()
    )


def _create_outbox(
    db: Session,
    *,
    provider_message_id: str,
    status: str = "sending",
    phone_number: str = "5511999999999",
    raw_payload: dict | None = None,
    attempt_count: int = 1,
    max_attempts: int = 3,
) -> tuple[User, OutboundMessage]:
    user = User(whatsapp_id=phone_number, phone_number=phone_number)
    db.add(user)
    db.commit()
    db.refresh(user)

    outbox = OutboundMessage(
        user_id=user.id,
        phone_number=user.phone_number,
        channel="whatsapp",
        message_type="text",
        body="Mensagem de teste",
        status=status,
        attempt_count=attempt_count,
        max_attempts=max_attempts,
        next_attempt_at=now_utc(),
        provider_message_id=provider_message_id,
        idempotency_key=f"test:outbox:{provider_message_id}",
        raw_payload=raw_payload,
    )
    db.add(outbox)
    db.commit()
    db.refresh(outbox)
    return user, outbox


def _assert_processed(response, *, handled: int, statuses: int = 0, duplicates: int = 0, ignored: int = 0, errors: int = 0) -> None:
    assert response.status_code == 200
    assert response.json() == {
        "status": "processed",
        "handled": handled,
        "statuses": statuses,
        "duplicates": duplicates,
        "ignored": ignored,
        "errors": errors,
    }


def test_api_smoke_flow(tmp_path):
    engine, testing_session_local, original_scheduler_enabled = _build_test_context(tmp_path)

    try:
        with TestClient(app) as client:
            health_response = client.get("/health")
            assert health_response.status_code == 200
            assert health_response.json() == {"status": "ok"}

            verify_response = client.get(
                "/webhook",
                params={
                    "hub.mode": "subscribe",
                    "hub.verify_token": settings.whatsapp_verify_token,
                    "hub.challenge": "123456",
                },
            )
            assert verify_response.status_code == 200
            assert verify_response.text == "123456"

            first_response = client.post(
                "/webhook",
                json=_payload("wamid-123", "Me lembre amanha as 9h de tomar o remedio"),
            )
            _assert_processed(first_response, handled=1)

            confirm_response = client.post("/webhook", json=_payload("wamid-124", "sim"))
            _assert_processed(confirm_response, handled=1)

        with testing_session_local() as db:
            saved_user = db.execute(select(User)).scalar_one()
            saved_reminder = db.execute(select(Reminder)).scalar_one()
            saved_pending = db.execute(select(PendingReminder)).scalar_one()
            logs = db.execute(select(MessageLog).order_by(MessageLog.id)).scalars().all()

            assert saved_user.phone_number == "5511999999999"
            assert saved_pending.status == "confirmed"
            assert saved_reminder.description == "tomar o remedio"
            assert saved_reminder.status == "scheduled"
            assert any(log.direction == "outbound" and "posso salvar" in normalize_text(log.content or "") for log in logs)
            assert any(log.direction == "outbound" and "combinado" in normalize_text(log.content or "") for log in logs)

            reminder_service = ReminderService(db)
            reminder_service.create_reminder(
                ReminderCreate(
                    user_id=saved_user.id,
                    description="ligar para a filha",
                    remind_at=now_utc() - timedelta(minutes=1),
                )
            )

        fake_whatsapp = FakeWhatsAppService()
        scheduler = SchedulerService(
            session_factory=testing_session_local,
            whatsapp_client=fake_whatsapp,
        )
        processed = scheduler.process_due_reminders()

        assert processed == 1
        assert len(fake_whatsapp.sent_messages) == 1
        assert "ligar para a filha" in str(fake_whatsapp.sent_messages[0]["body"])
    finally:
        app.dependency_overrides.clear()
        settings.scheduler_enabled = original_scheduler_enabled
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_webhook_get_with_invalid_verify_token_returns_403(tmp_path):
    engine, testing_session_local, original_scheduler_enabled = _build_test_context(tmp_path)

    try:
        with TestClient(app) as client:
            response = client.get(
                "/webhook",
                params={
                    "hub.mode": "subscribe",
                    "hub.verify_token": "wrong-token",
                    "hub.challenge": "12345",
                },
            )
            assert response.status_code == 403
            assert response.text != "12345"
    finally:
        app.dependency_overrides.clear()
        settings.scheduler_enabled = original_scheduler_enabled
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_webhook_get_with_missing_params_returns_400(tmp_path):
    engine, testing_session_local, original_scheduler_enabled = _build_test_context(tmp_path)

    try:
        with TestClient(app) as client:
            response = client.get(
                "/webhook",
                params={
                    "hub.mode": "subscribe",
                    "hub.verify_token": settings.whatsapp_verify_token,
                },
            )
            assert response.status_code == 400
    finally:
        app.dependency_overrides.clear()
        settings.scheduler_enabled = original_scheduler_enabled
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_webhook_post_without_signature_still_works_when_signature_not_required(tmp_path, monkeypatch):
    engine, testing_session_local, original_scheduler_enabled = _build_test_context(tmp_path)
    monkeypatch.setattr(settings, "whatsapp_require_signature", False)

    try:
        with TestClient(app) as client:
            response = client.post("/webhook", json=_payload("wamid-signature-off-1", "Me lembre amanha as 9h de tomar o remedio"))
            _assert_processed(response, handled=1)
    finally:
        app.dependency_overrides.clear()
        settings.scheduler_enabled = original_scheduler_enabled
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_webhook_post_with_valid_signature_processes_payload(tmp_path, monkeypatch):
    engine, testing_session_local, original_scheduler_enabled = _build_test_context(tmp_path)
    monkeypatch.setattr(settings, "whatsapp_require_signature", True)
    monkeypatch.setattr(settings, "whatsapp_app_secret", "top-secret")
    payload = _payload("wamid-signature-on-1", "Me lembre amanha as 9h de tomar o remedio")
    raw_body = _payload_bytes(payload)
    signature = _signature_for(raw_body, settings.whatsapp_app_secret)

    try:
        with TestClient(app) as client:
            response = client.post(
                "/webhook",
                content=raw_body,
                headers={"Content-Type": "application/json", "X-Hub-Signature-256": signature},
            )
            _assert_processed(response, handled=1)
    finally:
        app.dependency_overrides.clear()
        settings.scheduler_enabled = original_scheduler_enabled
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_webhook_post_with_required_signature_missing_is_rejected(tmp_path, monkeypatch):
    engine, testing_session_local, original_scheduler_enabled = _build_test_context(tmp_path)
    monkeypatch.setattr(settings, "whatsapp_require_signature", True)
    monkeypatch.setattr(settings, "whatsapp_app_secret", "top-secret")

    try:
        with TestClient(app) as client:
            response = client.post("/webhook", json=_payload("wamid-signature-missing-1", "Me lembre amanha as 9h de tomar o remedio"))
            assert response.status_code == 403

        with testing_session_local() as db:
            assert db.execute(select(User)).scalars().all() == []
            assert db.execute(select(Reminder)).scalars().all() == []
            assert db.execute(select(PendingReminder)).scalars().all() == []
            assert db.execute(select(MessageLog)).scalars().all() == []
    finally:
        app.dependency_overrides.clear()
        settings.scheduler_enabled = original_scheduler_enabled
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_webhook_post_with_invalid_signature_is_rejected(tmp_path, monkeypatch, caplog):
    engine, testing_session_local, original_scheduler_enabled = _build_test_context(tmp_path)
    monkeypatch.setattr(settings, "whatsapp_require_signature", True)
    monkeypatch.setattr(settings, "whatsapp_app_secret", "top-secret")
    payload = _payload("wamid-signature-invalid-1", "Me lembre amanha as 9h de tomar o remedio")
    raw_body = _payload_bytes(payload)
    caplog.set_level(logging.WARNING)

    try:
        with TestClient(app) as client:
            response = client.post(
                "/webhook",
                content=raw_body,
                headers={"Content-Type": "application/json", "X-Hub-Signature-256": "sha256=invalid"},
            )
            assert response.status_code == 403

        with testing_session_local() as db:
            assert db.execute(select(User)).scalars().all() == []
            assert db.execute(select(Reminder)).scalars().all() == []
            assert db.execute(select(PendingReminder)).scalars().all() == []
            assert db.execute(select(MessageLog)).scalars().all() == []

        assert "top-secret" not in caplog.text
        assert "sha256=invalid" not in caplog.text
    finally:
        app.dependency_overrides.clear()
        settings.scheduler_enabled = original_scheduler_enabled
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_webhook_signature_uses_raw_body(tmp_path, monkeypatch):
    engine, testing_session_local, original_scheduler_enabled = _build_test_context(tmp_path)
    monkeypatch.setattr(settings, "whatsapp_require_signature", True)
    monkeypatch.setattr(settings, "whatsapp_app_secret", "top-secret")
    payload = _payload("wamid-signature-raw-1", "Me lembre amanha as 9h de tomar o remedio")
    pretty_body = json.dumps(payload, indent=2, ensure_ascii=False).encode("utf-8")
    compact_body = _payload_bytes(payload)
    compact_signature = _signature_for(compact_body, settings.whatsapp_app_secret)

    try:
        with TestClient(app) as client:
            response = client.post(
                "/webhook",
                content=pretty_body,
                headers={"Content-Type": "application/json", "X-Hub-Signature-256": compact_signature},
            )
            assert response.status_code == 403

            valid_response = client.post(
                "/webhook",
                content=pretty_body,
                headers={
                    "Content-Type": "application/json",
                    "X-Hub-Signature-256": _signature_for(pretty_body, settings.whatsapp_app_secret),
                },
            )
            _assert_processed(valid_response, handled=1)
    finally:
        app.dependency_overrides.clear()
        settings.scheduler_enabled = original_scheduler_enabled
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_clear_message_creates_pending_confirmation_not_reminder(tmp_path):
    engine, testing_session_local, original_scheduler_enabled = _build_test_context(tmp_path)

    try:
        with TestClient(app) as client:
            response = client.post(
                "/webhook",
                json=_payload("wamid-pending-1", "Me lembre amanha cedo de tomar o remedio"),
            )
            _assert_processed(response, handled=1)

        with testing_session_local() as db:
            reminders = db.execute(select(Reminder)).scalars().all()
            pendings = db.execute(select(PendingReminder)).scalars().all()
            outbound_logs = _outbound_logs(db)

            assert reminders == []
            assert len(pendings) == 1
            assert pendings[0].status == "pending"
            assert pendings[0].state == ReminderService.STATE_AWAITING_CONFIRMATION
            assert pendings[0].pending_date is not None
            assert pendings[0].pending_time == "08:00"
            assert len(outbound_logs) == 1
            assert outbound_logs[0].raw_payload["kind"] == "confirmation_request"
            assert "posso salvar" in normalize_text(outbound_logs[0].content or "")
    finally:
        app.dependency_overrides.clear()
        settings.scheduler_enabled = original_scheduler_enabled
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_missing_datetime_pending_then_completion_then_confirmation_creates_reminder(tmp_path):
    engine, testing_session_local, original_scheduler_enabled = _build_test_context(tmp_path)

    try:
        with TestClient(app) as client:
            first = client.post("/webhook", json=_payload("wamid-multi-1", "Me lembre de tomar o remedio"))
            second = client.post("/webhook", json=_payload("wamid-multi-2", "amanha as 8h"))
            third = client.post("/webhook", json=_payload("wamid-multi-3", "sim"))

            _assert_processed(first, handled=1)
            _assert_processed(second, handled=1)
            _assert_processed(third, handled=1)

        with testing_session_local() as db:
            reminders = db.execute(select(Reminder)).scalars().all()
            pending = db.execute(select(PendingReminder)).scalar_one()
            outbound_logs = _outbound_logs(db)

            assert len(reminders) == 1
            assert pending.status == "confirmed"
            assert pending.state == ReminderService.STATE_AWAITING_CONFIRMATION
            assert pending.pending_date is not None
            assert pending.pending_time == "08:00"
            assert outbound_logs[0].raw_payload["kind"] == "clarification_pending"
            assert "qual dia e horario" in normalize_text(outbound_logs[0].content or "")
            assert "posco salvar" not in normalize_text(outbound_logs[0].content or "")
            assert outbound_logs[1].raw_payload["kind"] == "confirmation_request"
            assert "amanha as 08:00" in normalize_text(outbound_logs[1].content or "")
            assert outbound_logs[2].raw_payload["kind"] == "confirmation_final"
    finally:
        app.dependency_overrides.clear()
        settings.scheduler_enabled = original_scheduler_enabled
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_missing_only_time_flow(tmp_path):
    engine, testing_session_local, original_scheduler_enabled = _build_test_context(tmp_path)

    try:
        with TestClient(app) as client:
            first = client.post("/webhook", json=_payload("wamid-time-1", "Tenho consulta amanha"))
            second = client.post("/webhook", json=_payload("wamid-time-2", "as 14h"))
            third = client.post("/webhook", json=_payload("wamid-time-3", "sim"))

            _assert_processed(first, handled=1)
            _assert_processed(second, handled=1)
            _assert_processed(third, handled=1)

        with testing_session_local() as db:
            reminder = db.execute(select(Reminder)).scalar_one()
            pending = db.execute(select(PendingReminder)).scalar_one()
            outbound_logs = _outbound_logs(db)

            assert pending.status == "confirmed"
            assert pending.pending_date is not None
            assert pending.pending_time == "14:00"
            assert reminder.description == "consulta"
            assert outbound_logs[0].raw_payload["kind"] == "clarification_pending"
            assert "qual horario" in normalize_text(outbound_logs[0].content or "")
            assert "amanha as 14:00" in normalize_text(outbound_logs[1].content or "")
    finally:
        app.dependency_overrides.clear()
        settings.scheduler_enabled = original_scheduler_enabled
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_missing_only_date_flow(tmp_path):
    engine, testing_session_local, original_scheduler_enabled = _build_test_context(tmp_path)

    try:
        with TestClient(app) as client:
            first = client.post("/webhook", json=_payload("wamid-date-1", "Me lembre as 9h de tomar o remedio"))
            second = client.post("/webhook", json=_payload("wamid-date-2", "amanha"))
            third = client.post("/webhook", json=_payload("wamid-date-3", "sim"))

            _assert_processed(first, handled=1)
            _assert_processed(second, handled=1)
            _assert_processed(third, handled=1)

        with testing_session_local() as db:
            reminder = db.execute(select(Reminder)).scalar_one()
            pending = db.execute(select(PendingReminder)).scalar_one()
            outbound_logs = _outbound_logs(db)

            assert pending.status == "confirmed"
            assert pending.pending_date is not None
            assert pending.pending_time == "09:00"
            assert reminder.description == "tomar o remedio"
            assert outbound_logs[0].raw_payload["kind"] == "clarification_pending"
            assert "para qual dia" in normalize_text(outbound_logs[0].content or "")
            assert "amanha as 09:00" in normalize_text(outbound_logs[1].content or "")
    finally:
        app.dependency_overrides.clear()
        settings.scheduler_enabled = original_scheduler_enabled
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_positive_confirmation_creates_reminder(tmp_path):
    engine, testing_session_local, original_scheduler_enabled = _build_test_context(tmp_path)

    try:
        with TestClient(app) as client:
            client.post("/webhook", json=_payload("wamid-confirm-1", "Me lembre amanha cedo de tomar o remedio"))
            response = client.post("/webhook", json=_payload("wamid-confirm-2", "sim"))
            _assert_processed(response, handled=1)

        with testing_session_local() as db:
            reminders = db.execute(select(Reminder)).scalars().all()
            pendings = db.execute(select(PendingReminder)).scalars().all()
            outbound_logs = _outbound_logs(db)

            assert len(reminders) == 1
            assert len(pendings) == 1
            assert pendings[0].status == "confirmed"
            assert outbound_logs[-1].raw_payload["kind"] == "confirmation_final"
            assert "combinado" in normalize_text(outbound_logs[-1].content or "")
    finally:
        app.dependency_overrides.clear()
        settings.scheduler_enabled = original_scheduler_enabled
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_negative_confirmation_cancels_pending(tmp_path):
    engine, testing_session_local, original_scheduler_enabled = _build_test_context(tmp_path)

    try:
        with TestClient(app) as client:
            client.post("/webhook", json=_payload("wamid-cancel-1", "Me lembre amanha cedo de tomar o remedio"))
            response = client.post("/webhook", json=_payload("wamid-cancel-2", "nao"))
            _assert_processed(response, handled=1)

        with testing_session_local() as db:
            reminders = db.execute(select(Reminder)).scalars().all()
            pendings = db.execute(select(PendingReminder)).scalars().all()
            outbound_logs = _outbound_logs(db)

            assert reminders == []
            assert len(pendings) == 1
            assert pendings[0].status == "cancelled"
            assert "nao salvei" in normalize_text(outbound_logs[-1].content or "")
    finally:
        app.dependency_overrides.clear()
        settings.scheduler_enabled = original_scheduler_enabled
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_awaiting_confirmation_with_ambiguous_reply_keeps_pending(tmp_path):
    engine, testing_session_local, original_scheduler_enabled = _build_test_context(tmp_path)

    try:
        with TestClient(app) as client:
            client.post("/webhook", json=_payload("wamid-confirm-amb-1", "Me lembre amanha cedo de tomar o remedio"))
            response = client.post("/webhook", json=_payload("wamid-confirm-amb-2", "talvez"))
            _assert_processed(response, handled=1)

        with testing_session_local() as db:
            reminders = db.execute(select(Reminder)).scalars().all()
            pending = db.execute(select(PendingReminder)).scalar_one()
            outbound_logs = _outbound_logs(db)

            assert reminders == []
            assert pending.status == "pending"
            assert pending.state == ReminderService.STATE_AWAITING_CONFIRMATION
            assert "responda sim para salvar ou nao para cancelar" in normalize_text(outbound_logs[-1].content or "")
    finally:
        app.dependency_overrides.clear()
        settings.scheduler_enabled = original_scheduler_enabled
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_awaiting_confirmation_accepts_alternative_positive_reply(tmp_path):
    engine, testing_session_local, original_scheduler_enabled = _build_test_context(tmp_path)

    try:
        with TestClient(app) as client:
            client.post("/webhook", json=_payload("wamid-confirm-alt-pos-1", "Me lembre amanha cedo de tomar o remedio"))
            response = client.post("/webhook", json=_payload("wamid-confirm-alt-pos-2", "beleza"))
            _assert_processed(response, handled=1)

        with testing_session_local() as db:
            reminders = db.execute(select(Reminder)).scalars().all()
            pending = db.execute(select(PendingReminder)).scalar_one()

            assert len(reminders) == 1
            assert pending.status == "confirmed"
    finally:
        app.dependency_overrides.clear()
        settings.scheduler_enabled = original_scheduler_enabled
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_awaiting_confirmation_accepts_alternative_negative_reply(tmp_path):
    engine, testing_session_local, original_scheduler_enabled = _build_test_context(tmp_path)

    try:
        with TestClient(app) as client:
            client.post("/webhook", json=_payload("wamid-confirm-alt-neg-1", "Me lembre amanha cedo de tomar o remedio"))
            response = client.post("/webhook", json=_payload("wamid-confirm-alt-neg-2", "deixa pra la"))
            _assert_processed(response, handled=1)

        with testing_session_local() as db:
            reminders = db.execute(select(Reminder)).scalars().all()
            pending = db.execute(select(PendingReminder)).scalar_one()

            assert reminders == []
            assert pending.status == "cancelled"
    finally:
        app.dependency_overrides.clear()
        settings.scheduler_enabled = original_scheduler_enabled
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_awaiting_confirmation_with_edit_attempt_keeps_pending(tmp_path):
    engine, testing_session_local, original_scheduler_enabled = _build_test_context(tmp_path)

    try:
        with TestClient(app) as client:
            client.post("/webhook", json=_payload("wamid-confirm-edit-1", "Me lembre amanha cedo de tomar o remedio"))
            response = client.post("/webhook", json=_payload("wamid-confirm-edit-2", "muda para 9h"))
            _assert_processed(response, handled=1)

        with testing_session_local() as db:
            reminders = db.execute(select(Reminder)).scalars().all()
            pending = db.execute(select(PendingReminder)).scalar_one()
            outbound_logs = _outbound_logs(db)

            assert reminders == []
            assert pending.status == "pending"
            assert pending.state == ReminderService.STATE_AWAITING_CONFIRMATION
            assert pending.pending_time == "08:00"
            assert "ainda nao consigo editar esse lembrete" in normalize_text(outbound_logs[-1].content or "")
    finally:
        app.dependency_overrides.clear()
        settings.scheduler_enabled = original_scheduler_enabled
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_awaiting_confirmation_with_strong_new_reminder_replaces_previous_pending(tmp_path):
    engine, testing_session_local, original_scheduler_enabled = _build_test_context(tmp_path)

    try:
        with TestClient(app) as client:
            client.post("/webhook", json=_payload("wamid-confirm-replace-1", "Me lembre amanha cedo de tomar o remedio"))
            response = client.post("/webhook", json=_payload("wamid-confirm-replace-2", "me lembre sexta as 9h de pagar conta"))
            _assert_processed(response, handled=1)

        with testing_session_local() as db:
            reminders = db.execute(select(Reminder)).scalars().all()
            pendings = db.execute(select(PendingReminder).order_by(PendingReminder.id)).scalars().all()
            outbound_logs = _outbound_logs(db)

            assert reminders == []
            assert len(pendings) == 2
            assert pendings[0].status == "cancelled"
            assert pendings[1].status == "pending"
            assert pendings[1].state == ReminderService.STATE_AWAITING_CONFIRMATION
            assert pendings[1].description == "pagar conta"
            assert outbound_logs[-1].raw_payload["kind"] == "confirmation_request"
    finally:
        app.dependency_overrides.clear()
        settings.scheduler_enabled = original_scheduler_enabled
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_sim_with_incomplete_pending_returns_missing_info(tmp_path):
    engine, testing_session_local, original_scheduler_enabled = _build_test_context(tmp_path)

    try:
        with TestClient(app) as client:
            client.post("/webhook", json=_payload("wamid-inc-1", "Me lembre de tomar agua"))
            response = client.post("/webhook", json=_payload("wamid-inc-2", "sim"))
            _assert_processed(response, handled=1)

        with testing_session_local() as db:
            reminders = db.execute(select(Reminder)).scalars().all()
            pending = db.execute(select(PendingReminder)).scalar_one()
            outbound_logs = _outbound_logs(db)

            assert reminders == []
            assert pending.status == "pending"
            assert pending.state == ReminderService.STATE_AWAITING_DATETIME
            assert "ainda preciso saber o dia e horario" in normalize_text(outbound_logs[-1].content or "")
    finally:
        app.dependency_overrides.clear()
        settings.scheduler_enabled = original_scheduler_enabled
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_nao_with_incomplete_pending_cancels_pending(tmp_path):
    engine, testing_session_local, original_scheduler_enabled = _build_test_context(tmp_path)

    try:
        with TestClient(app) as client:
            client.post("/webhook", json=_payload("wamid-inc-cancel-1", "Me lembre de tomar agua"))
            response = client.post("/webhook", json=_payload("wamid-inc-cancel-2", "nao"))
            _assert_processed(response, handled=1)

        with testing_session_local() as db:
            reminders = db.execute(select(Reminder)).scalars().all()
            pending = db.execute(select(PendingReminder)).scalar_one()
            outbound_logs = _outbound_logs(db)

            assert reminders == []
            assert pending.status == "cancelled"
            assert "nao salvei" in normalize_text(outbound_logs[-1].content or "")
    finally:
        app.dependency_overrides.clear()
        settings.scheduler_enabled = original_scheduler_enabled
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_sim_without_pending_returns_friendly_message(tmp_path):
    engine, testing_session_local, original_scheduler_enabled = _build_test_context(tmp_path)

    try:
        with TestClient(app) as client:
            response = client.post("/webhook", json=_payload("wamid-no-pending-1", "sim"))
            _assert_processed(response, handled=1)

        with testing_session_local() as db:
            reminders = db.execute(select(Reminder)).scalars().all()
            pendings = db.execute(select(PendingReminder)).scalars().all()
            outbound_logs = _outbound_logs(db)

            assert reminders == []
            assert pendings == []
            assert len(outbound_logs) == 1
            assert "nao ha lembrete aguardando confirmacao" in normalize_text(outbound_logs[0].content or "")
    finally:
        app.dependency_overrides.clear()
        settings.scheduler_enabled = original_scheduler_enabled
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_nao_without_pending_returns_friendly_message(tmp_path):
    engine, testing_session_local, original_scheduler_enabled = _build_test_context(tmp_path)

    try:
        with TestClient(app) as client:
            response = client.post("/webhook", json=_payload("wamid-no-pending-2", "nao"))
            _assert_processed(response, handled=1)

        with testing_session_local() as db:
            outbound_logs = _outbound_logs(db)
            assert len(outbound_logs) == 1
            assert "nao ha lembrete aguardando confirmacao para cancelar" in normalize_text(outbound_logs[0].content or "")
    finally:
        app.dependency_overrides.clear()
        settings.scheduler_enabled = original_scheduler_enabled
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_list_reminders_without_saved_items_returns_empty_message(tmp_path):
    engine, testing_session_local, original_scheduler_enabled = _build_test_context(tmp_path)

    try:
        with TestClient(app) as client:
            response = client.post("/webhook", json=_payload("wamid-list-empty-1", "meus lembretes"))
            _assert_processed(response, handled=1)

        with testing_session_local() as db:
            reminders = db.execute(select(Reminder)).scalars().all()
            pendings = db.execute(select(PendingReminder)).scalars().all()
            outbound_logs = _outbound_logs(db)

            assert reminders == []
            assert pendings == []
            assert len(outbound_logs) == 1
            assert outbound_logs[-1].raw_payload["kind"] == "list_reminders"
            assert "nao tem lembretes futuros salvos" in normalize_text(outbound_logs[-1].content or "")
    finally:
        app.dependency_overrides.clear()
        settings.scheduler_enabled = original_scheduler_enabled
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_list_reminders_returns_upcoming_scheduled_in_order(tmp_path):
    engine, testing_session_local, original_scheduler_enabled = _build_test_context(tmp_path)

    try:
        with testing_session_local() as db:
            user = User(whatsapp_id="5511999999999", phone_number="5511999999999", name="Maria")
            db.add(user)
            db.commit()
            db.refresh(user)

            reminder_service = ReminderService(db)
            reminder_service.create_reminder(
                ReminderCreate(user_id=user.id, description="consulta medica", remind_at=now_utc() + timedelta(days=2))
            )
            reminder_service.create_reminder(
                ReminderCreate(user_id=user.id, description="tomar o remedio", remind_at=now_utc() + timedelta(days=1))
            )

        with TestClient(app) as client:
            response = client.post("/webhook", json=_payload("wamid-list-1", "quais sao meus lembretes?"))
            _assert_processed(response, handled=1)

        with testing_session_local() as db:
            outbound_logs = _outbound_logs(db)
            content = normalize_text(outbound_logs[-1].content or "")

            assert outbound_logs[-1].raw_payload["kind"] == "list_reminders"
            assert "voce tem 2 lembretes futuros" in content
            assert "1. amanha" in content
            assert "tomar o remedio" in content
            assert "2. sexta-feira" in content or "2. quinta-feira" in content or "2. sabado" in content or "2. domingo" in content or "2. segunda-feira" in content or "2. terca-feira" in content or "2. quarta-feira" in content
            assert content.index("tomar o remedio") < content.index("consulta medica")
    finally:
        app.dependency_overrides.clear()
        settings.scheduler_enabled = original_scheduler_enabled
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_list_reminders_ignores_sent_failed_and_past_items(tmp_path):
    engine, testing_session_local, original_scheduler_enabled = _build_test_context(tmp_path)

    try:
        with testing_session_local() as db:
            user = User(whatsapp_id="5511999999999", phone_number="5511999999999", name="Maria")
            db.add(user)
            db.commit()
            db.refresh(user)

            reminder_service = ReminderService(db)
            future_reminder = reminder_service.create_reminder(
                ReminderCreate(user_id=user.id, description="futuro scheduled", remind_at=now_utc() + timedelta(days=1))
            )
            sent_reminder = reminder_service.create_reminder(
                ReminderCreate(user_id=user.id, description="ja enviado", remind_at=now_utc() + timedelta(days=2))
            )
            sent_reminder.status = "sent"
            past_reminder = reminder_service.create_reminder(
                ReminderCreate(user_id=user.id, description="passado", remind_at=now_utc() - timedelta(days=1))
            )
            failed_reminder = reminder_service.create_reminder(
                ReminderCreate(user_id=user.id, description="falhou", remind_at=now_utc() + timedelta(days=3))
            )
            failed_reminder.status = "failed"
            db.commit()
            assert future_reminder.id is not None and sent_reminder.id is not None and past_reminder.id is not None and failed_reminder.id is not None

        with TestClient(app) as client:
            response = client.post("/webhook", json=_payload("wamid-list-2", "me mostra meus lembretes"))
            _assert_processed(response, handled=1)

        with testing_session_local() as db:
            content = normalize_text(_outbound_logs(db)[-1].content or "")
            assert "futuro scheduled" in content
            assert "ja enviado" not in content
            assert "passado" not in content
            assert "falhou" not in content
    finally:
        app.dependency_overrides.clear()
        settings.scheduler_enabled = original_scheduler_enabled
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_list_reminders_limits_to_ten_items(tmp_path):
    engine, testing_session_local, original_scheduler_enabled = _build_test_context(tmp_path)

    try:
        with testing_session_local() as db:
            user = User(whatsapp_id="5511999999999", phone_number="5511999999999", name="Maria")
            db.add(user)
            db.commit()
            db.refresh(user)

            reminder_service = ReminderService(db)
            for index in range(12):
                reminder_service.create_reminder(
                    ReminderCreate(
                        user_id=user.id,
                        description=f"lembrete {index + 1}",
                        remind_at=now_utc() + timedelta(days=index + 1),
                    )
                )

        with TestClient(app) as client:
            response = client.post("/webhook", json=_payload("wamid-list-3", "o que tenho marcado?"))
            _assert_processed(response, handled=1)

        with testing_session_local() as db:
            content = normalize_text(_outbound_logs(db)[-1].content or "")
            assert "voce tem 12 lembretes futuros" in content
            assert "1." in content and "10." in content
            assert "11." not in content and "12." not in content
            assert "mostrei os 10 proximos lembretes" in content
    finally:
        app.dependency_overrides.clear()
        settings.scheduler_enabled = original_scheduler_enabled
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_duplicate_list_request_does_not_duplicate_outbound(tmp_path):
    engine, testing_session_local, original_scheduler_enabled = _build_test_context(tmp_path)
    payload = _payload("wamid-list-duplicate-1", "meus lembretes")

    try:
        with TestClient(app) as client:
            first_response = client.post("/webhook", json=payload)
            second_response = client.post("/webhook", json=payload)
            _assert_processed(first_response, handled=1)
            _assert_processed(second_response, handled=0, duplicates=1)

        with testing_session_local() as db:
            outbound_logs = _outbound_logs(db)
            assert len(outbound_logs) == 1
            assert outbound_logs[0].raw_payload["kind"] == "list_reminders"
    finally:
        app.dependency_overrides.clear()
        settings.scheduler_enabled = original_scheduler_enabled
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_list_reminders_does_not_confirm_or_cancel_active_pending(tmp_path):
    engine, testing_session_local, original_scheduler_enabled = _build_test_context(tmp_path)

    try:
        with TestClient(app) as client:
            client.post("/webhook", json=_payload("wamid-list-pending-1", "Me lembre amanha cedo de tomar o remedio"))
            response = client.post("/webhook", json=_payload("wamid-list-pending-2", "meus lembretes"))
            _assert_processed(response, handled=1)

        with testing_session_local() as db:
            reminders = db.execute(select(Reminder)).scalars().all()
            pending = db.execute(select(PendingReminder)).scalar_one()
            content = normalize_text(_outbound_logs(db)[-1].content or "")

            assert reminders == []
            assert pending.status == "pending"
            assert pending.state == ReminderService.STATE_AWAITING_CONFIRMATION
            assert "nao tem lembretes futuros salvos" in content
            assert "aguardando confirmacao" in content
    finally:
        app.dependency_overrides.clear()
        settings.scheduler_enabled = original_scheduler_enabled
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_cancel_reminder_after_recent_listing(tmp_path):
    engine, testing_session_local, original_scheduler_enabled = _build_test_context(tmp_path)

    try:
        with testing_session_local() as db:
            user = User(whatsapp_id="5511999999999", phone_number="5511999999999", name="Maria")
            db.add(user)
            db.commit()
            db.refresh(user)

            reminder_service = ReminderService(db)
            reminder_service.create_reminder(
                ReminderCreate(user_id=user.id, description="tomar o remedio", remind_at=now_utc() + timedelta(days=1))
            )
            reminder_service.create_reminder(
                ReminderCreate(user_id=user.id, description="consulta medica", remind_at=now_utc() + timedelta(days=2))
            )

        with TestClient(app) as client:
            list_response = client.post("/webhook", json=_payload("wamid-cancel-list-1", "meus lembretes"))
            cancel_response = client.post("/webhook", json=_payload("wamid-cancel-list-2", "cancela o 1"))
            _assert_processed(list_response, handled=1)
            _assert_processed(cancel_response, handled=1)

        with testing_session_local() as db:
            reminders = db.execute(select(Reminder).order_by(Reminder.id)).scalars().all()
            content = normalize_text(_outbound_logs(db)[-1].content or "")

            assert reminders[0].status == "cancelled"
            assert reminders[1].status == "scheduled"
            assert "cancelei o lembrete: tomar o remedio" in content
    finally:
        app.dependency_overrides.clear()
        settings.scheduler_enabled = original_scheduler_enabled
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_cancel_reminder_without_recent_listing_returns_guidance(tmp_path):
    engine, testing_session_local, original_scheduler_enabled = _build_test_context(tmp_path)

    try:
        with TestClient(app) as client:
            response = client.post("/webhook", json=_payload("wamid-cancel-no-list-1", "cancela o 1"))
            _assert_processed(response, handled=1)

        with testing_session_local() as db:
            reminders = db.execute(select(Reminder)).scalars().all()
            content = normalize_text(_outbound_logs(db)[-1].content or "")
            assert reminders == []
            assert "primeiro me peca: meus lembretes" in content
    finally:
        app.dependency_overrides.clear()
        settings.scheduler_enabled = original_scheduler_enabled
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_cancel_reminder_with_number_outside_last_listing_does_not_cancel(tmp_path):
    engine, testing_session_local, original_scheduler_enabled = _build_test_context(tmp_path)

    try:
        with testing_session_local() as db:
            user = User(whatsapp_id="5511999999999", phone_number="5511999999999", name="Maria")
            db.add(user)
            db.commit()
            db.refresh(user)

            reminder_service = ReminderService(db)
            reminder_service.create_reminder(
                ReminderCreate(user_id=user.id, description="tomar o remedio", remind_at=now_utc() + timedelta(days=1))
            )
            reminder_service.create_reminder(
                ReminderCreate(user_id=user.id, description="consulta medica", remind_at=now_utc() + timedelta(days=2))
            )

        with TestClient(app) as client:
            client.post("/webhook", json=_payload("wamid-cancel-outside-1", "meus lembretes"))
            response = client.post("/webhook", json=_payload("wamid-cancel-outside-2", "cancela o 3"))
            _assert_processed(response, handled=1)

        with testing_session_local() as db:
            reminders = db.execute(select(Reminder).order_by(Reminder.id)).scalars().all()
            content = normalize_text(_outbound_logs(db)[-1].content or "")
            assert all(reminder.status == "scheduled" for reminder in reminders)
            assert "nao encontrei esse numero" in content
    finally:
        app.dependency_overrides.clear()
        settings.scheduler_enabled = original_scheduler_enabled
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_cancel_reminder_with_expired_listing_requires_refresh(tmp_path):
    engine, testing_session_local, original_scheduler_enabled = _build_test_context(tmp_path)

    try:
        with testing_session_local() as db:
            user = User(whatsapp_id="5511999999999", phone_number="5511999999999", name="Maria")
            db.add(user)
            db.commit()
            db.refresh(user)

            reminder_service = ReminderService(db)
            reminder_service.create_reminder(
                ReminderCreate(user_id=user.id, description="tomar o remedio", remind_at=now_utc() + timedelta(days=1))
            )

        with TestClient(app) as client:
            client.post("/webhook", json=_payload("wamid-cancel-expired-1", "meus lembretes"))

        with testing_session_local() as db:
            latest_log = _outbound_logs(db)[-1]
            latest_log.created_at = now_utc() - timedelta(minutes=31)
            db.commit()

        with TestClient(app) as client:
            response = client.post("/webhook", json=_payload("wamid-cancel-expired-2", "cancela o 1"))
            _assert_processed(response, handled=1)

        with testing_session_local() as db:
            reminder = db.execute(select(Reminder)).scalar_one()
            content = normalize_text(_outbound_logs(db)[-1].content or "")
            assert reminder.status == "scheduled"
            assert "primeiro me peca: meus lembretes" in content
    finally:
        app.dependency_overrides.clear()
        settings.scheduler_enabled = original_scheduler_enabled
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_cancel_reminder_when_item_is_no_longer_scheduled(tmp_path):
    engine, testing_session_local, original_scheduler_enabled = _build_test_context(tmp_path)

    try:
        with testing_session_local() as db:
            user = User(whatsapp_id="5511999999999", phone_number="5511999999999", name="Maria")
            db.add(user)
            db.commit()
            db.refresh(user)

            reminder_service = ReminderService(db)
            reminder = reminder_service.create_reminder(
                ReminderCreate(user_id=user.id, description="tomar o remedio", remind_at=now_utc() + timedelta(days=1))
            )
            assert reminder.id is not None

        with TestClient(app) as client:
            client.post("/webhook", json=_payload("wamid-cancel-unavail-1", "meus lembretes"))

        with testing_session_local() as db:
            reminder = db.execute(select(Reminder)).scalar_one()
            reminder.status = "sent"
            db.commit()

        with TestClient(app) as client:
            response = client.post("/webhook", json=_payload("wamid-cancel-unavail-2", "cancela o 1"))
            _assert_processed(response, handled=1)

        with testing_session_local() as db:
            reminder = db.execute(select(Reminder)).scalar_one()
            content = normalize_text(_outbound_logs(db)[-1].content or "")
            assert reminder.status == "sent"
            assert "nao esta mais disponivel para cancelamento" in content
    finally:
        app.dependency_overrides.clear()
        settings.scheduler_enabled = original_scheduler_enabled
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_cancel_reminder_is_scoped_per_user_listing_session(tmp_path):
    engine, testing_session_local, original_scheduler_enabled = _build_test_context(tmp_path)

    try:
        with testing_session_local() as db:
            user_a = User(whatsapp_id="5511999999999", phone_number="5511999999999", name="Maria")
            user_b = User(whatsapp_id="5511888888888", phone_number="5511888888888", name="Joao")
            db.add_all([user_a, user_b])
            db.commit()
            db.refresh(user_a)
            db.refresh(user_b)

            reminder_service = ReminderService(db)
            reminder_service.create_reminder(
                ReminderCreate(user_id=user_a.id, description="tomar o remedio", remind_at=now_utc() + timedelta(days=1))
            )

        with TestClient(app) as client:
            client.post("/webhook", json=_payload("wamid-user-scope-1", "meus lembretes", wa_id="5511999999999"))
            response = client.post("/webhook", json=_payload("wamid-user-scope-2", "cancela o 1", wa_id="5511888888888"))
            _assert_processed(response, handled=1)

        with testing_session_local() as db:
            reminder = db.execute(select(Reminder)).scalar_one()
            user_b = db.execute(select(User).where(User.whatsapp_id == "5511888888888")).scalar_one()
            content = normalize_text(
                db.execute(select(MessageLog).where(MessageLog.user_id == user_b.id, MessageLog.direction == "outbound").order_by(MessageLog.id))
                .scalars()
                .all()[-1].content
                or ""
            )
            assert reminder.status == "scheduled"
            assert "primeiro me peca: meus lembretes" in content
    finally:
        app.dependency_overrides.clear()
        settings.scheduler_enabled = original_scheduler_enabled
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_duplicate_cancel_request_does_not_cancel_twice_or_duplicate_outbound(tmp_path):
    engine, testing_session_local, original_scheduler_enabled = _build_test_context(tmp_path)
    cancel_payload = _payload("wamid-cancel-dup-2", "cancela o 1")

    try:
        with testing_session_local() as db:
            user = User(whatsapp_id="5511999999999", phone_number="5511999999999", name="Maria")
            db.add(user)
            db.commit()
            db.refresh(user)

            reminder_service = ReminderService(db)
            reminder_service.create_reminder(
                ReminderCreate(user_id=user.id, description="tomar o remedio", remind_at=now_utc() + timedelta(days=1))
            )

        with TestClient(app) as client:
            client.post("/webhook", json=_payload("wamid-cancel-dup-1", "meus lembretes"))
            first_response = client.post("/webhook", json=cancel_payload)
            second_response = client.post("/webhook", json=cancel_payload)
            _assert_processed(first_response, handled=1)
            _assert_processed(second_response, handled=0, duplicates=1)

        with testing_session_local() as db:
            reminder = db.execute(select(Reminder)).scalar_one()
            outbound_logs = _outbound_logs(db)
            assert reminder.status == "cancelled"
            assert len([log for log in outbound_logs if log.raw_payload and log.raw_payload.get("kind") == "cancel_reminder"]) == 1
    finally:
        app.dependency_overrides.clear()
        settings.scheduler_enabled = original_scheduler_enabled
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_cancel_reminder_by_natural_query_with_single_match(tmp_path):
    engine, testing_session_local, original_scheduler_enabled = _build_test_context(tmp_path)

    try:
        with testing_session_local() as db:
            user = User(whatsapp_id="5511999999999", phone_number="5511999999999", name="Maria")
            db.add(user)
            db.commit()
            db.refresh(user)

            reminder_service = ReminderService(db)
            reminder_service.create_reminder(
                ReminderCreate(user_id=user.id, description="tomar o remedio", remind_at=now_utc() + timedelta(days=1))
            )

        with TestClient(app) as client:
            response = client.post("/webhook", json=_payload("wamid-cancel-natural-1", "cancela o remedio"))
            _assert_processed(response, handled=1)

        with testing_session_local() as db:
            reminder = db.execute(select(Reminder)).scalar_one()
            outbound_log = _outbound_logs(db)[-1]
            content = normalize_text(outbound_log.content or "")

            assert reminder.status == "cancelled"
            assert "cancelei o lembrete: tomar o remedio" in content
            assert outbound_log.raw_payload["kind"] == "cancel_reminder"
            assert outbound_log.raw_payload["mode"] == "natural_query"
            assert outbound_log.raw_payload["query"] == "remedio"
            assert outbound_log.raw_payload["status"] == "cancelled"
    finally:
        app.dependency_overrides.clear()
        settings.scheduler_enabled = original_scheduler_enabled
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_cancel_reminder_by_natural_query_without_match_returns_guidance(tmp_path):
    engine, testing_session_local, original_scheduler_enabled = _build_test_context(tmp_path)

    try:
        with testing_session_local() as db:
            user = User(whatsapp_id="5511999999999", phone_number="5511999999999", name="Maria")
            db.add(user)
            db.commit()
            db.refresh(user)

            reminder_service = ReminderService(db)
            reminder_service.create_reminder(
                ReminderCreate(user_id=user.id, description="consulta medica", remind_at=now_utc() + timedelta(days=1))
            )

        with TestClient(app) as client:
            response = client.post("/webhook", json=_payload("wamid-cancel-natural-2", "cancela o remedio"))
            _assert_processed(response, handled=1)

        with testing_session_local() as db:
            reminder = db.execute(select(Reminder)).scalar_one()
            outbound_log = _outbound_logs(db)[-1]
            content = normalize_text(outbound_log.content or "")

            assert reminder.status == "scheduled"
            assert "nao encontrei um lembrete futuro com esse nome" in content
            assert outbound_log.raw_payload["status"] == "not_found"
    finally:
        app.dependency_overrides.clear()
        settings.scheduler_enabled = original_scheduler_enabled
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_cancel_reminder_by_natural_query_with_ambiguous_match_requires_listing(tmp_path):
    engine, testing_session_local, original_scheduler_enabled = _build_test_context(tmp_path)

    try:
        with testing_session_local() as db:
            user = User(whatsapp_id="5511999999999", phone_number="5511999999999", name="Maria")
            db.add(user)
            db.commit()
            db.refresh(user)

            reminder_service = ReminderService(db)
            reminder_service.create_reminder(
                ReminderCreate(user_id=user.id, description="tomar o remedio da manha", remind_at=now_utc() + timedelta(days=1))
            )
            reminder_service.create_reminder(
                ReminderCreate(user_id=user.id, description="tomar o remedio da noite", remind_at=now_utc() + timedelta(days=2))
            )

        with TestClient(app) as client:
            response = client.post("/webhook", json=_payload("wamid-cancel-natural-3", "cancela o remedio"))
            _assert_processed(response, handled=1)

        with testing_session_local() as db:
            reminders = db.execute(select(Reminder).order_by(Reminder.id)).scalars().all()
            outbound_log = _outbound_logs(db)[-1]
            content = normalize_text(outbound_log.content or "")

            assert all(reminder.status == "scheduled" for reminder in reminders)
            assert "encontrei mais de um lembrete parecido" in content
            assert "qual numero voce quer cancelar" in content
            assert outbound_log.raw_payload["status"] == "ambiguous"
            assert outbound_log.raw_payload["candidate_reminder_ids"] == [reminders[0].id, reminders[1].id]
    finally:
        app.dependency_overrides.clear()
        settings.scheduler_enabled = original_scheduler_enabled
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_cancel_reminder_by_natural_query_then_selects_first_candidate(tmp_path):
    engine, testing_session_local, original_scheduler_enabled = _build_test_context(tmp_path)

    try:
        with testing_session_local() as db:
            user = User(whatsapp_id="5511999999999", phone_number="5511999999999", name="Maria")
            db.add(user)
            db.commit()
            db.refresh(user)

            reminder_service = ReminderService(db)
            reminder_service.create_reminder(
                ReminderCreate(user_id=user.id, description="tomar remedio de pressao", remind_at=now_utc() + timedelta(days=1))
            )
            reminder_service.create_reminder(
                ReminderCreate(user_id=user.id, description="tomar remedio da noite", remind_at=now_utc() + timedelta(hours=10))
            )

        with TestClient(app) as client:
            first = client.post("/webhook", json=_payload("wamid-cancel-amb-select-1", "cancela o remedio"))
            second = client.post("/webhook", json=_payload("wamid-cancel-amb-select-2", "1"))
            _assert_processed(first, handled=1)
            _assert_processed(second, handled=1)

        with testing_session_local() as db:
            reminders = db.execute(select(Reminder).order_by(Reminder.remind_at.asc(), Reminder.id.asc())).scalars().all()
            content = normalize_text(_outbound_logs(db)[-1].content or "")

            assert reminders[0].status == "cancelled"
            assert reminders[1].status == "scheduled"
            assert "cancelei o lembrete" in content
    finally:
        app.dependency_overrides.clear()
        settings.scheduler_enabled = original_scheduler_enabled
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_cancel_reminder_by_ambiguity_selection_variations(tmp_path):
    engine, testing_session_local, original_scheduler_enabled = _build_test_context(tmp_path)

    try:
        phrases = ["o 1", "numero 1", "primeiro"]
        for idx, phrase in enumerate(phrases, start=1):
            Base.metadata.drop_all(bind=engine)
            Base.metadata.create_all(bind=engine)

            with testing_session_local() as db:
                user = User(whatsapp_id="5511999999999", phone_number="5511999999999", name="Maria")
                db.add(user)
                db.commit()
                db.refresh(user)

                reminder_service = ReminderService(db)
                reminder_service.create_reminder(
                    ReminderCreate(user_id=user.id, description="tomar remedio de pressao", remind_at=now_utc() + timedelta(days=1))
                )
                reminder_service.create_reminder(
                    ReminderCreate(user_id=user.id, description="tomar remedio da noite", remind_at=now_utc() + timedelta(hours=10))
                )

            with TestClient(app) as client:
                first = client.post("/webhook", json=_payload(f"wamid-cancel-amb-var-{idx}-1", "cancela o remedio"))
                second = client.post("/webhook", json=_payload(f"wamid-cancel-amb-var-{idx}-2", phrase))
                _assert_processed(first, handled=1)
                _assert_processed(second, handled=1)

            with testing_session_local() as db:
                reminders = db.execute(select(Reminder).order_by(Reminder.remind_at.asc(), Reminder.id.asc())).scalars().all()
                assert reminders[0].status == "cancelled"
                assert reminders[1].status == "scheduled"
    finally:
        app.dependency_overrides.clear()
        settings.scheduler_enabled = original_scheduler_enabled
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_cancel_reminder_by_ambiguity_selection_with_invalid_number(tmp_path):
    engine, testing_session_local, original_scheduler_enabled = _build_test_context(tmp_path)

    try:
        with testing_session_local() as db:
            user = User(whatsapp_id="5511999999999", phone_number="5511999999999", name="Maria")
            db.add(user)
            db.commit()
            db.refresh(user)

            reminder_service = ReminderService(db)
            reminder_service.create_reminder(
                ReminderCreate(user_id=user.id, description="tomar remedio de pressao", remind_at=now_utc() + timedelta(days=1))
            )
            reminder_service.create_reminder(
                ReminderCreate(user_id=user.id, description="tomar remedio da noite", remind_at=now_utc() + timedelta(hours=10))
            )

        with TestClient(app) as client:
            client.post("/webhook", json=_payload("wamid-cancel-amb-invalid-1", "cancela o remedio"))
            response = client.post("/webhook", json=_payload("wamid-cancel-amb-invalid-2", "3"))
            _assert_processed(response, handled=1)

        with testing_session_local() as db:
            reminders = db.execute(select(Reminder).order_by(Reminder.id)).scalars().all()
            content = normalize_text(_outbound_logs(db)[-1].content or "")
            assert all(reminder.status == "scheduled" for reminder in reminders)
            assert "nao encontrei esse numero entre as opcoes" in content
    finally:
        app.dependency_overrides.clear()
        settings.scheduler_enabled = original_scheduler_enabled
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_cancel_reminder_by_ambiguity_selection_expires_after_30_minutes(tmp_path):
    engine, testing_session_local, original_scheduler_enabled = _build_test_context(tmp_path)

    try:
        with testing_session_local() as db:
            user = User(whatsapp_id="5511999999999", phone_number="5511999999999", name="Maria")
            db.add(user)
            db.commit()
            db.refresh(user)

            reminder_service = ReminderService(db)
            reminder_service.create_reminder(
                ReminderCreate(user_id=user.id, description="tomar remedio de pressao", remind_at=now_utc() + timedelta(days=1))
            )
            reminder_service.create_reminder(
                ReminderCreate(user_id=user.id, description="tomar remedio da noite", remind_at=now_utc() + timedelta(hours=10))
            )

        with TestClient(app) as client:
            client.post("/webhook", json=_payload("wamid-cancel-amb-expired-1", "cancela o remedio"))

        with testing_session_local() as db:
            outbound_log = _outbound_logs(db)[-1]
            outbound_log.created_at = now_utc() - timedelta(minutes=31)
            db.commit()

        with TestClient(app) as client:
            response = client.post("/webhook", json=_payload("wamid-cancel-amb-expired-2", "1"))
            _assert_processed(response, handled=1)

        with testing_session_local() as db:
            reminders = db.execute(select(Reminder).order_by(Reminder.id)).scalars().all()
            content = normalize_text(_outbound_logs(db)[-1].content or "")
            assert all(reminder.status == "scheduled" for reminder in reminders)
            assert "essa escolha expirou" in content
    finally:
        app.dependency_overrides.clear()
        settings.scheduler_enabled = original_scheduler_enabled
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_cancel_reminder_by_ambiguity_selection_when_candidate_is_unavailable(tmp_path):
    engine, testing_session_local, original_scheduler_enabled = _build_test_context(tmp_path)

    try:
        with testing_session_local() as db:
            user = User(whatsapp_id="5511999999999", phone_number="5511999999999", name="Maria")
            db.add(user)
            db.commit()
            db.refresh(user)

            reminder_service = ReminderService(db)
            first = reminder_service.create_reminder(
                ReminderCreate(user_id=user.id, description="tomar remedio de pressao", remind_at=now_utc() + timedelta(days=1))
            )
            reminder_service.create_reminder(
                ReminderCreate(user_id=user.id, description="tomar remedio da noite", remind_at=now_utc() + timedelta(hours=10))
            )
            assert first.id is not None

        with TestClient(app) as client:
            client.post("/webhook", json=_payload("wamid-cancel-amb-unavail-1", "cancela o remedio"))

        with testing_session_local() as db:
            reminder = db.execute(select(Reminder).where(Reminder.description == "tomar remedio da noite")).scalar_one()
            reminder.status = "sent"
            db.commit()

        with TestClient(app) as client:
            response = client.post("/webhook", json=_payload("wamid-cancel-amb-unavail-2", "1"))
            _assert_processed(response, handled=1)

        with testing_session_local() as db:
            content = normalize_text(_outbound_logs(db)[-1].content or "")
            assert "nao esta mais disponivel para cancelamento" in content
    finally:
        app.dependency_overrides.clear()
        settings.scheduler_enabled = original_scheduler_enabled
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_cancel_reminder_by_ambiguity_selection_is_scoped_per_user(tmp_path):
    engine, testing_session_local, original_scheduler_enabled = _build_test_context(tmp_path)

    try:
        with testing_session_local() as db:
            user_a = User(whatsapp_id="5511999999999", phone_number="5511999999999", name="Maria")
            user_b = User(whatsapp_id="5511888888888", phone_number="5511888888888", name="Joao")
            db.add_all([user_a, user_b])
            db.commit()
            db.refresh(user_a)
            db.refresh(user_b)

            reminder_service = ReminderService(db)
            reminder_service.create_reminder(
                ReminderCreate(user_id=user_a.id, description="tomar remedio de pressao", remind_at=now_utc() + timedelta(days=1))
            )
            reminder_service.create_reminder(
                ReminderCreate(user_id=user_a.id, description="tomar remedio da noite", remind_at=now_utc() + timedelta(hours=10))
            )

        with TestClient(app) as client:
            client.post("/webhook", json=_payload("wamid-cancel-amb-user-1", "cancela o remedio", wa_id="5511999999999"))
            response = client.post("/webhook", json=_payload("wamid-cancel-amb-user-2", "1", wa_id="5511888888888"))
            _assert_processed(response, handled=1)

        with testing_session_local() as db:
            reminders = db.execute(select(Reminder).order_by(Reminder.id)).scalars().all()
            user_b = db.execute(select(User).where(User.whatsapp_id == "5511888888888")).scalar_one()
            content = normalize_text(
                db.execute(select(MessageLog).where(MessageLog.user_id == user_b.id, MessageLog.direction == "outbound").order_by(MessageLog.id))
                .scalars()
                .all()[-1].content
                or ""
            )
            assert all(reminder.status == "scheduled" for reminder in reminders)
            assert "primeiro me peca: meus lembretes" in content
    finally:
        app.dependency_overrides.clear()
        settings.scheduler_enabled = original_scheduler_enabled
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_cancel_reminder_by_natural_query_is_scoped_per_user(tmp_path):
    engine, testing_session_local, original_scheduler_enabled = _build_test_context(tmp_path)

    try:
        with testing_session_local() as db:
            user_a = User(whatsapp_id="5511999999999", phone_number="5511999999999", name="Maria")
            user_b = User(whatsapp_id="5511888888888", phone_number="5511888888888", name="Joao")
            db.add_all([user_a, user_b])
            db.commit()
            db.refresh(user_a)
            db.refresh(user_b)

            reminder_service = ReminderService(db)
            reminder_service.create_reminder(
                ReminderCreate(user_id=user_a.id, description="tomar o remedio", remind_at=now_utc() + timedelta(days=1))
            )

        with TestClient(app) as client:
            response = client.post("/webhook", json=_payload("wamid-cancel-natural-4", "cancela o remedio", wa_id="5511888888888"))
            _assert_processed(response, handled=1)

        with testing_session_local() as db:
            reminder = db.execute(select(Reminder)).scalar_one()
            user_b = db.execute(select(User).where(User.whatsapp_id == "5511888888888")).scalar_one()
            content = normalize_text(
                db.execute(select(MessageLog).where(MessageLog.user_id == user_b.id, MessageLog.direction == "outbound").order_by(MessageLog.id))
                .scalars()
                .all()[-1].content
                or ""
            )

            assert reminder.status == "scheduled"
            assert "nao encontrei um lembrete futuro com esse nome" in content
    finally:
        app.dependency_overrides.clear()
        settings.scheduler_enabled = original_scheduler_enabled
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_cancel_reminder_by_natural_query_does_not_cancel_non_scheduled(tmp_path):
    engine, testing_session_local, original_scheduler_enabled = _build_test_context(tmp_path)

    try:
        with testing_session_local() as db:
            user = User(whatsapp_id="5511999999999", phone_number="5511999999999", name="Maria")
            db.add(user)
            db.commit()
            db.refresh(user)

            reminder_service = ReminderService(db)
            reminder = reminder_service.create_reminder(
                ReminderCreate(user_id=user.id, description="tomar o remedio", remind_at=now_utc() + timedelta(days=1))
            )
            reminder.status = "sent"
            db.commit()

        with TestClient(app) as client:
            response = client.post("/webhook", json=_payload("wamid-cancel-natural-5", "cancela o remedio"))
            _assert_processed(response, handled=1)

        with testing_session_local() as db:
            reminder = db.execute(select(Reminder)).scalar_one()
            content = normalize_text(_outbound_logs(db)[-1].content or "")

            assert reminder.status == "sent"
            assert "nao encontrei um lembrete futuro com esse nome" in content
    finally:
        app.dependency_overrides.clear()
        settings.scheduler_enabled = original_scheduler_enabled
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_duplicate_natural_cancel_request_does_not_duplicate_outbound(tmp_path):
    engine, testing_session_local, original_scheduler_enabled = _build_test_context(tmp_path)
    cancel_payload = _payload("wamid-cancel-natural-dup", "cancela o remedio")

    try:
        with testing_session_local() as db:
            user = User(whatsapp_id="5511999999999", phone_number="5511999999999", name="Maria")
            db.add(user)
            db.commit()
            db.refresh(user)

            reminder_service = ReminderService(db)
            reminder_service.create_reminder(
                ReminderCreate(user_id=user.id, description="tomar o remedio", remind_at=now_utc() + timedelta(days=1))
            )

        with TestClient(app) as client:
            first_response = client.post("/webhook", json=cancel_payload)
            second_response = client.post("/webhook", json=cancel_payload)
            _assert_processed(first_response, handled=1)
            _assert_processed(second_response, handled=0, duplicates=1)

        with testing_session_local() as db:
            reminder = db.execute(select(Reminder)).scalar_one()
            outbound_logs = _outbound_logs(db)

            assert reminder.status == "cancelled"
            assert len([log for log in outbound_logs if log.raw_payload and log.raw_payload.get("mode") == "natural_query"]) == 1
    finally:
        app.dependency_overrides.clear()
        settings.scheduler_enabled = original_scheduler_enabled
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_expired_incomplete_pending_is_not_completed(tmp_path):
    engine, testing_session_local, original_scheduler_enabled = _build_test_context(tmp_path)

    try:
        with testing_session_local() as db:
            user = User(whatsapp_id="5511999999999", phone_number="5511999999999", name="Maria")
            db.add(user)
            db.commit()
            db.refresh(user)

            reminder_service = ReminderService(db)
            pending = reminder_service.create_pending_reminder(
                PendingReminderCreate(
                    user_id=user.id,
                    description="tomar o remedio",
                    original_message="Me lembre amanha de tomar o remedio",
                    title="tomar o remedio",
                    state=ReminderService.STATE_AWAITING_TIME,
                    pending_date=(now_utc() + timedelta(days=1)).date(),
                )
            )
            pending.expires_at = now_utc() - timedelta(minutes=1)
            db.commit()

        with TestClient(app) as client:
            response = client.post("/webhook", json=_payload("wamid-expired-1", "as 8h"))
            _assert_processed(response, handled=1)

        with testing_session_local() as db:
            reminders = db.execute(select(Reminder)).scalars().all()
            pending = db.execute(select(PendingReminder)).scalar_one()
            outbound_logs = _outbound_logs(db)

            assert reminders == []
            assert pending.status == "expired"
            assert "esse lembrete expirou" in normalize_text(outbound_logs[-1].content or "")
    finally:
        app.dependency_overrides.clear()
        settings.scheduler_enabled = original_scheduler_enabled
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_duplicate_initial_message_does_not_create_two_pendings(tmp_path):
    engine, testing_session_local, original_scheduler_enabled = _build_test_context(tmp_path)
    payload = _payload("wamid-duplicate-pending", "Me lembre de tomar o remedio")

    try:
        with TestClient(app) as client:
            first_response = client.post("/webhook", json=payload)
            second_response = client.post("/webhook", json=payload)

            _assert_processed(first_response, handled=1)
            _assert_processed(second_response, handled=0, duplicates=1)

        with testing_session_local() as db:
            pendings = db.execute(select(PendingReminder)).scalars().all()
            reminders = db.execute(select(Reminder)).scalars().all()
            outbound_logs = _outbound_logs(db)

            assert len(pendings) == 1
            assert len(reminders) == 0
            assert len(outbound_logs) == 1
            assert pendings[0].state == ReminderService.STATE_AWAITING_DATETIME
    finally:
        app.dependency_overrides.clear()
        settings.scheduler_enabled = original_scheduler_enabled
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_duplicate_completion_message_does_not_duplicate_update(tmp_path):
    engine, testing_session_local, original_scheduler_enabled = _build_test_context(tmp_path)
    completion_payload = _payload("wamid-duplicate-completion", "amanha as 8h")

    try:
        with TestClient(app) as client:
            client.post("/webhook", json=_payload("wamid-duplicate-initial", "Me lembre de tomar o remedio"))
            first_response = client.post("/webhook", json=completion_payload)
            second_response = client.post("/webhook", json=completion_payload)

            _assert_processed(first_response, handled=1)
            _assert_processed(second_response, handled=0, duplicates=1)

        with testing_session_local() as db:
            reminders = db.execute(select(Reminder)).scalars().all()
            pending = db.execute(select(PendingReminder)).scalar_one()
            outbound_logs = _outbound_logs(db)

            assert reminders == []
            assert pending.status == "pending"
            assert pending.state == ReminderService.STATE_AWAITING_CONFIRMATION
            assert pending.pending_time == "08:00"
            assert len(outbound_logs) == 2
            assert outbound_logs[-1].raw_payload["kind"] == "confirmation_request"
    finally:
        app.dependency_overrides.clear()
        settings.scheduler_enabled = original_scheduler_enabled
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_duplicate_confirmation_message_does_not_create_two_reminders(tmp_path):
    engine, testing_session_local, original_scheduler_enabled = _build_test_context(tmp_path)
    confirm_payload = _payload("wamid-duplicate-sim", "sim")

    try:
        with TestClient(app) as client:
            client.post("/webhook", json=_payload("wamid-duplicate-initial", "Me lembre amanha cedo de tomar o remedio"))
            first_response = client.post("/webhook", json=confirm_payload)
            second_response = client.post("/webhook", json=confirm_payload)

            _assert_processed(first_response, handled=1)
            _assert_processed(second_response, handled=0, duplicates=1)

        with testing_session_local() as db:
            reminders = db.execute(select(Reminder)).scalars().all()
            pendings = db.execute(select(PendingReminder)).scalars().all()
            assert len(reminders) == 1
            assert len(pendings) == 1
            assert pendings[0].status == "confirmed"
    finally:
        app.dependency_overrides.clear()
        settings.scheduler_enabled = original_scheduler_enabled
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_awaiting_time_with_text_without_time_keeps_pending_and_reasks(tmp_path):
    engine, testing_session_local, original_scheduler_enabled = _build_test_context(tmp_path)

    try:
        with TestClient(app) as client:
            client.post("/webhook", json=_payload("wamid-safe-time-1", "Tenho consulta amanha"))
            response = client.post("/webhook", json=_payload("wamid-safe-time-2", "no medico"))
            _assert_processed(response, handled=1)

        with testing_session_local() as db:
            reminders = db.execute(select(Reminder)).scalars().all()
            pending = db.execute(select(PendingReminder)).scalar_one()
            outbound_logs = _outbound_logs(db)

            assert reminders == []
            assert pending.status == "pending"
            assert pending.state == ReminderService.STATE_AWAITING_TIME
            assert len(outbound_logs) == 2
            assert "ainda preciso saber o horario" in normalize_text(outbound_logs[-1].content or "")
    finally:
        app.dependency_overrides.clear()
        settings.scheduler_enabled = original_scheduler_enabled
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_awaiting_date_with_text_without_date_keeps_pending_and_reasks(tmp_path):
    engine, testing_session_local, original_scheduler_enabled = _build_test_context(tmp_path)

    try:
        with TestClient(app) as client:
            client.post("/webhook", json=_payload("wamid-safe-date-1", "Me lembre as 9h de tomar o remedio"))
            response = client.post("/webhook", json=_payload("wamid-safe-date-2", "tomar o remedio"))
            _assert_processed(response, handled=1)

        with testing_session_local() as db:
            reminders = db.execute(select(Reminder)).scalars().all()
            pending = db.execute(select(PendingReminder)).scalar_one()
            outbound_logs = _outbound_logs(db)

            assert reminders == []
            assert pending.status == "pending"
            assert pending.state == ReminderService.STATE_AWAITING_DATE
            assert len(outbound_logs) == 2
            assert "ainda preciso saber o dia" in normalize_text(outbound_logs[-1].content or "")
    finally:
        app.dependency_overrides.clear()
        settings.scheduler_enabled = original_scheduler_enabled
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_awaiting_datetime_with_only_date_updates_partial_and_reasks_time(tmp_path):
    engine, testing_session_local, original_scheduler_enabled = _build_test_context(tmp_path)

    try:
        with TestClient(app) as client:
            client.post("/webhook", json=_payload("wamid-safe-datetime-1", "Me lembre de tomar o remedio"))
            response = client.post("/webhook", json=_payload("wamid-safe-datetime-2", "amanha"))
            _assert_processed(response, handled=1)

        with testing_session_local() as db:
            reminders = db.execute(select(Reminder)).scalars().all()
            pending = db.execute(select(PendingReminder)).scalar_one()
            outbound_logs = _outbound_logs(db)

            assert reminders == []
            assert pending.status == "pending"
            assert pending.state == ReminderService.STATE_AWAITING_TIME
            assert pending.pending_date is not None
            assert pending.pending_time is None
            assert "ainda preciso saber o horario" in normalize_text(outbound_logs[-1].content or "")
    finally:
        app.dependency_overrides.clear()
        settings.scheduler_enabled = original_scheduler_enabled
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_awaiting_datetime_with_only_time_updates_partial_and_reasks_date(tmp_path):
    engine, testing_session_local, original_scheduler_enabled = _build_test_context(tmp_path)

    try:
        with TestClient(app) as client:
            client.post("/webhook", json=_payload("wamid-safe-datetime-3", "Me lembre de tomar o remedio"))
            response = client.post("/webhook", json=_payload("wamid-safe-datetime-4", "as 8h"))
            _assert_processed(response, handled=1)

        with testing_session_local() as db:
            reminders = db.execute(select(Reminder)).scalars().all()
            pending = db.execute(select(PendingReminder)).scalar_one()
            outbound_logs = _outbound_logs(db)

            assert reminders == []
            assert pending.status == "pending"
            assert pending.state == ReminderService.STATE_AWAITING_DATE
            assert pending.pending_date is None
            assert pending.pending_time == "08:00"
            assert "ainda preciso saber o dia" in normalize_text(outbound_logs[-1].content or "")
    finally:
        app.dependency_overrides.clear()
        settings.scheduler_enabled = original_scheduler_enabled
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_incomplete_pending_with_strong_new_reminder_replaces_previous_pending(tmp_path):
    engine, testing_session_local, original_scheduler_enabled = _build_test_context(tmp_path)

    try:
        with TestClient(app) as client:
            client.post("/webhook", json=_payload("wamid-replace-1", "Me lembre de tomar o remedio"))
            response = client.post("/webhook", json=_payload("wamid-replace-2", "me lembre sexta as 9h de pagar conta"))
            _assert_processed(response, handled=1)

        with testing_session_local() as db:
            reminders = db.execute(select(Reminder)).scalars().all()
            pendings = db.execute(select(PendingReminder).order_by(PendingReminder.id)).scalars().all()
            outbound_logs = _outbound_logs(db)

            assert reminders == []
            assert len(pendings) == 2
            assert pendings[0].status == "cancelled"
            assert pendings[1].status == "pending"
            assert pendings[1].state == ReminderService.STATE_AWAITING_CONFIRMATION
            assert pendings[1].description == "pagar conta"
            assert outbound_logs[-1].raw_payload["kind"] == "confirmation_request"
    finally:
        app.dependency_overrides.clear()
        settings.scheduler_enabled = original_scheduler_enabled
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_incomplete_pending_with_ambiguous_phrase_prefers_current_pending(tmp_path):
    engine, testing_session_local, original_scheduler_enabled = _build_test_context(tmp_path)

    try:
        with TestClient(app) as client:
            client.post("/webhook", json=_payload("wamid-ambiguous-1", "Tenho consulta amanha"))
            response = client.post("/webhook", json=_payload("wamid-ambiguous-2", "consulta amanha"))
            _assert_processed(response, handled=1)

        with testing_session_local() as db:
            reminders = db.execute(select(Reminder)).scalars().all()
            pendings = db.execute(select(PendingReminder).order_by(PendingReminder.id)).scalars().all()
            outbound_logs = _outbound_logs(db)

            assert reminders == []
            assert len(pendings) == 1
            assert pendings[0].status == "pending"
            assert pendings[0].state == ReminderService.STATE_AWAITING_TIME
            assert "ainda preciso saber o horario" in normalize_text(outbound_logs[-1].content or "")
    finally:
        app.dependency_overrides.clear()
        settings.scheduler_enabled = original_scheduler_enabled
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_message_without_datetime_creates_incomplete_pending(tmp_path):
    engine, testing_session_local, original_scheduler_enabled = _build_test_context(tmp_path)

    try:
        with TestClient(app) as client:
            response = client.post("/webhook", json=_payload("wamid-clarify-1", "Me lembre de tomar agua"))
            _assert_processed(response, handled=1)

        with testing_session_local() as db:
            reminders = db.execute(select(Reminder)).scalars().all()
            pending = db.execute(select(PendingReminder)).scalar_one()
            outbound_logs = _outbound_logs(db)

            assert reminders == []
            assert pending.status == "pending"
            assert pending.state == ReminderService.STATE_AWAITING_DATETIME
            assert len(outbound_logs) == 1
            assert outbound_logs[0].raw_payload["kind"] == "clarification_pending"
            assert "qual dia e horario" in normalize_text(outbound_logs[0].content or "")
    finally:
        app.dependency_overrides.clear()
        settings.scheduler_enabled = original_scheduler_enabled
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_webhook_without_messages_is_ignored(tmp_path):
    engine, testing_session_local, original_scheduler_enabled = _build_test_context(tmp_path)
    payload = {
        "object": "whatsapp_business_account",
        "entry": [{"changes": [{"value": {}}]}],
    }

    try:
        with TestClient(app) as client:
            response = client.post("/webhook", json=payload)
            assert response.status_code == 200
            body = response.json()
            assert body["handled"] == 0
            assert body["statuses"] == 0
            assert body["duplicates"] == 0
            assert body["ignored"] >= 1
            assert body["errors"] == 0
    finally:
        app.dependency_overrides.clear()
        settings.scheduler_enabled = original_scheduler_enabled
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_webhook_treats_duplicate_integrity_error_as_duplicate(tmp_path, monkeypatch):
    engine, testing_session_local, original_scheduler_enabled = _build_test_context(tmp_path)
    payload = _payload("wamid-race-duplicate", "Me lembre amanha cedo de tomar o remedio")

    from sqlalchemy.exc import IntegrityError

    original_exists = MessageLogRepository.exists_inbound_message
    original_create = MessageLogRepository.create

    def always_false_exists(self, whatsapp_message_id: str) -> bool:
        return False

    def failing_create(self, log, commit=True):
        if log.direction == "inbound":
            raise IntegrityError(
                "INSERT INTO message_logs ...",
                {},
                Exception("UNIQUE constraint failed: message_logs.direction, message_logs.whatsapp_message_id"),
            )
        return original_create(self, log, commit=commit)

    monkeypatch.setattr(MessageLogRepository, "exists_inbound_message", always_false_exists)
    monkeypatch.setattr(MessageLogRepository, "create", failing_create)

    try:
        with TestClient(app) as client:
            response = client.post("/webhook", json=payload)
            _assert_processed(response, handled=0, duplicates=1)

        with testing_session_local() as db:
            assert db.execute(select(User)).scalars().all() == []
            assert db.execute(select(Reminder)).scalars().all() == []
            assert db.execute(select(PendingReminder)).scalars().all() == []
            assert db.execute(select(MessageLog)).scalars().all() == []
    finally:
        monkeypatch.setattr(MessageLogRepository, "exists_inbound_message", original_exists)
        monkeypatch.setattr(MessageLogRepository, "create", original_create)
        app.dependency_overrides.clear()
        settings.scheduler_enabled = original_scheduler_enabled
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_webhook_keeps_committed_data_when_outbound_send_fails_after_confirmation(tmp_path, monkeypatch, caplog):
    engine, testing_session_local, original_scheduler_enabled = _build_test_context(tmp_path)

    def failing_send_text_message(to: str, body: str):
        raise RuntimeError("simulated outbound failure")

    monkeypatch.setattr("app.api.webhook.whatsapp_service.send_text_message", failing_send_text_message)
    caplog.set_level(logging.INFO)

    try:
        with TestClient(app) as client:
            first_response = client.post("/webhook", json=_payload("wamid-fail-1", "Me lembre amanha cedo de tomar o remedio"))
            second_response = client.post("/webhook", json=_payload("wamid-fail-2", "sim"))

            _assert_processed(first_response, handled=1, errors=1)
            _assert_processed(second_response, handled=1, errors=1)

        with testing_session_local() as db:
            reminders = db.execute(select(Reminder)).scalars().all()
            pendings = db.execute(select(PendingReminder)).scalars().all()
            outbound_logs = _outbound_logs(db)

            assert len(reminders) == 1
            assert len(pendings) == 1
            assert pendings[0].status == "confirmed"
            assert len(outbound_logs) == 2
            assert outbound_logs[-1].raw_payload["event"] == "outbound_failed"
            assert outbound_logs[-1].raw_payload["kind"] == "confirmation_final"
            assert "simulated outbound failure" in outbound_logs[-1].raw_payload["error"]
            assert any("Outbound send failed after commit" in record.message for record in caplog.records)
    finally:
        app.dependency_overrides.clear()
        settings.scheduler_enabled = original_scheduler_enabled
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_webhook_processes_sent_status_callback_without_creating_domain_data(tmp_path):
    engine, testing_session_local, original_scheduler_enabled = _build_test_context(tmp_path)

    try:
        with TestClient(app) as client:
            response = client.post("/webhook", json=_status_payload("sent", status_id="wamid-status-sent"))
            _assert_processed(response, handled=0, statuses=1)

        with testing_session_local() as db:
            assert db.execute(select(User)).scalars().all() == []
            assert db.execute(select(Reminder)).scalars().all() == []
            assert db.execute(select(PendingReminder)).scalars().all() == []
            assert _outbound_logs(db) == []
            status_logs = _status_logs(db)
            assert len(status_logs) == 1
            assert status_logs[0].direction == "status_sent"
            assert status_logs[0].whatsapp_message_id == "wamid-status-sent"
            assert status_logs[0].raw_payload["kind"] == "whatsapp_status_callback"
            assert status_logs[0].raw_payload["status"] == "sent"
            assert status_logs[0].raw_payload["outbox_correlation"] == "not_found"
    finally:
        app.dependency_overrides.clear()
        settings.scheduler_enabled = original_scheduler_enabled
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_webhook_processes_delivered_status_callback_with_same_wamid_as_sent(tmp_path):
    engine, testing_session_local, original_scheduler_enabled = _build_test_context(tmp_path)
    shared_wamid = "wamid-status-shared"

    try:
        with TestClient(app) as client:
            first = client.post("/webhook", json=_status_payload("sent", status_id=shared_wamid))
            second = client.post("/webhook", json=_status_payload("delivered", status_id=shared_wamid))
            _assert_processed(first, handled=0, statuses=1)
            _assert_processed(second, handled=0, statuses=1)

        with testing_session_local() as db:
            status_logs = _status_logs(db)
            assert len(status_logs) == 2
            assert {status_logs[0].direction, status_logs[1].direction} == {"status_sent", "status_delivered"}
            assert all(log.whatsapp_message_id == shared_wamid for log in status_logs)
    finally:
        app.dependency_overrides.clear()
        settings.scheduler_enabled = original_scheduler_enabled
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_webhook_correlates_sent_status_callback_with_outbox(tmp_path):
    engine, testing_session_local, original_scheduler_enabled = _build_test_context(tmp_path)

    try:
        with testing_session_local() as db:
            user, outbox = _create_outbox(db, provider_message_id="wamid-status-outbox-sent")
            outbox_id = outbox.id
            phone_number = user.phone_number

        with TestClient(app) as client:
            response = client.post(
                "/webhook",
                json=_status_payload("sent", status_id="wamid-status-outbox-sent", recipient_id=phone_number),
            )
            _assert_processed(response, handled=0, statuses=1)

        with testing_session_local() as db:
            status_logs = _status_logs(db)
            correlated_outbox = db.execute(select(OutboundMessage).where(OutboundMessage.id == outbox_id)).scalar_one()

            assert len(status_logs) == 1
            assert status_logs[0].raw_payload["outbox_correlation"] == "matched"
            assert status_logs[0].raw_payload["outbox_id"] == outbox_id
            assert correlated_outbox.status == "sent"
            assert correlated_outbox.raw_payload["delivery_status"] == "sent"
            assert len(correlated_outbox.raw_payload["status_history"]) == 1
    finally:
        app.dependency_overrides.clear()
        settings.scheduler_enabled = original_scheduler_enabled
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_webhook_correlates_delivered_and_read_status_callbacks_with_outbox(tmp_path):
    engine, testing_session_local, original_scheduler_enabled = _build_test_context(tmp_path)

    try:
        with testing_session_local() as db:
            user, outbox = _create_outbox(
                db,
                provider_message_id="wamid-status-outbox-progress",
                status="sent",
                raw_payload={"delivery_status": "sent", "status_history": []},
            )
            outbox_id = outbox.id
            phone_number = user.phone_number

        with TestClient(app) as client:
            delivered = client.post(
                "/webhook",
                json=_status_payload("delivered", status_id="wamid-status-outbox-progress", recipient_id=phone_number),
            )
            read = client.post(
                "/webhook",
                json=_status_payload("read", status_id="wamid-status-outbox-progress", recipient_id=phone_number),
            )
            _assert_processed(delivered, handled=0, statuses=1)
            _assert_processed(read, handled=0, statuses=1)

        with testing_session_local() as db:
            correlated_outbox = db.execute(select(OutboundMessage).where(OutboundMessage.id == outbox_id)).scalar_one()
            assert correlated_outbox.status == "sent"
            assert correlated_outbox.raw_payload["delivery_status"] == "read"
            assert [item["status"] for item in correlated_outbox.raw_payload["status_history"]] == ["delivered", "read"]
    finally:
        app.dependency_overrides.clear()
        settings.scheduler_enabled = original_scheduler_enabled
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_webhook_processes_read_status_callback(tmp_path):
    engine, testing_session_local, original_scheduler_enabled = _build_test_context(tmp_path)

    try:
        with TestClient(app) as client:
            response = client.post("/webhook", json=_status_payload("read", status_id="wamid-status-read"))
            _assert_processed(response, handled=0, statuses=1)

        with testing_session_local() as db:
            status_logs = _status_logs(db)
            assert len(status_logs) == 1
            assert status_logs[0].direction == "status_read"
            assert status_logs[0].raw_payload["status"] == "read"
    finally:
        app.dependency_overrides.clear()
        settings.scheduler_enabled = original_scheduler_enabled
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_webhook_processes_failed_status_callback_and_sanitizes_errors(tmp_path):
    engine, testing_session_local, original_scheduler_enabled = _build_test_context(tmp_path)
    payload = _status_payload(
        "failed",
        status_id="wamid-status-failed",
        errors=[{"code": 131026, "title": "Message Undeliverable", "details": "blocked", "access_token": "should-not-log"}],
    )

    try:
        with TestClient(app) as client:
            response = client.post("/webhook", json=payload)
            _assert_processed(response, handled=0, statuses=1)

        with testing_session_local() as db:
            status_logs = _status_logs(db)
            assert len(status_logs) == 1
            assert status_logs[0].direction == "status_failed"
            assert status_logs[0].raw_payload["status"] == "failed"
            assert status_logs[0].raw_payload["errors"][0]["access_token"] == "[redacted]"
            assert "should-not-log" not in str(status_logs[0].raw_payload)
    finally:
        app.dependency_overrides.clear()
        settings.scheduler_enabled = original_scheduler_enabled
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_webhook_correlates_failed_status_callback_without_reopening_sent_outbox(tmp_path):
    engine, testing_session_local, original_scheduler_enabled = _build_test_context(tmp_path)
    payload = _status_payload(
        "failed",
        status_id="wamid-status-outbox-failed",
        errors=[{"title": "Message Undeliverable", "details": "blocked by recipient"}],
    )

    try:
        with testing_session_local() as db:
            user, outbox = _create_outbox(
                db,
                provider_message_id="wamid-status-outbox-failed",
                status="sent",
                raw_payload={"delivery_status": "read", "status_history": [{"status": "read", "meta_message_id": "wamid-status-outbox-failed", "timestamp": None}]},
            )
            outbox_id = outbox.id
            phone_number = user.phone_number

        payload["entry"][0]["changes"][0]["value"]["statuses"][0]["recipient_id"] = phone_number
        with TestClient(app) as client:
            response = client.post("/webhook", json=payload)
            _assert_processed(response, handled=0, statuses=1)

        with testing_session_local() as db:
            correlated_outbox = db.execute(select(OutboundMessage).where(OutboundMessage.id == outbox_id)).scalar_one()
            status_logs = _status_logs(db)

            assert correlated_outbox.status == "sent"
            assert correlated_outbox.raw_payload["delivery_status"] == "read"
            assert correlated_outbox.raw_payload["last_delivery_status_callback"] == "failed"
            assert correlated_outbox.last_error == "Message Undeliverable | blocked by recipient"
            assert status_logs[0].raw_payload["outbox_correlation"] == "matched"
    finally:
        app.dependency_overrides.clear()
        settings.scheduler_enabled = original_scheduler_enabled
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_webhook_processes_unknown_status_callback_without_breaking(tmp_path):
    engine, testing_session_local, original_scheduler_enabled = _build_test_context(tmp_path)

    try:
        with TestClient(app) as client:
            response = client.post("/webhook", json=_status_payload("queued_elsewhere", status_id="wamid-status-unknown"))
            _assert_processed(response, handled=0, statuses=1)

        with testing_session_local() as db:
            status_logs = _status_logs(db)
            assert len(status_logs) == 1
            assert status_logs[0].direction == "status_queued_elsewh"
            assert status_logs[0].raw_payload["status"] == "queued_elsewhere"
            assert status_logs[0].raw_payload["status_known"] is False
    finally:
        app.dependency_overrides.clear()
        settings.scheduler_enabled = original_scheduler_enabled
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_webhook_does_not_regress_delivery_status_when_callbacks_arrive_out_of_order(tmp_path):
    engine, testing_session_local, original_scheduler_enabled = _build_test_context(tmp_path)

    try:
        with testing_session_local() as db:
            user, outbox = _create_outbox(
                db,
                provider_message_id="wamid-status-outbox-ordered",
                status="sent",
                raw_payload={"delivery_status": "read", "status_history": []},
            )
            outbox_id = outbox.id
            phone_number = user.phone_number

        with TestClient(app) as client:
            delivered = client.post(
                "/webhook",
                json=_status_payload("delivered", status_id="wamid-status-outbox-ordered", recipient_id=phone_number),
            )
            sent = client.post(
                "/webhook",
                json=_status_payload("sent", status_id="wamid-status-outbox-ordered", recipient_id=phone_number, timestamp="1718123998"),
            )
            _assert_processed(delivered, handled=0, statuses=1)
            _assert_processed(sent, handled=0, statuses=1)

        with testing_session_local() as db:
            correlated_outbox = db.execute(select(OutboundMessage).where(OutboundMessage.id == outbox_id)).scalar_one()
            assert correlated_outbox.raw_payload["delivery_status"] == "read"
    finally:
        app.dependency_overrides.clear()
        settings.scheduler_enabled = original_scheduler_enabled
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_webhook_records_unknown_status_in_history_without_changing_delivery_status(tmp_path):
    engine, testing_session_local, original_scheduler_enabled = _build_test_context(tmp_path)

    try:
        with testing_session_local() as db:
            user, outbox = _create_outbox(
                db,
                provider_message_id="wamid-status-outbox-unknown",
                status="sent",
                raw_payload={"delivery_status": "delivered", "status_history": []},
            )
            outbox_id = outbox.id
            phone_number = user.phone_number

        with TestClient(app) as client:
            response = client.post(
                "/webhook",
                json=_status_payload("queued_elsewhere", status_id="wamid-status-outbox-unknown", recipient_id=phone_number),
            )
            _assert_processed(response, handled=0, statuses=1)

        with testing_session_local() as db:
            correlated_outbox = db.execute(select(OutboundMessage).where(OutboundMessage.id == outbox_id)).scalar_one()
            assert correlated_outbox.raw_payload["delivery_status"] == "delivered"
            assert correlated_outbox.raw_payload["last_delivery_status_callback"] == "queued_elsewhere"
            assert correlated_outbox.raw_payload["status_history"][0]["status"] == "queued_elsewhere"
    finally:
        app.dependency_overrides.clear()
        settings.scheduler_enabled = original_scheduler_enabled
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_webhook_processes_messages_and_statuses_in_same_payload(tmp_path):
    engine, testing_session_local, original_scheduler_enabled = _build_test_context(tmp_path)
    status_event = {
        "id": "wamid-shared-combined",
        "status": "delivered",
        "recipient_id": "5511999999999",
        "timestamp": "1718123999",
    }

    try:
        with TestClient(app) as client:
            response = client.post(
                "/webhook",
                json=_payload_with_statuses(
                    "wamid-message-combined",
                    "Me lembre amanha cedo de tomar o remedio",
                    status_event,
                ),
            )
            _assert_processed(response, handled=1, statuses=1)

        with testing_session_local() as db:
            assert len(db.execute(select(User)).scalars().all()) == 1
            assert len(db.execute(select(PendingReminder)).scalars().all()) == 1
            assert len(_outbound_logs(db)) == 1
            status_logs = _status_logs(db)
            assert len(status_logs) == 1
            assert status_logs[0].raw_payload["status"] == "delivered"
    finally:
        app.dependency_overrides.clear()
        settings.scheduler_enabled = original_scheduler_enabled
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_webhook_processes_status_callback_with_valid_signature(tmp_path, monkeypatch):
    engine, testing_session_local, original_scheduler_enabled = _build_test_context(tmp_path)
    monkeypatch.setattr(settings, "whatsapp_require_signature", True)
    monkeypatch.setattr(settings, "whatsapp_app_secret", "top-secret")

    try:
        with testing_session_local() as db:
            user, outbox = _create_outbox(db, provider_message_id="wamid-status-signed")
            outbox_id = outbox.id
            payload = _status_payload("sent", status_id="wamid-status-signed", recipient_id=user.phone_number)
            raw_body = _payload_bytes(payload)
            signature = _signature_for(raw_body, settings.whatsapp_app_secret)

        with TestClient(app) as client:
            response = client.post(
                "/webhook",
                content=raw_body,
                headers={"Content-Type": "application/json", "X-Hub-Signature-256": signature},
            )
            _assert_processed(response, handled=0, statuses=1)

        with testing_session_local() as db:
            correlated_outbox = db.execute(select(OutboundMessage).where(OutboundMessage.id == outbox_id)).scalar_one()
            assert correlated_outbox.raw_payload["delivery_status"] == "sent"
    finally:
        app.dependency_overrides.clear()
        settings.scheduler_enabled = original_scheduler_enabled
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_webhook_rejects_status_callback_with_invalid_signature(tmp_path, monkeypatch):
    engine, testing_session_local, original_scheduler_enabled = _build_test_context(tmp_path)
    monkeypatch.setattr(settings, "whatsapp_require_signature", True)
    monkeypatch.setattr(settings, "whatsapp_app_secret", "top-secret")
    payload = _status_payload("sent", status_id="wamid-status-invalid-signature")
    raw_body = _payload_bytes(payload)

    try:
        with testing_session_local() as db:
            _, outbox = _create_outbox(db, provider_message_id="wamid-status-invalid-signature")
            outbox_id = outbox.id

        with TestClient(app) as client:
            response = client.post(
                "/webhook",
                content=raw_body,
                headers={"Content-Type": "application/json", "X-Hub-Signature-256": "sha256=invalid"},
            )
            assert response.status_code == 403

        with testing_session_local() as db:
            assert _status_logs(db) == []
            unchanged_outbox = db.execute(select(OutboundMessage).where(OutboundMessage.id == outbox_id)).scalar_one()
            assert unchanged_outbox.raw_payload is None
    finally:
        app.dependency_overrides.clear()
        settings.scheduler_enabled = original_scheduler_enabled
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_duplicate_status_callback_does_not_duplicate_persisted_log(tmp_path):
    engine, testing_session_local, original_scheduler_enabled = _build_test_context(tmp_path)

    try:
        with testing_session_local() as db:
            user, outbox = _create_outbox(db, provider_message_id="wamid-status-duplicate")
            outbox_id = outbox.id
            payload = _status_payload("sent", status_id="wamid-status-duplicate", recipient_id=user.phone_number)

        with TestClient(app) as client:
            first_response = client.post("/webhook", json=payload)
            second_response = client.post("/webhook", json=payload)
            _assert_processed(first_response, handled=0, statuses=1)
            _assert_processed(second_response, handled=0, statuses=0, duplicates=1)

        with testing_session_local() as db:
            status_logs = _status_logs(db)
            correlated_outbox = db.execute(select(OutboundMessage).where(OutboundMessage.id == outbox_id)).scalar_one()
            assert len(status_logs) == 1
            assert status_logs[0].direction == "status_sent"
            assert len(correlated_outbox.raw_payload["status_history"]) == 1
    finally:
        app.dependency_overrides.clear()
        settings.scheduler_enabled = original_scheduler_enabled
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_webhook_preserves_cancelled_outbox_on_status_callback(tmp_path):
    engine, testing_session_local, original_scheduler_enabled = _build_test_context(tmp_path)

    try:
        with testing_session_local() as db:
            user, outbox = _create_outbox(db, provider_message_id="wamid-status-cancelled", status="cancelled")
            outbox_id = outbox.id
            phone_number = user.phone_number

        with TestClient(app) as client:
            response = client.post(
                "/webhook",
                json=_status_payload("sent", status_id="wamid-status-cancelled", recipient_id=phone_number),
            )
            _assert_processed(response, handled=0, statuses=1)

        with testing_session_local() as db:
            correlated_outbox = db.execute(select(OutboundMessage).where(OutboundMessage.id == outbox_id)).scalar_one()
            assert correlated_outbox.status == "cancelled"
            assert correlated_outbox.raw_payload["status_history"][0]["status"] == "sent"
    finally:
        app.dependency_overrides.clear()
        settings.scheduler_enabled = original_scheduler_enabled
        Base.metadata.drop_all(bind=engine)
        engine.dispose()
