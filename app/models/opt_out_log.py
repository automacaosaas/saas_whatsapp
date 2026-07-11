from datetime import datetime
from typing import Any

from sqlalchemy import CheckConstraint, ForeignKey, Index, JSON, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.core.types import UTCDateTime
from app.utils.datetime_utils import now_utc


class OptOutLog(Base):
    """Records historical opt-out and resubscription facts.

    The existence or absence of a record does not execute or authorize delivery.
    """

    __tablename__ = "opt_out_logs"
    __table_args__ = (
        CheckConstraint(
            "channel IN ('whatsapp', 'sms', 'email', 'voice', 'in_app')",
            name="ck_opt_out_logs_channel",
        ),
        CheckConstraint(
            "scope IN ('all', 'transactional', 'reminder', 'marketing')",
            name="ck_opt_out_logs_scope",
        ),
        CheckConstraint(
            "action IN ('opted_out', 'resubscribed')",
            name="ck_opt_out_logs_action",
        ),
        CheckConstraint(
            "source IN ('manual', 'webhook', 'user_message', 'import', 'api', 'system')",
            name="ck_opt_out_logs_source",
        ),
        CheckConstraint(
            "length(trim(destination)) > 0",
            name="ck_opt_out_logs_destination_not_blank",
        ),
        Index("ix_opt_out_logs_workspace_id", "workspace_id"),
        Index("ix_opt_out_logs_contact_id", "contact_id"),
        Index("ix_opt_out_logs_channel", "channel"),
        Index("ix_opt_out_logs_destination", "destination"),
        Index("ix_opt_out_logs_action", "action"),
        Index("ix_opt_out_logs_captured_at", "captured_at"),
        Index("ix_opt_out_logs_effective_at", "effective_at"),
        Index("ix_opt_out_logs_workspace_action", "workspace_id", "action"),
        Index(
            "ix_opt_out_logs_workspace_contact_channel_destination_scope",
            "workspace_id",
            "contact_id",
            "channel",
            "destination",
            "scope",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    workspace_id: Mapped[int] = mapped_column(ForeignKey("workspaces.id"), nullable=False)
    contact_id: Mapped[int] = mapped_column(ForeignKey("contacts.id"), nullable=False)
    channel: Mapped[str] = mapped_column(String(50), nullable=False)
    destination: Mapped[str] = mapped_column(String(255), nullable=False)
    scope: Mapped[str] = mapped_column(String(50), nullable=False)
    action: Mapped[str] = mapped_column(String(50), nullable=False)
    source: Mapped[str] = mapped_column(String(50), nullable=False)
    source_reference: Mapped[str | None] = mapped_column(String(255), nullable=True)
    reason: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    captured_at: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False)
    effective_at: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False)
    metadata_payload: Mapped[dict[str, Any] | None] = mapped_column("metadata", JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=now_utc)
    updated_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), default=now_utc, onupdate=now_utc)

    workspace = relationship("Workspace", back_populates="opt_out_logs")
    contact = relationship("Contact", back_populates="opt_out_logs")
