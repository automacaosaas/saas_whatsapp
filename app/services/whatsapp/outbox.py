"""A saída do WhatsApp por empresa: o que a Luvela manda a um cliente final, depois do ok do dono.

- Texto livre só dentro da janela de 24 horas, contada da última mensagem do cliente. Fora dela, só um modelo
  aprovado pela Meta (`send_template`).
- Cada envio vira uma linha em `customer_messages` (direção 'out', remetente 'luvela', rota 'api'), com a ação de
  origem. A mesma ação nunca manda duas vezes.
- O recibo diz o que aconteceu de verdade: "Modo simulado" quando nada saiu; "enviada" quando a Meta aceitou. A entrega
  só é registrada quando o status do WhatsApp chega (`apply_status`). Nenhum recibo traz o nome nem o texto do cliente.
- Cada linha que sai guarda o número da empresa que mandou (`phone_number_id`): a apresentação da Luvela como IA vale
  por número.
- Na hora de mandar de verdade, o cartão que o dono aprovou ainda tem de dizer a verdade (`_check_real_reply`): um
  cartão que avisava "Modo simulado" não sai, e a primeira resposta que chega ao cliente por um número não sai sem a
  frase de que a Luvela é uma IA. O cartão fica "Não deu"; o texto que o dono aprovou nunca é reescrito.
- Os status da Meta só andam para a frente (aceita < enviada < entregue < lida; falha encerra) e só valem para as
  mensagens da empresa dona do número que mandou o status. Cada mudança é um UPDATE condicional no banco, e o medidor
  só conta o que esse UPDATE mudou de fato: dois status da mesma mensagem processados ao mesmo tempo nunca andam para
  trás nem contam duas vezes. Quando uma resposta de um cartão falha, o dono recebe um aviso na conversa dele.

Nenhuma função faz commit: quem chama (o executor do cartão) decide. Um WhatsAppError do cliente sobe para quem
chamou, sem deixar linha para trás.
"""

import logging
from dataclasses import dataclass
from datetime import datetime, timedelta

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.logging import mask_phone
from app.models.customer_conversation import CustomerConversation, CustomerMessage
from app.models.whatsapp_account import WhatsAppAccount
from app.services.whatsapp import meter
from app.services.whatsapp.cloud_api import TEXT_MAX, CloudApiClient, WhatsAppError, real_send_blockers
from app.utils.datetime_utils import UTC, now_utc, to_utc

logger = logging.getLogger(__name__)

CHANNEL = "whatsapp"
WINDOW_CLOSED = (
    "A janela de 24 horas com esse cliente fechou. Fora dela o WhatsApp só aceita um modelo aprovado pela Meta. "
    "Responda pelo seu celular."
)
NOT_CONFIGURED = "O WhatsApp desta empresa não está ligado para envio."
CONVERSATION_GONE = "Não achei essa conversa."
SEND_UNCERTAIN = "Esse envio ficou sem confirmação. Confira no seu celular antes de mandar de novo."
TEXT_UNUSABLE = "Essa resposta está vazia ou passou do tamanho que o WhatsApp aceita. Responda pelo celular."
# O cartão foi preparado com o envio simulado (ele avisava "nada sai de verdade") e o envio de verdade foi ligado depois.
MODE_CHANGED = "Este cartão dizia que nada sairia de verdade, e agora sairia. Responda pelo celular."
# A resposta foi preparada sem a frase de que a Luvela é uma IA e, até a hora de mandar, a apresentação deixou de valer
# (a empresa passou a atender por outro número, ou a resposta que se apresentava não foi entregue).
NEEDS_INTRODUCTION = "Essa resposta sairia sem eu avisar o cliente de que sou uma IA. Responda pelo celular."

# A ordem dos status de uma mensagem que saiu. 'failed' encerra e fica fora da escada.
STATUS_RANK = {"sending": 0, "simulated": 0, "accepted": 1, "sent": 2, "delivered": 3, "read": 4}
META_STATUSES = ("sent", "delivered", "read", "failed")


class SendRefused(Exception):
    """O envio não pode sair. A mensagem, em pt-BR, é para o dono."""


@dataclass(frozen=True)
class SendResult:
    customer_message_id: int
    simulated: bool
    receipt: str


def window_open(conversation: CustomerConversation, now: datetime) -> bool:
    """A janela de atendimento (24 horas desde a última mensagem do cliente) ainda está aberta? O antigo
    WHATSAPP_ALLOW_FREEFORM_OUTSIDE_WINDOW não vale aqui: a regra é da Meta."""
    last = conversation.last_customer_message_at
    if last is None:
        return False
    return to_utc(last) + timedelta(hours=settings.whatsapp_customer_service_window_hours) > to_utc(now)


def _label(conversation: CustomerConversation) -> str:
    from app.services.whatsapp import accounts

    return accounts.customer_label(conversation.customer_phone)


def _receipt(conversation: CustomerConversation, account: WhatsAppAccount, *, simulated: bool, template: bool) -> str:
    label = _label(conversation)
    what = "o modelo" if template else "a resposta"
    done = "Modelo enviado" if template else "Resposta enviada"
    if simulated:
        return f"Modo simulado: {what} para {label} não saiu de verdade."
    if account.mode == "test":
        return f"{done} para {label} pelo número de teste."
    return f"{done} para {label} pelo WhatsApp."


def _conversation(db: Session, workspace_id: int, conversation_id: int) -> CustomerConversation:
    conversation = db.get(CustomerConversation, conversation_id)
    if conversation is None or conversation.workspace_id != workspace_id:
        raise SendRefused(CONVERSATION_GONE)
    return conversation


def _account(db: Session, workspace_id: int, conversation: CustomerConversation) -> WhatsAppAccount:
    account = db.get(WhatsAppAccount, conversation.whatsapp_account_id)
    if account is None or account.workspace_id != workspace_id or account.status != "active":
        raise SendRefused(NOT_CONFIGURED)
    return account


def _previous(
    db: Session, workspace_id: int, conversation: CustomerConversation, action_id: str | None
) -> SendResult | None:
    """O envio que esta ação já fez, se fez (a mesma ação nunca manda duas vezes)."""
    if not action_id:
        return None
    row = db.scalar(select(CustomerMessage).where(CustomerMessage.action_id == action_id))
    if row is None:
        return None
    if row.workspace_id != workspace_id or row.conversation_id != conversation.id:
        raise SendRefused(CONVERSATION_GONE)
    if row.status == "sending":
        raise SendRefused(SEND_UNCERTAIN)
    account = db.get(WhatsAppAccount, conversation.whatsapp_account_id)
    simulated = row.status == "simulated"
    receipt = _receipt(conversation, account, simulated=simulated, template=row.kind == "template")
    return SendResult(customer_message_id=row.id, simulated=simulated, receipt=receipt)


def _client(account: WhatsAppAccount) -> CloudApiClient:
    client = CloudApiClient(account)
    if not client.simulated:
        blockers = real_send_blockers(account)
        if blockers:
            logger.warning("WhatsApp outbox refused workspace=%s reasons=%s", account.workspace_id, ",".join(blockers))
            raise SendRefused(NOT_CONFIGURED)
    return client


def _deliver(
    db: Session,
    *,
    conversation: CustomerConversation,
    account: WhatsAppAccount,
    client: CloudApiClient,
    row: CustomerMessage,
    send,
    template: bool,
    moment: datetime,
) -> SendResult:
    """Grava a linha 'sending', chama a Meta (ou o simulado) e anota o resultado. Erro do cliente: a linha sai e o erro
    sobe."""
    db.add(row)
    db.flush()
    try:
        ack = send()
    except WhatsAppError:
        db.delete(row)
        db.flush()
        raise
    row.provider_message_id = ack.provider_message_id
    row.status = "simulated" if ack.simulated else "accepted"
    row.status_at = moment
    meter.record_sent(db, conversation.workspace_id, CHANNEL, simulated=ack.simulated, template=template, at=moment)
    db.flush()
    logger.info(
        "WhatsApp outbox %s workspace=%s to=%s kind=%s",
        row.status, conversation.workspace_id, mask_phone(conversation.customer_phone), row.kind,
    )
    receipt = _receipt(conversation, account, simulated=ack.simulated, template=template)
    return SendResult(customer_message_id=row.id, simulated=ack.simulated, receipt=receipt)


def _check_real_reply(
    db: Session, conversation: CustomerConversation, account: WhatsAppAccount, text: str, card_said_simulated: bool
) -> None:
    """Só quando a resposta vai sair de verdade: o cartão que o dono aprovou ainda diz a verdade?

    - Ele avisava "Modo simulado: ao enviar, nada sai de verdade" (foi preparado antes de o envio de verdade ser
      ligado): não sai. O dono tocou em Enviar achando que nada chegaria ao cliente.
    - O texto não começa pela frase de que a Luvela é uma IA e ela ainda não se apresentou a esse cliente por este
      número (o número mudou, ou a resposta que se apresentava não foi entregue, depois de o cartão ser preparado):
      não sai. A primeira mensagem que o cliente recebe da Luvela sempre diz que ela é uma IA.

    Nos dois casos o cartão fica "Não deu" com a frase para o dono. Acrescentar a frase aqui mandaria um texto que o
    dono não aprovou."""
    from app.services.business import customer_inbox  # aqui: a caixa de entrada usa este módulo

    if card_said_simulated:
        logger.warning("WhatsApp outbox refused workspace=%s reason=card_said_simulated", conversation.workspace_id)
        raise SendRefused(MODE_CHANGED)
    if not customer_inbox.introduces_luvela(text) and not customer_inbox.said_hello(db, conversation, account):
        logger.warning("WhatsApp outbox refused workspace=%s reason=needs_introduction", conversation.workspace_id)
        raise SendRefused(NEEDS_INTRODUCTION)


def send_reply(
    db: Session,
    *,
    workspace_id: int,
    conversation_id: int,
    text: str,
    action_id: str,
    now: datetime | None = None,
    card_said_simulated: bool = False,
) -> SendResult:
    """Manda o texto aprovado pelo dono ao cliente da conversa, dentro da janela de 24 horas. `card_said_simulated`: o
    cartão que o dono aprovou avisava que nada sairia de verdade (o `simulated` que o cartão guardou ao nascer)."""
    moment = to_utc(now or now_utc())
    conversation = _conversation(db, workspace_id, conversation_id)
    previous = _previous(db, workspace_id, conversation, action_id)
    if previous is not None:
        return previous
    account = _account(db, workspace_id, conversation)
    if not window_open(conversation, moment):
        raise SendRefused(WINDOW_CLOSED)
    if not text.strip() or len(text) > TEXT_MAX:
        raise SendRefused(TEXT_UNUSABLE)  # antes de qualquer linha ou chamada: a Meta recusaria
    client = _client(account)
    if not client.simulated:
        _check_real_reply(db, conversation, account, text, card_said_simulated)
    row = CustomerMessage(
        workspace_id=workspace_id,
        conversation_id=conversation.id,
        direction="out",
        sender="luvela",
        kind="text",
        route="api",
        text=text,
        status="sending",
        action_id=action_id,
        phone_number_id=account.phone_number_id,
        created_at=moment,
    )
    return _deliver(
        db, conversation=conversation, account=account, client=client, row=row, template=False, moment=moment,
        send=lambda: client.send_text(conversation.customer_phone, text),
    )


def send_template(
    db: Session,
    *,
    workspace_id: int,
    conversation_id: int,
    template_name: str,
    language: str,
    components: list | None = None,
    action_id: str | None = None,
    now: datetime | None = None,
) -> SendResult:
    """Manda um modelo aprovado pela Meta: o único jeito de falar com o cliente fora da janela de 24 horas."""
    moment = to_utc(now or now_utc())
    conversation = _conversation(db, workspace_id, conversation_id)
    previous = _previous(db, workspace_id, conversation, action_id)
    if previous is not None:
        return previous
    account = _account(db, workspace_id, conversation)
    client = _client(account)
    row = CustomerMessage(
        workspace_id=workspace_id,
        conversation_id=conversation.id,
        direction="out",
        sender="luvela",
        kind="template",
        route="api",
        text=f"[modelo {template_name}]",
        template_name=template_name[:80],
        status="sending",
        action_id=action_id,
        phone_number_id=account.phone_number_id,
        created_at=moment,
    )
    return _deliver(
        db, conversation=conversation, account=account, client=client, row=row, template=True, moment=moment,
        send=lambda: client.send_template(conversation.customer_phone, template_name, language, components),
    )


def _status_time(status: dict) -> datetime:
    """O horário do status (segundos Unix, como texto), ou agora quando falta ou não faz sentido."""
    raw = status.get("timestamp")
    try:
        moment = datetime.fromtimestamp(int(str(raw)), tz=UTC)
    except (TypeError, ValueError, OverflowError, OSError):
        return now_utc()
    return min(moment, now_utc())


def _update_if(db: Session, row_id: int, condition, **values) -> bool:
    """Um UPDATE da linha só se a condição ainda vale no banco. Devolve se mudou: é isso que decide o que conta no
    medidor, não o que esta sessão leu antes (outro status da mesma mensagem pode ter chegado no meio)."""
    result = db.execute(
        update(CustomerMessage)
        .where(CustomerMessage.id == row_id, condition)
        .values(**values)
        .execution_options(synchronize_session=False)
    )
    return result.rowcount == 1


def _forward_steps(new_status: str) -> list[tuple[tuple[str, ...], int, int]]:
    """De onde o status novo pode vir, em grupos do mais baixo ao mais alto, com o que cada grupo conta (entregue,
    lida). 'read' sobre uma linha ainda não entregue conta entregue e lida; sobre 'delivered', só lida. Tentar do mais
    baixo ao mais alto nunca perde a linha: ela só anda para cima."""
    new_rank = STATUS_RANK[new_status]
    steps: dict[tuple[int, int], list[str]] = {}
    for old, old_rank in STATUS_RANK.items():  # o dicionário já está do mais baixo ao mais alto
        if old_rank >= new_rank:
            continue
        delivered = int(old_rank < STATUS_RANK["delivered"] <= new_rank)
        read = int(old_rank < STATUS_RANK["read"] <= new_rank)
        steps.setdefault((delivered, read), []).append(old)
    return [(tuple(olds), delivered, read) for (delivered, read), olds in steps.items()]


def _move_forward(db: Session, row_id: int, new_status: str, moment: datetime, counts: dict[str, int]) -> None:
    for olds, delivered, read in _forward_steps(new_status):
        if _update_if(db, row_id, CustomerMessage.status.in_(olds), status=new_status, status_at=moment):
            counts["delivered"], counts["read"] = delivered, read
            return


def _apply_pricing(db: Session, row_id: int, pricing: object, counts: dict[str, int]) -> None:
    """Cobrada ou grátis e a categoria, só na primeira vez (só quando ainda estão vazias no banco)."""
    if not isinstance(pricing, dict):
        return
    billable = pricing.get("billable")
    if isinstance(billable, bool) and _update_if(db, row_id, CustomerMessage.billable.is_(None), billable=billable):
        counts["billable" if billable else "free"] = 1
    category = pricing.get("category")
    if isinstance(category, str) and category:
        _update_if(db, row_id, CustomerMessage.pricing_category.is_(None), pricing_category=category[:40])


def apply_status(db: Session, account: WhatsAppAccount, status: dict) -> bool:
    """Aplica um status da Meta à mensagem que a Luvela mandou por esta conta. Outra empresa, id desconhecido ou status
    estranho: devolve False e não muda nada. Os status só andam para a frente; uma falha encerra.

    Quando ESTE UPDATE leva a resposta de um cartão para 'failed', o dono recebe o aviso de que não foi entregue, na
    mesma transação (quem chama faz o commit; um status repetido ou reprocessado não acha mais nada para mudar e não
    avisa de novo)."""
    message_id = status.get("id")
    new_status = status.get("status")
    if not isinstance(message_id, str) or not message_id or new_status not in META_STATUSES:
        return False
    row = db.scalar(
        select(CustomerMessage).where(
            CustomerMessage.provider_message_id == message_id,
            CustomerMessage.workspace_id == account.workspace_id,
            CustomerMessage.direction == "out",
        )
    )
    if row is None:
        return False
    db.flush()
    row_id, action_id = row.id, row.action_id
    moment = _status_time(status)
    counts = {"delivered": 0, "read": 0, "failed": 0, "billable": 0, "free": 0}

    failed_now = False
    if new_status == "failed":
        failed_now = _update_if(
            db, row_id, CustomerMessage.status != "failed",
            status="failed", status_at=moment, error_code=_error_code(status),
        )
        counts["failed"] = int(failed_now)
    else:
        _move_forward(db, row_id, new_status, moment, counts)
    _apply_pricing(db, row_id, status.get("pricing"), counts)
    db.expire(row)  # o que esta sessão leu antes pode estar velho; a próxima leitura vem do banco

    if any(counts.values()):
        meter.record_status(db, account.workspace_id, CHANNEL, at=moment, **counts)
    if failed_now and action_id:
        from app.services.business import customer_inbox

        customer_inbox.reply_not_delivered(db, account, row)
    db.flush()
    return True


def _error_code(status: dict) -> str | None:
    """Só o código do primeiro erro da Meta (o título e os detalhes não ficam)."""
    errors = status.get("errors")
    if isinstance(errors, list) and errors and isinstance(errors[0], dict):
        code = errors[0].get("code")
        if isinstance(code, (int, str)) and not isinstance(code, bool):
            return str(code)[:40]
    return None
