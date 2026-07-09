from datetime import datetime

from sqlalchemy import Boolean, CheckConstraint, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.core.types import UTCDateTime
from app.utils.datetime_utils import now_utc


class ReminderJob(Base):
    __tablename__ = "reminder_jobs"
    __table_args__ = (
        CheckConstraint(
            "status IN ('pending', 'locked', 'ready', 'sent_to_outbox', 'sent', 'skipped', 'cancelled', 'failed', 'expired')",
            name="ck_reminder_jobs_status",
        ),
        CheckConstraint(
            "channel IN ('whatsapp', 'sms', 'email', 'voice', 'in_app')",
            name="ck_reminder_jobs_channel",
        ),
        Index("ix_reminder_jobs_workspace_id", "workspace_id"),
        Index("ix_reminder_jobs_event_id", "event_id"),
        Index("ix_reminder_jobs_notification_recipient_id", "notification_recipient_id"),
        Index("ix_reminder_jobs_reminder_rule_id", "reminder_rule_id"),
        Index("ix_reminder_jobs_status", "status"),
        Index("ix_reminder_jobs_scheduled_for", "scheduled_for"),
        Index("ix_reminder_jobs_next_attempt_at", "next_attempt_at"),
        Index("ix_reminder_jobs_workspace_status_scheduled", "workspace_id", "status", "scheduled_for"),
        Index("uq_reminder_jobs_idempotency_key", "idempotency_key", unique=True),
    )

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    workspace_id: Mapped[int] = mapped_column(ForeignKey("workspaces.id"), nullable=False)
    event_id: Mapped[int] = mapped_column(ForeignKey("events.id"), nullable=False)
    notification_recipient_id: Mapped[int] = mapped_column(ForeignKey("notification_recipients.id"), nullable=False)
    reminder_rule_id: Mapped[int] = mapped_column(ForeignKey("reminder_rules.id"), nullable=False)
    status: Mapped[str] = mapped_column(String(50), nullable=False)
    channel: Mapped[str] = mapped_column(String(50), nullable=False)
    scheduled_for: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False)
    locked_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)
    locked_by: Mapped[str | None] = mapped_column(String(255), nullable=True)
    attempt_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    max_attempts: Mapped[int | None] = mapped_column(Integer, nullable=True)
    last_attempt_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)
    next_attempt_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)
    outbound_message_id: Mapped[int | None] = mapped_column(ForeignKey("outbound_messages.id"), nullable=True)
    idempotency_key: Mapped[str] = mapped_column(String(255), nullable=False)
    template_key: Mapped[str | None] = mapped_column(String(255), nullable=True)
    requires_consent: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    requires_opt_out_check: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    requires_template_approval: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    cancelled_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    failure_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=now_utc)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=now_utc, onupdate=now_utc)

    workspace = relationship("Workspace", back_populates="reminder_jobs")
    event = relationship("Event", back_populates="reminder_jobs")
    notification_recipient = relationship("NotificationRecipient", back_populates="reminder_jobs")
    reminder_rule = relationship("ReminderRule", back_populates="reminder_jobs")
    outbound_message = relationship("OutboundMessage")
