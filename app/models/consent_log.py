from datetime import datetime
from typing import Any

from sqlalchemy import CheckConstraint, ForeignKey, Index, JSON, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.core.types import UTCDateTime
from app.utils.datetime_utils import now_utc


class ConsentLog(Base):
    __tablename__ = "consent_logs"
    __table_args__ = (
        CheckConstraint(
            "channel IN ('whatsapp', 'sms', 'email', 'voice', 'in_app')",
            name="ck_consent_logs_channel",
        ),
        CheckConstraint(
            "consent_type IN ('transactional', 'marketing', 'reminder', 'confirmation', 'caregiver', 'support')",
            name="ck_consent_logs_consent_type",
        ),
        CheckConstraint(
            "status IN ('granted', 'revoked', 'expired', 'unknown')",
            name="ck_consent_logs_status",
        ),
        CheckConstraint(
            "source IN ('manual', 'web_form', 'whatsapp_reply', 'import', 'api', 'system')",
            name="ck_consent_logs_source",
        ),
        Index("ix_consent_logs_workspace_id", "workspace_id"),
        Index("ix_consent_logs_contact_id", "contact_id"),
        Index("ix_consent_logs_channel", "channel"),
        Index("ix_consent_logs_destination", "destination"),
        Index("ix_consent_logs_status", "status"),
        Index("ix_consent_logs_workspace_contact_channel_destination", "workspace_id", "contact_id", "channel", "destination"),
        Index(
            "ix_consent_logs_workspace_contact_channel_destination_status",
            "workspace_id",
            "contact_id",
            "channel",
            "destination",
            "status",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    workspace_id: Mapped[int] = mapped_column(ForeignKey("workspaces.id"), nullable=False)
    contact_id: Mapped[int] = mapped_column(ForeignKey("contacts.id"), nullable=False)
    channel: Mapped[str] = mapped_column(String(50), nullable=False)
    destination: Mapped[str] = mapped_column(String(255), nullable=False)
    consent_type: Mapped[str] = mapped_column(String(50), nullable=False)
    status: Mapped[str] = mapped_column(String(50), nullable=False)
    source: Mapped[str] = mapped_column(String(50), nullable=False)
    source_reference: Mapped[str | None] = mapped_column(String(255), nullable=True)
    captured_at: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False)
    revoked_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)
    expires_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)
    metadata_payload: Mapped[dict[str, Any] | None] = mapped_column("metadata", JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=now_utc)
    updated_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), default=now_utc, onupdate=now_utc)

    workspace = relationship("Workspace", back_populates="consent_logs")
    contact = relationship("Contact", back_populates="consent_logs")
