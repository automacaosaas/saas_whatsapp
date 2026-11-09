from datetime import datetime

from sqlalchemy import BigInteger, Boolean, CheckConstraint, ForeignKey, Index, Integer, String, UniqueConstraint, false
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.core.types import UTCDateTime
from app.utils.datetime_utils import now_utc


class AIUsage(Base):
    """Uma chamada de IA: tarefa, modelo, tokens por tipo, custo e resultado. Nunca o conteúdo (nem do pedido, nem
    da resposta). Guardada 90 dias e apagada com a conta."""

    __tablename__ = "ai_usage"
    __table_args__ = (
        CheckConstraint("cost_micro_usd >= 0", name="ck_ai_usage_cost_micro_usd"),
        Index("ix_ai_usage_workspace_created", "workspace_id", "created_at"),
        Index("ix_ai_usage_created_at", "created_at"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    # Nulo só em chamadas que não são de uma empresa (scripts da equipe).
    workspace_id: Mapped[int | None] = mapped_column(
        ForeignKey("workspaces.id", name="fk_ai_usage_workspace_id_workspaces"), nullable=True
    )
    task: Mapped[str] = mapped_column(String(40), nullable=False)
    tier: Mapped[str] = mapped_column(String(20), nullable=False)
    effort: Mapped[str | None] = mapped_column(String(10), nullable=True)
    model_requested: Mapped[str] = mapped_column(String(60), nullable=False)
    model_served: Mapped[str | None] = mapped_column(String(60), nullable=True)
    request_id: Mapped[str | None] = mapped_column(String(100), nullable=True)
    input_tokens: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    output_tokens: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    cache_read_tokens: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    cache_write_5m_tokens: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    cache_write_1h_tokens: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    web_search_requests: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    web_fetch_requests: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    batch: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default=false())
    cost_micro_usd: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0, server_default="0")
    prompt_version: Mapped[str | None] = mapped_column(String(40), nullable=True)
    playbook_version: Mapped[str | None] = mapped_column(String(40), nullable=True)
    release: Mapped[str | None] = mapped_column(String(40), nullable=True)
    stop_reason: Mapped[str | None] = mapped_column(String(30), nullable=True)
    outcome: Mapped[str] = mapped_column(String(20), nullable=False)  # ok, refusal, invalid, timeout, error...
    latency_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False, default=now_utc)


class UsageCounter(Base):
    """Quanto a empresa usou de cada franquia no mês (AAAA-MM, em America/Sao_Paulo). O incremento é atômico."""

    __tablename__ = "usage_counters"
    __table_args__ = (
        CheckConstraint("used >= 0", name="ck_usage_counters_used"),
        CheckConstraint("period LIKE '____-__'", name="ck_usage_counters_period"),
        UniqueConstraint("workspace_id", "period", "metric", name="uq_usage_counters_workspace_period_metric"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    workspace_id: Mapped[int] = mapped_column(
        ForeignKey("workspaces.id", name="fk_usage_counters_workspace_id_workspaces"), nullable=False
    )
    period: Mapped[str] = mapped_column(String(7), nullable=False)
    metric: Mapped[str] = mapped_column(String(40), nullable=False)
    used: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False, default=now_utc, onupdate=now_utc)
