from datetime import datetime

from sqlalchemy import CheckConstraint, ForeignKey, Index, String
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.core.types import UTCDateTime
from app.utils.datetime_utils import now_utc


class AgentActivity(Base):
    """Histórico da empresa: quem fez o quê e quando. Nunca guarda senhas, tokens ou conteúdo sensível."""

    __tablename__ = "agent_activity"
    __table_args__ = (
        CheckConstraint("actor IN ('owner', 'agent', 'system')", name="ck_agent_activity_actor"),
        Index("ix_agent_activity_workspace_created", "workspace_id", "created_at"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    workspace_id: Mapped[int] = mapped_column(ForeignKey("workspaces.id"), nullable=False)
    actor: Mapped[str] = mapped_column(String(10), nullable=False)
    action: Mapped[str] = mapped_column(String(60), nullable=False)
    summary: Mapped[str] = mapped_column(String(300), nullable=False)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False, default=now_utc)
