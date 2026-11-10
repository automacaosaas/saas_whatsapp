"""Modelos do agente da empresa: cérebro em camadas, conectores, automações e chat com o dono."""

from datetime import datetime
from typing import Any

from sqlalchemy import JSON, Boolean, CheckConstraint, ForeignKey, Index, Integer, String, Text, UniqueConstraint, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.core.types import UTCDateTime
from app.utils.datetime_utils import now_utc

BRAIN_LAYERS = ("identity", "channels", "customers", "finance", "routines")
# Clientes e Rotinas nunca aparecem para clientes nem no Instagram: a visibilidade delas é sempre "internal".
PRIVATE_LAYERS = ("customers", "routines")
# proposed: espera o ok do dono; confirmed: vale; superseded: trocado por um mais novo; rejected: o dono recusou.
FACT_STATUSES = ("proposed", "confirmed", "superseded", "rejected")
# Fatos vigentes. Os outros ficam só como histórico, com a data em que deixaram de valer (valid_to).
CURRENT_FACT_STATUSES = ("proposed", "confirmed")
FACT_VISIBILITIES = ("public", "internal")
SNAPSHOT_AUDIENCES = ("owner", "public")
GAP_STATUSES = ("open", "answered", "dismissed")
MESSAGE_VIA = ("text", "voice")
CONNECTORS = ("site", "google_maps", "whatsapp", "payments", "gmail", "instagram")
PERMISSIONS = ("read", "suggest", "approve", "auto")

# Mesmas frases da migração 0024 (índices únicos parciais: só os fatos vigentes contam).
CURRENT_FACT_WHERE = "status IN ('proposed', 'confirmed')"
CURRENT_KEY_WHERE = "key IS NOT NULL AND status = 'confirmed'"


def _in(column: str, values: tuple[str, ...]) -> str:
    joined = ", ".join(f"'{v}'" for v in values)
    return f"{column} IN ({joined})"


def _default_visibility(context: Any) -> str:
    """Fato sem visibilidade escolhida: Clientes e Rotinas ficam internos; as outras camadas podem ir a clientes."""
    return "internal" if context.get_current_parameters().get("layer") in PRIVATE_LAYERS else "public"


def _default_confirmed_at(context: Any) -> datetime | None:
    """Fato gravado sem status (o caminho antigo) nasce confirmado agora; proposto não tem data de confirmação.
    (O ORM troca um None explícito pelo default, então a regra mora aqui.)"""
    status = context.get_current_parameters().get("status", "confirmed")
    return now_utc() if status == "confirmed" else None


class BrainFact(Base):
    """Uma informação do cérebro, com origem, prova e validade. Corrigir encerra o fato antigo (valid_to,
    superseded_by_id) e cria outro: o histórico fica. Apagar o fato apaga também as versões antigas dele."""

    __tablename__ = "brain_facts"
    __table_args__ = (
        CheckConstraint(_in("layer", BRAIN_LAYERS), name="ck_brain_facts_layer"),
        CheckConstraint(_in("status", FACT_STATUSES), name="ck_brain_facts_status"),
        CheckConstraint(_in("visibility", FACT_VISIBILITIES), name="ck_brain_facts_visibility"),
        CheckConstraint(
            "layer NOT IN ('customers', 'routines') OR visibility = 'internal'", name="ck_brain_facts_private_layers"
        ),
        CheckConstraint(
            "status NOT IN ('superseded', 'rejected') OR valid_to IS NOT NULL", name="ck_brain_facts_closed"
        ),
        CheckConstraint("status <> 'confirmed' OR confirmed_at IS NOT NULL", name="ck_brain_facts_confirmed_at"),
        CheckConstraint("superseded_by_id IS NULL OR status = 'superseded'", name="ck_brain_facts_superseded_by"),
        Index(
            "uq_brain_facts_workspace_layer_text_current",
            "workspace_id",
            "layer",
            "text",
            unique=True,
            sqlite_where=text(CURRENT_FACT_WHERE),
            postgresql_where=text(CURRENT_FACT_WHERE),
        ),
        Index(
            "uq_brain_facts_workspace_key_current",
            "workspace_id",
            "key",
            unique=True,
            sqlite_where=text(CURRENT_KEY_WHERE),
            postgresql_where=text(CURRENT_KEY_WHERE),
        ),
        Index("ix_brain_facts_superseded_by_id", "superseded_by_id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    workspace_id: Mapped[int] = mapped_column(ForeignKey("workspaces.id"), nullable=False, index=True)
    layer: Mapped[str] = mapped_column(String(20), nullable=False)
    # O "lugar" canônico (hours.sat, service.corte.price): no máximo um valor confirmado por lugar.
    key: Mapped[str | None] = mapped_column(String(80), nullable=True)
    text: Mapped[str] = mapped_column(String(500), nullable=False)
    # Tipo da origem: owner, owner_edit, signup, agent, site, maps, connection, connector:<id>, document, inference.
    source: Mapped[str] = mapped_column(String(50), nullable=False)
    # De onde exatamente: o link do site, "thread:<id>/message:<id>", "document:<id>"...
    source_ref: Mapped[str | None] = mapped_column(String(500), nullable=True)
    evidence: Mapped[str | None] = mapped_column(String(300), nullable=True)  # trecho curto que prova o fato
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="confirmed", server_default="confirmed")
    visibility: Mapped[str] = mapped_column(
        String(10), nullable=False, default=_default_visibility, server_default="public"
    )
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=now_utc)
    confirmed_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True, default=_default_confirmed_at)
    # A última vez que o dono disse que a informação ainda vale ("Ainda vale", no cartão do Sono da Mira). Nulo: nunca
    # conferida depois de confirmada (o frescor usa confirmed_at).
    verified_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)
    valid_to: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)
    superseded_by_id: Mapped[int | None] = mapped_column(
        Integer,
        ForeignKey("brain_facts.id", ondelete="CASCADE", name="fk_brain_facts_superseded_by_id_brain_facts"),
        nullable=True,
    )


class BrainSnapshot(Base):
    """A "foto" do cérebro: o texto montado sempre do mesmo jeito, com o hash dele. A conversa guarda a sua."""

    __tablename__ = "brain_snapshots"
    __table_args__ = (
        CheckConstraint(_in("audience", SNAPSHOT_AUDIENCES), name="ck_brain_snapshots_audience"),
        UniqueConstraint("workspace_id", "audience", "hash", name="uq_brain_snapshots_workspace_audience_hash"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    workspace_id: Mapped[int] = mapped_column(
        ForeignKey("workspaces.id", name="fk_brain_snapshots_workspace_id_workspaces"), nullable=False
    )
    audience: Mapped[str] = mapped_column(String(10), nullable=False)
    hash: Mapped[str] = mapped_column(String(64), nullable=False)  # sha256 do texto, em hexadecimal
    text: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False, default=now_utc)


class BrainGap(Base):
    """O que a Mira ainda não sabe da empresa ("Ainda não sei o horário de domingo"), um por lugar."""

    __tablename__ = "brain_gaps"
    __table_args__ = (
        CheckConstraint(_in("status", GAP_STATUSES), name="ck_brain_gaps_status"),
        CheckConstraint("occurrences >= 1", name="ck_brain_gaps_occurrences"),
        UniqueConstraint("workspace_id", "key", name="uq_brain_gaps_workspace_key"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    workspace_id: Mapped[int] = mapped_column(
        ForeignKey("workspaces.id", name="fk_brain_gaps_workspace_id_workspaces"), nullable=False
    )
    key: Mapped[str] = mapped_column(String(80), nullable=False)
    question: Mapped[str] = mapped_column(String(300), nullable=False)  # em pt-BR, para o dono
    # Por que falta: playbook (o roteiro do ramo pede), owner_chat (o dono perguntou), customer (F2), conflict...
    reason: Mapped[str] = mapped_column(String(40), nullable=False)
    occurrences: Mapped[int] = mapped_column(Integer, nullable=False, default=1, server_default="1")
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="open", server_default="open")
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False, default=now_utc)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False, default=now_utc, onupdate=now_utc)


class Connection(Base):
    __tablename__ = "connections"
    __table_args__ = (
        CheckConstraint(_in("connector", CONNECTORS), name="ck_connections_connector"),
        CheckConstraint(_in("permission", PERMISSIONS), name="ck_connections_permission"),
        UniqueConstraint("workspace_id", "connector", name="uq_connections_workspace_connector"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    workspace_id: Mapped[int] = mapped_column(ForeignKey("workspaces.id"), nullable=False, index=True)
    connector: Mapped[str] = mapped_column(String(30), nullable=False)
    permission: Mapped[str] = mapped_column(String(20), nullable=False)
    connected: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=now_utc, onupdate=now_utc)


class AgentAutomation(Base):
    __tablename__ = "agent_automations"
    __table_args__ = (UniqueConstraint("source_message_id", name="uq_agent_automations_source_message_id"),)

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    workspace_id: Mapped[int] = mapped_column(ForeignKey("workspaces.id"), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str] = mapped_column(String(1000), nullable=False, default="")
    schedule: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    channel: Mapped[str] = mapped_column(String(50), nullable=False, default="")
    active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    source_message_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=now_utc)


class AgentThread(Base):
    __tablename__ = "agent_threads"
    __table_args__ = (Index("ix_agent_threads_snapshot_id", "snapshot_id"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    workspace_id: Mapped[int] = mapped_column(ForeignKey("workspaces.id"), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    # A foto do cérebro congelada nesta conversa (o prefixo em cache não muda no meio dela).
    snapshot_id: Mapped[int | None] = mapped_column(
        Integer,
        ForeignKey("brain_snapshots.id", ondelete="SET NULL", name="fk_agent_threads_snapshot_id_brain_snapshots"),
        nullable=True,
    )
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=now_utc)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=now_utc, onupdate=now_utc)

    messages = relationship(
        "AgentMessage",
        back_populates="thread",
        order_by="AgentMessage.created_at",
        cascade="all, delete-orphan",
    )


class AgentMessage(Base):
    __tablename__ = "agent_messages"
    __table_args__ = (
        CheckConstraint("role IN ('user', 'assistant')", name="ck_agent_messages_role"),
        CheckConstraint(
            "proposal_status IS NULL OR proposal_status IN ('pending', 'accepted', 'dismissed')",
            name="ck_agent_messages_proposal_status",
        ),
        CheckConstraint(_in("via", MESSAGE_VIA), name="ck_agent_messages_via"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    thread_id: Mapped[str] = mapped_column(ForeignKey("agent_threads.id", ondelete="CASCADE"), nullable=False, index=True)
    role: Mapped[str] = mapped_column(String(20), nullable=False)
    text: Mapped[str] = mapped_column(Text, nullable=False)
    proposal: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    proposal_status: Mapped[str | None] = mapped_column(String(20), nullable=True)
    # Como o dono mandou: digitando ("text") ou por áudio transcrito ("voice"). O áudio nunca é guardado.
    via: Mapped[str] = mapped_column(String(10), nullable=False, default="text", server_default="text")
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=now_utc)

    thread = relationship("AgentThread", back_populates="messages")
