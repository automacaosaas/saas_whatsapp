from datetime import datetime

from sqlalchemy import CheckConstraint, ForeignKey, Index, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.core.types import UTCDateTime
from app.utils.datetime_utils import now_utc


class AgentNotice(Base):
    """Aviso da Mira para o dono ("A Luvela está de olho"). Um por condição da empresa, achado pela dedupe_key."""

    __tablename__ = "agent_notices"
    __table_args__ = (
        CheckConstraint("severity IN ('info', 'tip', 'warning', 'success')", name="ck_agent_notices_severity"),
        UniqueConstraint("workspace_id", "dedupe_key", name="uq_agent_notices_workspace_dedupe_key"),
        Index("ix_agent_notices_workspace_id", "workspace_id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    workspace_id: Mapped[int] = mapped_column(ForeignKey("workspaces.id"), nullable=False)
    kind: Mapped[str] = mapped_column(String(40), nullable=False)
    severity: Mapped[str] = mapped_column(String(10), nullable=False)
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    body: Mapped[str] = mapped_column(String(400), nullable=False)
    action_label: Mapped[str | None] = mapped_column(String(40), nullable=True)
    action_href: Mapped[str | None] = mapped_column(String(200), nullable=True)
    dedupe_key: Mapped[str] = mapped_column(String(120), nullable=False)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False, default=now_utc)
    dismissed_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)
    resolved_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)
