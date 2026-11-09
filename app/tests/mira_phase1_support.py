"""Ajudantes dos testes da Fase 1 da Mira (fundação F1.0): empresas criadas direto no banco, sem a API."""

from datetime import datetime
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.account import Account
from app.models.agent_activity import AgentActivity
from app.models.workspace import Workspace

SAO_PAULO = ZoneInfo("America/Sao_Paulo")
UTC = ZoneInfo("UTC")


def make_company(db: Session, email: str = "dono@example.com", plan: str = "free", name: str = "Empresa") -> Account:
    """Uma empresa com a conta do dono, como o cadastro faria (sem os fatos e avisos do cadastro)."""
    workspace = Workspace(name=name, type="business")
    db.add(workspace)
    db.flush()
    account = Account(workspace_id=workspace.id, name="Dono", email=email, password_hash="hash", plan=plan)
    db.add(account)
    db.flush()
    return account


def sp(year: int, month: int, day: int, hour: int = 9, minute: int = 0) -> datetime:
    """Uma hora de São Paulo, já com fuso."""
    return datetime(year, month, day, hour, minute, tzinfo=SAO_PAULO)


def activity_lines(db: Session, workspace_id: int) -> list[tuple[str, str, str]]:
    rows = db.scalars(
        select(AgentActivity).where(AgentActivity.workspace_id == workspace_id).order_by(AgentActivity.id)
    )
    return [(row.actor, row.action, row.summary) for row in rows]
