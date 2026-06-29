import logging
from collections.abc import Callable
from datetime import datetime
from zoneinfo import ZoneInfo

from apscheduler.schedulers.background import BackgroundScheduler
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import SessionLocal
from app.repositories.reminder_repository import ReminderRepository
from app.services.outbound_message_service import OutboundMessageService
from app.services.reminder_service import ReminderService
from app.services.whatsapp_service import whatsapp_service
from app.utils.datetime_utils import now_utc

logger = logging.getLogger(__name__)


def _scheduler_context(*, reminder_id: int | None = None, wa_id: str | None = None) -> str:
    parts = ["source=scheduler", "kind=reminder"]
    if reminder_id is not None:
        parts.append(f"reminder_id={reminder_id}")
    if wa_id:
        parts.append(f"whatsapp_id={wa_id}")
    return " ".join(parts)


class SchedulerService:
    def __init__(
        self,
        session_factory: Callable[[], Session] = SessionLocal,
        whatsapp_client=whatsapp_service,
    ) -> None:
        self.session_factory = session_factory
        self.whatsapp_client = whatsapp_client
        self.scheduler = BackgroundScheduler(timezone=ZoneInfo(settings.app_timezone))
        self.started = False

    def start(self) -> None:
        if self.started:
            return
        self.scheduler.add_job(self.process_due_reminders, "interval", seconds=60, id="due-reminders", replace_existing=True)
        self.scheduler.start()
        self.started = True

    def shutdown(self) -> None:
        if self.started:
            self.scheduler.shutdown(wait=False)
            self.started = False

    def process_due_reminders(self) -> int:
        db = self.session_factory()
        try:
            repository = ReminderRepository(db)
            reminder_service = ReminderService(db)
            outbound_message_service = OutboundMessageService(db)
            current_time = now_utc()
            due = repository.get_pending_due(current_time)
            processed = 0
            for reminder in due:
                body = ""
                outbox_message = None
                try:
                    logger.info(
                        "Sending due reminder %s",
                        _scheduler_context(
                            reminder_id=reminder.id,
                            wa_id=reminder.user.phone_number,
                        ),
                    )
                    body = reminder_service.build_due_message(reminder)
                    plan = reminder_service.plan_outbound_delivery(
                        reminder.user_id,
                        template_name=settings.whatsapp_template_reminder_name or None,
                        template_components=reminder_service.build_due_template_components(reminder),
                    )
                    outbox_message = outbound_message_service.get_or_create_due_message(
                        reminder,
                        body=body,
                        plan=plan,
                        raw_payload={
                            "source": "scheduler",
                            "kind": "reminder",
                            "delivery_mode": plan.delivery_mode,
                            "template_name": plan.template_name,
                            "window_open": plan.window_open,
                        },
                    )

                    if outbox_message.status == OutboundMessageService.STATUS_SENT:
                        reminder_service.mark_as_sent(reminder)
                        logger.info(
                            "Skipping already sent outbox message %s",
                            _scheduler_context(
                                reminder_id=reminder.id,
                                wa_id=reminder.user.phone_number,
                            ),
                        )
                        continue

                    if outbox_message.status in {
                        OutboundMessageService.STATUS_SENDING,
                        OutboundMessageService.STATUS_CANCELLED,
                    }:
                        logger.info(
                            "Skipping outbox message with non-sendable status %s",
                            _scheduler_context(
                                reminder_id=reminder.id,
                                wa_id=reminder.user.phone_number,
                            ),
                        )
                        continue

                    outbound_message_service.mark_sending(outbox_message, commit=False)
                    send_result = outbound_message_service.send_message(
                        outbox_message,
                        self.whatsapp_client,
                    )
                    outbound_message_service.mark_sent(
                        outbox_message,
                        provider_message_id=send_result.provider_message_id,
                        provider_response=send_result.response,
                        commit=False,
                    )
                    reminder_service.log_outbound(
                        reminder.user_id,
                        body,
                        source="scheduler",
                        kind="reminder",
                        event="outbound_sent",
                        to=reminder.user.phone_number,
                        reminder_id=reminder.id,
                        provider_response=send_result.response,
                        delivery_mode=plan.delivery_mode,
                        template_name=plan.template_name,
                        window_open=plan.window_open,
                        outbox_id=outbox_message.id,
                        message_type=plan.delivery_mode,
                    )
                    reminder_service.mark_as_sent(reminder)
                    logger.info(
                        "Due reminder sent %s",
                        _scheduler_context(
                            reminder_id=reminder.id,
                            wa_id=reminder.user.phone_number,
                        ),
                    )
                    processed += 1
                except Exception as exc:
                    logger.exception(
                        "Failed to send due reminder %s",
                        _scheduler_context(
                            reminder_id=reminder.id,
                            wa_id=reminder.user.phone_number,
                        ),
                    )
                    try:
                        if outbox_message is not None:
                            outbound_message_service.mark_failed(
                                outbox_message,
                                error=str(exc),
                                commit=False,
                            )
                        reminder_service.log_outbound(
                            reminder.user_id,
                            body or f"Falha ao enviar lembrete {reminder.id}.",
                            source="scheduler",
                            kind="reminder",
                            event="outbound_failed",
                            to=reminder.user.phone_number,
                            reminder_id=reminder.id,
                            error=str(exc),
                            outbox_id=outbox_message.id if outbox_message is not None else None,
                        )
                    except Exception:
                        logger.exception(
                            "Failed to persist scheduler outbound failure log %s",
                            _scheduler_context(
                                reminder_id=reminder.id,
                                wa_id=reminder.user.phone_number,
                            ),
                        )
                    reminder_service.mark_as_failed(reminder)
            recovered_stale = outbound_message_service.recover_stale_sending(
                now=current_time,
                reminder_service=reminder_service,
            )
            if recovered_stale:
                logger.warning(
                    "Recovered stale sending outbox messages source=scheduler count=%s",
                    recovered_stale,
                )
            retry_processed = outbound_message_service.process_due_retries(
                whatsapp_client=self.whatsapp_client,
                now=current_time,
                reminder_service=reminder_service,
            )
            if retry_processed:
                logger.info("Processed due outbox retries source=scheduler count=%s", retry_processed)
            return processed
        finally:
            db.close()

    def process_outbox_retries(self, now: datetime | None = None) -> int:
        db = self.session_factory()
        try:
            outbound_message_service = OutboundMessageService(db)
            reminder_service = ReminderService(db)
            reference_time = now_utc() if now is None else now
            outbound_message_service.recover_stale_sending(
                now=reference_time,
                reminder_service=reminder_service,
            )
            return outbound_message_service.process_due_retries(
                whatsapp_client=self.whatsapp_client,
                now=reference_time,
                reminder_service=reminder_service,
            )
        finally:
            db.close()


scheduler_service = SchedulerService()
