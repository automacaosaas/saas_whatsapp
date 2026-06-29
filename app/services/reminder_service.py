from dataclasses import dataclass
from datetime import date, datetime, time, timedelta

from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.message_log import MessageLog
from app.models.pending_reminder import PendingReminder
from app.models.reminder import Reminder
from app.models.user import User
from app.repositories.message_log_repository import MessageLogRepository
from app.repositories.pending_reminder_repository import PendingReminderRepository
from app.repositories.reminder_repository import ReminderRepository
from app.schemas.reminder import PendingReminderCreate, ReminderCreate
from app.services.parser_service import parser_service
from app.utils.datetime_utils import ensure_timezone, format_datetime_br, now_local, now_utc, to_utc
from app.utils.text_utils import normalize_text


@dataclass
class PendingReplyResult:
    handled: bool
    reply: str | None = None
    kind: str | None = None
    reminder: Reminder | None = None
    pending_reminder: PendingReminder | None = None


@dataclass
class OutboundDispatchPlan:
    delivery_mode: str
    window_open: bool
    template_name: str | None = None
    language_code: str | None = None
    components: list[dict] | None = None


@dataclass
class OutboundDispatchResult:
    response: dict
    plan: OutboundDispatchPlan


class ReminderService:
    CONFIRMATION_TERMS = {"sim", "s", "pode", "isso", "confirmo", "ok", "beleza", "ta bom", "certo"}
    REJECTION_TERMS = {"nao", "n", "cancela", "cancelar", "nao precisa", "deixa", "deixa pra la"}
    PENDING_EXPIRATION_MINUTES = 30
    LISTING_EXPIRATION_MINUTES = 30
    CANCEL_AMBIGUITY_LIMIT = 5
    STATE_AWAITING_DATETIME = "awaiting_datetime"
    STATE_AWAITING_TIME = "awaiting_time"
    STATE_AWAITING_DATE = "awaiting_date"
    STATE_AWAITING_CONFIRMATION = "awaiting_confirmation"

    def __init__(self, db: Session):
        self.db = db
        self.repository = ReminderRepository(db)
        self.pending_repository = PendingReminderRepository(db)
        self.message_log_repository = MessageLogRepository(db)

    def create_reminder(self, data: ReminderCreate, commit: bool = True) -> Reminder:
        reminder = Reminder(
            user_id=data.user_id,
            title=data.title,
            description=data.description,
            remind_at=to_utc(data.remind_at),
            source_type=data.source_type,
            original_message=data.original_message,
        )
        return self.repository.create(reminder, commit=commit)

    def create_pending_reminder(self, data: PendingReminderCreate, commit: bool = True) -> PendingReminder:
        self.cancel_active_pending(data.user_id, commit=False)
        pending_reminder = PendingReminder(
            user_id=data.user_id,
            title=data.title,
            description=data.description,
            remind_at=self._resolve_pending_remind_at(data),
            pending_date=data.pending_date,
            pending_time=data.pending_time,
            source_type=data.source_type,
            original_message=data.original_message,
            status="pending",
            state=data.state,
            expires_at=now_utc() + timedelta(minutes=self.PENDING_EXPIRATION_MINUTES),
        )
        created = self.pending_repository.create(pending_reminder, commit=False)
        if commit:
            self.db.commit()
            self.db.refresh(created)
        return created

    def cancel_active_pending(self, user_id: int, commit: bool = True) -> list[PendingReminder]:
        active = self.pending_repository.get_all_pending_by_user(user_id)
        for item in active:
            item.status = "cancelled"
        if commit and active:
            self.db.commit()
        return active

    def get_active_pending(self, user_id: int) -> PendingReminder | None:
        return self.pending_repository.get_latest_pending_by_user(user_id)

    def get_pending_for_processing(self, user_id: int) -> tuple[PendingReminder | None, bool]:
        pending_reminder = self.get_active_pending(user_id)
        if pending_reminder is None:
            return None, False
        if pending_reminder.expires_at <= now_utc():
            pending_reminder.status = "expired"
            self.db.flush()
            return pending_reminder, True
        return pending_reminder, False

    def confirm_pending_reminder(self, pending_reminder: PendingReminder, commit: bool = True) -> Reminder:
        if pending_reminder.pending_date is None or pending_reminder.pending_time is None:
            if pending_reminder.remind_at is None:
                raise ValueError("Pending reminder is incomplete and cannot be confirmed")
            localized = ensure_timezone(pending_reminder.remind_at, settings.app_timezone)
            pending_reminder.pending_date = localized.date()
            pending_reminder.pending_time = localized.strftime("%H:%M")

        remind_at = self._combine_pending_parts(
            pending_reminder.pending_date,
            pending_reminder.pending_time,
        )
        reminder = self.create_reminder(
            ReminderCreate(
                user_id=pending_reminder.user_id,
                title=pending_reminder.title,
                description=pending_reminder.description,
                remind_at=remind_at,
                source_type=pending_reminder.source_type,
                original_message=pending_reminder.original_message,
            ),
            commit=False,
        )
        pending_reminder.status = "confirmed"
        pending_reminder.state = self.STATE_AWAITING_CONFIRMATION
        pending_reminder.remind_at = to_utc(remind_at)
        self.db.flush()
        if commit:
            self.db.commit()
            self.db.refresh(reminder)
            self.db.refresh(pending_reminder)
        return reminder

    def reject_pending_reminder(self, pending_reminder: PendingReminder, commit: bool = True) -> PendingReminder:
        pending_reminder.status = "cancelled"
        self.db.flush()
        if commit:
            self.db.commit()
            self.db.refresh(pending_reminder)
        return pending_reminder

    def is_confirmation_reply(self, message: str) -> bool:
        return normalize_text(message) in self.CONFIRMATION_TERMS

    def is_rejection_reply(self, message: str) -> bool:
        return normalize_text(message) in self.REJECTION_TERMS

    def process_pending_reply(self, user_id: int, message: str) -> PendingReplyResult:
        pending_reminder, expired = self.get_pending_for_processing(user_id)
        if expired:
            return PendingReplyResult(
                handled=True,
                reply="Esse lembrete expirou. Pode me enviar de novo?",
                kind="pending_expired",
                pending_reminder=pending_reminder,
            )

        if pending_reminder is None:
            if self.is_confirmation_reply(message):
                return PendingReplyResult(
                    handled=True,
                    reply="Nao ha lembrete aguardando confirmacao no momento.",
                    kind="pending_missing",
                )
            if self.is_rejection_reply(message):
                return PendingReplyResult(
                    handled=True,
                    reply="Nao ha lembrete aguardando confirmacao para cancelar.",
                    kind="pending_missing",
                )
            return PendingReplyResult(handled=False)

        if parser_service.is_list_reminders_intent(message):
            return PendingReplyResult(handled=False)
        if parser_service.extract_cancel_index(message) is not None:
            return PendingReplyResult(handled=False)
        if parser_service.extract_cancel_query(message) is not None:
            return PendingReplyResult(handled=False)
        if self.has_recent_number_selection_session(user_id) and parser_service.extract_selection_index(message) is not None:
            return PendingReplyResult(handled=False)

        if self.is_confirmation_reply(message):
            if pending_reminder.state != self.STATE_AWAITING_CONFIRMATION:
                return PendingReplyResult(
                    handled=True,
                    reply=self._build_incomplete_pending_message(pending_reminder.state),
                    kind="pending_incomplete",
                    pending_reminder=pending_reminder,
                )
            reminder = self.confirm_pending_reminder(pending_reminder, commit=False)
            return PendingReplyResult(
                handled=True,
                reply=self.build_confirmation_message(reminder),
                kind="confirmation_final",
                reminder=reminder,
                pending_reminder=pending_reminder,
            )

        if self.is_rejection_reply(message):
            self.reject_pending_reminder(pending_reminder, commit=False)
            return PendingReplyResult(
                handled=True,
                reply="Tudo bem, nao salvei esse lembrete.",
                kind="confirmation_cancelled",
                pending_reminder=pending_reminder,
            )

        if pending_reminder.state == self.STATE_AWAITING_CONFIRMATION:
            if parser_service.has_strong_new_reminder_intent(message):
                return PendingReplyResult(handled=False)
            if self._looks_like_edit_attempt(message):
                return PendingReplyResult(
                    handled=True,
                    reply="Ainda nao consigo editar esse lembrete. Responda nao para cancelar e envie o lembrete novamente.",
                    kind="confirmation_edit_unsupported",
                    pending_reminder=pending_reminder,
                )
            return PendingReplyResult(
                handled=True,
                reply="Ainda nao salvei. Responda sim para salvar ou nao para cancelar.",
                kind="confirmation_pending",
                pending_reminder=pending_reminder,
            )

        return self._process_pending_completion(pending_reminder, message)

    def _process_pending_completion(self, pending_reminder: PendingReminder, message: str) -> PendingReplyResult:
        normalized = normalize_text(message)
        if parser_service.has_strong_new_reminder_intent(normalized):
            return PendingReplyResult(handled=False)

        current = parser_service.now_provider()
        relative_datetime = parser_service.extract_relative_datetime(normalized, current)

        if relative_datetime is not None:
            pending_reminder.pending_date = relative_datetime.date()
            pending_reminder.pending_time = relative_datetime.strftime("%H:%M")
            pending_reminder.remind_at = to_utc(relative_datetime)
            pending_reminder.state = self.STATE_AWAITING_CONFIRMATION
            self.db.flush()
            return PendingReplyResult(
                handled=True,
                reply=self.build_confirmation_prompt(pending_reminder),
                kind="confirmation_request",
                pending_reminder=pending_reminder,
            )

        incoming_date = parser_service.extract_date_part(normalized, current)
        incoming_time = parser_service.extract_time_part(normalized)

        if incoming_date is None and incoming_time is None:
            return PendingReplyResult(
                handled=True,
                reply=self._build_missing_field_followup_message(pending_reminder.state),
                kind="clarification_pending",
                pending_reminder=pending_reminder,
            )

        if incoming_date is not None:
            pending_reminder.pending_date = incoming_date
        if incoming_time is not None:
            pending_reminder.pending_time = incoming_time.strftime("%H:%M")

        if pending_reminder.pending_date and pending_reminder.pending_time:
            remind_at = self._combine_pending_parts(
                pending_reminder.pending_date,
                pending_reminder.pending_time,
            )
            pending_reminder.remind_at = to_utc(remind_at)
            pending_reminder.state = self.STATE_AWAITING_CONFIRMATION
            self.db.flush()
            return PendingReplyResult(
                handled=True,
                reply=self.build_confirmation_prompt(pending_reminder),
                kind="confirmation_request",
                pending_reminder=pending_reminder,
            )

        if pending_reminder.pending_date and not pending_reminder.pending_time:
            pending_reminder.state = self.STATE_AWAITING_TIME
            self.db.flush()
            return PendingReplyResult(
                handled=True,
                reply=self._build_missing_field_followup_message(self.STATE_AWAITING_TIME),
                kind="clarification_pending",
                pending_reminder=pending_reminder,
            )

        if pending_reminder.pending_time and not pending_reminder.pending_date:
            pending_reminder.state = self.STATE_AWAITING_DATE
            self.db.flush()
            return PendingReplyResult(
                handled=True,
                reply=self._build_missing_field_followup_message(self.STATE_AWAITING_DATE),
                kind="clarification_pending",
                pending_reminder=pending_reminder,
            )

        pending_reminder.state = self.STATE_AWAITING_DATETIME
        self.db.flush()
        return PendingReplyResult(
            handled=True,
            reply=self._build_missing_field_followup_message(self.STATE_AWAITING_DATETIME),
            kind="clarification_pending",
            pending_reminder=pending_reminder,
        )

    def mark_as_sent(self, reminder: Reminder) -> Reminder:
        reminder.status = "sent"
        reminder.sent_at = now_utc()
        self.db.commit()
        self.db.refresh(reminder)
        return reminder

    def mark_as_failed(self, reminder: Reminder) -> Reminder:
        reminder.status = "failed"
        self.db.commit()
        self.db.refresh(reminder)
        return reminder

    def list_upcoming_reminders(self, user_id: int, limit: int = 10) -> tuple[list[Reminder], int]:
        current = now_utc()
        reminders = self.repository.list_upcoming_for_user(user_id, current, limit=limit)
        total = self.repository.count_upcoming_for_user(user_id, current)
        return reminders, total

    def build_reminders_list_message(
        self,
        user: User,
        reminders: list[Reminder],
        *,
        total_count: int,
        has_pending_confirmation: bool = False,
    ) -> str:
        if not reminders:
            message = "Voce nao tem lembretes futuros salvos."
        else:
            lines = [f"Voce tem {total_count} lembrete{'s' if total_count != 1 else ''} futuro{'s' if total_count != 1 else ''}:", ""]
            for index, reminder in enumerate(reminders, start=1):
                lines.append(f"{index}. {self._format_list_human_remind_at(reminder.remind_at, user.timezone)} - {reminder.description}")
            if total_count > len(reminders):
                lines.extend(["", "Mostrei os 10 proximos lembretes."])
            message = "\n".join(lines)

        if has_pending_confirmation:
            suffix = "Voce tambem tem um lembrete aguardando confirmacao. Responda sim para salvar ou nao para cancelar."
            return f"{message}\n\n{suffix}" if message else suffix
        return message

    def get_last_listing_session(self, user_id: int) -> list[int] | None:
        cutoff = now_utc() - timedelta(minutes=self.LISTING_EXPIRATION_MINUTES)
        logs = self.message_log_repository.get_recent_outbound_logs(user_id=user_id, limit=20)
        for log in logs:
            if log.created_at < cutoff:
                continue
            raw_payload = log.raw_payload or {}
            if raw_payload.get("kind") != "list_reminders":
                continue
            listed_reminder_ids = raw_payload.get("listed_reminder_ids")
            if isinstance(listed_reminder_ids, list) and all(isinstance(item, int) for item in listed_reminder_ids):
                return listed_reminder_ids
        return None

    def cancel_reminder_by_list_index(self, user_id: int, index: int) -> tuple[str, Reminder | None]:
        listed_reminder_ids = self.get_last_listing_session(user_id)
        if listed_reminder_ids is None:
            return "listing_missing", None
        if index < 1 or index > len(listed_reminder_ids):
            return "index_missing", None

        reminder_id = listed_reminder_ids[index - 1]
        reminder = self.repository.get_by_id_for_user(reminder_id, user_id)
        if reminder is None:
            return "index_missing", None
        if reminder.status != "scheduled":
            return "unavailable", reminder

        reminder.status = "cancelled"
        self.db.flush()
        return "cancelled", reminder

    def has_recent_number_selection_session(self, user_id: int) -> bool:
        return self._get_recent_number_selection_session(user_id)[0] is not None

    def _get_recent_number_selection_session(self, user_id: int) -> tuple[dict | None, bool]:
        cutoff = now_utc() - timedelta(minutes=self.LISTING_EXPIRATION_MINUTES)
        logs = self.message_log_repository.get_recent_outbound_logs(user_id=user_id, limit=20)
        for log in logs:
            raw_payload = log.raw_payload or {}
            if raw_payload.get("kind") == "cancel_reminder" and raw_payload.get("mode") == "natural_query" and raw_payload.get("status") == "ambiguous":
                return raw_payload, log.created_at < cutoff
            if raw_payload.get("kind") == "list_reminders":
                if log.created_at < cutoff:
                    continue
                return raw_payload, False
        return None, False

    def cancel_reminder_by_selection_index(self, user_id: int, index: int) -> tuple[str, Reminder | None, str | None]:
        session_payload, expired = self._get_recent_number_selection_session(user_id)
        if session_payload is None:
            return "selection_missing", None, None

        mode = session_payload.get("mode")
        if mode == "natural_query" and expired:
            return "ambiguity_expired", None, "natural_query"

        if mode == "natural_query":
            candidate_ids = session_payload.get("candidate_reminder_ids")
            if not isinstance(candidate_ids, list) or not all(isinstance(item, int) for item in candidate_ids):
                return "selection_missing", None, "natural_query"
            if index < 1 or index > len(candidate_ids):
                return "index_missing", None, "natural_query"
            reminder = self.repository.get_by_id_for_user(candidate_ids[index - 1], user_id)
            if reminder is None:
                return "index_missing", None, "natural_query"
            if reminder.status != "scheduled":
                return "unavailable", reminder, "natural_query"
            reminder.status = "cancelled"
            self.db.flush()
            return "cancelled", reminder, "natural_query"

        listed_reminder_ids = session_payload.get("listed_reminder_ids")
        if not isinstance(listed_reminder_ids, list) or not all(isinstance(item, int) for item in listed_reminder_ids):
            return "selection_missing", None, "list_index"
        if index < 1 or index > len(listed_reminder_ids):
            return "index_missing", None, "list_index"
        reminder = self.repository.get_by_id_for_user(listed_reminder_ids[index - 1], user_id)
        if reminder is None:
            return "index_missing", None, "list_index"
        if reminder.status != "scheduled":
            return "unavailable", reminder, "list_index"
        reminder.status = "cancelled"
        self.db.flush()
        return "cancelled", reminder, "list_index"

    def cancel_reminder_by_natural_query(self, user_id: int, query: str) -> tuple[str, Reminder | None, list[Reminder], bool]:
        matches = self.repository.search_scheduled_for_user(
            user_id=user_id,
            query=query,
            now=now_utc(),
            limit=self.CANCEL_AMBIGUITY_LIMIT + 1,
        )
        if not matches:
            return "not_found", None, [], False
        if len(matches) > 1:
            return "ambiguous", None, matches[: self.CANCEL_AMBIGUITY_LIMIT], len(matches) > self.CANCEL_AMBIGUITY_LIMIT

        reminder = matches[0]
        reminder.status = "cancelled"
        self.db.flush()
        return "cancelled", reminder, [reminder], False

    def build_cancel_ambiguity_message(self, user: User, reminders: list[Reminder], *, truncated: bool = False) -> str:
        lines = ["Encontrei mais de um lembrete parecido:", ""]
        for index, reminder in enumerate(reminders, start=1):
            lines.append(f"{index}. {self._format_human_remind_at(reminder.remind_at)} - {reminder.description}")
        if truncated:
            lines.extend(["", 'Mostrei os 5 mais proximos. Se nao for nenhum deles, peca "meus lembretes".'])
        lines.extend(["", "Qual numero voce quer cancelar?"])
        return "\n".join(lines)

    def build_confirmation_prompt(self, pending_reminder: PendingReminder) -> str:
        human_datetime = self._format_pending_human_remind_at(pending_reminder)
        return (
            f"Entendi. Voce quer que eu te lembre {human_datetime} de {pending_reminder.description}. "
            "Posso salvar? Responda sim ou nao."
        )

    def build_confirmation_message(self, reminder: Reminder) -> str:
        human_datetime = self._format_human_remind_at(reminder.remind_at)
        return f"Combinado. Vou te lembrar {human_datetime} de {reminder.description}."

    def build_due_message(self, reminder: Reminder) -> str:
        return f"Ola! Passando para lembrar: {reminder.description}."

    def build_due_template_components(self, reminder: Reminder) -> list[dict]:
        return [
            {
                "type": "body",
                "parameters": [
                    {
                        "type": "text",
                        "text": reminder.description,
                    }
                ],
            }
        ]

    def is_customer_service_window_open(self, user_id: int, reference_time: datetime | None = None) -> bool:
        last_inbound_log = self.message_log_repository.get_last_inbound_created_at(user_id)
        if last_inbound_log is None:
            return False
        current = reference_time or now_utc()
        cutoff = current - timedelta(hours=settings.whatsapp_customer_service_window_hours)
        return last_inbound_log.created_at >= cutoff

    def plan_outbound_delivery(
        self,
        user_id: int,
        *,
        template_name: str | None = None,
        template_components: list[dict] | None = None,
        reference_time: datetime | None = None,
    ) -> OutboundDispatchPlan:
        window_open = self.is_customer_service_window_open(user_id, reference_time=reference_time)
        resolved_template_name = template_name or settings.whatsapp_template_reminder_name or None

        if window_open or settings.whatsapp_allow_freeform_outside_window:
            return OutboundDispatchPlan(delivery_mode="text", window_open=window_open)

        if resolved_template_name:
            return OutboundDispatchPlan(
                delivery_mode="template",
                window_open=False,
                template_name=resolved_template_name,
                language_code=settings.whatsapp_template_language,
                components=template_components,
            )

        raise RuntimeError(
            "WhatsApp customer service window is closed and no template is configured. "
            "Configure WHATSAPP_TEMPLATE_REMINDER_NAME or explicitly allow freeform sends outside the window."
        )

    def dispatch_outbound_message(
        self,
        *,
        user: User,
        body: str,
        whatsapp_client,
        template_name: str | None = None,
        template_components: list[dict] | None = None,
        reference_time: datetime | None = None,
    ) -> OutboundDispatchResult:
        plan = self.plan_outbound_delivery(
            user.id,
            template_name=template_name,
            template_components=template_components,
            reference_time=reference_time,
        )
        if plan.delivery_mode == "template":
            response = whatsapp_client.send_template_message(
                user.phone_number,
                plan.template_name or "",
                plan.language_code or settings.whatsapp_template_language,
                components=plan.components,
            )
        else:
            response = whatsapp_client.send_text_message(user.phone_number, body)
        return OutboundDispatchResult(response=response, plan=plan)

    def build_outbound_log_payload(
        self,
        *,
        source: str,
        kind: str,
        event: str,
        to: str | None = None,
        reminder_id: int | None = None,
        whatsapp_message_id: str | None = None,
        error: str | None = None,
        provider_response: dict | None = None,
        pending_reminder_id: int | None = None,
        listed_reminder_ids: list[int] | None = None,
        candidate_reminder_ids: list[int] | None = None,
        mode: str | None = None,
        query: str | None = None,
        status: str | None = None,
        delivery_mode: str | None = None,
        template_name: str | None = None,
        window_open: bool | None = None,
        outbox_id: int | None = None,
    ) -> dict:
        payload = {
            "event": event,
            "source": source,
            "kind": kind,
        }
        if to:
            payload["to"] = to
        if reminder_id is not None:
            payload["reminder_id"] = reminder_id
        if pending_reminder_id is not None:
            payload["pending_reminder_id"] = pending_reminder_id
        if whatsapp_message_id:
            payload["whatsapp_message_id"] = whatsapp_message_id
        if error:
            payload["error"] = error
        if provider_response is not None:
            payload["provider_response"] = provider_response
        if listed_reminder_ids is not None:
            payload["listed_reminder_ids"] = listed_reminder_ids
        if candidate_reminder_ids is not None:
            payload["candidate_reminder_ids"] = candidate_reminder_ids
        if mode:
            payload["mode"] = mode
        if query:
            payload["query"] = query
        if status:
            payload["status"] = status
        if delivery_mode:
            payload["delivery_mode"] = delivery_mode
        if template_name:
            payload["template_name"] = template_name
        if window_open is not None:
            payload["window_open"] = window_open
        if outbox_id is not None:
            payload["outbox_id"] = outbox_id
        return payload

    def log_outbound(
        self,
        user_id: int | None,
        content: str,
        raw_payload: dict | None = None,
        *,
        source: str = "unknown",
        kind: str = "message",
        event: str = "outbound_sent",
        to: str | None = None,
        reminder_id: int | None = None,
        whatsapp_message_id: str | None = None,
        error: str | None = None,
        provider_response: dict | None = None,
        pending_reminder_id: int | None = None,
        listed_reminder_ids: list[int] | None = None,
        candidate_reminder_ids: list[int] | None = None,
        mode: str | None = None,
        query: str | None = None,
        status: str | None = None,
        delivery_mode: str | None = None,
        template_name: str | None = None,
        window_open: bool | None = None,
        outbox_id: int | None = None,
        message_type: str = "text",
    ) -> None:
        payload = raw_payload or self.build_outbound_log_payload(
            source=source,
            kind=kind,
            event=event,
            to=to,
            reminder_id=reminder_id,
            whatsapp_message_id=whatsapp_message_id,
            error=error,
            provider_response=provider_response,
            pending_reminder_id=pending_reminder_id,
            listed_reminder_ids=listed_reminder_ids,
            candidate_reminder_ids=candidate_reminder_ids,
            mode=mode,
            query=query,
            status=status,
            delivery_mode=delivery_mode,
            template_name=template_name,
            window_open=window_open,
            outbox_id=outbox_id,
        )
        log = MessageLog(
            user_id=user_id,
            whatsapp_message_id=None,
            direction="outbound",
            message_type=message_type,
            content=content,
            raw_payload=payload,
        )
        self.db.add(log)
        self.db.commit()

    def _resolve_pending_remind_at(self, data: PendingReminderCreate) -> datetime:
        if data.remind_at is not None:
            return to_utc(data.remind_at)
        if data.pending_date and data.pending_time:
            return to_utc(self._combine_pending_parts(data.pending_date, data.pending_time))
        if data.pending_date:
            placeholder = datetime.combine(data.pending_date, time(hour=0, minute=0))
            return to_utc(ensure_timezone(placeholder, settings.app_timezone))
        if data.pending_time:
            placeholder_time = datetime.strptime(data.pending_time, "%H:%M").time()
            placeholder = datetime.combine(parser_service.now_provider().date(), placeholder_time)
            return to_utc(ensure_timezone(placeholder, settings.app_timezone))
        return now_utc()

    def _combine_pending_parts(self, pending_date: date, pending_time: str) -> datetime:
        parsed_time = datetime.strptime(pending_time, "%H:%M").time()
        return parser_service.combine_date_and_time(pending_date, parsed_time, parser_service.now_provider())

    def _format_pending_human_remind_at(self, pending_reminder: PendingReminder) -> str:
        if pending_reminder.pending_date and pending_reminder.pending_time:
            remind_at = self._combine_pending_parts(
                pending_reminder.pending_date,
                pending_reminder.pending_time,
            )
            return self._format_human_remind_at(remind_at)
        if pending_reminder.remind_at is not None:
            return self._format_human_remind_at(pending_reminder.remind_at)
        if pending_reminder.pending_date:
            localized = ensure_timezone(
                datetime.combine(pending_reminder.pending_date, time(hour=0, minute=0)),
                settings.app_timezone,
            )
            now = now_local(settings.app_timezone)
            if localized.date() == now.date():
                return "hoje"
            if localized.date() == (now + timedelta(days=1)).date():
                return "amanha"
            return localized.strftime("%d/%m/%Y")
        if pending_reminder.pending_time:
            return f"as {pending_reminder.pending_time}"
        return "quando voce indicar"

    def _format_human_remind_at(self, remind_at: datetime) -> str:
        timezone_name = settings.app_timezone
        localized = ensure_timezone(to_utc(remind_at), timezone_name)
        now = now_local(timezone_name)
        if localized.date() == now.date():
            return f"hoje as {localized.strftime('%H:%M')}"
        if localized.date() == (now + timedelta(days=1)).date():
            return f"amanha as {localized.strftime('%H:%M')}"
        return format_datetime_br(localized, timezone_name)

    def _format_list_human_remind_at(self, remind_at: datetime, timezone_name: str) -> str:
        localized = ensure_timezone(to_utc(remind_at), timezone_name)
        now = now_local(timezone_name)
        if localized.date() == now.date():
            return f"Hoje as {localized.strftime('%H:%M')}"
        if localized.date() == (now + timedelta(days=1)).date():
            return f"Amanha as {localized.strftime('%H:%M')}"
        weekday_names = {
            0: "Segunda-feira",
            1: "Terca-feira",
            2: "Quarta-feira",
            3: "Quinta-feira",
            4: "Sexta-feira",
            5: "Sabado",
            6: "Domingo",
        }
        return f"{weekday_names[localized.weekday()]} as {localized.strftime('%H:%M')}"

    def _build_incomplete_pending_message(self, state: str) -> str:
        if state == self.STATE_AWAITING_DATETIME:
            return "Ainda preciso saber o dia e horario antes de salvar."
        if state == self.STATE_AWAITING_TIME:
            return "Ainda preciso saber o horario antes de salvar."
        if state == self.STATE_AWAITING_DATE:
            return "Ainda preciso saber o dia antes de salvar."
        return "Ainda faltam informacoes antes de salvar."

    def _build_missing_field_followup_message(self, state: str) -> str:
        if state == self.STATE_AWAITING_DATETIME:
            return "Ainda preciso saber o dia e horario. Pode me dizer, por exemplo: amanha as 8h?"
        if state == self.STATE_AWAITING_TIME:
            return "Ainda preciso saber o horario. Pode me dizer, por exemplo: as 14h?"
        if state == self.STATE_AWAITING_DATE:
            return "Ainda preciso saber o dia. Pode me dizer, por exemplo: amanha?"
        return "Ainda faltam informacoes. Pode me mandar o dia e horario?"

    def _looks_like_edit_attempt(self, message: str) -> bool:
        normalized = normalize_text(message)
        if any(normalized.startswith(prefix) for prefix in ("muda", "troca", "altera", "ajusta", "passa")):
            return True

        current = parser_service.now_provider()
        has_datetime_hint = any(
            value is not None
            for value in (
                parser_service.extract_relative_datetime(normalized, current),
                parser_service.extract_date_part(normalized, current),
                parser_service.extract_time_part(normalized),
            )
        )
        return normalized.startswith("nao") and has_datetime_hint
