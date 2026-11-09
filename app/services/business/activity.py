"""Histórico da empresa (tela Histórico): quem fez o quê e quando, para o dono acompanhar tudo.

Só a descrição curta da ação entra aqui. Nunca senhas, tokens ou o conteúdo das mensagens.
"""

import textwrap
from typing import Literal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.agent_activity import AgentActivity

Actor = Literal["owner", "agent", "system"]

DEFAULT_LIMIT = 50
MAX_LIMIT = 200
SUMMARY_MAX = 300  # tamanho da coluna


def log_activity(db: Session, workspace_id: int, actor: Actor, action: str, summary: str) -> None:
    """Registra a ação no histórico. Quem chama faz o commit, junto com a própria ação."""
    db.add(
        AgentActivity(
            workspace_id=workspace_id,
            actor=actor,
            action=action,
            summary=textwrap.shorten(summary, SUMMARY_MAX, placeholder="…"),
        )
    )


def list_activity(db: Session, workspace_id: int, limit: int | None) -> list[AgentActivity]:
    """Mais recentes primeiro. `limit=None` traz tudo (usado no arquivo de dados do dono)."""
    # O id desempata: no Windows o relógio anda de 15 em 15 ms, e ações do mesmo pedido saem com a mesma hora.
    query = (
        select(AgentActivity)
        .where(AgentActivity.workspace_id == workspace_id)
        .order_by(AgentActivity.created_at.desc(), AgentActivity.id.desc())
    )
    if limit is not None:
        query = query.limit(limit)
    return list(db.scalars(query))


def activity_out(row: AgentActivity) -> dict:
    return {
        "id": str(row.id),
        "actor": row.actor,
        "action": row.action,
        "summary": row.summary,
        "createdAt": row.created_at.isoformat(),
    }
