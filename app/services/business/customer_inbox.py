"""O laço do atendimento no WhatsApp: o cliente escreve, a Luvela prepara a resposta, o dono confere e aprova.

O portão do webhook (app/services/whatsapp/gate.py) já achou a empresa pelo número que recebeu a mensagem (nunca pelo
texto) e entrega cada mensagem uma vez aqui. `receive_message`:
1. guarda a mensagem na conversa daquela empresa com aquele cliente, como texto de fora (untrusted.clean). Áudio vira
   texto pela transcrição (a conta vai para a parte "customer" da empresa; o som nunca é guardado);
2. com o agente de IA da Meta atendendo (standby), só avisa o dono na conversa dele e fica quieta;
3. senão, a Luvela escreve um rascunho com assist.suggest_reply (gasto "customer", franquia customer_replies), com a
   frase de que é uma IA na primeira resposta da conversa;
4. o rascunho vira um cartão N2 ("whatsapp_reply") na conversa do dono "WhatsApp · cliente final 1234", mais um aviso.
   Nada sai sozinho: só o "Enviar" do dono manda o texto exato do cartão (actions._whatsapp_reply → outbox).

O texto e o nome do cliente moram só em customer_messages e no conteúdo do cartão (que a tela mostra ao dono). Nunca
entram no que a IA do dono lê: as mensagens da Luvela na conversa do dono, o título dela, as notas das ações
(actions.describe), os recibos e os avisos são escritos pelo código, só com o rótulo "cliente final 1234".

Receber de novo continua de onde parou: a mensagem é guardada num commit e o passo do dono (cartão, nota ou aviso do
standby) termina em outro, que marca `owner_notified_at`. Se o processo cai no meio, o portão entrega a mesma mensagem
outra vez e `receive_message` só faz o que faltou, sem guardar, contar, ouvir nem gastar duas vezes.

Quando a Meta aceita uma resposta e depois avisa que não entregou, `reply_not_delivered` conta ao dono na conversa
dele e o cartão deixa de dizer "enviada".
"""

import hashlib
import logging
import uuid
from datetime import datetime, timedelta
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.logging import mask_phone
from app.core.types import UTC
from app.models.account import Account
from app.models.business_brain import AgentMessage, AgentThread
from app.models.customer_conversation import CustomerConversation, CustomerMessage
from app.models.mira_action import MiraAction
from app.models.whatsapp_account import WhatsAppAccount
from app.schemas.business import AssistMessage
from app.services.business import actions, ai_router, assist, phrasing, quota, untrusted, watch
from app.services.business.insert_once import insert_once
from app.services.voice import transcription
from app.services.whatsapp import accounts
from app.utils.datetime_utils import now_utc

logger = logging.getLogger(__name__)

ACTION_TYPE = "whatsapp_reply"
CHANNEL = "whatsapp"
MAX_DRAFTS_PER_CONVERSATION_DAY = 8
MAX_AUDIOS_PER_CONVERSATION_DAY = 8  # áudios do mesmo cliente por dia: depois disso, nem baixa nem transcreve
CUSTOMER_TEXT_MAX = 4096  # o maior texto que a Meta aceita numa mensagem
CARD_CUSTOMER_TEXT_MAX = 500
HISTORY_FOR_DRAFT = 20
HISTORY_TEXT_MAX = 1000  # o mesmo teto de assist (AssistMessage.text)
CUSTOMER_NAME_MAX = 80
WAMID_MAX = 160
PHONE_MIN, PHONE_MAX = 6, 32

THREAD_TITLE = "WhatsApp · {label}"
SUPERSEDED = "O cliente escreveu de novo. Preparei outra resposta."
# O cliente escreveu de novo e desta vez não há resposta preparada: o cartão antigo responderia a outra coisa.
SUPERSEDED_NO_DRAFT = "O cliente escreveu de novo. Confira a conversa e responda pelo celular."
# O começo fixo da frase de que a Luvela é uma IA (o nome da empresa, que vem depois, pode mudar).
DISCLOSURE_OPENING = "Sou a Luvela, assistente virtual (uma IA)"
DISCLOSURE = DISCLOSURE_OPENING + " da {empresa}.\n\n"

# O que a Luvela diz ao dono, escrito pelo código: nunca o texto nem o nome do cliente.
DRAFT_MESSAGE = "Um cliente ({label}) escreveu no WhatsApp. Preparei uma resposta: confira antes de enviar."
NO_DRAFT_MESSAGE = (
    "Um cliente ({label}) escreveu no WhatsApp. Não preparei resposta: {reason}. Você pode responder pelo celular."
)
STANDBY_MESSAGE = "O agente de IA da Meta está atendendo {label}; eu fiquei quieta."
# A Meta aceitou a resposta e depois avisou que não entregou (reply_not_delivered).
NOT_DELIVERED = "A resposta para {label} não foi entregue pelo WhatsApp. Responda pelo celular."

# Por que não há rascunho (vai no meio da frase NO_DRAFT_MESSAGE).
REASON_NOT_TEXT = "a mensagem não tem texto (foto, documento, figurinha ou outro tipo)"
REASON_EMPTY = "a mensagem veio vazia"
REASON_AUDIO_DOWNLOAD = "não consegui baixar o áudio"
REASON_AUDIO_OFF = "a transcrição de áudios está desligada agora"
REASON_AUDIO_LONG = "o áudio é longo demais para eu ouvir"
REASON_AUDIO_UNREADABLE = "não consegui abrir esse áudio"
REASON_AUDIO_SILENT = "não ouvi fala nesse áudio"
REASON_AUDIO_FAILED = "não consegui ouvir o áudio agora"
REASON_AUDIO_CAP = f"já ouvi {MAX_AUDIOS_PER_CONVERSATION_DAY} áudios dessa conversa hoje"
REASON_STANDBY = "o agente de IA da Meta está atendendo"  # o aviso do standby diz isso por inteiro; fica só guardado
REASON_DAILY_CAP = f"já preparei {MAX_DRAFTS_PER_CONVERSATION_DAY} respostas para essa conversa hoje"
REASON_PLAN = "o seu plano não inclui atendimentos pela Luvela"
REASON_QUOTA = "os atendimentos do mês acabaram"
REASON_AI_PAUSED = "a inteligência artificial está pausada agora"
REASON_AI_FAILED = "a inteligência artificial não respondeu agora"
REASON_CARD = "não consegui montar o cartão"

# As saídas que o cliente recebeu de verdade: só as que o WhatsApp confirmou como entregues (ou lidas). "Aceita" e
# "enviada" ainda podem virar "falhou" mais tarde, ou a falha pode nunca chegar aqui; contar com elas deixaria a
# resposta seguinte sair sem a frase de que é uma IA e ser a primeira que o cliente recebe. O preço: se o cliente
# escreve de novo antes de a confirmação da entrega chegar, a resposta seguinte se apresenta outra vez.
DELIVERED_OUT_STATUSES = ("delivered", "read")


def card_key(customer_message_id: int) -> str:
    """A chave de idempotência do cartão de uma mensagem do cliente: uma mensagem, no máximo um cartão."""
    return hashlib.sha256(f"{ACTION_TYPE}:{customer_message_id}".encode()).hexdigest()


def customer_label(conversation: CustomerConversation) -> str:
    return accounts.customer_label(conversation.customer_phone)


def _card_label(conversation: CustomerConversation) -> str:
    """O cliente no cartão (só a tela mostra): "Maria (final 1234)", com o nome do perfil quando há."""
    if not conversation.customer_name:
        return customer_label(conversation)
    return f"{conversation.customer_name} (final {conversation.customer_phone[-4:]})"


# ---------- o que chegou ----------

def _part(message: dict[str, Any], kind: str, field: str) -> Any:
    """`message[kind][field]` (o formato da Meta) ou `message["kind.field"]`."""
    nested = message.get(kind)
    if isinstance(nested, dict) and field in nested:
        return nested[field]
    return message.get(f"{kind}.{field}")


def _valid(message: Any) -> tuple[str, str, str] | None:
    if not isinstance(message, dict):
        return None
    wamid, phone, kind = message.get("id"), message.get("from"), message.get("type")
    if not isinstance(wamid, str) or not 0 < len(wamid) <= WAMID_MAX:
        return None
    if not isinstance(phone, str) or not phone.isdigit() or not PHONE_MIN <= len(phone) <= PHONE_MAX:
        return None
    if not isinstance(kind, str) or not kind:
        return None
    return wamid, phone, kind


def _meta_time(raw: Any, fallback: datetime, now: datetime) -> datetime:
    """O horário da Meta (segundos desde 1970), nunca no futuro; sem ele, quando o evento chegou."""
    try:
        moment = datetime.fromtimestamp(int(str(raw)), tz=UTC)
    except (TypeError, ValueError, OverflowError, OSError):
        return min(fallback, now)
    return min(moment, now)


def _audio_reason(exc: BaseException) -> str:
    from app.services.whatsapp import cloud_api  # aqui: o cliente da Meta é de outro pacote

    too_big = getattr(cloud_api, "WhatsAppMediaTooLarge", None)
    if isinstance(exc, transcription.AudioTooLong) or (too_big is not None and isinstance(exc, too_big)):
        return REASON_AUDIO_LONG
    if isinstance(exc, cloud_api.WhatsAppError):
        return REASON_AUDIO_DOWNLOAD
    if isinstance(exc, transcription.CustomerAudioUnavailable):
        return REASON_AUDIO_OFF
    if isinstance(exc, transcription.AudioTooLong):
        return REASON_AUDIO_LONG
    if isinstance(exc, transcription.UnreadableAudio):
        return REASON_AUDIO_UNREADABLE
    if isinstance(exc, transcription.NoSpeech):
        return REASON_AUDIO_SILENT
    return REASON_AUDIO_FAILED


def _audios_today(db: Session, workspace_id: int, phone: str, now: datetime) -> int:
    """Quantos áudios esse cliente já mandou hoje (dia de São Paulo) para esta empresa, ouvidos ou não."""
    return db.scalar(
        select(func.count(CustomerMessage.id))
        .join(CustomerConversation, CustomerConversation.id == CustomerMessage.conversation_id)
        .where(
            CustomerConversation.workspace_id == workspace_id,
            CustomerConversation.channel == CHANNEL,
            CustomerConversation.customer_phone == phone,
            CustomerMessage.workspace_id == workspace_id,
            CustomerMessage.direction == "in",
            CustomerMessage.kind == "audio",
            CustomerMessage.created_at >= _today_start(now),
        )
    ) or 0


def _audio_refusal(db: Session, account: WhatsAppAccount, phone: str, standby: bool, now: datetime) -> str | None:
    """Por que este áudio nem é baixado (None: pode ouvir). Só leituras, antes de qualquer custo: em standby a Luvela
    fica quieta; sem atendimentos no plano não haveria resposta para preparar; e cada conversa tem um teto de áudios
    por dia, para um cliente (ou alguém se passando por um) não gastar o transcritor da empresa à vontade."""
    if standby:
        return REASON_STANDBY
    plan = db.scalar(select(Account.plan).where(Account.workspace_id == account.workspace_id))
    if plan is None or quota.limit_for(plan, "customer_replies") == 0:
        return REASON_PLAN
    if _audios_today(db, account.workspace_id, phone, now) >= MAX_AUDIOS_PER_CONVERSATION_DAY:
        return REASON_AUDIO_CAP
    return None


def _listen(db: Session, account: WhatsAppAccount, message: dict[str, Any]) -> tuple[str | None, int | None, str | None]:
    """(transcrição, segundos, motivo da falha). Baixa o áudio pela Cloud API desta empresa e transcreve; os bytes
    ficam só na memória. Qualquer falha dá transcrição vazia e o motivo, para o dono."""
    from app.services.whatsapp.cloud_api import CloudApiClient  # aqui: o cliente da Meta é de outro pacote

    media_id = _part(message, "audio", "id")
    try:
        if not isinstance(media_id, str) or not 0 < len(media_id) <= 200:
            raise transcription.UnreadableAudio("áudio sem id")
        if not settings.voice_enabled:
            raise transcription.CustomerAudioUnavailable("a transcrição de áudios está desligada")
        media = CloudApiClient(account).download_media(media_id, max_bytes=transcription.CUSTOMER_AUDIO_MAX_BYTES)
        heard = transcription.transcribe_customer_audio(
            db,
            account.workspace_id,
            media.data,
            content_type=media.mime_type or str(_part(message, "audio", "mime_type") or ""),
            provider=transcription.make_provider(),
        )
    except Exception as exc:  # noqa: BLE001 - toda falha vira "não deu para ouvir", com o motivo para o dono
        logger.info(
            "whatsapp customer audio failed workspace=%s error=%s", account.workspace_id, type(exc).__name__
        )
        return None, None, _audio_reason(exc)
    return heard.text, max(1, round(heard.duration_seconds)), None


def _conversation(
    db: Session, account: WhatsAppAccount, phone: str, contact_name: str | None, now: datetime
) -> CustomerConversation:
    wid = account.workspace_id
    insert_once(
        db,
        CustomerConversation,
        {
            "workspace_id": wid,
            "whatsapp_account_id": account.id,
            "channel": CHANNEL,
            "customer_phone": phone,
            "created_at": now,
            "updated_at": now,
        },
        ["workspace_id", "channel", "customer_phone"],
    )
    conversation = db.scalar(
        select(CustomerConversation).where(
            CustomerConversation.workspace_id == wid,
            CustomerConversation.channel == CHANNEL,
            CustomerConversation.customer_phone == phone,
        )
    )
    assert conversation is not None
    name = untrusted.clean(contact_name, CUSTOMER_NAME_MAX) if contact_name else ""
    if name:
        conversation.customer_name = name
    conversation.whatsapp_account_id = account.id  # o número pode ter sido ligado de novo a esta empresa
    conversation.updated_at = now
    return conversation


def receive_message(
    db: Session,
    account: WhatsAppAccount,
    message: dict[str, Any],
    *,
    contact_name: str | None,
    standby: bool,
    received_at: datetime,
) -> CustomerMessage | None:
    """Guarda a mensagem de um cliente na conversa da empresa do número e, quando dá, põe na frente do dono um cartão
    com a resposta que a Luvela preparou. Devolve a mensagem guardada; None quando ela não serve ou já tinha chegado e
    o dono já soube (a Meta repete entregas). Faz os próprios commits (o primeiro antes de chamar a IA).

    Dá para chamar de novo com a mesma mensagem: se ela já está guardada mas o passo do dono não terminou
    (`owner_notified_at` vazio: o processo caiu, o banco estava ocupado), só esse passo roda."""
    valid = _valid(message)
    if valid is None:
        logger.info("whatsapp customer message ignored workspace=%s reason=invalid", account.workspace_id)
        return None
    wamid, phone, kind = valid
    now = now_utc()
    inbound = db.scalar(select(CustomerMessage).where(CustomerMessage.provider_message_id == wamid))
    if inbound is None:
        inbound, reason = _store(
            db, account, message, phone, kind, contact_name=contact_name, standby=standby, received_at=received_at,
            now=now,
        )
        if inbound is None:
            return None
    elif inbound.direction != "in" or inbound.workspace_id != account.workspace_id:
        return None  # esse id é de outra coisa (uma saída, outra empresa): nada a fazer aqui
    elif inbound.owner_notified_at is not None:
        return None  # a Meta mandou de novo: já foi guardada e o dono já soube
    else:
        reason = _stored_reason(inbound)
        logger.info("whatsapp customer message resumed workspace=%s kind=%s", account.workspace_id, inbound.kind)
    _tell_owner(db, account, inbound, reason, now)
    return inbound


def _store(
    db: Session,
    account: WhatsAppAccount,
    message: dict[str, Any],
    phone: str,
    kind: str,
    *,
    contact_name: str | None,
    standby: bool,
    received_at: datetime,
    now: datetime,
) -> tuple[CustomerMessage | None, str | None]:
    """Guarda a mensagem (com commit) e conta a recebida. Devolve (a linha, por que não há texto para responder);
    (None, None) quando outra entrega da mesma mensagem ganhou a corrida."""
    wid = account.workspace_id
    wamid = message["id"]
    # Antes de qualquer escrita (no SQLite a escrita seguraria o banco durante o download e o transcritor).
    text: str | None = None
    media_seconds: int | None = None
    reason: str | None = None
    if kind == "text":
        text = untrusted.clean(_part(message, "text", "body"), CUSTOMER_TEXT_MAX) or None
        reason = None if text else REASON_EMPTY
    elif kind == "audio":
        reason = _audio_refusal(db, account, phone, standby, now)
        if reason is None:
            text, media_seconds, reason = _listen(db, account, message)
    else:
        kind, reason = "other", REASON_NOT_TEXT

    conversation = _conversation(db, account, phone, contact_name, now)
    created = insert_once(
        db,
        CustomerMessage,
        {
            "workspace_id": wid,
            "conversation_id": conversation.id,
            "direction": "in",
            "sender": "customer",
            "kind": kind,
            "route": "standby" if standby else "messages",
            "text": text,
            "media_seconds": media_seconds,
            "provider_message_id": wamid,
            "status": "received",
            # O número da empresa que recebeu: a frase de que é uma IA vale por número (said_hello).
            "phone_number_id": account.phone_number_id,
            "created_at": now,
        },
        ["provider_message_id"],
    )
    if not created:  # outra entrega da mesma mensagem ganhou a corrida
        db.commit()
        return None, None
    inbound = db.scalar(select(CustomerMessage).where(CustomerMessage.provider_message_id == wamid))
    assert inbound is not None
    sent_at = _meta_time(message.get("timestamp"), received_at, now)
    last = conversation.last_customer_message_at
    conversation.last_customer_message_at = sent_at if last is None else max(last, sent_at)
    if standby:
        conversation.last_standby_at = now
    from app.services.whatsapp import meter  # aqui: o medidor é de outro pacote

    meter.record_received(db, wid, CHANNEL, at=received_at)
    db.commit()
    logger.info(
        "whatsapp customer message stored workspace=%s from=%s kind=%s route=%s",
        wid, mask_phone(phone), kind, inbound.route,
    )
    return inbound, reason


def _stored_reason(inbound: CustomerMessage) -> str | None:
    """Por que uma mensagem já guardada não tem texto para responder (ao continuar depois de uma queda, o motivo exato
    do áudio não ficou guardado: vale o geral)."""
    if inbound.text:
        return None
    if inbound.kind == "other":
        return REASON_NOT_TEXT
    return REASON_AUDIO_FAILED if inbound.kind == "audio" else REASON_EMPTY


def _newer_message(db: Session, inbound: CustomerMessage) -> bool:
    """O cliente já escreveu de novo depois desta mensagem?"""
    return db.scalar(
        select(CustomerMessage.id)
        .where(
            CustomerMessage.workspace_id == inbound.workspace_id,
            CustomerMessage.conversation_id == inbound.conversation_id,
            CustomerMessage.direction == "in",
            CustomerMessage.id > inbound.id,
        )
        .limit(1)
    ) is not None


def _has_card(db: Session, inbound: CustomerMessage) -> bool:
    return db.scalar(
        select(MiraAction.id).where(
            MiraAction.workspace_id == inbound.workspace_id, MiraAction.idempotency_key == card_key(inbound.id)
        )
    ) is not None


def _give_back(db: Session, workspace_id: int, now: datetime) -> None:
    """Devolve (com commit) o atendimento de um rascunho que não virou cartão. Se nem isso der, o erro de quem chamou
    é o que importa: este só vai para o log."""
    try:
        quota.refund(db, workspace_id, "customer_replies", now=now)
        db.commit()
    except Exception as exc:  # noqa: BLE001
        db.rollback()
        logger.warning("whatsapp customer draft refund failed workspace=%s error=%s", workspace_id, type(exc).__name__)


def _tell_owner(
    db: Session, account: WhatsAppAccount, inbound: CustomerMessage, reason: str | None, now: datetime
) -> None:
    """O passo do dono de uma mensagem já guardada: o aviso do standby, o cartão com o rascunho ou a nota de que não há
    rascunho. Todo caminho termina marcando `owner_notified_at` no mesmo commit do que o dono vê: ou ele soube e a
    marca existe, ou nada ficou e a próxima entrega tenta de novo."""
    wid = account.workspace_id
    conversation = db.get(CustomerConversation, inbound.conversation_id)
    assert conversation is not None
    owner = db.scalar(select(Account).where(Account.workspace_id == wid))
    if owner is None:  # a conta saiu: a mensagem fica guardada, sem cartão (e sem tentar de novo para sempre)
        inbound.owner_notified_at = now
        db.commit()
        return

    label = customer_label(conversation)
    thread = _owner_thread(db, conversation, now)
    if inbound.route == "standby":
        _assistant_message(db, thread, STANDBY_MESSAGE.format(label=label), now)
        inbound.owner_notified_at = now
        db.commit()
        _refresh_notices(db, owner)
        return

    # Se o cliente já escreveu de novo, responder a esta seria responder à mensagem errada: nem gasta a IA.
    overtaken = inbound.text is not None and _newer_message(db, inbound)
    draft: str | None = None
    if inbound.text is not None and not overtaken:
        draft, reason = _draft(db, owner, account, conversation, inbound, now)
    paid = draft is not None
    try:
        # Duas mensagens preparadas ao mesmo tempo: a mais antiga, se terminar por último, não derruba o cartão da
        # mais nova. O rascunho dela é descartado (e o atendimento volta), sem cartão e sem aviso.
        if paid and (_newer_message(db, inbound) or _has_card(db, inbound)):
            quota.refund(db, wid, "customer_replies", now=now)
            draft, overtaken = None, True
        if not overtaken:
            _supersede(db, conversation, inbound, SUPERSEDED if draft else SUPERSEDED_NO_DRAFT)
            if draft is not None:
                intro = _assistant_message(db, thread, DRAFT_MESSAGE.format(label=label), now)
                if not _register_card(db, account, conversation, inbound, thread, intro, draft):
                    intro.text = NO_DRAFT_MESSAGE.format(label=label, reason=REASON_CARD)
            else:
                text = NO_DRAFT_MESSAGE.format(label=label, reason=reason or REASON_AI_FAILED)
                _assistant_message(db, thread, text, now)
            thread.updated_at = now
        inbound.owner_notified_at = now
        db.commit()
    except Exception:
        # O cartão não nasceu: a próxima entrega prepara de novo, e o atendimento não pode ser contado duas vezes.
        db.rollback()
        if paid:
            _give_back(db, wid, now)
        raise
    _refresh_notices(db, owner)


# ---------- o rascunho ----------

def _today_start(now: datetime) -> datetime:
    local = now.astimezone(phrasing.TIMEZONE)
    return local.replace(hour=0, minute=0, second=0, microsecond=0).astimezone(UTC)


def _drafts_today(db: Session, conversation: CustomerConversation, now: datetime) -> int:
    """Quantos cartões as mensagens de hoje (dia de São Paulo) desta conversa já tiveram."""
    ids = db.scalars(
        select(CustomerMessage.id).where(
            CustomerMessage.workspace_id == conversation.workspace_id,
            CustomerMessage.conversation_id == conversation.id,
            CustomerMessage.direction == "in",
            CustomerMessage.created_at >= _today_start(now),
        )
    ).all()
    if not ids:
        return 0
    return db.scalar(
        select(func.count(MiraAction.id)).where(
            MiraAction.workspace_id == conversation.workspace_id,
            MiraAction.idempotency_key.in_([card_key(i) for i in ids]),
        )
    ) or 0


def history(db: Session, conversation: CustomerConversation) -> list[AssistMessage]:
    """As últimas HISTORY_FOR_DRAFT mensagens da conversa, no formato do "Sugerir resposta" (a mais antiga primeiro).
    Saída que não chegou ao cliente (falhou) fica de fora."""
    rows = db.scalars(
        select(CustomerMessage)
        .where(
            CustomerMessage.workspace_id == conversation.workspace_id,
            CustomerMessage.conversation_id == conversation.id,
            CustomerMessage.status.not_in(("failed", "sending")),
        )
        .order_by(CustomerMessage.created_at.desc(), CustomerMessage.id.desc())
        .limit(HISTORY_FOR_DRAFT)
    ).all()
    out: list[AssistMessage] = []
    for row in reversed(rows):
        sender = "customer" if row.direction == "in" else ("agent" if row.sender == "luvela" else "human")
        text = (row.text or "").strip()
        if not text:
            text = "[áudio sem transcrição]" if row.kind == "audio" else "[mensagem sem texto]"
        out.append(AssistMessage.model_validate({"from": sender, "text": text[:HISTORY_TEXT_MAX]}))
    return out


def introduces_luvela(text: str) -> bool:
    """O texto começa pela frase de que a Luvela é uma IA? Só o começo fixo é conferido: o nome da empresa, que vem
    depois, pode ter mudado desde que a resposta foi preparada. Começa mesmo: sem espaço nem linha antes, do jeito que
    said_hello procura no banco."""
    return text.startswith(DISCLOSURE_OPENING)


def said_hello(db: Session, conversation: CustomerConversation, account: WhatsAppAccount) -> bool:
    """A Luvela já disse a esse cliente que é uma IA, por este número da empresa? Só conta uma resposta que o WhatsApp
    confirmou como entregue (não a simulada, nem a que falhou, nem a que a Meta só aceitou), que começa pela própria
    frase, e pelo número de agora: se a empresa passou a atender por outro número, para o cliente é uma conversa nova,
    e a primeira resposta se apresenta de novo.

    Quem pergunta: o rascunho (para pôr a frase) e a saída, na hora de mandar de verdade (outbox.send_reply: uma
    resposta preparada sem a frase não sai se, até lá, a apresentação deixou de valer)."""
    return db.scalar(
        select(CustomerMessage.id)
        .where(
            CustomerMessage.workspace_id == conversation.workspace_id,
            CustomerMessage.conversation_id == conversation.id,
            CustomerMessage.direction == "out",
            CustomerMessage.sender == "luvela",
            CustomerMessage.status.in_(DELIVERED_OUT_STATUSES),
            CustomerMessage.phone_number_id == account.phone_number_id,
            CustomerMessage.text.startswith(DISCLOSURE_OPENING, autoescape=True),
        )
        .limit(1)
    ) is not None


def _draft(
    db: Session,
    owner: Account,
    account: WhatsAppAccount,
    conversation: CustomerConversation,
    inbound: CustomerMessage,
    now: datetime,
) -> tuple[str | None, str | None]:
    """(rascunho, motivo de não haver). Gasta um atendimento do mês (customer_replies) antes da IA e devolve se ela
    nem chegou a gerar. Qualquer outro erro no caminho também devolve o atendimento e sobe: quem entrega a mensagem de
    novo prepara outra vez, e um cartão nunca custa dois atendimentos."""
    wid, plan = owner.workspace_id, owner.plan
    company_name = owner.workspace.name
    if _drafts_today(db, conversation, now) >= MAX_DRAFTS_PER_CONVERSATION_DAY:
        return None, REASON_DAILY_CAP
    spent = quota.consume(db, wid, "customer_replies", plan=plan, now=now)
    if not spent.allowed:  # recusado, nada mudou
        return None, REASON_PLAN if spent.limit == 0 else REASON_QUOTA
    db.commit()  # antes da IA: no SQLite a escrita seguraria o banco enquanto ela escreve
    try:
        messages = history(db, conversation)
        name = conversation.customer_name or "Cliente"
        disclosure = DISCLOSURE.format(empresa=company_name)
        # Se a frase de que é uma IA ainda vai na frente, a IA fica sabendo, para não se apresentar duas vezes.
        opening = None if said_hello(db, conversation, account) else disclosure.strip()
        with ai_router.billing(db, workspace_id=wid, plan=plan, origin="request", category="customer"):
            reply = assist.suggest_reply(db, owner, name, messages, opening=opening)
        reply = reply.strip()
        # Conferido de novo depois da IA: enquanto ela escrevia, a entrega da apresentação anterior pode ter chegado.
        if reply and not introduces_luvela(reply) and not said_hello(db, conversation, account):
            reply = disclosure + reply
    except ai_router.AIError as exc:
        if not exc.charged:
            quota.refund(db, wid, "customer_replies", now=now)
            db.commit()
        logger.info("whatsapp customer draft failed workspace=%s error=%s", wid, type(exc).__name__)
        return None, REASON_AI_PAUSED if isinstance(exc, ai_router.AIUsagePaused) else REASON_AI_FAILED
    except Exception as exc:
        # Não é a IA dizendo que não deu (banco ocupado, erro nosso): nada ficou pela metade nesta sessão desde o
        # commit de cima, e o rascunho não volta. O atendimento também não fica gasto.
        db.rollback()
        logger.warning("whatsapp customer draft crashed workspace=%s error=%s", wid, type(exc).__name__)
        _give_back(db, wid, now)
        raise
    if not reply:
        return None, REASON_AI_FAILED
    return reply, None


# ---------- o lado do dono ----------

def _next_moment(db: Session, thread_id: str, now: datetime) -> datetime:
    """Um instante depois da última mensagem da conversa: a ordem não depende do relógio empatar."""
    last = db.scalar(select(func.max(AgentMessage.created_at)).where(AgentMessage.thread_id == thread_id))
    if last is None or last < now:
        return now
    return last + timedelta(milliseconds=1)


def _assistant_message(db: Session, thread: AgentThread, text: str, now: datetime) -> AgentMessage:
    message = AgentMessage(
        id=str(uuid.uuid4()), thread_id=thread.id, role="assistant", text=text, created_at=_next_moment(db, thread.id, now)
    )
    db.add(message)
    db.flush()
    return message


def _owner_thread(db: Session, conversation: CustomerConversation, now: datetime) -> AgentThread:
    """A conversa do dono desta conversa com o cliente ("WhatsApp · cliente final 1234"); nasce de novo se ele a apagou."""
    thread = db.get(AgentThread, conversation.owner_thread_id) if conversation.owner_thread_id else None
    if thread is not None and thread.workspace_id == conversation.workspace_id:
        return thread
    thread = AgentThread(
        id=str(uuid.uuid4()),
        workspace_id=conversation.workspace_id,
        title=THREAD_TITLE.format(label=customer_label(conversation)),
        created_at=now,
        updated_at=now,
    )
    db.add(thread)
    db.flush()
    conversation.owner_thread_id = thread.id
    return thread


def _supersede(db: Session, conversation: CustomerConversation, inbound: CustomerMessage, message: str) -> None:
    """O cliente escreveu de novo: o cartão que ainda espera responderia a uma mensagem anterior e sai. Só os cartões
    de mensagens mais antigas que esta: o de uma mensagem mais nova (preparada ao mesmo tempo) fica."""
    pending = db.scalars(
        select(MiraAction).where(
            MiraAction.workspace_id == conversation.workspace_id,
            MiraAction.type == ACTION_TYPE,
            MiraAction.status == "pending",
        )
    ).all()
    for action in pending:
        payload = action.payload or {}
        answered = payload.get("customerMessageId")
        older = isinstance(answered, int) and not isinstance(answered, bool) and answered < inbound.id
        if payload.get("conversationId") == conversation.id and older:
            actions.mark_failed(db, action, message)


def _register_card(
    db: Session,
    account: WhatsAppAccount,
    conversation: CustomerConversation,
    inbound: CustomerMessage,
    thread: AgentThread,
    intro: AgentMessage,
    draft: str,
) -> bool:
    from app.services.whatsapp import cloud_api  # aqui: o cliente da Meta é de outro pacote

    heard = inbound.text or ""
    customer_text = f"[áudio] {heard}" if inbound.kind == "audio" else heard
    window = timedelta(hours=settings.whatsapp_customer_service_window_hours)
    closes = conversation.last_customer_message_at + window if conversation.last_customer_message_at else None
    payload = {
        "conversationId": conversation.id,
        "customerMessageId": inbound.id,
        "customerLabel": _card_label(conversation),
        "customerText": untrusted.clean(customer_text, CARD_CUSTOMER_TEXT_MAX),
        "text": draft,
        "channel": CHANNEL,
        "mode": account.mode,
        "windowClosesAt": closes.isoformat() if closes else None,
        # Aprovar agora mandaria de verdade? A tela avisa "Modo simulado" antes de o dono tocar em Enviar.
        "simulated": settings.whatsapp_mock_mode or bool(cloud_api.real_send_blockers(account)),
    }
    try:
        actions.register(
            db,
            conversation.workspace_id,
            thread_id=thread.id,
            message_id=intro.id,
            type=ACTION_TYPE,
            payload=payload,
            level="N2",
            idempotency_key=card_key(inbound.id),
            origin=actions.WHATSAPP_ORIGIN,
        )
    except Exception as exc:  # noqa: BLE001 - tipo recusado, plano, conversa de outra empresa: sem cartão, frase honesta
        logger.warning("whatsapp reply card refused workspace=%s error=%s", conversation.workspace_id, type(exc).__name__)
        return False
    return True


def reply_not_delivered(db: Session, account: WhatsAppAccount, row: CustomerMessage) -> None:
    """A Meta aceitou uma resposta aprovada pelo dono e depois avisou que não entregou (outbox.apply_status chama isto
    quando a saída passa a 'failed'). O dono precisa saber: uma mensagem escrita pelo código entra na conversa dele e o
    cartão deixa de dizer "Resposta enviada" (actions.mark_undelivered). Só o rótulo "cliente final 1234": nunca o
    texto nem o nome do cliente. Só flush, sem commit: roda dentro da transação do portão."""
    wid = account.workspace_id
    if row.workspace_id != wid or row.direction != "out" or not row.action_id:
        return
    conversation = db.get(CustomerConversation, row.conversation_id)
    action = db.get(MiraAction, row.action_id)
    if conversation is None or conversation.workspace_id != wid:
        return
    sentence = NOT_DELIVERED.format(label=customer_label(conversation))
    if action is not None and action.workspace_id == wid:
        actions.mark_undelivered(db, action, sentence)
    now = now_utc()
    thread = _owner_thread(db, conversation, now)
    _assistant_message(db, thread, sentence, now)
    thread.updated_at = now
    db.flush()
    logger.info("whatsapp reply not delivered workspace=%s to=%s", wid, mask_phone(conversation.customer_phone))


def _refresh_notices(db: Session, owner: Account) -> None:
    """O aviso "Um cliente espera sua resposta" nasce (ou se resolve) já, sem esperar a próxima verificação."""
    try:
        watch.check(db, owner)
    except Exception:  # noqa: BLE001 - o aviso volta na próxima verificação; a mensagem já está guardada
        db.rollback()
        logger.exception("whatsapp notice refresh failed workspace=%s", owner.workspace_id)
