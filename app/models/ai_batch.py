"""Lotes da Batch API da Anthropic (50% mais barato, sem ninguém esperando): só metadados, nunca o conteúdo.

O pedido e a resposta de cada item nunca entram no banco. O pedido é montado de novo a partir do banco na hora de enviar
(app/services/business/batches.py) e a resposta é aplicada na hora em que chega (vira proposta para o dono aprovar).
Veja docs/MIRA_IA_EVOLUCAO.md, anexo técnico.
"""

from datetime import datetime

from sqlalchemy import BigInteger, CheckConstraint, ForeignKey, Index, Integer, SmallInteger, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.core.types import UTCDateTime
from app.utils.datetime_utils import now_utc

# O que roda em lote. "rede_review" é o único sem empresa (a análise semanal das somas da Rede Mira).
BATCH_KINDS = ("sleep", "weekly_review", "site_reread", "doc_recheck", "rede_review")
SYSTEM_BATCH_KINDS = ("rede_review",)
# creating: a linha existe e o pedido de criação está a caminho (se o servidor cair aqui, a varredura de órfãos
# cancela e apaga o lote do lado da Anthropic); create_failed: a criação falhou e os itens voltaram a "pending";
# submitted: a Anthropic está processando; canceling: pedimos para cancelar (os resultados já prontos ainda chegam);
# ended: os resultados estão prontos para baixar; applied: todos os itens foram resolvidos; deleted: pedimos à
# Anthropic para apagar entrada e saída (DELETE); stuck: passou do prazo de 24 h + 1 h sem terminar.
BATCH_STATUSES = ("creating", "create_failed", "submitted", "canceling", "ended", "applied", "deleted", "stuck")
# A chave que criou o lote: o lote só é visto pela mesma área de trabalho (workspace) da Anthropic.
API_KEY_SLOTS = ("main", "background")
# pending: esperando o próximo envio; submitted: dentro de um lote; applied: resultado aplicado (propostas criadas ou
# nada a fazer); stale: o resultado chegou, mas o cérebro mudou depois do envio (nada é aplicado); discarded: a empresa
# apagou uma informação ou desligou o recurso antes do resultado (nada é aplicado); refused, errored, expired,
# canceled: o que a Anthropic devolveu; failed: resposta inválida, cortada no teto ou erro de pedido (sem nova tentativa).
BATCH_ITEM_STATUSES = (
    "pending",
    "submitted",
    "applied",
    "stale",
    "discarded",
    "refused",
    "errored",
    "expired",
    "canceled",
    "failed",
)
OPEN_ITEM_STATUSES = ("pending", "submitted")


def _in(column: str, values: tuple[str, ...]) -> str:
    joined = ", ".join(f"'{v}'" for v in values)
    return f"{column} IN ({joined})"


class AIBatch(Base):
    """Um lote enviado à Anthropic. Sem empresa e sem conteúdo: só o tipo, o estado, as datas e o custo somado (que
    fica mesmo quando uma empresa do lote apaga a conta). Guardado 90 dias."""

    __tablename__ = "ai_batches"
    __table_args__ = (
        CheckConstraint(_in("kind", BATCH_KINDS), name="ck_ai_batches_kind"),
        CheckConstraint(_in("status", BATCH_STATUSES), name="ck_ai_batches_status"),
        CheckConstraint(_in("api_key_slot", API_KEY_SLOTS), name="ck_ai_batches_api_key_slot"),
        CheckConstraint("request_count >= 0", name="ck_ai_batches_request_count"),
        CheckConstraint("reserved_micro_usd >= 0", name="ck_ai_batches_reserved_micro_usd"),
        CheckConstraint("cost_micro_usd >= 0", name="ck_ai_batches_cost_micro_usd"),
        UniqueConstraint("anthropic_batch_id", name="uq_ai_batches_anthropic_batch_id"),
        Index("ix_ai_batches_status", "status"),
        Index("ix_ai_batches_created_at", "created_at"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    anthropic_batch_id: Mapped[str | None] = mapped_column(String(100), nullable=True)  # msgbatch_...
    kind: Mapped[str] = mapped_column(String(30), nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="creating", server_default="creating")
    api_key_slot: Mapped[str] = mapped_column(String(12), nullable=False, default="main", server_default="main")
    request_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    betas: Mapped[str | None] = mapped_column(String(200), nullable=True)  # "advisor-tool-2026-03-01", separados por vírgula
    reserved_micro_usd: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0, server_default="0")
    cost_micro_usd: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0, server_default="0")
    error: Mapped[str | None] = mapped_column(String(200), nullable=True)  # só o tipo do erro, nunca conteúdo
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False, default=now_utc)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False, default=now_utc, onupdate=now_utc)
    submitted_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)
    expires_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)
    ended_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)
    applied_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)
    deleted_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)  # DELETE feito na Anthropic


class AIBatchItem(Base):
    """Um pedido dentro de um lote, de uma empresa. Só metadados: nenhuma coluna guarda o texto do pedido ou da
    resposta. O `id` (uuid4) é também o `custom_id` mandado à Anthropic: opaco e nunca reaproveitado.

    Entra no arquivo de dados do dono e sai com a conta. Guardado 90 dias."""

    __tablename__ = "ai_batch_items"
    __table_args__ = (
        CheckConstraint(_in("kind", BATCH_KINDS), name="ck_ai_batch_items_kind"),
        CheckConstraint(_in("status", BATCH_ITEM_STATUSES), name="ck_ai_batch_items_status"),
        # Só a análise da Rede Mira roda sem empresa; todo o resto é de uma empresa.
        CheckConstraint(
            "workspace_id IS NOT NULL OR kind IN ('rede_review')", name="ck_ai_batch_items_workspace"
        ),
        CheckConstraint("attempt >= 0", name="ck_ai_batch_items_attempt"),
        CheckConstraint("reserved_micro_usd >= 0", name="ck_ai_batch_items_reserved_micro_usd"),
        CheckConstraint("cost_micro_usd >= 0", name="ck_ai_batch_items_cost_micro_usd"),
        UniqueConstraint("dedupe_key", name="uq_ai_batch_items_dedupe_key"),
        Index("ix_ai_batch_items_status_kind", "status", "kind"),
        Index("ix_ai_batch_items_workspace_created", "workspace_id", "created_at"),
        Index("ix_ai_batch_items_batch_id", "batch_id"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    batch_id: Mapped[str | None] = mapped_column(
        ForeignKey("ai_batches.id", ondelete="SET NULL", name="fk_ai_batch_items_batch_id_ai_batches"),
        nullable=True,
    )
    workspace_id: Mapped[int | None] = mapped_column(
        ForeignKey("workspaces.id", name="fk_ai_batch_items_workspace_id_workspaces"), nullable=True
    )
    kind: Mapped[str] = mapped_column(String(30), nullable=False)
    task: Mapped[str] = mapped_column(String(40), nullable=False)  # a tarefa do ai_router (sleep, rede_review...)
    model: Mapped[str] = mapped_column(String(60), nullable=False)  # o modelo pedido
    effort: Mapped[str | None] = mapped_column(String(10), nullable=True)
    # Do que o pedido trata, sem texto: "learning_run:<id>", "document:<id>", "rede:2026-W46".
    subject_ref: Mapped[str | None] = mapped_column(String(80), nullable=True)
    # Única: rodar o mesmo trabalho de novo não cria outro item ("sleep:<empresa>:2026-11-10", "...:r1" na repetição).
    dedupe_key: Mapped[str] = mapped_column(String(120), nullable=False)
    attempt: Mapped[int] = mapped_column(SmallInteger, nullable=False, default=0, server_default="0")
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="pending", server_default="pending")
    stop_reason: Mapped[str | None] = mapped_column(String(30), nullable=True)
    error_type: Mapped[str | None] = mapped_column(String(40), nullable=True)  # invalid_request_error, api_error...
    request_sha: Mapped[str | None] = mapped_column(String(64), nullable=True)  # sha256 do pedido enviado
    # A versão do que o pedido leu (a do cérebro da empresa, ou o hash das somas da Rede): conferida quando a resposta
    # chega. Mudou no meio do caminho → "stale", e nada é aplicado.
    input_version: Mapped[str | None] = mapped_column(String(64), nullable=True)
    prompt_version: Mapped[str | None] = mapped_column(String(40), nullable=True)
    playbook_version: Mapped[str | None] = mapped_column(String(40), nullable=True)
    reserved_micro_usd: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0, server_default="0")
    cost_micro_usd: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0, server_default="0")
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False, default=now_utc)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False, default=now_utc, onupdate=now_utc)
    submitted_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)
    finished_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)
