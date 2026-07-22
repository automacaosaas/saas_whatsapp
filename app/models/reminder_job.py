from datetime import datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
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
        CheckConstraint(
            "environment IS NULL OR environment IN ('development', 'staging', 'production')",
            name="ck_reminder_jobs_environment",
        ),
        CheckConstraint(
            "purpose IS NULL OR purpose IN ('appointment_reminder', 'appointment_confirmation', 'reschedule', "
            "'follow_up', 'marketing_campaign')",
            name="ck_reminder_jobs_purpose",
        ),
        CheckConstraint(
            "provider IS NULL OR provider IN ('meta', 'twilio', 'sendgrid', 'internal', 'other')",
            name="ck_reminder_jobs_provider",
        ),
        CheckConstraint(
            "provider_account_reference IS NULL OR length(trim(provider_account_reference)) > 0",
            name="ck_reminder_jobs_provider_account_reference_not_blank",
        ),
        CheckConstraint(
            "provider_route_key IS NULL OR length(trim(provider_route_key)) > 0",
            name="ck_reminder_jobs_provider_route_key_not_blank",
        ),
        CheckConstraint(
            "(provider IS NULL AND provider_account_reference IS NULL AND provider_route_key IS NULL) OR "
            "(provider IS NOT NULL AND provider_account_reference IS NOT NULL AND "
            "provider_route_key IS NOT NULL AND environment IS NOT NULL)",
            name="ck_reminder_jobs_provider_route_bundle",
        ),
        CheckConstraint(
            "attempt_count IS NULL OR attempt_count >= 0",
            name="ck_reminder_jobs_attempt_count_non_negative",
        ),
        CheckConstraint(
            "max_attempts IS NULL OR max_attempts > 0",
            name="ck_reminder_jobs_max_attempts_positive",
        ),
        CheckConstraint(
            "(locked_at IS NULL AND locked_by IS NULL AND lock_expires_at IS NULL AND lock_token IS NULL) OR "
            "(locked_at IS NOT NULL AND locked_by IS NOT NULL AND length(trim(locked_by)) > 0 AND "
            "((lock_expires_at IS NULL AND lock_token IS NULL) OR "
            "(lock_expires_at IS NOT NULL AND lock_token IS NOT NULL AND length(trim(lock_token)) > 0 "
            "AND lock_expires_at > locked_at)))",
            name="ck_reminder_jobs_lease_transition",
        ),
        ForeignKeyConstraint(
            ["workspace_id", "message_template_id"],
            ["message_templates.workspace_id", "message_templates.id"],
            name="fk_reminder_jobs_workspace_message_template",
        ),
        UniqueConstraint("workspace_id", "id", name="uq_reminder_jobs_workspace_id_id"),
        Index("ix_reminder_jobs_workspace_id", "workspace_id"),
        Index("ix_reminder_jobs_event_id", "event_id"),
        Index("ix_reminder_jobs_notification_recipient_id", "notification_recipient_id"),
        Index("ix_reminder_jobs_reminder_rule_id", "reminder_rule_id"),
        Index("ix_reminder_jobs_status", "status"),
        Index("ix_reminder_jobs_scheduled_for", "scheduled_for"),
        Index("ix_reminder_jobs_next_attempt_at", "next_attempt_at"),
        Index("ix_reminder_jobs_workspace_status_scheduled", "workspace_id", "status", "scheduled_for"),
        Index(
            "ix_reminder_jobs_workspace_status_schedule_retry",
            "workspace_id",
            "status",
            "scheduled_for",
            "next_attempt_at",
        ),
        Index(
            "ix_reminder_jobs_workspace_status_lock_expires",
            "workspace_id",
            "status",
            "lock_expires_at",
        ),
        Index("ix_reminder_jobs_workspace_message_template", "workspace_id", "message_template_id"),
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
    environment: Mapped[str | None] = mapped_column(String(50), nullable=True)
    purpose: Mapped[str | None] = mapped_column(String(100), nullable=True)
    message_template_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    provider: Mapped[str | None] = mapped_column(String(50), nullable=True)
    provider_account_reference: Mapped[str | None] = mapped_column(String(255), nullable=True)
    provider_route_key: Mapped[str | None] = mapped_column(String(255), nullable=True)
    locked_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)
    locked_by: Mapped[str | None] = mapped_column(String(255), nullable=True)
    lock_expires_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)
    lock_token: Mapped[str | None] = mapped_column(String(255), nullable=True)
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
    message_template = relationship(
        "MessageTemplate",
        primaryjoin=(
            "and_(ReminderJob.workspace_id == MessageTemplate.workspace_id, "
            "ReminderJob.message_template_id == MessageTemplate.id)"
        ),
        foreign_keys="[ReminderJob.workspace_id, ReminderJob.message_template_id]",
        viewonly=True,
    )
    outbound_message = relationship(
        "OutboundMessage",
        foreign_keys=[outbound_message_id],
        viewonly=True,
    )
    prepared_outbound_message = relationship(
        "OutboundMessage",
        primaryjoin=(
            "and_(ReminderJob.workspace_id == OutboundMessage.workspace_id, "
            "ReminderJob.id == OutboundMessage.reminder_job_id)"
        ),
        foreign_keys="[OutboundMessage.workspace_id, OutboundMessage.reminder_job_id]",
        back_populates="reminder_job",
        uselist=False,
    )
