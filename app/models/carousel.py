from datetime import datetime
from typing import Any

from sqlalchemy import JSON, CheckConstraint, ForeignKey, Index, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.core.types import UTCDateTime
from app.utils.datetime_utils import now_utc


class Carousel(Base):
    """Carrossel do Instagram feito no Criar (plano Studio). As lâminas ficam em JSON, sempre já validadas."""

    __tablename__ = "carousels"
    __table_args__ = (
        CheckConstraint("goal IN ('sell', 'teach', 'engage')", name="ck_carousels_goal"),
        CheckConstraint("style IN ('mira', 'light', 'night')", name="ck_carousels_style"),
        Index("ix_carousels_workspace_id", "workspace_id"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    workspace_id: Mapped[int] = mapped_column(ForeignKey("workspaces.id"), nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    topic: Mapped[str] = mapped_column(String(300), nullable=False)
    goal: Mapped[str] = mapped_column(String(10), nullable=False)
    style: Mapped[str] = mapped_column(String(10), nullable=False)
    caption: Mapped[str] = mapped_column(Text, nullable=False)
    slides: Mapped[list[dict[str, Any]]] = mapped_column(JSON, nullable=False)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False, default=now_utc)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False, default=now_utc, onupdate=now_utc)
