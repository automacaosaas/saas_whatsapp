from datetime import datetime

from sqlalchemy import CheckConstraint, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.core.types import UTCDateTime
from app.utils.datetime_utils import now_utc


class Event(Base):
    __tablename__ = "events"
    __table_args__ = (
        CheckConstraint(
            "type IN ('personal_reminder', 'appointment', 'follow_up', 'task', 'payment_due', 'medication', 'custom')",
            name="ck_events_type",
        ),
        CheckConstraint(
            "status IN ('draft', 'scheduled', 'awaiting_confirmation', 'confirmed', 'reschedule_requested', "
            "'cancelled', 'completed', 'missed', 'failed')",
            name="ck_events_status",
        ),
        Index("ix_events_workspace_id", "workspace_id"),
        Index("ix_events_starts_at", "starts_at"),
        Index("ix_events_status", "status"),
        Index("ix_events_source_type_source_id", "source_type", "source_id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    workspace_id: Mapped[int] = mapped_column(ForeignKey("workspaces.id"), nullable=False)
    created_by_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    primary_contact_id: Mapped[int | None] = mapped_column(ForeignKey("contacts.id"), nullable=True)
    type: Mapped[str] = mapped_column(String(50), nullable=False)
    status: Mapped[str] = mapped_column(String(50), nullable=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    starts_at: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False)
    ends_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)
    timezone: Mapped[str | None] = mapped_column(String(100), nullable=True)
    source_type: Mapped[str | None] = mapped_column(String(50), nullable=True)
    source_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=now_utc)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=now_utc, onupdate=now_utc)

    workspace = relationship("Workspace", back_populates="events")
    created_by_user = relationship("User", back_populates="created_events")
    primary_contact = relationship("Contact", back_populates="primary_events")
    notification_recipients = relationship("NotificationRecipient", back_populates="event")
    reminder_rules = relationship("ReminderRule", back_populates="event")
    reminder_jobs = relationship("ReminderJob", back_populates="event")
