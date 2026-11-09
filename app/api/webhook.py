import logging
import hmac
import re
from hashlib import sha256

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import PlainTextResponse
from pydantic import ValidationError
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import get_db
from app.core.logging import mask_phone
from app.models.message_log import MessageLog
from app.repositories.message_log_repository import MessageLogRepository
from app.repositories.user_repository import UserRepository
from app.schemas.reminder import PendingReminderCreate
from app.schemas.whatsapp import WebhookPayload
from app.services.outbound_message_service import OutboundMessageService
from app.services.parser_service import parser_service
from app.services.reminder_service import ReminderService
from app.services.whatsapp_service import whatsapp_service

router = APIRouter(tags=["webhook"])
logger = logging.getLogger(__name__)
KNOWN_WHATSAPP_STATUS_VALUES = {"sent", "delivered", "read", "failed"}


def _extract_text_body(message: dict) -> str:
    text_payload = message.get("text", {})
    if not isinstance(text_payload, dict):
        return ""
    body = text_payload.get("body", "")
    return body if isinstance(body, str) else ""


def _webhook_context(
    *,
    wa_id: str | None = None,
    msg_id: str | None = None,
    reminder_id: int | None = None,
    pending_reminder_id: int | None = None,
    kind: str | None = None,
) -> str:
    parts = ["source=webhook"]
    if kind:
        parts.append(f"kind={kind}")
    if wa_id:
        parts.append(f"whatsapp_id={mask_phone(wa_id)}")  # o id do WhatsApp é o telefone: só os 4 últimos dígitos
    if msg_id:
        parts.append(f"whatsapp_message_id={msg_id}")
    if reminder_id is not None:
        parts.append(f"reminder_id={reminder_id}")
    if pending_reminder_id is not None:
        parts.append(f"pending_reminder_id={pending_reminder_id}")
    return " ".join(parts)


def _pending_state_from_missing_fields(missing_fields: list[str]) -> str:
    fields = set(missing_fields)
    if fields == {"date", "time"}:
        return ReminderService.STATE_AWAITING_DATETIME
    if fields == {"time"}:
        return ReminderService.STATE_AWAITING_TIME
    if fields == {"date"}:
        return ReminderService.STATE_AWAITING_DATE
    return ReminderService.STATE_AWAITING_CONFIRMATION


def _build_webhook_signature(raw_body: bytes, app_secret: str) -> str:
    digest = hmac.new(app_secret.encode("utf-8"), raw_body, sha256).hexdigest()
    return f"sha256={digest}"


def _validate_webhook_signature(raw_body: bytes, signature_header: str, app_secret: str) -> bool:
    expected_signature = _build_webhook_signature(raw_body, app_secret)
    return hmac.compare_digest(expected_signature, signature_header.strip())


def _sanitize_for_log(value):
    if isinstance(value, dict):
        sanitized = {}
        for key, item in value.items():
            lower_key = str(key).lower()
            if any(secret_key in lower_key for secret_key in ("token", "secret", "signature")):
                sanitized[key] = "[redacted]"
            else:
                sanitized[key] = _sanitize_for_log(item)
        return sanitized
    if isinstance(value, list):
        return [_sanitize_for_log(item) for item in value]
    return value


def _extract_status_message_id(status_event: dict) -> str | None:
    for key in ("id", "wamid"):
        value = status_event.get(key)
        if isinstance(value, str) and value.strip():
            return value.strip()
    return None


def _normalize_status_value(status_value: object) -> str:
    if not isinstance(status_value, str) or not status_value.strip():
        return "unknown"
    normalized = re.sub(r"[^a-z0-9]+", "_", status_value.strip().lower()).strip("_")
    return normalized or "unknown"


def _status_direction(status_value: object) -> str:
    normalized = _normalize_status_value(status_value)
    return f"status_{normalized[:13]}"


def _build_status_log_payload(status_event: dict) -> dict:
    status_value = status_event.get("status") if isinstance(status_event, dict) else None
    message_id = _extract_status_message_id(status_event) if isinstance(status_event, dict) else None
    recipient_id = status_event.get("recipient_id") if isinstance(status_event, dict) else None
    timestamp = status_event.get("timestamp") if isinstance(status_event, dict) else None
    conversation = status_event.get("conversation") if isinstance(status_event, dict) else None
    pricing = status_event.get("pricing") if isinstance(status_event, dict) else None
    errors = status_event.get("errors") if isinstance(status_event, dict) else None
    return {
        "kind": "whatsapp_status_callback",
        "status": status_value if isinstance(status_value, str) and status_value.strip() else "unknown",
        "status_known": _normalize_status_value(status_value) in KNOWN_WHATSAPP_STATUS_VALUES,
        "recipient_id": recipient_id if isinstance(recipient_id, str) and recipient_id.strip() else None,
        "timestamp": timestamp,
        "conversation": _sanitize_for_log(conversation),
        "pricing": _sanitize_for_log(pricing),
        "errors": _sanitize_for_log(errors),
        "meta_message_id": message_id,
        "raw_status": _sanitize_for_log(status_event),
    }


def _enrich_status_log_payload(
    payload: dict,
    *,
    outbox_correlation: str,
    outbox_id: int | None = None,
) -> dict:
    enriched = {**payload, "outbox_correlation": outbox_correlation}
    if outbox_id is not None:
        enriched["outbox_id"] = outbox_id
    return enriched


@router.get("/webhook")
def verify_webhook(
    hub_mode: str | None = Query(default=None, alias="hub.mode"),
    hub_verify_token: str | None = Query(default=None, alias="hub.verify_token"),
    hub_challenge: str | None = Query(default=None, alias="hub.challenge"),
) -> PlainTextResponse:
    if not hub_mode or not hub_verify_token or hub_challenge is None:
        raise HTTPException(status_code=400, detail="Missing webhook verification params")
    if hub_mode == "subscribe" and hub_verify_token == settings.whatsapp_verify_token:
        return PlainTextResponse(content=hub_challenge or "")
    raise HTTPException(status_code=403, detail="Invalid verify token")


@router.post("/webhook")
async def receive_webhook(request: Request, db: Session = Depends(get_db)) -> dict[str, object]:
    raw_body = await request.body()
    if settings.webhook_signature_required:  # em produção, sempre
        signature_header = request.headers.get("X-Hub-Signature-256")
        if not signature_header:
            logger.warning("Rejected webhook request source=webhook reason=missing_signature")
            raise HTTPException(status_code=403, detail="Missing webhook signature")
        if not settings.whatsapp_app_secret:
            logger.error(
                "Webhook signature validation misconfigured source=webhook has_app_secret=%s",
                bool(settings.whatsapp_app_secret),
            )
            raise HTTPException(status_code=500, detail="Webhook signature validation misconfigured")
        if not _validate_webhook_signature(raw_body, signature_header, settings.whatsapp_app_secret):
            logger.warning(
                "Rejected webhook request source=webhook reason=invalid_signature header_present=%s",
                True,
            )
            raise HTTPException(status_code=403, detail="Invalid webhook signature")

    try:
        payload = WebhookPayload.model_validate_json(raw_body or b"{}")
    except ValidationError as exc:
        logger.info("Rejected webhook request source=webhook reason=invalid_json")
        raise HTTPException(status_code=400, detail="Invalid webhook payload") from exc

    message_log_repo = MessageLogRepository(db)
    user_repo = UserRepository(db)
    reminder_service = ReminderService(db)
    outbound_message_service = OutboundMessageService(db)
    handled = 0
    statuses_count = 0
    duplicates = 0
    ignored = 0
    errors = 0

    if not payload.entry:
        return {"status": "processed", "handled": handled, "statuses": statuses_count, "duplicates": duplicates, "ignored": 1, "errors": errors}

    for entry in payload.entry:
        changes = entry.get("changes", [])
        if not isinstance(changes, list) or not changes:
            ignored += 1
            continue

        for change in changes:
            value = change.get("value", {}) if isinstance(change, dict) else {}
            if not isinstance(value, dict):
                ignored += 1
                continue

            contacts = value.get("contacts", [])
            messages = value.get("messages", [])
            statuses = value.get("statuses", [])

            has_statuses = isinstance(statuses, list) and bool(statuses)
            if has_statuses:
                for status_event in statuses:
                    if not isinstance(status_event, dict):
                        ignored += 1
                        logger.info("Ignored malformed WhatsApp status callback source=webhook")
                        continue

                    status_name = status_event.get("status") if isinstance(status_event.get("status"), str) else "unknown"
                    status_message_id = _extract_status_message_id(status_event)
                    recipient_id = status_event.get("recipient_id")
                    direction = _status_direction(status_event.get("status"))

                    if status_message_id and message_log_repo.exists_message(direction, status_message_id):
                        duplicates += 1
                        logger.info(
                            "Ignored duplicate WhatsApp status callback %s",
                            _webhook_context(
                                wa_id=recipient_id if isinstance(recipient_id, str) else None,
                                msg_id=status_message_id,
                                kind=direction,
                            ),
                        )
                        continue

                    try:
                        status_payload = _build_status_log_payload(status_event)
                        correlation, matched_outbox = outbound_message_service.apply_status_callback_to_outbox(
                            provider_message_id=status_message_id,
                            status=status_name,
                            payload=status_payload,
                        )
                        status_user = (
                            user_repo.get_by_phone_number(recipient_id)
                            if isinstance(recipient_id, str) and recipient_id.strip()
                            else None
                        )
                        status_log = MessageLog(
                            user_id=status_user.id if status_user else None,
                            whatsapp_message_id=status_message_id,
                            direction=direction,
                            message_type="status",
                            content=f"WhatsApp status callback: {status_name}.",
                            raw_payload=_enrich_status_log_payload(
                                status_payload,
                                outbox_correlation=correlation,
                                outbox_id=matched_outbox.id if matched_outbox is not None else None,
                            ),
                        )
                        message_log_repo.create(status_log, commit=False)
                        db.commit()
                        statuses_count += 1
                        logger.info(
                            "Recorded WhatsApp status callback %s",
                            _webhook_context(
                                wa_id=recipient_id if isinstance(recipient_id, str) else None,
                                msg_id=status_message_id,
                                kind=direction,
                            ),
                        )
                    except IntegrityError as exc:
                        db.rollback()
                        if status_message_id and message_log_repo.is_duplicate_whatsapp_message_error(exc):
                            duplicates += 1
                            logger.info(
                                "Detected duplicate WhatsApp status callback during database write %s",
                                _webhook_context(
                                    wa_id=recipient_id if isinstance(recipient_id, str) else None,
                                    msg_id=status_message_id,
                                    kind=direction,
                                ),
                            )
                            continue
                        errors += 1
                        logger.exception(
                            "Integrity error during WhatsApp status callback processing %s",
                            _webhook_context(
                                wa_id=recipient_id if isinstance(recipient_id, str) else None,
                                msg_id=status_message_id,
                                kind=direction,
                            ),
                        )
                    except Exception:
                        db.rollback()
                        errors += 1
                        logger.exception(
                            "Failed to process WhatsApp status callback %s",
                            _webhook_context(
                                wa_id=recipient_id if isinstance(recipient_id, str) else None,
                                msg_id=status_message_id,
                                kind=direction,
                            ),
                        )

            if not isinstance(messages, list) or not messages:
                if not has_statuses:
                    ignored += 1
                continue

            contact_name = contacts[0].get("profile", {}).get("name") if contacts else None

            for message in messages:
                if not isinstance(message, dict):
                    ignored += 1
                    logger.info("Ignored malformed message object source=webhook")
                    continue

                if message.get("type") != "text":
                    ignored += 1
                    logger.info("Ignored unsupported inbound message source=webhook type=%s", message.get("type"))
                    continue

                wa_id = message.get("from")
                msg_id = message.get("id")
                body = _extract_text_body(message).strip()
                if not msg_id or not wa_id or not body:
                    ignored += 1
                    logger.info(
                        "Ignored inbound message with missing required data %s",
                        _webhook_context(wa_id=wa_id, msg_id=msg_id),
                    )
                    continue

                if message_log_repo.exists_inbound_message(msg_id):
                    duplicates += 1
                    logger.info(
                        "Ignored duplicate inbound message %s",
                        _webhook_context(wa_id=wa_id, msg_id=msg_id),
                    )
                    continue

                user = None
                reply = None
                reminder = None
                pending_reminder = None
                listed_reminders = None
                candidate_reminders = None
                outbound_kind = "fallback"
                outbound_mode = None
                outbound_query = None
                outbound_status = None

                logger.info("Received inbound message %s", _webhook_context(wa_id=wa_id, msg_id=msg_id))
                try:
                    user = user_repo.create_or_update(
                        whatsapp_id=wa_id,
                        phone_number=wa_id,
                        name=contact_name,
                        commit=False,
                    )
                    inbound_log = MessageLog(
                        user_id=user.id,
                        whatsapp_message_id=msg_id,
                        direction="inbound",
                        message_type="text",
                        content=body,
                        raw_payload=message,
                    )
                    message_log_repo.create(inbound_log, commit=False)

                    pending_result = reminder_service.process_pending_reply(user.id, body)
                    if pending_result.handled:
                        reply = pending_result.reply
                        reminder = pending_result.reminder
                        pending_reminder = pending_result.pending_reminder
                        outbound_kind = pending_result.kind or "fallback"
                    else:
                        selection_index = parser_service.extract_selection_index(body)
                        if selection_index is not None:
                            cancel_status, cancelled_reminder, selection_mode = reminder_service.cancel_reminder_by_selection_index(
                                user.id,
                                selection_index,
                            )
                            reminder = cancelled_reminder
                            outbound_kind = "cancel_reminder"
                            outbound_mode = selection_mode or "list_index"
                            outbound_status = cancel_status
                            if cancel_status == "cancelled" and cancelled_reminder is not None:
                                reply = f"Cancelei o lembrete: {cancelled_reminder.description}."
                            elif cancel_status == "ambiguity_expired":
                                reply = 'Essa escolha expirou. Peca "meus lembretes" para ver a lista atualizada.'
                            elif cancel_status == "index_missing":
                                if outbound_mode == "natural_query":
                                    reply = (
                                        'Nao encontrei esse numero entre as opcoes. '
                                        'Peca "meus lembretes" para ver a lista atualizada.'
                                    )
                                else:
                                    reply = (
                                        "Nao encontrei esse numero na sua lista de lembretes. "
                                        "Peca meus lembretes para ver a lista atualizada."
                                    )
                            elif cancel_status == "unavailable":
                                reply = "Esse lembrete nao esta mais disponivel para cancelamento."
                            else:
                                reply = (
                                    "Para cancelar, primeiro me peca: meus lembretes. "
                                    "Depois diga qual numero quer cancelar."
                                )
                        else:
                            parsed = parser_service.parse(body)
                            if parsed.intent == "list_reminders":
                                reminders, total_count = reminder_service.list_upcoming_reminders(user.id, limit=10)
                                listed_reminders = reminders
                                active_pending = reminder_service.get_active_pending(user.id)
                                has_pending_confirmation = (
                                    active_pending is not None
                                    and active_pending.status == "pending"
                                    and active_pending.state == ReminderService.STATE_AWAITING_CONFIRMATION
                                )
                                reply = reminder_service.build_reminders_list_message(
                                    user,
                                    reminders,
                                    total_count=total_count,
                                    has_pending_confirmation=has_pending_confirmation,
                                )
                                outbound_kind = "list_reminders"
                            elif parsed.intent == "cancel_reminder" and parsed.cancel_index is not None:
                                cancel_status, cancelled_reminder, selection_mode = reminder_service.cancel_reminder_by_selection_index(
                                    user.id,
                                    parsed.cancel_index,
                                )
                                reminder = cancelled_reminder
                                outbound_kind = "cancel_reminder"
                                outbound_mode = selection_mode or "list_index"
                                outbound_status = cancel_status
                                if cancel_status == "cancelled" and cancelled_reminder is not None:
                                    reply = f"Cancelei o lembrete: {cancelled_reminder.description}."
                                elif cancel_status == "ambiguity_expired":
                                    reply = 'Essa escolha expirou. Peca "meus lembretes" para ver a lista atualizada.'
                                elif cancel_status == "index_missing":
                                    if outbound_mode == "natural_query":
                                        reply = (
                                            'Nao encontrei esse numero entre as opcoes. '
                                            'Peca "meus lembretes" para ver a lista atualizada.'
                                        )
                                    else:
                                        reply = (
                                            "Nao encontrei esse numero na sua lista de lembretes. "
                                            "Peca meus lembretes para ver a lista atualizada."
                                        )
                                elif cancel_status == "unavailable":
                                    reply = "Esse lembrete nao esta mais disponivel para cancelamento."
                                else:
                                    reply = (
                                        "Para cancelar, primeiro me peca: meus lembretes. "
                                        "Depois diga qual numero quer cancelar."
                                    )
                            elif parsed.intent == "cancel_reminder" and parsed.cancel_query:
                                cancel_status, cancelled_reminder, matched_reminders, was_truncated = reminder_service.cancel_reminder_by_natural_query(
                                    user.id,
                                    parsed.cancel_query,
                                )
                                reminder = cancelled_reminder
                                outbound_kind = "cancel_reminder"
                                outbound_mode = "natural_query"
                                outbound_query = parsed.cancel_query
                                outbound_status = cancel_status
                                if cancel_status == "cancelled" and cancelled_reminder is not None:
                                    reply = f"Cancelei o lembrete: {cancelled_reminder.description}."
                                elif cancel_status == "not_found":
                                    reply = 'Nao encontrei um lembrete futuro com esse nome. Peca "meus lembretes" para ver a lista.'
                                else:
                                    candidate_reminders = matched_reminders
                                    reply = reminder_service.build_cancel_ambiguity_message(
                                        user,
                                        matched_reminders,
                                        truncated=was_truncated,
                                    )
                            elif parsed.intent != "create_reminder":
                                reply = "Ainda estou aprendendo. Em breve vou conseguir listar e cancelar lembretes tambem."
                            elif parsed.needs_clarification and not parsed.description:
                                reply = parsed.clarification_question or "Pode me dar mais detalhes?"
                                outbound_kind = "clarification_request"
                            else:
                                pending_state = (
                                    _pending_state_from_missing_fields(parsed.missing_fields)
                                    if parsed.needs_clarification
                                    else ReminderService.STATE_AWAITING_CONFIRMATION
                                )
                                pending_reminder = reminder_service.create_pending_reminder(
                                    PendingReminderCreate(
                                        user_id=user.id,
                                        description=parsed.description or body,
                                        remind_at=parsed.remind_at,
                                        source_type="text",
                                        original_message=body,
                                        title=(parsed.description or body)[:60],
                                        state=pending_state,
                                        pending_date=parsed.pending_date,
                                        pending_time=parsed.pending_time,
                                    ),
                                    commit=False,
                                )
                                outbound_kind = (
                                    "clarification_pending"
                                    if parsed.needs_clarification
                                    else "confirmation_request"
                                )
                                reply = (
                                    parsed.clarification_question
                                    if parsed.needs_clarification
                                    else reminder_service.build_confirmation_prompt(pending_reminder)
                                )

                    db.commit()
                    handled += 1
                    logger.info(
                        "Committed inbound processing %s",
                        _webhook_context(
                            wa_id=wa_id,
                            msg_id=msg_id,
                            reminder_id=reminder.id if reminder else None,
                            pending_reminder_id=pending_reminder.id if pending_reminder else None,
                            kind=outbound_kind,
                        ),
                    )
                except IntegrityError as exc:
                    db.rollback()
                    if message_log_repo.is_duplicate_whatsapp_message_error(exc):
                        duplicates += 1
                        logger.info(
                            "Detected duplicate inbound during database write %s",
                            _webhook_context(wa_id=wa_id, msg_id=msg_id),
                        )
                        continue
                    errors += 1
                    logger.exception(
                        "Integrity error during inbound processing %s",
                        _webhook_context(wa_id=wa_id, msg_id=msg_id),
                    )
                    continue
                except Exception:
                    db.rollback()
                    errors += 1
                    logger.exception(
                        "Failed to process inbound message before commit %s",
                        _webhook_context(wa_id=wa_id, msg_id=msg_id),
                    )
                    continue

                if not user or not reply:
                    continue

                try:
                    logger.info(
                        "Sending outbound message %s",
                        _webhook_context(
                            wa_id=user.phone_number,
                            msg_id=msg_id,
                            reminder_id=reminder.id if reminder else None,
                            pending_reminder_id=pending_reminder.id if pending_reminder else None,
                            kind=outbound_kind,
                        ),
                    )
                    dispatch = reminder_service.dispatch_outbound_message(
                        user=user,
                        body=reply,
                        whatsapp_client=whatsapp_service,
                    )
                    reminder_service.log_outbound(
                        user.id,
                        reply,
                        source="webhook",
                        kind=outbound_kind,
                        event="outbound_sent",
                        to=user.phone_number,
                        reminder_id=reminder.id if reminder else None,
                        pending_reminder_id=pending_reminder.id if pending_reminder else None,
                        whatsapp_message_id=msg_id,
                        provider_response=dispatch.response,
                        listed_reminder_ids=[item.id for item in (listed_reminders or [])] if outbound_kind == "list_reminders" else None,
                        candidate_reminder_ids=[item.id for item in (candidate_reminders or [])] if candidate_reminders else None,
                        mode=outbound_mode,
                        query=outbound_query,
                        status=outbound_status,
                        delivery_mode=dispatch.plan.delivery_mode,
                        template_name=dispatch.plan.template_name,
                        window_open=dispatch.plan.window_open,
                        message_type=dispatch.plan.delivery_mode,
                    )
                    logger.info(
                        "Outbound message sent %s",
                        _webhook_context(
                            wa_id=user.phone_number,
                            msg_id=msg_id,
                            reminder_id=reminder.id if reminder else None,
                            pending_reminder_id=pending_reminder.id if pending_reminder else None,
                            kind=outbound_kind,
                        ),
                    )
                except Exception as exc:
                    errors += 1
                    logger.exception(
                        "Outbound send failed after commit %s",
                        _webhook_context(
                            wa_id=user.phone_number,
                            msg_id=msg_id,
                            reminder_id=reminder.id if reminder else None,
                            pending_reminder_id=pending_reminder.id if pending_reminder else None,
                            kind=outbound_kind,
                        ),
                    )
                    try:
                        reminder_service.log_outbound(
                            user.id,
                            reply,
                            source="webhook",
                            kind=outbound_kind,
                            event="outbound_failed",
                            to=user.phone_number,
                            reminder_id=reminder.id if reminder else None,
                            pending_reminder_id=pending_reminder.id if pending_reminder else None,
                            whatsapp_message_id=msg_id,
                            error=str(exc),
                            candidate_reminder_ids=[item.id for item in (candidate_reminders or [])] if candidate_reminders else None,
                            mode=outbound_mode,
                            query=outbound_query,
                            status=outbound_status,
                        )
                    except Exception:
                        logger.exception(
                            "Failed to persist outbound failure log %s",
                            _webhook_context(
                                wa_id=user.phone_number,
                                msg_id=msg_id,
                                reminder_id=reminder.id if reminder else None,
                                pending_reminder_id=pending_reminder.id if pending_reminder else None,
                                kind=outbound_kind,
                            ),
                        )

    return {"status": "processed", "handled": handled, "statuses": statuses_count, "duplicates": duplicates, "ignored": ignored, "errors": errors}
