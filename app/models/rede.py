"""A Rede Mira: o que a equipe aprende somando várias empresas, sem dado de nenhuma delas.

Nenhuma das duas tabelas tem empresa (sem workspace_id) nem texto de empresa:
- rede_mira_aggregates: contagens categóricas por ramo, sempre com 5 empresas ou mais por linha (o banco recusa
  menos), refeitas do zero toda semana (quem desliga "Ajudar a melhorar a Luvela" ou apaga a conta sai na próxima);
- playbook_proposals: sugestões de mudança nos roteiros por ramo, que uma pessoa da equipe decide; adotadas só como
  uma versão nova do roteiro que passa no portão de avaliação.
Nada daqui entra no pedido de IA de uma empresa. Nunca entra dado do WhatsApp (Termos da Meta, §4.7).
Veja docs/MIRA_IA_EVOLUCAO.md.
"""

from datetime import datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import JSON, CheckConstraint, Index, Integer, Numeric, SmallInteger, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.core.types import UTCDateTime
from app.utils.datetime_utils import now_utc

# O mínimo de empresas distintas por linha. O código também recusa menos (rede.min_workspaces()), mas o banco é a
# segunda trava.
MIN_WORKSPACES_PER_ROW = 5
AGGREGATE_WINDOWS = (4, 12)  # semanas
PROPOSAL_KINDS = ("new_place", "better_question", "reorder_first_steps", "routine_idea", "demote_place")
PROPOSAL_STATUSES = ("new", "reviewing", "accepted", "rejected", "shipped")


def _in(column: str, values: tuple[str, ...]) -> str:
    joined = ", ".join(f"'{v}'" for v in values)
    return f"{column} IN ({joined})"


class RedeMiraAggregate(Base):
    """Uma contagem da Rede Mira: semana ISO, janela, ramo (ou "todos"), medida e dimensão (ids de listas fechadas,
    unidos por "|"). Sem empresa, sem texto, com no mínimo 5 empresas."""

    __tablename__ = "rede_mira_aggregates"
    __table_args__ = (
        CheckConstraint(
            f"n_workspaces >= {MIN_WORKSPACES_PER_ROW}", name="ck_rede_mira_aggregates_n_workspaces"
        ),
        CheckConstraint(
            f"denominator IS NULL OR denominator >= {MIN_WORKSPACES_PER_ROW}",
            name="ck_rede_mira_aggregates_denominator",
        ),
        CheckConstraint("window_weeks IN (4, 12)", name="ck_rede_mira_aggregates_window_weeks"),
        CheckConstraint("period LIKE '____-W__'", name="ck_rede_mira_aggregates_period"),
        UniqueConstraint(
            "period", "window_weeks", "segment", "metric", "dimension", "release", name="uq_rede_mira_aggregates_cell"
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    period: Mapped[str] = mapped_column(String(8), nullable=False)  # semana ISO: 2026-W46
    window_weeks: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    segment: Mapped[str] = mapped_column(String(30), nullable=False)  # ramo, ou "todos"
    metric: Mapped[str] = mapped_column(String(40), nullable=False)  # place_coverage, owner_asks...
    # Ids de listas fechadas (chave do roteiro, id do trabalho, código do motivo), unidos por "|"; "" sem dimensão.
    dimension: Mapped[str] = mapped_column(String(120), nullable=False, default="", server_default="")
    release: Mapped[str] = mapped_column(String(40), nullable=False, default="", server_default="")
    n_workspaces: Mapped[int] = mapped_column(Integer, nullable=False)
    denominator: Mapped[int | None] = mapped_column(Integer, nullable=True)
    value: Mapped[Decimal | None] = mapped_column(Numeric(12, 4), nullable=True)
    computed_at: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False, default=now_utc)


class PlaybookProposal(Base):
    """Uma sugestão de mudança num roteiro de ramo, escrita a partir das contagens da Rede Mira. Só muda algo quando
    uma pessoa da equipe aceita e a mudança sai como versão nova do roteiro, aprovada no portão de avaliação."""

    __tablename__ = "playbook_proposals"
    __table_args__ = (
        CheckConstraint(_in("kind", PROPOSAL_KINDS), name="ck_playbook_proposals_kind"),
        CheckConstraint(_in("status", PROPOSAL_STATUSES), name="ck_playbook_proposals_status"),
        Index("ix_playbook_proposals_status_created", "status", "created_at"),
        Index("ix_playbook_proposals_dedupe_key", "dedupe_key"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    period: Mapped[str] = mapped_column(String(8), nullable=False)
    segment: Mapped[str] = mapped_column(String(30), nullable=False)
    kind: Mapped[str] = mapped_column(String(30), nullable=False)
    # sha256 de (ramo, tipo, alvo, chave nova): a mesma sugestão não volta enquanto a anterior está aberta.
    dedupe_key: Mapped[str] = mapped_column(String(64), nullable=False)
    # Conferido por código: textos de até 300 caracteres que passam no filtro de privacidade (sem CPF, CNPJ,
    # telefone, e-mail, CEP, valores, links ou sequências de 4+ dígitos).
    payload: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    evidence: Mapped[list[Any]] = mapped_column(JSON, nullable=False)  # as linhas de contagem citadas (com n)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="new", server_default="new")
    model: Mapped[str | None] = mapped_column(String(60), nullable=True)
    prompt_version: Mapped[str | None] = mapped_column(String(40), nullable=True)
    note: Mapped[str | None] = mapped_column(String(500), nullable=True)  # a nota de quem decidiu
    decided_by: Mapped[str | None] = mapped_column(String(60), nullable=True)
    shipped_version: Mapped[str | None] = mapped_column(String(20), nullable=True)  # versão do roteiro que saiu
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False, default=now_utc)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False, default=now_utc, onupdate=now_utc)
    decided_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)
