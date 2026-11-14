import logging
from collections.abc import Callable
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from apscheduler.schedulers.background import BackgroundScheduler
from sqlalchemy.orm import Session

from app.core import access_log
from app.core.config import settings
from app.core.database import SessionLocal
from app.core.logging import mask_phone
from app.repositories.reminder_repository import ReminderRepository
from app.services.business import ai_router, watch
from app.services.business import learning
from app.services.business import batches
from app.services.business import rede
from app.services.outbound_message_service import OutboundMessageService
from app.services.reminder_service import ReminderService
from app.services.whatsapp_service import whatsapp_service
from app.utils.datetime_utils import now_utc

logger = logging.getLogger(__name__)

# Registros de acesso com mais de 6 meses saem uma vez por dia. A primeira limpeza roda logo depois de subir, porque
# um servidor que reinicia ou dorme pode nunca chegar às 24 h seguidas.
ACCESS_LOG_PURGE_EVERY_HOURS = 24
ACCESS_LOG_PURGE_FIRST_DELAY = timedelta(minutes=2)
# O uso da IA (ai_usage, sem conteúdo) fica 90 dias: a mesma limpeza diária, logo depois da dos acessos.
AI_USAGE_PURGE_EVERY_HOURS = 24
AI_USAGE_PURGE_FIRST_DELAY = timedelta(minutes=3)
# Lotes da Batch API (app/services/business/batches.py): o poll roda sempre, mesmo com a IA de segundo plano desligada
# (drena e apaga o que já foi pago); a limpeza dos lotes com mais de 90 dias vai junto das limpezas diárias.
AI_BATCHES_PURGE_EVERY_HOURS = 24
AI_BATCHES_PURGE_FIRST_DELAY = timedelta(minutes=4)


def _scheduler_context(*, reminder_id: int | None = None, wa_id: str | None = None) -> str:
    parts = ["source=scheduler", "kind=reminder"]
    if reminder_id is not None:
        parts.append(f"reminder_id={reminder_id}")
    if wa_id:
        parts.append(f"whatsapp_id={mask_phone(wa_id)}")  # o id do WhatsApp é o telefone: só os 4 últimos dígitos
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
        self._register_legacy_reminders()
        self.scheduler.add_job(
            watch.scan_all, "interval", minutes=30, args=[self.session_factory], id="mira-watch", replace_existing=True
        )
        self.scheduler.add_job(
            self.purge_access_logs,
            "interval",
            hours=ACCESS_LOG_PURGE_EVERY_HOURS,
            next_run_time=datetime.now(ZoneInfo(settings.app_timezone)) + ACCESS_LOG_PURGE_FIRST_DELAY,
            id="access-logs-purge",
            replace_existing=True,
        )
        self.scheduler.add_job(
            self.purge_ai_usage,
            "interval",
            hours=AI_USAGE_PURGE_EVERY_HOURS,
            next_run_time=datetime.now(ZoneInfo(settings.app_timezone)) + AI_USAGE_PURGE_FIRST_DELAY,
            id="ai-usage-purge",
            replace_existing=True,
        )
        # Sono da Mira (02:10), resumo da semana (segunda, 06:30) e a limpeza de 12 meses: learning.register_jobs.
        learning.register_jobs(self.scheduler, self.session_factory)
        self._register_batch_jobs()
        self._register_network_jobs()
        self.scheduler.start()
        self.started = True

    def _register_legacy_reminders(self) -> None:
        """O robô de lembretes antigo (process_due_reminders) só entra com LEGACY_REMINDER_BOT_ENABLED=true: ele manda
        pelo whatsapp_service, no mesmo número da Meta, sem nenhuma aprovação do dono. Com o envio real ligado para o
        teste da Luvela, ele mandaria sozinho. process_due_reminders continua existindo para quem chamar direto."""
        if not settings.legacy_reminder_bot_enabled:
            return
        self.scheduler.add_job(self.process_due_reminders, "interval", seconds=60, id="due-reminders", replace_existing=True)

    def shutdown(self) -> None:
        if self.started:
            self.scheduler.shutdown(wait=False)
            self.started = False

    def purge_access_logs(self, now: datetime | None = None) -> int:
        """Apaga os registros de acesso com mais de 6 meses (Marco Civil, art. 15). Devolve quantos saíram."""
        db = self.session_factory()
        try:
            removed = access_log.purge_expired(db, now=now)
            db.commit()
        except Exception:
            db.rollback()
            logger.exception("Access log purge failed source=scheduler")
            return 0
        finally:
            db.close()
        if removed:
            logger.info("Access logs purged source=scheduler count=%s", removed)
        return removed

    def purge_ai_usage(self, now: datetime | None = None) -> int:
        """Apaga os registros de uso da IA com mais de 90 dias (ai_router.USAGE_RETENTION). Devolve quantos saíram."""
        db = self.session_factory()
        try:
            removed = ai_router.purge_old_usage(db, now=now)
            db.commit()
        except Exception:
            db.rollback()
            logger.exception("AI usage purge failed source=scheduler")
            return 0
        finally:
            db.close()
        if removed:
            logger.info("AI usage purged source=scheduler count=%s", removed)
        return removed

    # ---------- Rede Mira (domingo) ----------

    def _register_network_jobs(self) -> None:
        """A contagem da semana (domingo, 03:00) e a análise com IA (domingo, 03:30) da Rede Mira, só com a Rede ligada
        (rede.network_enabled(): MIRA_LEARNING_ENABLED e MIRA_NETWORK_ENABLED). A análise ainda pede
        rede.network_ai_enabled() lá dentro. O agendador já roda no fuso de São Paulo."""
        if not rede.network_enabled():
            return
        for job_id, function, minute in (("rede-rollup", rede.weekly_rollup, 0), ("rede-review", rede.weekly_review, 30)):
            self.scheduler.add_job(
                function,
                "cron",
                day_of_week="sun",
                hour=3,
                minute=minute,
                args=[self.session_factory],
                id=job_id,
                replace_existing=True,
                max_instances=1,
                coalesce=True,
                misfire_grace_time=3600,
            )

    # ---------- lotes da Batch API ----------

    def _register_batch_jobs(self) -> None:
        """O poll dos lotes é sempre registrado (drena o que já foi pago, mesmo com a IA de segundo plano desligada);
        um poll por vez, e os atrasados viram um só. A limpeza de 90 dias roda logo depois de subir e uma vez por dia."""
        self.scheduler.add_job(
            self.poll_ai_batches,
            "interval",
            minutes=max(1, settings.ai_batch_poll_minutes),
            id="ai-batches-poll",
            max_instances=1,
            coalesce=True,
            replace_existing=True,
        )
        self.scheduler.add_job(
            self.purge_ai_batches,
            "interval",
            hours=AI_BATCHES_PURGE_EVERY_HOURS,
            next_run_time=datetime.now(ZoneInfo(settings.app_timezone)) + AI_BATCHES_PURGE_FIRST_DELAY,
            id="ai-batches-purge",
            replace_existing=True,
        )

    def poll_ai_batches(self, now: datetime | None = None) -> batches.PollReport:
        """Uma passada do ciclo dos lotes (batches.poll). Nunca derruba o agendador: a falha vai para o log."""
        try:
            return batches.poll(self.session_factory, now=now)
        except Exception:
            logger.exception("AI batch poll failed source=scheduler")
            return batches.PollReport()

    def purge_ai_batches(self, now: datetime | None = None) -> int:
        """Apaga os lotes e itens com mais de 90 dias (batches.RETENTION). Devolve quantas linhas saíram."""
        db = self.session_factory()
        try:
            removed = batches.purge_old(db, now=now)
            db.commit()
        except Exception:
            db.rollback()
            logger.exception("AI batch purge failed source=scheduler")
            return 0
        finally:
            db.close()
        if removed:
            logger.info("AI batches purged source=scheduler count=%s", removed)
        return removed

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
