from datetime import datetime
from typing import Any

from sqlalchemy import (
    JSON,
    BigInteger,
    Boolean,
    CheckConstraint,
    ForeignKey,
    Index,
    Integer,
    String,
    UniqueConstraint,
    false,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.core.types import UTCDateTime
from app.utils.datetime_utils import now_utc

# Quem pediu a chamada: alguém esperando (request), um trabalho em segundo plano (background: lotes, tarefas agendadas)
# ou uma avaliação (eval). O orçamento e os tetos diários olham para isto.
AI_ORIGINS = ("request", "background", "eval")
# O gasto do mês da conta inteira da Anthropic: tudo ("all") e as partes que têm teto próprio.
SPEND_SCOPES = ("all", "background", "eval")
# A lua do mês de cada empresa (workspace_spend_counters): para onde vai cada gasto. Só as quatro de
# COUNTED_SPEND_CATEGORIES enchem a lua (o que a empresa pede); carrosséis (creation) contam à parte, a resposta a
# cliente da Fase 2 (customer) terá o seu balde, e system é o custo da Luvela (segundo plano, avaliações, falhas, o
# vigia, a primeira leitura do site, a gravação das camadas comuns do cache e a cortesia das chamadas que falharam).
SPEND_CATEGORIES = ("chat", "voice", "documents", "site", "creation", "customer", "system")
COUNTED_SPEND_CATEGORIES = frozenset({"chat", "voice", "documents", "site"})
SPEND_MONEY_COLUMNS = (
    "counted_micro_usd",
    "reserved_micro_usd",
    "bonus_micro_usd",
    "chat_micro_usd",
    "voice_micro_usd",
    "documents_micro_usd",
    "site_micro_usd",
    "creation_micro_usd",
    "customer_micro_usd",
    "system_micro_usd",
    "courtesy_micro_usd",
)


def _in(column: str, values: tuple[str, ...]) -> str:
    joined = ", ".join(f"'{v}'" for v in values)
    return f"{column} IN ({joined})"


class AIUsage(Base):
    """Uma chamada de IA: tarefa, modelo, tokens por tipo, custo e resultado. Nunca o conteúdo (nem do pedido, nem
    da resposta). Guardada 90 dias e apagada com a conta.

    Os tokens de cima são os do modelo que executou (o `usage` de cima da resposta). Quando o modelo consulta o
    conselheiro (ferramenta "advisor"), a parte dele vai nas colunas advisor_*; `cost_micro_usd` é sempre o TOTAL
    (executor + conselheiro + tentativas recusadas). `iterations` guarda o detalhe por rodada, só números e nomes de
    modelo (docs/MIRA_IA_EVOLUCAO.md, anexo A.3)."""

    __tablename__ = "ai_usage"
    __table_args__ = (
        CheckConstraint("cost_micro_usd >= 0", name="ck_ai_usage_cost_micro_usd"),
        CheckConstraint(_in("origin", AI_ORIGINS), name="ck_ai_usage_origin"),
        CheckConstraint("advisor_calls >= 0", name="ck_ai_usage_advisor_calls"),
        CheckConstraint(
            "advisor_cost_micro_usd >= 0 AND advisor_cost_micro_usd <= cost_micro_usd",
            name="ck_ai_usage_advisor_cost_micro_usd",
        ),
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
    origin: Mapped[str] = mapped_column(String(12), nullable=False, default="request", server_default="request")
    # A parte do conselheiro (ferramenta "advisor"), pelo preço do modelo dele. Zero quando não houve consulta.
    advisor_model: Mapped[str | None] = mapped_column(String(60), nullable=True)
    advisor_calls: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    advisor_input_tokens: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    advisor_output_tokens: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    advisor_cache_read_tokens: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    advisor_cache_write_tokens: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    advisor_cost_micro_usd: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0, server_default="0")
    # Detalhe por rodada de `usage.iterations` (tipo, modelo, tokens, custo) e códigos de erro do conselheiro.
    iterations: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False, default=now_utc)


class AISpendCounter(Base):
    """Quanto a conta inteira da Anthropic gastou no mês (AAAA-MM, em America/Sao_Paulo), em micro-dólares: tudo
    ("all") e as partes com teto próprio ("background", "eval"). Somado na mesma transação de cada linha de ai_usage.

    Não é de nenhuma empresa e não sai com a conta: o orçamento do mês continua certo depois que alguém apaga a conta
    (as linhas de ai_usage dela saem junto)."""

    __tablename__ = "ai_spend_counters"
    __table_args__ = (
        CheckConstraint("micro_usd >= 0", name="ck_ai_spend_counters_micro_usd"),
        CheckConstraint("period LIKE '____-__'", name="ck_ai_spend_counters_period"),
        CheckConstraint(_in("scope", SPEND_SCOPES), name="ck_ai_spend_counters_scope"),
        UniqueConstraint("period", "scope", name="uq_ai_spend_counters_period_scope"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    period: Mapped[str] = mapped_column(String(7), nullable=False)
    scope: Mapped[str] = mapped_column(String(20), nullable=False)
    micro_usd: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0, server_default="0")
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False, default=now_utc, onupdate=now_utc)


def _money() -> Any:
    return mapped_column(BigInteger, nullable=False, default=0, server_default="0")


class WorkspaceSpendCounter(Base):
    """A lua do mês de uma empresa (AAAA-MM, em America/Sao_Paulo), em micro-dólares internos, que nunca aparecem para
    o cliente (app/services/business/spend.py). Uma linha por empresa e mês: a admissão de cada chamada compara
    `counted + reserved` com o teto e soma a reserva num UPDATE só, atômico no SQLite e no PostgreSQL.

    - `counted_micro_usd`: o que enche a lua, sempre igual a chat + voice + documents + site;
    - `reserved_micro_usd` / `reserved_until`: as reservas das chamadas em curso (vencidas depois de `reserved_until`,
      não contam mais);
    - `bonus_micro_usd`: espaço a mais só deste mês (pacotes, quando existirem);
    - uma coluna por categoria (SPEND_CATEGORIES); `system` guarda o que não enche a lua e a diferença entre o custo de
      verdade e o medido. O custo de verdade do mês é counted + creation + customer + system;
    - `courtesy_micro_usd`: quanto das chamadas que falharam no mês (recusa, saída inválida ou cortada, site que não deu
      para ler) ficou por nossa conta, sem encher a lua. Já está dentro de `system` (não entra de novo no custo de
      verdade). A cortesia do mês é 5% do incluído (spend.COURTESY_PERCENT): passou disso, a falha conta na lua.
    Sai com a conta (o gasto continua em ai_usage, pelos 90 dias dele, e em ai_spend_counters)."""

    __tablename__ = "workspace_spend_counters"
    __table_args__ = (
        CheckConstraint(
            " AND ".join(f"{name} >= 0" for name in SPEND_MONEY_COLUMNS), name="ck_workspace_spend_counters_amounts"
        ),
        CheckConstraint("period LIKE '____-__'", name="ck_workspace_spend_counters_period"),
        UniqueConstraint("workspace_id", "period", name="uq_workspace_spend_counters_workspace_period"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    workspace_id: Mapped[int] = mapped_column(
        ForeignKey("workspaces.id", name="fk_workspace_spend_counters_workspace_id_workspaces"), nullable=False
    )
    period: Mapped[str] = mapped_column(String(7), nullable=False)
    counted_micro_usd: Mapped[int] = _money()
    reserved_micro_usd: Mapped[int] = _money()
    bonus_micro_usd: Mapped[int] = _money()
    chat_micro_usd: Mapped[int] = _money()
    voice_micro_usd: Mapped[int] = _money()
    documents_micro_usd: Mapped[int] = _money()
    site_micro_usd: Mapped[int] = _money()
    creation_micro_usd: Mapped[int] = _money()
    customer_micro_usd: Mapped[int] = _money()
    system_micro_usd: Mapped[int] = _money()
    courtesy_micro_usd: Mapped[int] = _money()
    reserved_until: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False, default=now_utc)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False, default=now_utc, onupdate=now_utc)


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
