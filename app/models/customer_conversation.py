"""As conversas da empresa com os clientes dela (migração 0027), por canal. Hoje só o WhatsApp.

O texto do cliente é dado de fora, nunca ordem (app/services/business/untrusted.py), e mora só aqui e no conteúdo do
cartão de resposta: nunca no texto da conversa do dono, nos recibos, nos títulos nem nos avisos. Lá o cliente aparece
só como "cliente final 1234" (app/services/whatsapp/accounts.customer_label). Tudo sai com a conta e vai no arquivo de
dados do dono (a empresa é a controladora desses dados; a Luvela, a operadora).
"""

from datetime import datetime

from sqlalchemy import Boolean, CheckConstraint, ForeignKey, Index, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.core.types import UTCDateTime
from app.utils.datetime_utils import now_utc

CHANNELS = ("whatsapp",)
MESSAGE_DIRECTIONS = ("in", "out")
# customer: o cliente final; luvela: o que a Luvela mandou (sempre com o ok do dono, nesta fase); owner: o dono.
MESSAGE_SENDERS = ("customer", "luvela", "owner")
MESSAGE_KINDS = ("text", "audio", "template", "other")
# messages: o campo normal do webhook; standby: chegou enquanto o agente de IA da Meta atendia; api: saiu pela Cloud API.
MESSAGE_ROUTES = ("messages", "standby", "api")
# received: entrada; sending: saída antes da resposta da Meta; simulated: modo simulado, não saiu de verdade;
# accepted: a Meta aceitou; sent / delivered / read: o que a Meta confirmou depois; failed: não saiu.
MESSAGE_STATUSES = ("received", "sending", "simulated", "accepted", "sent", "delivered", "read", "failed")


def _in(column: str, values: tuple[str, ...]) -> str:
    joined = ", ".join(f"'{v}'" for v in values)
    return f"{column} IN ({joined})"


class CustomerConversation(Base):
    """Uma conversa por empresa, canal e telefone do cliente (o wa_id da Meta, só dígitos)."""

    __tablename__ = "customer_conversations"
    __table_args__ = (
        UniqueConstraint(
            "workspace_id", "channel", "customer_phone", name="uq_customer_conversations_workspace_channel_phone"
        ),
        CheckConstraint(_in("channel", CHANNELS), name="ck_customer_conversations_channel"),
        Index("ix_customer_conversations_workspace_updated", "workspace_id", "updated_at"),
        {"sqlite_autoincrement": True},
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    workspace_id: Mapped[int] = mapped_column(
        ForeignKey("workspaces.id", name="fk_customer_conversations_workspace_id_workspaces"), nullable=False
    )
    whatsapp_account_id: Mapped[int] = mapped_column(
        ForeignKey("whatsapp_accounts.id", name="fk_customer_conversations_whatsapp_account_id_whatsapp_accounts"),
        nullable=False,
    )
    channel: Mapped[str] = mapped_column(String(20), nullable=False, default="whatsapp", server_default="whatsapp")
    customer_phone: Mapped[str] = mapped_column(String(32), nullable=False)
    customer_name: Mapped[str | None] = mapped_column(String(80), nullable=True)  # o nome do perfil, já limpo
    # A conversa do dono onde ficam os cartões desta conversa ("WhatsApp · cliente final 1234").
    owner_thread_id: Mapped[str | None] = mapped_column(
        ForeignKey(
            "agent_threads.id", ondelete="SET NULL", name="fk_customer_conversations_owner_thread_id_agent_threads"
        ),
        nullable=True,
    )
    # A janela de 24 horas conta daqui (o horário da Meta da última mensagem do cliente).
    last_customer_message_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)
    last_standby_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False, default=now_utc)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False, default=now_utc, onupdate=now_utc)


class CustomerMessage(Base):
    """Uma mensagem de uma conversa com cliente, de entrada ou de saída. Áudio guarda só a transcrição, nunca o som."""

    __tablename__ = "customer_messages"
    __table_args__ = (
        UniqueConstraint("provider_message_id", name="uq_customer_messages_provider_message_id"),
        UniqueConstraint("action_id", name="uq_customer_messages_action_id"),
        CheckConstraint(_in("direction", MESSAGE_DIRECTIONS), name="ck_customer_messages_direction"),
        CheckConstraint(_in("sender", MESSAGE_SENDERS), name="ck_customer_messages_sender"),
        CheckConstraint(_in("kind", MESSAGE_KINDS), name="ck_customer_messages_kind"),
        CheckConstraint(_in("route", MESSAGE_ROUTES), name="ck_customer_messages_route"),
        CheckConstraint(_in("status", MESSAGE_STATUSES), name="ck_customer_messages_status"),
        CheckConstraint(
            "(direction = 'in' AND sender = 'customer') OR (direction = 'out' AND sender IN ('luvela', 'owner'))",
            name="ck_customer_messages_direction_sender",
        ),
        Index("ix_customer_messages_conversation_created", "conversation_id", "created_at"),
        Index("ix_customer_messages_workspace_direction_created", "workspace_id", "direction", "created_at"),
        {"sqlite_autoincrement": True},
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    workspace_id: Mapped[int] = mapped_column(
        ForeignKey("workspaces.id", name="fk_customer_messages_workspace_id_workspaces"), nullable=False
    )
    conversation_id: Mapped[int] = mapped_column(
        ForeignKey(
            "customer_conversations.id",
            ondelete="CASCADE",
            name="fk_customer_messages_conversation_id_customer_conversations",
        ),
        nullable=False,
    )
    direction: Mapped[str] = mapped_column(String(3), nullable=False)
    sender: Mapped[str] = mapped_column(String(10), nullable=False)
    kind: Mapped[str] = mapped_column(String(10), nullable=False)
    route: Mapped[str] = mapped_column(String(10), nullable=False)
    text: Mapped[str | None] = mapped_column(Text, nullable=True)
    media_seconds: Mapped[int | None] = mapped_column(Integer, nullable=True)
    template_name: Mapped[str | None] = mapped_column(String(80), nullable=True)
    provider_message_id: Mapped[str | None] = mapped_column(String(160), nullable=True)  # o wamid da Meta
    status: Mapped[str] = mapped_column(String(12), nullable=False)
    status_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)
    error_code: Mapped[str | None] = mapped_column(String(40), nullable=True)
    # O que a Meta disse sobre a cobrança desta mensagem (pricing.billable e pricing.category), quando disse.
    billable: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    pricing_category: Mapped[str | None] = mapped_column(String(40), nullable=True)
    # O cartão que o dono aprovou para esta saída: um cartão, uma mensagem.
    action_id: Mapped[str | None] = mapped_column(
        ForeignKey("mira_actions.id", ondelete="SET NULL", name="fk_customer_messages_action_id_mira_actions"),
        nullable=True,
    )
    # O número da EMPRESA que recebeu ou mandou esta mensagem (o phone_number_id da Meta, migração 0028). A Luvela se
    # apresenta como IA na primeira resposta que sai de verdade de cada número, então a conta é por número.
    phone_number_id: Mapped[str | None] = mapped_column(String(40), nullable=True)
    # Entrada: quando o passo do dono (cartão, nota ou aviso do standby) terminou. Nulo quer dizer "guardada, mas o
    # dono ainda não soube": o reprocessamento continua daí, sem guardar, contar nem ouvir de novo. Saída: sempre nulo.
    owner_notified_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False, default=now_utc)
