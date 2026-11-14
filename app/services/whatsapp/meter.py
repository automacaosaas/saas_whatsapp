"""O medidor de mensagens por empresa e por canal (fatia H1.08 do plano mestre).

- `message_usage_daily`: uma linha por empresa, dia (o calendário de São Paulo) e canal, com contadores que só somam.
  Recebidas, enviadas (de verdade ou simuladas), modelos, entregues, lidas, falhas, cobradas e grátis pela Meta.
- "Clientes atendidos no mês": telefones distintos que receberam pelo menos uma mensagem da Luvela pela API no mês de
  São Paulo, com a entrega confirmada pelo WhatsApp (status 'delivered' ou 'read'). Simuladas, falhas, mensagens do
  dono e o número de teste (a não ser com include_test) não contam.

Nenhuma função faz commit: quem chama decide. Os contadores sobem com um UPDATE "col = col + n" no banco, então dois
pedidos ao mesmo tempo nunca perdem uma soma.
"""

import re
from datetime import date, datetime

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.models.customer_conversation import CHANNELS, CustomerConversation, CustomerMessage
from app.models.message_usage import MessageUsageDaily
from app.models.whatsapp_account import WhatsAppAccount
from app.services.business import quota
from app.services.business.insert_once import insert_once
from app.utils.datetime_utils import UTC, now_utc, to_utc

TIMEZONE = quota.TIMEZONE  # America/Sao_Paulo
SERVED_STATUSES = ("delivered", "read")
# Nome no relatório -> coluna em message_usage_daily.
COUNTERS: dict[str, str] = {
    "received": "received_count",
    "sent": "sent_count",
    "simulated": "simulated_count",
    "templates": "template_count",
    "delivered": "delivered_count",
    "read": "read_count",
    "failed": "failed_count",
    "billable": "billable_count",
    "free": "free_count",
}
_MONTH = re.compile(r"(\d{4})-(0[1-9]|1[0-2])")


def sao_paulo_day(at: datetime) -> date:
    """O dia do calendário de São Paulo de um instante (com fuso)."""
    if at.tzinfo is None:
        raise ValueError("data sem fuso horário")
    return to_utc(at).astimezone(TIMEZONE).date()


def _check_channel(channel: str) -> None:
    if channel not in CHANNELS:
        raise ValueError(f"canal inválido: {channel!r}")


def _bump(db: Session, workspace_id: int, channel: str, at: datetime, amounts: dict[str, int]) -> None:
    _check_channel(channel)
    for name, amount in amounts.items():
        if not isinstance(amount, int) or isinstance(amount, bool) or amount < 0:
            raise ValueError(f"{name} precisa ser um inteiro, zero ou mais")
    amounts = {name: amount for name, amount in amounts.items() if amount}
    if not amounts:
        return
    day = sao_paulo_day(at)
    moment = now_utc()
    insert_once(
        db,
        MessageUsageDaily,
        {"workspace_id": workspace_id, "day": day, "channel": channel, "updated_at": moment},
        ["workspace_id", "day", "channel"],
    )
    values = {
        COUNTERS[name]: getattr(MessageUsageDaily, COUNTERS[name]) + amount for name, amount in amounts.items()
    }
    db.execute(
        update(MessageUsageDaily)
        .where(
            MessageUsageDaily.workspace_id == workspace_id,
            MessageUsageDaily.day == day,
            MessageUsageDaily.channel == channel,
        )
        .values(**values, updated_at=moment)
        .execution_options(synchronize_session=False)
    )


def record_received(db: Session, workspace_id: int, channel: str, *, at: datetime) -> None:
    _bump(db, workspace_id, channel, at, {"received": 1})


def record_sent(
    db: Session, workspace_id: int, channel: str, *, simulated: bool, template: bool = False, at: datetime
) -> None:
    """Uma mensagem que a Luvela mandou (simulada conta à parte, nunca como enviada)."""
    amounts = {"simulated": 1} if simulated else {"sent": 1}
    if template:
        amounts["templates"] = 1
    _bump(db, workspace_id, channel, at, amounts)


def record_status(
    db: Session,
    workspace_id: int,
    channel: str,
    *,
    delivered: int = 0,
    read: int = 0,
    failed: int = 0,
    billable: int = 0,
    free: int = 0,
    at: datetime,
) -> None:
    _bump(
        db, workspace_id, channel, at,
        {"delivered": delivered, "read": read, "failed": failed, "billable": billable, "free": free},
    )


def parse_month(month: str | None, *, now: datetime | None = None) -> str:
    """'AAAA-MM' (o mês de São Paulo); sem mês, o de agora."""
    period = month or quota.period_for(now)
    if not _MONTH.fullmatch(period):
        raise ValueError("use o mês no formato AAAA-MM")
    return period


def month_days(month: str) -> tuple[date, date]:
    """O primeiro dia do mês e o primeiro do mês seguinte (calendário de São Paulo)."""
    year, number = int(month[:4]), int(month[5:7])
    first = date(year, number, 1)
    following = date(year + 1, 1, 1) if number == 12 else date(year, number + 1, 1)
    return first, following


def month_bounds_utc(month: str) -> tuple[datetime, datetime]:
    """O começo e o fim (exclusivo) do mês de São Paulo, em UTC."""
    first, following = month_days(month)
    start = datetime(first.year, first.month, first.day, tzinfo=TIMEZONE).astimezone(UTC)
    end = datetime(following.year, following.month, following.day, tzinfo=TIMEZONE).astimezone(UTC)
    return start, end


def monthly_usage(db: Session, workspace_id: int, *, month: str | None = None, channel: str = "whatsapp") -> dict:
    """A soma do mês: received, sent, simulated, templates, delivered, read, failed, billable e free."""
    _check_channel(channel)
    first, following = month_days(parse_month(month))
    columns = [func.coalesce(func.sum(getattr(MessageUsageDaily, column)), 0) for column in COUNTERS.values()]
    row = db.execute(
        select(*columns).where(
            MessageUsageDaily.workspace_id == workspace_id,
            MessageUsageDaily.channel == channel,
            MessageUsageDaily.day >= first,
            MessageUsageDaily.day < following,
        )
    ).one()
    return {name: int(value) for name, value in zip(COUNTERS, row)}


def customers_served(
    db: Session,
    workspace_id: int,
    *,
    month: str | None = None,
    channel: str = "whatsapp",
    include_test: bool = False,
    now: datetime | None = None,
) -> int:
    """Clientes atendidos no mês: telefones distintos com pelo menos uma mensagem da Luvela pela API entregue (ou lida)
    no mês de São Paulo. O número de teste só conta com include_test."""
    _check_channel(channel)
    start, end = month_bounds_utc(parse_month(month, now=now))
    statement = (
        select(func.count(func.distinct(CustomerConversation.customer_phone)))
        .select_from(CustomerMessage)
        .join(CustomerConversation, CustomerConversation.id == CustomerMessage.conversation_id)
        .join(WhatsAppAccount, WhatsAppAccount.id == CustomerConversation.whatsapp_account_id)
        .where(
            CustomerMessage.workspace_id == workspace_id,
            CustomerConversation.workspace_id == workspace_id,
            WhatsAppAccount.workspace_id == workspace_id,
            CustomerConversation.channel == channel,
            CustomerMessage.direction == "out",
            CustomerMessage.sender == "luvela",
            CustomerMessage.route == "api",
            CustomerMessage.status.in_(SERVED_STATUSES),
            CustomerMessage.created_at >= start,
            CustomerMessage.created_at < end,
        )
    )
    if not include_test:
        statement = statement.where(WhatsAppAccount.mode != "test")
    return int(db.scalar(statement) or 0)


def report(db: Session, workspace_id: int, *, month: str | None = None, include_test: bool = False) -> dict:
    """Contadores do mês e clientes atendidos, só números (para o script scripts/whatsapp_usage.py)."""
    period = parse_month(month)
    return {
        "workspaceId": workspace_id,
        "month": period,
        "channel": "whatsapp",
        "includeTest": include_test,
        "counters": monthly_usage(db, workspace_id, month=period),
        "customersServed": customers_served(db, workspace_id, month=period, include_test=include_test),
    }
