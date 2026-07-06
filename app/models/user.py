from datetime import datetime

from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.core.types import UTCDateTime
from app.utils.datetime_utils import now_utc


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    whatsapp_id: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    phone_number: Mapped[str] = mapped_column(String(50), nullable=False)
    name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    timezone: Mapped[str] = mapped_column(String(100), default="America/Sao_Paulo")
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=now_utc)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=now_utc, onupdate=now_utc)

    reminders = relationship("Reminder", back_populates="user")
    message_logs = relationship("MessageLog", back_populates="user")
    pending_reminders = relationship("PendingReminder", back_populates="user")
    outbound_messages = relationship("OutboundMessage", back_populates="user")
    workspace_members = relationship("WorkspaceMember", back_populates="user")
    created_events = relationship("Event", back_populates="created_by_user")
