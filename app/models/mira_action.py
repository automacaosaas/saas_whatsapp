from datetime import datetime
from typing import Any

from sqlalchemy import JSON, CheckConstraint, ForeignKey, Index, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.core.types import UTCDateTime
from app.utils.datetime_utils import now_utc

ACTION_LEVELS = ("N0", "N1", "N2", "N3")
# pending: espera o ok do dono ou a execução; executing: o executor pegou; executed: feito, com recibo;
# failed: não deu (dá para tentar de novo); dismissed: o dono disse "Agora não"; undone: o dono desfez.
ACTION_STATUSES = ("pending", "executing", "executed", "failed", "dismissed", "undone")
# De onde a ação veio: a conversa com o dono (chat), o "Sono da Mira" (sleep), uma nota fiscal (document), a revisão
# semanal (review, Fase 2) ou uma mensagem de cliente no WhatsApp (whatsapp, migração 0027). Tudo que não vem da
# conversa é sempre cartão (N2).
ACTION_ORIGINS = ("chat", "sleep", "document", "review", "whatsapp")


def _in(column: str, values: tuple[str, ...]) -> str:
    joined = ", ".join(f"'{v}'" for v in values)
    return f"{column} IN ({joined})"


class MiraAction(Base):
    """Uma ação tipada que a Mira propôs ou fez. A IA propõe; quem confere, executa e registra é o código.
    A chave de idempotência (por empresa) garante que o mesmo pedido repetido não faz a ação duas vezes."""

    __tablename__ = "mira_actions"
    __table_args__ = (
        CheckConstraint(_in("level", ACTION_LEVELS), name="ck_mira_actions_level"),
        CheckConstraint(_in("status", ACTION_STATUSES), name="ck_mira_actions_status"),
        CheckConstraint(_in("origin", ACTION_ORIGINS), name="ck_mira_actions_origin"),
        UniqueConstraint("workspace_id", "idempotency_key", name="uq_mira_actions_workspace_idempotency_key"),
        Index("ix_mira_actions_workspace_created", "workspace_id", "created_at"),
        Index("ix_mira_actions_thread_id", "thread_id"),
        Index("ix_mira_actions_message_id", "message_id"),
        Index("ix_mira_actions_workspace_origin_status", "workspace_id", "origin", "status"),
        Index("ix_mira_actions_run_id", "run_id"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    workspace_id: Mapped[int] = mapped_column(
        ForeignKey("workspaces.id", name="fk_mira_actions_workspace_id_workspaces"), nullable=False
    )
    thread_id: Mapped[str | None] = mapped_column(
        ForeignKey("agent_threads.id", ondelete="SET NULL", name="fk_mira_actions_thread_id_agent_threads"),
        nullable=True,
    )
    message_id: Mapped[str | None] = mapped_column(
        ForeignKey("agent_messages.id", ondelete="SET NULL", name="fk_mira_actions_message_id_agent_messages"),
        nullable=True,
    )
    type: Mapped[str] = mapped_column(String(40), nullable=False)
    payload: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    level: Mapped[str] = mapped_column(String(2), nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="pending", server_default="pending")
    idempotency_key: Mapped[str] = mapped_column(String(64), nullable=False)
    receipt: Mapped[str | None] = mapped_column(String(300), nullable=True)  # a linha do recibo no chat
    result: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)  # ids criados, erro amigável
    origin: Mapped[str] = mapped_column(String(20), nullable=False, default="chat", server_default="chat")
    # A rodada do "Sono da Mira" que propôs este cartão (origin = sleep).
    run_id: Mapped[str | None] = mapped_column(
        ForeignKey("learning_runs.id", ondelete="SET NULL", name="fk_mira_actions_run_id_learning_runs"),
        nullable=True,
    )
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False, default=now_utc)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False, default=now_utc, onupdate=now_utc)
    decided_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)
    executed_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)
    undone_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)
