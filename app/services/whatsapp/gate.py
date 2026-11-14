"""A porta do webhook do WhatsApp: guarda cada aviso da Meta uma vez, pela empresa certa, e processa depois.

1. store_payload (dentro do pedido da Meta): cada mensagem e cada status vira uma linha em `whatsapp_events`, com a
   chave dos ids da Meta (a Meta reenvia por até 7 dias e a ordem não é garantida). A empresa vem só de
   `metadata.phone_number_id` (accounts.for_phone_number_id), nunca do texto. Número desconhecido ou desligado: a linha
   fica `ignored`, sem empresa e só com os ids. Campo que não usamos (smb_message_echoes, account_update...): `other`,
   `ignored`, sem conteúdo nenhum. Um corpo com mais de MAX_EVENTS_PER_BODY eventos não guarda nada (TooManyEvents).
2. process_events (tarefa de fundo, depois do 200): cada evento pendente é pego uma vez só, num UPDATE pending →
   processing que também anota claimed_at e soma 1 em attempts. Esse UPDATE é a única trava, e vale entre dois
   processos no mesmo SQLite. O evento vai para a caixa de entrada (mensagens) ou para o envio (status). Depois, o
   conteúdo sai do evento: o texto do cliente mora em `customer_messages`.
3. Um erro (um "database is locked" do SQLite, a Meta fora do ar no áudio) não perde a mensagem: o evento volta a
   `pending` com só o nome da exceção, e o conteúdo fica. A mesma tarefa tenta de novo depois de cada pausa de
   RETRY_DELAYS; o que sobrar fica para as varreduras dos próximos avisos. Na MAX_ATTEMPTS-ésima falha, `failed`.
4. A varredura também devolve a `pending` o evento preso em `processing` há mais de PROCESSING_STALE_AFTER (o processo
   que o pegou caiu no meio); sem tentativas sobrando, ele vira `failed`.

O texto que chega aqui é dado de fora, nunca ordem: este módulo não lê o que o cliente escreveu, só passa adiante.
"""

import hashlib
import json
import logging
import re
import time
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any

from sqlalchemy import and_, or_, select, update
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from app.core.logging import mask_phone
from app.models.whatsapp_account import WhatsAppAccount, WhatsAppEvent
from app.services.business.insert_once import insert_once
from app.services.whatsapp import accounts
from app.utils.datetime_utils import now_utc

logger = logging.getLogger(__name__)

MESSAGE_FIELDS = ("messages", "standby")
STALE_AFTER = timedelta(seconds=60)  # pendente há mais que isto: a tarefa de fundo que o pegaria se perdeu
SWEEP_LIMIT = 20
MAX_ID = 120  # um wamid tem uns 60 caracteres; a chave inteira cabe em 160
MAX_NAME = 256
MAX_TEXT = 8192  # a Meta aceita até 4096 caracteres; a caixa de entrada corta de novo depois de limpar
MAX_ATTEMPTS = 5  # tentativas por evento; na última que falha, `failed`
RETRY_DELAYS = (1.0, 3.0)  # segundos de pausa antes de cada nova tentativa, na mesma tarefa de fundo
PROCESSING_STALE_AFTER = timedelta(minutes=10)  # em `processing` há mais que isto: o processo que o pegou caiu
MAX_EVENTS_PER_BODY = 2000  # changes + messages + statuses num corpo só; a Meta manda poucos por vez
_ID = re.compile(r"[A-Za-z0-9._:=+/-]{1,120}")
_FIELD = re.compile(r"[A-Za-z0-9_]{1,40}")
_DIGITS = re.compile(r"\d")
_sleep = time.sleep  # os testes trocam por uma função que não espera


class TooManyEvents(ValueError):
    """Um corpo com mais de MAX_EVENTS_PER_BODY eventos: a rota responde 400 e nada é guardado."""


@dataclass
class GateResult:
    stored_ids: list[int] = field(default_factory=list)  # pendentes, para a tarefa de fundo
    duplicates: int = 0
    ignored: int = 0


def _clean(value: str) -> str:
    """Um "\\ud800" sozinho no JSON vira um caractere que não existe em UTF-8 e derrubaria a gravação: vira "?"."""
    return value.encode("utf-8", "replace").decode("utf-8")


def _text(value: object, limit: int) -> str | None:
    return _clean(value[:limit]) if isinstance(value, str) and value else None


def _field(value: object) -> str:
    """O nome do campo do aviso só entra como veio se for um nome simples (letras, dígitos, _); senão, 'unknown'."""
    return value if isinstance(value, str) and _FIELD.fullmatch(value) else "unknown"


def _id(value: object) -> str | None:
    """Um id da Meta (wamid, phone_number_id, media id). O que não parece id fica de fora (e a chave nunca estoura)."""
    if isinstance(value, int) and not isinstance(value, bool):
        value = str(value)
    if not isinstance(value, str):
        return None
    value = value.strip()
    return value if _ID.fullmatch(value) else None


def _dict(value: object) -> dict:
    return value if isinstance(value, dict) else {}


def _list(value: object) -> list:
    return value if isinstance(value, list) else []


def _message_payload(message: dict, contact_name: str | None, display_phone: str | None) -> dict[str, Any]:
    """Só o que a caixa de entrada usa, no formato da Meta."""
    kept: dict[str, Any] = {
        "id": _id(message.get("id")),
        "from": _text(message.get("from"), 40),
        "timestamp": _text(message.get("timestamp"), 20),
        "type": _text(message.get("type"), 40),
    }
    text = _dict(message.get("text"))
    if "body" in text:
        kept["text"] = {"body": _clean(text["body"][:MAX_TEXT]) if isinstance(text["body"], str) else ""}
    audio = _dict(message.get("audio"))
    if audio:
        kept["audio"] = {"id": _id(audio.get("id")), "mime_type": _text(audio.get("mime_type"), 80)}
    return {"message": kept, "contactName": contact_name, "displayPhone": display_phone}


def _status_payload(status: dict) -> dict[str, Any]:
    errors = [
        {"code": error.get("code"), "title": _text(error.get("title"), 200)}
        for error in _list(status.get("errors"))
        if isinstance(error, dict)
    ]
    kept: dict[str, Any] = {
        "id": _id(status.get("id")),
        "status": _text(status.get("status"), 20),
        "timestamp": _text(status.get("timestamp"), 20),
        "recipient_id": _text(status.get("recipient_id"), 40),
        "pricing": status.get("pricing") if isinstance(status.get("pricing"), dict) else None,
        "conversation": status.get("conversation") if isinstance(status.get("conversation"), dict) else None,
        "errors": errors,
    }
    return {"status": kept}


def _contact_names(value: dict) -> dict[str, str]:
    names = {}
    for contact in _list(value.get("contacts")):
        contact = _dict(contact)
        wa_id = _text(contact.get("wa_id"), 40)
        name = _text(_dict(contact.get("profile")).get("name"), MAX_NAME)
        if wa_id and name:
            names[wa_id] = name
    return names


def _remember_display_phone(account: WhatsAppAccount, display_phone: str | None) -> None:
    if account.display_phone_last4 or not display_phone:
        return
    digits = _DIGITS.findall(display_phone)
    if len(digits) >= 4:
        account.display_phone_last4 = "".join(digits[-4:])


def _insert(db: Session, result: GateResult, values: dict[str, Any]) -> None:
    if not insert_once(db, WhatsAppEvent, values, ["dedupe_key"]):
        result.duplicates += 1
    elif values["state"] == "ignored":
        result.ignored += 1
    else:
        stored = db.scalar(select(WhatsAppEvent.id).where(WhatsAppEvent.dedupe_key == values["dedupe_key"]))
        result.stored_ids.append(stored)


def _store_change(db: Session, result: GateResult, change: dict, now: datetime) -> None:
    field_name = change.get("field")
    value = _dict(change.get("value"))
    if field_name not in MESSAGE_FIELDS:
        # Em ASCII (\uXXXX): um "\ud800" sozinho não quebra o resumo nem derruba o corpo inteiro.
        canonical = json.dumps(change, sort_keys=True, separators=(",", ":"), default=str)
        digest = hashlib.sha256(canonical.encode("ascii")).hexdigest()
        _insert(
            db,
            result,
            {
                "dedupe_key": f"other:{digest}",
                "field": _field(field_name),
                "kind": "other",
                "state": "ignored",
                "phone_number_id": _id(_dict(value.get("metadata")).get("phone_number_id")),
                "payload": {},
                "received_at": now,
                "processed_at": now,
            },
        )
        return

    metadata = _dict(value.get("metadata"))
    phone_number_id = _id(metadata.get("phone_number_id"))
    display_phone = _text(metadata.get("display_phone_number"), 40)
    account = accounts.for_phone_number_id(db, phone_number_id) if phone_number_id else None
    error = None
    if account is None:
        error = "unknown_number"
        logger.info("whatsapp event for an unknown number phone_number_id=%s", mask_phone(phone_number_id))
    elif account.status != "active":
        error = "disabled_number"
    else:
        _remember_display_phone(account, display_phone)
    names = _contact_names(value)

    def event(dedupe_key: str, kind: str, payload: dict, reduced: dict) -> None:
        values: dict[str, Any] = {
            "dedupe_key": dedupe_key,
            "field": field_name,
            "kind": kind,
            "phone_number_id": phone_number_id,
            "received_at": now,
        }
        if error is None:
            values.update(
                state="pending", whatsapp_account_id=account.id, workspace_id=account.workspace_id, payload=payload
            )
        else:  # nunca processado: sem empresa e sem conteúdo
            values.update(state="ignored", error=error, payload=reduced, processed_at=now)
        _insert(db, result, values)

    for message in _list(value.get("messages")):
        message = _dict(message)
        wamid = _id(message.get("id"))
        if wamid is None:
            result.ignored += 1
            continue
        sender = _text(message.get("from"), 40)
        payload = _message_payload(message, names.get(sender or ""), display_phone)
        event(f"message:{wamid}", "message", payload, {"id": wamid})
    for status in _list(value.get("statuses")):
        status = _dict(status)
        wamid = _id(status.get("id"))
        state = _id(status.get("status"))
        if wamid is None or state is None:
            result.ignored += 1
            continue
        event(f"status:{wamid}:{state[:20]}", "status", _status_payload(status), {"id": wamid})


def _changes(payload: dict) -> list[dict]:
    return [
        change
        for entry in _list(payload.get("entry"))
        for change in _list(_dict(entry).get("changes"))
        if isinstance(change, dict)
    ]


def _count_events(changes: list[dict]) -> int:
    """Quantas linhas o corpo poderia virar: cada change, mais cada mensagem e cada status dentro dele."""
    total = 0
    for change in changes:
        value = _dict(change.get("value"))
        total += 1 + len(_list(value.get("messages"))) + len(_list(value.get("statuses")))
    return total


def store_payload(db: Session, payload: dict, *, now: datetime) -> GateResult:
    """Grava os eventos do corpo do webhook (sem commit). Devolve os ids pendentes, os repetidos e os ignorados.
    Com mais de MAX_EVENTS_PER_BODY eventos, levanta TooManyEvents antes de gravar qualquer coisa: um corpo de 3 MB
    com milhares de itens prenderia o banco (e o app do dono, no mesmo SQLite) por vários segundos."""
    changes = _changes(payload)
    if _count_events(changes) > MAX_EVENTS_PER_BODY:
        raise TooManyEvents(MAX_EVENTS_PER_BODY)
    result = GateResult()
    for change in changes:
        _store_change(db, result, change, now)
    db.flush()
    return result


def _reduced(event: WhatsAppEvent) -> dict[str, Any]:
    if event.kind == "message":
        inner = _dict(event.payload.get("message"))
        return {"id": inner.get("id"), "type": inner.get("type")}
    inner = _dict(event.payload.get("status"))
    return {"id": inner.get("id"), "type": inner.get("status")}


def _claim(db: Session, event_id: int) -> int | None:
    """Pega o evento pendente (pending → processing, claimed_at agora, attempts + 1) num UPDATE só: é a trava, e vale
    entre dois processos no mesmo banco. Devolve o número desta tentativa, ou None se outro já pegou."""
    claimed = db.execute(
        update(WhatsAppEvent)
        .where(WhatsAppEvent.id == event_id, WhatsAppEvent.state == "pending")
        .values(state="processing", claimed_at=now_utc(), attempts=WhatsAppEvent.attempts + 1)
    ).rowcount
    attempt = db.scalar(select(WhatsAppEvent.attempts).where(WhatsAppEvent.id == event_id)) if claimed == 1 else None
    db.commit()
    return attempt


def _current_state(db: Session, event_id: int) -> str:
    return db.scalar(select(WhatsAppEvent.state).where(WhatsAppEvent.id == event_id)) or "missing"


def _finish(db: Session, event_id: int, attempt: int, **values: Any) -> bool:
    """Marca o fim desta tentativa, só se o evento ainda é dela (em `processing`, com o mesmo attempts). Se a
    varredura o devolveu e outro processo o pegou de novo, quem chegou atrasado não marca nada."""
    finished = db.execute(
        update(WhatsAppEvent)
        .where(WhatsAppEvent.id == event_id, WhatsAppEvent.state == "processing", WhatsAppEvent.attempts == attempt)
        .values(**values)
    ).rowcount
    db.commit()
    return finished == 1


def _end(db: Session, event_id: int, attempt: int, values: dict[str, Any]) -> str:
    if _finish(db, event_id, attempt, processed_at=now_utc(), **values):
        return values["state"]
    return _current_state(db, event_id)


def _failed_attempt(db: Session, event_id: int, attempt: int, error: str) -> str:
    """Um erro nesta tentativa: volta a `pending` (o conteúdo fica) enquanto houver tentativas; na última, `failed`."""
    if attempt >= MAX_ATTEMPTS:
        logger.warning("whatsapp event failed event_id=%s attempt=%s error=%s", event_id, attempt, error)
        return _end(db, event_id, attempt, {"state": "failed", "error": error[:80]})
    logger.warning("whatsapp event will be retried event_id=%s attempt=%s error=%s", event_id, attempt, error)
    if _finish(db, event_id, attempt, state="pending", error=error[:80]):
        return "pending"
    return _current_state(db, event_id)


def _dispatch(db: Session, event: WhatsAppEvent, account: WhatsAppAccount) -> None:
    # Importados aqui: a caixa de entrada e o envio são de outros módulos, que o webhook não precisa carregar.
    if event.kind == "message":
        from app.services.business import customer_inbox

        customer_inbox.receive_message(
            db,
            account,
            event.payload["message"],
            contact_name=event.payload.get("contactName"),
            standby=event.field == "standby",
            received_at=event.received_at,
        )
    else:
        from app.services.whatsapp import outbox

        outbox.apply_status(db, account, event.payload["status"])


def process_event(db: Session, event_id: int) -> str:
    """Uma tentativa de processar um evento pendente. Devolve o estado em que ele ficou: `done`, `ignored`, `pending`
    (falhou, mas ainda há tentativas) ou `failed`; se outro já pegou, o estado de agora."""
    attempt = _claim(db, event_id)
    if attempt is None:
        return _current_state(db, event_id)

    event = db.get(WhatsAppEvent, event_id)
    account = db.get(WhatsAppAccount, event.whatsapp_account_id) if event.whatsapp_account_id else None
    # O número pode ter sido desligado (ou ido para outra empresa) depois que o aviso chegou: não processa.
    if account is None or account.status != "active" or account.workspace_id != event.workspace_id:
        values = {"state": "ignored", "error": "disabled_number", "payload": {"id": _reduced(event)["id"]}}
        return _end(db, event_id, attempt, values)
    if event.kind not in ("message", "status"):
        return _end(db, event_id, attempt, {"state": "ignored", "payload": {}})
    reduced = _reduced(event)
    try:
        _dispatch(db, event, account)
        db.commit()
    except Exception as exc:  # noqa: BLE001 - o evento fica marcado; o detalhe pode ter texto do cliente
        db.rollback()
        return _failed_attempt(db, event_id, attempt, type(exc).__name__)
    # A caixa de entrada pode ter feito commit no meio: o estado vai num UPDATE próprio, pelo id.
    return _end(db, event_id, attempt, {"state": "done", "error": None, "payload": reduced})


def _process_one(bind: Engine, event_id: int) -> str:
    try:
        with Session(bind=bind, autoflush=False, future=True) as db:
            return process_event(db, event_id)
    except Exception as exc:  # noqa: BLE001 - a tarefa de fundo nunca derruba nada
        logger.warning("whatsapp event processing crashed event_id=%s error=%s", event_id, type(exc).__name__)
        return "crashed"


def _process_with_retries(bind: Engine, event_id: int) -> None:
    """Um evento que falhou de passagem volta a `pending`: a mesma tarefa tenta de novo depois de cada pausa."""
    state = _process_one(bind, event_id)
    for delay in RETRY_DELAYS:
        if state != "pending":
            return
        _sleep(delay)
        state = _process_one(bind, event_id)


def _requeue_stuck(db: Session) -> None:
    """Devolve a `pending` o que está em `processing` há mais de PROCESSING_STALE_AFTER (o processo caiu no meio);
    sem tentativas sobrando, `failed`. UPDATEs com condição: o evento que alguém acabou de pegar fica onde está.
    Sem claimed_at (pego antes da migração 0028), vale a hora em que chegou."""
    now = now_utc()
    cutoff = now - PROCESSING_STALE_AFTER
    stuck = and_(
        WhatsAppEvent.state == "processing",
        or_(
            WhatsAppEvent.claimed_at < cutoff,
            and_(WhatsAppEvent.claimed_at.is_(None), WhatsAppEvent.received_at < cutoff),
        ),
    )
    tired = db.execute(
        update(WhatsAppEvent)
        .where(stuck, WhatsAppEvent.attempts >= MAX_ATTEMPTS)
        .values(state="failed", error="processing_timeout", processed_at=now)
    ).rowcount
    back = db.execute(update(WhatsAppEvent).where(stuck).values(state="pending")).rowcount
    db.commit()
    if tired or back:
        logger.warning("whatsapp stuck events requeued=%s failed=%s", back, tired)


def _sweep(bind: Engine) -> list[int]:
    with Session(bind=bind, future=True) as db:
        _requeue_stuck(db)
        return list(
            db.scalars(
                select(WhatsAppEvent.id)
                .where(WhatsAppEvent.state == "pending", WhatsAppEvent.received_at < now_utc() - STALE_AFTER)
                .order_by(WhatsAppEvent.received_at, WhatsAppEvent.id)
                .limit(SWEEP_LIMIT)
            )
        )


def process_events(bind: Engine, event_ids: list[int]) -> None:
    """A tarefa de fundo do webhook: uma sessão por evento, com as novas tentativas; depois, a varredura. Os presos em
    `processing` voltam a `pending`, e os pendentes esquecidos ou que falharam antes (até 20) ganham mais uma
    tentativa cada, sem pausa: o resto fica para a varredura do próximo aviso. Nunca levanta."""
    for event_id in event_ids:
        _process_with_retries(bind, event_id)
    try:
        stale = _sweep(bind)
    except Exception as exc:  # noqa: BLE001
        logger.warning("whatsapp stale sweep failed error=%s", type(exc).__name__)
        return
    for event_id in stale:
        _process_one(bind, event_id)
