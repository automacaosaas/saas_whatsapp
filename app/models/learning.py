"""O aprendizado de cada empresa: as rodadas do "Sono da Mira" (toda noite) e do resumo "Sua semana com a Luvela".

Uma rodada nunca muda o Cérebro sozinha: o que ela acha vira cartão (N2) para o dono decidir. Nenhuma coluna guarda
texto livre: `input_refs` só tem ids e chaves do que foi lido (mensagens, fatos, lacunas) e `counts`, só números.
Veja docs/MIRA_IA_EVOLUCAO.md.
"""

from datetime import date, datetime
from typing import Any

from sqlalchemy import JSON, CheckConstraint, Date, ForeignKey, Index, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.core.types import UTCDateTime
from app.utils.datetime_utils import now_utc

LEARNING_RUN_KINDS = ("sleep", "weekly_summary")
# skipped: não rodou (o motivo em skip_reason); prepared: as regras rodaram e o pedido à IA espera o próximo lote;
# submitted: o pedido está num lote; applied: terminou (cartões criados ou nada a propor); failed / expired / canceled:
# o lote não trouxe resposta útil (a marca d'água não avança: a próxima noite lê de novo).
LEARNING_RUN_STATUSES = ("skipped", "prepared", "submitted", "applied", "failed", "expired", "canceled")
OPEN_RUN_STATUSES = ("prepared", "submitted")


def _in(column: str, values: tuple[str, ...]) -> str:
    joined = ", ".join(f"'{v}'" for v in values)
    return f"{column} IN ({joined})"


class LearningRun(Base):
    """Uma rodada de aprendizado de uma empresa num dia (no fuso de São Paulo). Única por empresa, tipo e dia: rodar o
    trabalho de novo não cria outra. Entra no arquivo de dados do dono, sai com a conta e é guardada 12 meses."""

    __tablename__ = "learning_runs"
    __table_args__ = (
        CheckConstraint(_in("kind", LEARNING_RUN_KINDS), name="ck_learning_runs_kind"),
        CheckConstraint(_in("status", LEARNING_RUN_STATUSES), name="ck_learning_runs_status"),
        CheckConstraint("proposals >= 0", name="ck_learning_runs_proposals"),
        UniqueConstraint("workspace_id", "kind", "run_date", name="uq_learning_runs_workspace_kind_run_date"),
        Index("ix_learning_runs_status_created", "status", "created_at"),
        Index("ix_learning_runs_batch_item_id", "batch_item_id"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    workspace_id: Mapped[int] = mapped_column(
        ForeignKey("workspaces.id", name="fk_learning_runs_workspace_id_workspaces"), nullable=False
    )
    kind: Mapped[str] = mapped_column(String(20), nullable=False)
    run_date: Mapped[date] = mapped_column(Date, nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="prepared", server_default="prepared")
    # Por que a parte da IA não rodou (ou a rodada inteira, quando status = skipped). Códigos fechados, em
    # app/services/business/learning.py (SKIP_REASONS): nothing_new, backlog, opted_out, cap...
    skip_reason: Mapped[str | None] = mapped_column(String(30), nullable=True)
    # A marca d'água: tudo até aqui foi considerado. A próxima rodada lê só o que veio depois da última aplicada.
    as_of: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False)
    batch_item_id: Mapped[str | None] = mapped_column(
        ForeignKey("ai_batch_items.id", ondelete="SET NULL", name="fk_learning_runs_batch_item_id_ai_batch_items"),
        nullable=True,
    )
    # A conversa "Enquanto você dormia" com os cartões desta rodada.
    thread_id: Mapped[str | None] = mapped_column(
        ForeignKey("agent_threads.id", ondelete="SET NULL", name="fk_learning_runs_thread_id_agent_threads"),
        nullable=True,
    )
    # O que foi mandado à IA, só por referência: {"M1": "<id da mensagem>", "F1": 123, "P1": [12, 15], "G1": "hours.sun"}.
    input_refs: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    # Números por regra e por categoria ({"duplicates": 1, "stale": 0, "aiFacts": 2}), nunca texto.
    counts: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    proposals: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")  # cartões criados
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False, default=now_utc)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False, default=now_utc, onupdate=now_utc)
    applied_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)
