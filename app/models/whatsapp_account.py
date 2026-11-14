"""O WhatsApp de cada empresa (migração 0027): o número ligado a ela e cada aviso da Meta guardado uma vez só.

- `whatsapp_accounts`: um número (o `phone_number_id` da Meta) por empresa, e cada número numa empresa só. O webhook
  acha a empresa por ele (`metadata.phone_number_id`), nunca pelo texto da mensagem. Nenhum token fica aqui: na fase do
  número de teste a credencial vem do .env (`credential_source = 'env'`) e só vale para o número igual ao do .env.
- `whatsapp_events`: o que o webhook recebeu, um por id da Meta (`dedupe_key`), para responder 200 na hora e processar
  depois sem fazer nada duas vezes (a Meta reenvia por até 7 dias). Número desconhecido ou desligado fica `ignored`, sem
  empresa e sem conteúdo (só os ids). Depois de processado, o conteúdo sai (`payload` só com o id e o tipo): o texto do
  cliente mora em `customer_messages`, que sai com a conta.
"""

from datetime import datetime
from typing import Any

from sqlalchemy import JSON, CheckConstraint, ForeignKey, Index, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.core.types import UTCDateTime
from app.utils.datetime_utils import now_utc

# test: o número de teste da Meta; live: o número de verdade da empresa (depois do Embedded Signup).
WHATSAPP_ACCOUNT_MODES = ("test", "live")
# De onde vem o token do número. Por enquanto só do .env (WHATSAPP_ACCESS_TOKEN), e só para o número do .env.
CREDENTIAL_SOURCES = ("env",)
WHATSAPP_ACCOUNT_STATUSES = ("active", "disabled")
EVENT_KINDS = ("message", "status", "other")
# pending: guardado, esperando; processing: um trabalhador pegou; done: entregue à caixa de entrada ou ao envio;
# ignored: número desconhecido, desligado ou campo que não usamos (nunca processado); failed: deu erro (só o nome dele).
EVENT_STATES = ("pending", "processing", "done", "ignored", "failed")


def _in(column: str, values: tuple[str, ...]) -> str:
    joined = ", ".join(f"'{v}'" for v in values)
    return f"{column} IN ({joined})"


class WhatsAppAccount(Base):
    """O número de WhatsApp de uma empresa. Ligar e desligar é pelo script da equipe
    (scripts/whatsapp_bind_test_number.py); desligado, o webhook ignora o que chega para ele e nada sai por ele."""

    __tablename__ = "whatsapp_accounts"
    __table_args__ = (
        UniqueConstraint("phone_number_id", name="uq_whatsapp_accounts_phone_number_id"),
        UniqueConstraint("workspace_id", name="uq_whatsapp_accounts_workspace_id"),
        CheckConstraint(_in("mode", WHATSAPP_ACCOUNT_MODES), name="ck_whatsapp_accounts_mode"),
        CheckConstraint(_in("credential_source", CREDENTIAL_SOURCES), name="ck_whatsapp_accounts_credential_source"),
        CheckConstraint(_in("status", WHATSAPP_ACCOUNT_STATUSES), name="ck_whatsapp_accounts_status"),
        CheckConstraint("TRIM(phone_number_id) <> ''", name="ck_whatsapp_accounts_phone_number_id_not_blank"),
        {"sqlite_autoincrement": True},
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    workspace_id: Mapped[int] = mapped_column(
        ForeignKey("workspaces.id", name="fk_whatsapp_accounts_workspace_id_workspaces"), nullable=False
    )
    phone_number_id: Mapped[str] = mapped_column(String(40), nullable=False)
    waba_id: Mapped[str | None] = mapped_column(String(40), nullable=True)
    # Só os 4 últimos dígitos do número que aparece para o cliente (metadata.display_phone_number), para o painel.
    display_phone_last4: Mapped[str | None] = mapped_column(String(4), nullable=True)
    mode: Mapped[str] = mapped_column(String(10), nullable=False, default="test", server_default="test")
    credential_source: Mapped[str] = mapped_column(String(10), nullable=False, default="env", server_default="env")
    status: Mapped[str] = mapped_column(String(12), nullable=False, default="active", server_default="active")
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False, default=now_utc)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False, default=now_utc, onupdate=now_utc)


class WhatsAppEvent(Base):
    """Um aviso da Meta (uma mensagem ou um status), guardado uma vez pela chave dos ids dela."""

    __tablename__ = "whatsapp_events"
    __table_args__ = (
        UniqueConstraint("dedupe_key", name="uq_whatsapp_events_dedupe_key"),
        CheckConstraint(_in("kind", EVENT_KINDS), name="ck_whatsapp_events_kind"),
        CheckConstraint(_in("state", EVENT_STATES), name="ck_whatsapp_events_state"),
        Index("ix_whatsapp_events_state_received", "state", "received_at"),
        Index("ix_whatsapp_events_workspace_id", "workspace_id"),
        {"sqlite_autoincrement": True},
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    # "message:<wamid>", "status:<wamid>:<status>" ou "other:<sha256 do change>".
    dedupe_key: Mapped[str] = mapped_column(String(160), nullable=False)
    field: Mapped[str] = mapped_column(String(40), nullable=False)  # messages, standby ou o campo que não usamos
    kind: Mapped[str] = mapped_column(String(10), nullable=False)
    state: Mapped[str] = mapped_column(String(12), nullable=False, default="pending", server_default="pending")
    phone_number_id: Mapped[str | None] = mapped_column(String(40), nullable=True)
    whatsapp_account_id: Mapped[int | None] = mapped_column(
        ForeignKey(
            "whatsapp_accounts.id", ondelete="SET NULL", name="fk_whatsapp_events_whatsapp_account_id_whatsapp_accounts"
        ),
        nullable=True,
    )
    workspace_id: Mapped[int | None] = mapped_column(
        ForeignKey("workspaces.id", name="fk_whatsapp_events_workspace_id_workspaces"), nullable=True
    )
    payload: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    error: Mapped[str | None] = mapped_column(String(80), nullable=True)  # código ou nome da exceção, nunca o texto
    # Quantas vezes um trabalhador pegou o aviso (migração 0028). Erro passageiro volta para pending até o limite do
    # portão (app/services/whatsapp/gate.py, MAX_ATTEMPTS); passou dele, fica failed.
    attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    # Quando foi de pending para processing da última vez: preso em processing por muito tempo, volta para a fila.
    claimed_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)
    received_at: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False, default=now_utc)
    processed_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)
