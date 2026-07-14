from datetime import datetime

from sqlalchemy import CheckConstraint, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.core.types import UTCDateTime
from app.utils.datetime_utils import now_utc


class Workspace(Base):
    __tablename__ = "workspaces"
    __table_args__ = (
        CheckConstraint(
            "type IN ('personal', 'clinic', 'business', 'caregiver')",
            name="ck_workspaces_type",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    type: Mapped[str] = mapped_column(String(50), nullable=False)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=now_utc)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=now_utc, onupdate=now_utc)

    members = relationship("WorkspaceMember", back_populates="workspace")
    contacts = relationship("Contact", back_populates="workspace")
    events = relationship("Event", back_populates="workspace")
    notification_recipients = relationship("NotificationRecipient", back_populates="workspace")
    reminder_rules = relationship("ReminderRule", back_populates="workspace")
    reminder_jobs = relationship("ReminderJob", back_populates="workspace")
    consent_logs = relationship("ConsentLog", back_populates="workspace")
    opt_out_logs = relationship("OptOutLog", back_populates="workspace")
    message_templates = relationship("MessageTemplate", back_populates="workspace")
    channel_policy_rules = relationship("ChannelPolicyRule", back_populates="workspace")
