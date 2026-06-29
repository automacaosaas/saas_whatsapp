import logging
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.outbound_message import OutboundMessage
from app.models.reminder import Reminder
from app.repositories.outbound_message_repository import OutboundMessageRepository
from app.services.reminder_service import OutboundDispatchPlan, ReminderService
from app.utils.datetime_utils import now_utc

logger = logging.getLogger(__name__)


@dataclass
class OutboundSendResult:
    response: dict[str, Any]
    provider_message_id: str | None


class OutboundMessageService:
    STATUS_PENDING = "pending"
    STATUS_SENDING = "sending"
    STATUS_SENT = "sent"
    STATUS_FAILED = "failed"
    STATUS_CANCELLED = "cancelled"
    BACKOFF_MINUTES = (1, 5, 15)
    STALE_SENDING_ERROR = "Recovered stale sending outbox. Previous send may be unknown."
    DELIVERY_STATUS_PRIORITY = {
        "sent": 1,
        "delivered": 2,
        "read": 3,
    }

    def __init__(self, db: Session):
        self.db = db
        self.repository = OutboundMessageRepository(db)

    def build_due_idempotency_key(self, reminder_id: int) -> str:
        return f"reminder:{reminder_id}:due"

    def get_or_create_due_message(
        self,
        reminder: Reminder,
        *,
        body: str,
        plan: OutboundDispatchPlan,
        raw_payload: dict[str, Any] | None = None,
        max_attempts: int = 3,
    ) -> OutboundMessage:
        idempotency_key = self.build_due_idempotency_key(reminder.id)
        existing = self.repository.get_by_idempotency_key(idempotency_key)
        if existing is not None:
            return existing

        message = OutboundMessage(
            user_id=reminder.user_id,
            reminder_id=reminder.id,
            phone_number=reminder.user.phone_number,
            channel="whatsapp",
            message_type=plan.delivery_mode,
            body=body if plan.delivery_mode == "text" else None,
            template_name=plan.template_name,
            template_language=plan.language_code,
            template_components=plan.components,
            status=self.STATUS_PENDING,
            attempt_count=0,
            max_attempts=max_attempts,
            next_attempt_at=now_utc(),
            idempotency_key=idempotency_key,
            raw_payload=raw_payload,
        )

        try:
            return self.repository.create(message, commit=False)
        except IntegrityError as exc:
            if self.repository.is_duplicate_idempotency_error(exc):
                self.db.rollback()
                existing = self.repository.get_by_idempotency_key(idempotency_key)
                if existing is not None:
                    return existing
            raise

    def list_by_status(self, status: str, limit: int = 100) -> list[OutboundMessage]:
        return self.repository.list_by_status(status=status, limit=limit)

    def get_by_provider_message_id(self, provider_message_id: str) -> OutboundMessage | None:
        return self.repository.get_by_provider_message_id(provider_message_id)

    def list_retry_candidates(self, now: datetime | None = None, limit: int = 100) -> list[OutboundMessage]:
        return self.repository.list_retry_candidates(now=now or now_utc(), limit=limit)

    def list_stale_sending(
        self,
        *,
        now: datetime | None = None,
        stale_after_minutes: int | None = None,
        limit: int = 50,
    ) -> list[OutboundMessage]:
        return self.repository.list_stale_sending(
            now=now or now_utc(),
            stale_after_minutes=stale_after_minutes or settings.outbox_sending_stale_after_minutes,
            limit=limit,
        )

    def mark_sending(self, message: OutboundMessage, commit: bool = True) -> OutboundMessage:
        message.status = self.STATUS_SENDING
        message.attempt_count += 1
        message.last_error = None
        message.next_attempt_at = now_utc()
        self.db.flush()
        if commit:
            self.db.commit()
            self.db.refresh(message)
        return message

    def mark_sent(
        self,
        message: OutboundMessage,
        *,
        provider_message_id: str | None,
        provider_response: dict[str, Any] | None = None,
        commit: bool = True,
    ) -> OutboundMessage:
        message.status = self.STATUS_SENT
        message.provider_message_id = provider_message_id
        message.last_error = None
        message.next_attempt_at = now_utc()
        if provider_response is not None:
            message.raw_payload = {
                **(message.raw_payload or {}),
                "provider_response": provider_response,
            }
        self.db.flush()
        if commit:
            self.db.commit()
            self.db.refresh(message)
        return message

    def mark_failed(
        self,
        message: OutboundMessage,
        *,
        error: str,
        provider_response: dict[str, Any] | None = None,
        failed_at: datetime | None = None,
        commit: bool = True,
    ) -> OutboundMessage:
        reference_time = failed_at or now_utc()
        if message.status != self.STATUS_SENDING:
            message.attempt_count += 1
        message.status = self.STATUS_FAILED
        message.last_error = error
        next_attempt_at = self.calculate_next_attempt_at(
            attempt_count=message.attempt_count,
            max_attempts=message.max_attempts,
            reference_time=reference_time,
        )
        message.next_attempt_at = next_attempt_at or reference_time
        if provider_response is not None:
            message.raw_payload = {
                **(message.raw_payload or {}),
                "provider_response": provider_response,
            }
        self.db.flush()
        if commit:
            self.db.commit()
            self.db.refresh(message)
        return message

    def cancel(self, message: OutboundMessage, *, reason: str, commit: bool = True) -> OutboundMessage:
        message.status = self.STATUS_CANCELLED
        message.last_error = reason
        message.next_attempt_at = now_utc()
        self.db.flush()
        if commit:
            self.db.commit()
            self.db.refresh(message)
        return message

    @classmethod
    def calculate_next_attempt_at(
        cls,
        *,
        attempt_count: int,
        max_attempts: int,
        reference_time: datetime | None = None,
    ) -> datetime | None:
        if attempt_count >= max_attempts:
            return None

        schedule_index = max(0, min(attempt_count - 1, len(cls.BACKOFF_MINUTES) - 1))
        delay_minutes = cls.BACKOFF_MINUTES[schedule_index]
        return (reference_time or now_utc()) + timedelta(minutes=delay_minutes)

    def should_send(self, message: OutboundMessage, *, current_time: datetime | None = None) -> bool:
        reference_time = current_time or now_utc()
        if message.status not in {self.STATUS_PENDING, self.STATUS_FAILED}:
            return False
        if message.attempt_count >= message.max_attempts:
            return False
        if message.next_attempt_at is not None and message.next_attempt_at > reference_time:
            return False
        if message.reminder_id is not None and message.reminder is None:
            return False
        if message.reminder is not None and message.reminder.status in {"cancelled", "sent"}:
            return False
        return True

    def send_message(self, message: OutboundMessage, whatsapp_client) -> OutboundSendResult:
        if message.message_type == "template":
            response = whatsapp_client.send_template_message(
                message.phone_number,
                message.template_name or "",
                message.template_language or "pt_BR",
                components=message.template_components,
            )
        else:
            response = whatsapp_client.send_text_message(message.phone_number, message.body or "")
        return OutboundSendResult(
            response=response,
            provider_message_id=self.extract_provider_message_id(response),
        )

    @staticmethod
    def extract_provider_message_id(response: dict[str, Any] | None) -> str | None:
        if not isinstance(response, dict):
            return None
        messages = response.get("messages")
        if isinstance(messages, list) and messages:
            first = messages[0]
            if isinstance(first, dict):
                provider_id = first.get("id")
                if isinstance(provider_id, str) and provider_id.strip():
                    return provider_id
        provider_id = response.get("provider_message_id")
        if isinstance(provider_id, str) and provider_id.strip():
            return provider_id.strip()
        return None

    def process_due_retries(
        self,
        *,
        whatsapp_client,
        now: datetime | None = None,
        limit: int = 100,
        reminder_service: ReminderService | None = None,
    ) -> int:
        reference_time = now or now_utc()
        reminder_service = reminder_service or ReminderService(self.db)
        processed = 0

        for message in self.list_retry_candidates(now=reference_time, limit=limit):
            if message.reminder_id is not None and message.reminder is None:
                self.cancel(message, reason="Associated reminder not found")
                continue

            if message.reminder is not None and message.reminder.status == "cancelled":
                self.cancel(message, reason="Associated reminder was cancelled")
                continue

            if message.reminder is not None and message.reminder.status == "sent":
                self.cancel(message, reason="Associated reminder was already sent")
                continue

            if not self.should_send(message, current_time=reference_time):
                continue

            try:
                self.mark_sending(message, commit=True)
                send_result = self.send_message(message, whatsapp_client)
            except Exception as exc:
                self.mark_failed(
                    message,
                    error=str(exc),
                    failed_at=reference_time,
                    commit=False,
                )
                self._commit_retry_failure(message, reminder_service)
                self._log_retry_failure(reminder_service, message, str(exc))
                continue

            self.mark_sent(
                message,
                provider_message_id=send_result.provider_message_id,
                provider_response=send_result.response,
                commit=False,
            )
            self._commit_retry_success(message, reminder_service)
            self._log_retry_success(reminder_service, message, send_result.response)
            processed += 1

        return processed

    def apply_status_callback_to_outbox(
        self,
        *,
        provider_message_id: str | None,
        status: str,
        payload: dict[str, Any] | None = None,
        reference_time: datetime | None = None,
    ) -> tuple[str, OutboundMessage | None]:
        normalized_status = self._normalize_delivery_status(status)
        if not provider_message_id:
            return "missing_provider_message_id", None

        message = self.get_by_provider_message_id(provider_message_id)
        if message is None:
            return "not_found", None

        status_payload = payload if isinstance(payload, dict) else {}
        raw_payload = dict(message.raw_payload or {})
        raw_payload["last_delivery_status_callback"] = normalized_status
        raw_payload["status_history"] = self._append_status_history(
            raw_payload.get("status_history"),
            status_payload,
            normalized_status,
            provider_message_id,
        )

        if message.status == self.STATUS_CANCELLED:
            message.raw_payload = raw_payload
            self.db.flush()
            return "matched", message

        current_delivery_status = raw_payload.get("delivery_status")
        merged_delivery_status = self._merge_delivery_status(current_delivery_status, normalized_status)
        if merged_delivery_status is not None:
            raw_payload["delivery_status"] = merged_delivery_status

        resolved_error = None
        callback_time = reference_time or now_utc()

        if normalized_status == "failed":
            resolved_error = self._resolve_status_callback_error(status_payload)
            raw_payload["delivery_failure_status"] = "failed"
            if message.status not in {self.STATUS_SENT, self.STATUS_CANCELLED, self.STATUS_FAILED}:
                self.mark_failed(
                    message,
                    error=resolved_error,
                    failed_at=callback_time,
                    commit=False,
                )
            else:
                message.last_error = resolved_error
        elif normalized_status in self.DELIVERY_STATUS_PRIORITY:
            if message.status not in {self.STATUS_SENT, self.STATUS_CANCELLED}:
                self.mark_sent(
                    message,
                    provider_message_id=provider_message_id,
                    commit=False,
                )
            elif merged_delivery_status != current_delivery_status:
                message.last_error = None

        message.provider_message_id = provider_message_id
        message.raw_payload = raw_payload
        self.db.flush()
        return "matched", message

    def recover_stale_sending(
        self,
        *,
        now: datetime | None = None,
        stale_after_minutes: int | None = None,
        limit: int = 50,
        reminder_service: ReminderService | None = None,
    ) -> int:
        reference_time = now or now_utc()
        reminder_service = reminder_service or ReminderService(self.db)
        recovered = 0

        for message in self.list_stale_sending(
            now=reference_time,
            stale_after_minutes=stale_after_minutes,
            limit=limit,
        ):
            logger.warning(
                "Recovering stale sending outbox conservatively outbox_id=%s reminder_id=%s",
                message.id,
                message.reminder_id,
            )
            self.mark_failed(
                message,
                error=self.STALE_SENDING_ERROR,
                failed_at=reference_time,
                commit=False,
            )
            self._commit_retry_failure(message, reminder_service)
            recovered += 1

        return recovered

    def _commit_retry_success(self, message: OutboundMessage, reminder_service: ReminderService) -> None:
        if message.reminder is not None and message.reminder.status != "sent":
            reminder_service.mark_as_sent(message.reminder)
            self.db.refresh(message)
            return

        self.db.commit()
        self.db.refresh(message)

    def _commit_retry_failure(self, message: OutboundMessage, reminder_service: ReminderService) -> None:
        if message.reminder is not None and message.reminder.status not in {"sent", "cancelled"}:
            reminder_service.mark_as_failed(message.reminder)
            self.db.refresh(message)
            return

        self.db.commit()
        self.db.refresh(message)

    def _log_retry_success(
        self,
        reminder_service: ReminderService,
        message: OutboundMessage,
        provider_response: dict[str, Any] | None,
    ) -> None:
        try:
            reminder_service.log_outbound(
                message.user_id,
                message.body or f"Template {message.template_name or 'outbound'}",
                source="scheduler",
                kind="reminder",
                event="outbound_retry_sent",
                to=message.phone_number,
                reminder_id=message.reminder_id,
                provider_response=provider_response,
                delivery_mode=message.message_type,
                template_name=message.template_name,
                outbox_id=message.id,
                message_type=message.message_type,
            )
        except Exception:
            logger.exception("Failed to persist outbound retry success log outbox_id=%s", message.id)

    def _log_retry_failure(
        self,
        reminder_service: ReminderService,
        message: OutboundMessage,
        error: str,
    ) -> None:
        try:
            reminder_service.log_outbound(
                message.user_id,
                message.body or f"Falha ao reenviar outbox {message.id}.",
                source="scheduler",
                kind="reminder",
                event="outbound_retry_failed",
                to=message.phone_number,
                reminder_id=message.reminder_id,
                error=error,
                delivery_mode=message.message_type,
                template_name=message.template_name,
                outbox_id=message.id,
                message_type=message.message_type,
            )
        except Exception:
            logger.exception("Failed to persist outbound retry failure log outbox_id=%s", message.id)

    @staticmethod
    def _normalize_delivery_status(status: object) -> str:
        if not isinstance(status, str) or not status.strip():
            return "unknown"
        return status.strip().lower()

    def _merge_delivery_status(self, current_status: object, incoming_status: str) -> str | None:
        current_normalized = self._normalize_delivery_status(current_status)
        if incoming_status == "failed":
            if current_normalized in self.DELIVERY_STATUS_PRIORITY:
                return current_normalized
            return "failed"
        if incoming_status not in self.DELIVERY_STATUS_PRIORITY:
            return current_normalized if current_normalized != "unknown" else None
        if current_normalized not in self.DELIVERY_STATUS_PRIORITY:
            return incoming_status
        if self.DELIVERY_STATUS_PRIORITY[incoming_status] >= self.DELIVERY_STATUS_PRIORITY[current_normalized]:
            return incoming_status
        return current_normalized

    def _append_status_history(
        self,
        current_history: object,
        payload: dict[str, Any],
        normalized_status: str,
        provider_message_id: str,
    ) -> list[dict[str, Any]]:
        history = list(current_history) if isinstance(current_history, list) else []
        entry = {
            "status": normalized_status,
            "meta_message_id": provider_message_id,
            "timestamp": payload.get("timestamp"),
        }
        errors = payload.get("errors")
        if isinstance(errors, list) and errors:
            entry["errors"] = errors
        if any(
            isinstance(item, dict)
            and item.get("status") == entry["status"]
            and item.get("meta_message_id") == entry["meta_message_id"]
            and item.get("timestamp") == entry["timestamp"]
            for item in history
        ):
            return history
        history.append(entry)
        return history

    @staticmethod
    def _resolve_status_callback_error(payload: dict[str, Any]) -> str:
        errors = payload.get("errors")
        if isinstance(errors, list) and errors:
            first = errors[0]
            if isinstance(first, dict):
                title = first.get("title")
                details = first.get("details")
                parts = [part.strip() for part in [title, details] if isinstance(part, str) and part.strip()]
                if parts:
                    return " | ".join(parts)
        return "WhatsApp delivery status callback reported failure."
