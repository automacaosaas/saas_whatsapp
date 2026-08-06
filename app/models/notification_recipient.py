from datetime import datetime

from sqlalchemy import Boolean, CheckConstraint, ForeignKey, Index, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.core.types import UTCDateTime
from app.utils.datetime_utils import now_utc


class NotificationRecipient(Base):
    __tablename__ = "notification_recipients"
    __table_args__ = (
        CheckConstraint(
            "role IN ('primary', 'self', 'patient', 'client', 'reception', 'caregiver', 'family', "
            "'responsible', 'staff', 'admin', 'observer')",
            name="ck_notification_recipients_role",
        ),
        CheckConstraint(
            "channel IN ('whatsapp', 'sms', 'email', 'voice', 'in_app')",
            name="ck_notification_recipients_channel",
        ),
        CheckConstraint(
            "status IN ('active', 'paused', 'cancelled', 'completed', 'failed')",
            name="ck_notification_recipients_status",
        ),
        CheckConstraint(
            "response_status IN ('not_required', 'awaiting_response', 'confirmed', 'declined', "
            "'reschedule_requested', 'no_response', 'unknown')",
            name="ck_notification_recipients_response_status",
        ),
        CheckConstraint(
            "destination_normalization_version IS NULL OR "
            "length(trim(destination_normalization_version)) > 0",
            name="ck_notification_recipients_dest_norm_version_not_blank",
        ),
        CheckConstraint(
            "destination_normalization_version IS NULL OR "
            "(channel = 'whatsapp' AND destination_normalization_version = 'whatsapp-e164-v1')",
            name="ck_notification_recipients_dest_norm_version_supported",
        ),
        CheckConstraint(
            "destination_normalization_version IS NULL OR destination IS NOT NULL",
            name="ck_notification_recipients_destination_normalization_bundle",
        ),
        Index("ix_notification_recipients_workspace_id", "workspace_id"),
        Index("ix_notification_recipients_event_id", "event_id"),
        Index("ix_notification_recipients_contact_id", "contact_id"),
        Index("ix_notification_recipients_status", "status"),
        Index("ix_notification_recipients_workspace_event", "workspace_id", "event_id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    workspace_id: Mapped[int] = mapped_column(ForeignKey("workspaces.id"), nullable=False)
    event_id: Mapped[int] = mapped_column(ForeignKey("events.id"), nullable=False)
    contact_id: Mapped[int | None] = mapped_column(ForeignKey("contacts.id"), nullable=True)
    role: Mapped[str] = mapped_column(String(50), nullable=False)
    channel: Mapped[str] = mapped_column(String(50), nullable=False)
    destination: Mapped[str | None] = mapped_column(String(255), nullable=True)
    destination_normalization_version: Mapped[str | None] = mapped_column(String(50), nullable=True)
    status: Mapped[str] = mapped_column(String(50), nullable=False)
    priority: Mapped[int | None] = mapped_column(Integer, nullable=True)
    requires_response: Mapped[bool] = mapped_column(Boolean, nullable=False)
    response_status: Mapped[str] = mapped_column(String(50), nullable=False)
    last_notified_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=now_utc)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=now_utc, onupdate=now_utc)

    workspace = relationship("Workspace", back_populates="notification_recipients")
    event = relationship("Event", back_populates="notification_recipients")
    contact = relationship("Contact", back_populates="notification_recipients")
    reminder_rules = relationship("ReminderRule", back_populates="notification_recipient")
    reminder_jobs = relationship("ReminderJob", back_populates="notification_recipient")
