from datetime import datetime

from sqlalchemy import Boolean, CheckConstraint, ForeignKey, Index, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.core.types import UTCDateTime
from app.utils.datetime_utils import now_utc


class ReminderRule(Base):
    __tablename__ = "reminder_rules"
    __table_args__ = (
        CheckConstraint(
            "type IN ('before_event', 'at_event_time', 'after_event', 'if_no_response', "
            "'if_confirmed', 'if_cancelled', 'if_reschedule_requested', 'custom')",
            name="ck_reminder_rules_type",
        ),
        CheckConstraint(
            "status IN ('active', 'paused', 'cancelled', 'completed', 'failed')",
            name="ck_reminder_rules_status",
        ),
        CheckConstraint(
            "channel IN ('whatsapp', 'sms', 'email', 'voice', 'in_app')",
            name="ck_reminder_rules_channel",
        ),
        Index("ix_reminder_rules_workspace_id", "workspace_id"),
        Index("ix_reminder_rules_event_id", "event_id"),
        Index("ix_reminder_rules_notification_recipient_id", "notification_recipient_id"),
        Index("ix_reminder_rules_status", "status"),
        Index("ix_reminder_rules_workspace_event", "workspace_id", "event_id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    workspace_id: Mapped[int] = mapped_column(ForeignKey("workspaces.id"), nullable=False)
    event_id: Mapped[int] = mapped_column(ForeignKey("events.id"), nullable=False)
    notification_recipient_id: Mapped[int | None] = mapped_column(ForeignKey("notification_recipients.id"), nullable=True)
    type: Mapped[str] = mapped_column(String(50), nullable=False)
    status: Mapped[str] = mapped_column(String(50), nullable=False)
    channel: Mapped[str] = mapped_column(String(50), nullable=False)
    offset_minutes: Mapped[int | None] = mapped_column(Integer, nullable=True)
    condition: Mapped[str | None] = mapped_column(String(50), nullable=True)
    requires_response: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    template_key: Mapped[str | None] = mapped_column(String(255), nullable=True)
    max_attempts: Mapped[int | None] = mapped_column(Integer, nullable=True)
    priority: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=now_utc)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=now_utc, onupdate=now_utc)

    workspace = relationship("Workspace", back_populates="reminder_rules")
    event = relationship("Event", back_populates="reminder_rules")
    notification_recipient = relationship("NotificationRecipient", back_populates="reminder_rules")
    reminder_jobs = relationship("ReminderJob", back_populates="reminder_rule")
