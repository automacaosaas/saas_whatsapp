from datetime import datetime
from typing import Any

from sqlalchemy import (
    JSON,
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


class OutboundMessage(Base):
    __tablename__ = "outbound_messages"
    __table_args__ = (
        CheckConstraint(
            "environment IS NULL OR environment IN ('development', 'staging', 'production')",
            name="ck_outbound_messages_environment",
        ),
        CheckConstraint(
            "purpose IS NULL OR purpose IN ('appointment_reminder', 'appointment_confirmation', 'reschedule', "
            "'follow_up', 'marketing_campaign', 'authentication')",
            name="ck_outbound_messages_purpose",
        ),
        CheckConstraint(
            "provider IS NULL OR provider IN ('meta', 'twilio', 'sendgrid', 'internal', 'other')",
            name="ck_outbound_messages_provider",
        ),
        CheckConstraint(
            "reminder_job_id IS NULL OR workspace_id IS NOT NULL",
            name="ck_outbound_messages_job_workspace",
        ),
        CheckConstraint(
            "destination IS NULL OR length(trim(destination)) > 0",
            name="ck_outbound_messages_destination_not_blank",
        ),
        CheckConstraint(
            "recipient_role IS NULL OR recipient_role IN ('primary', 'self', 'patient', 'client', "
            "'reception', 'caregiver', 'family', 'responsible', 'staff', 'admin', 'observer')",
            name="ck_outbound_messages_recipient_role",
        ),
        CheckConstraint(
            "destination_normalization_version IS NULL OR "
            "length(trim(destination_normalization_version)) > 0",
            name="ck_outbound_messages_dest_norm_version_not_blank",
        ),
        CheckConstraint(
            "destination_normalization_version IS NULL OR "
            "(channel = 'whatsapp' AND destination_normalization_version = 'whatsapp-e164-v1')",
            name="ck_outbound_messages_dest_norm_version_supported",
        ),
        CheckConstraint(
            "destination_normalization_version IS NULL OR destination IS NOT NULL",
            name="ck_outbound_messages_destination_normalization_bundle",
        ),
        CheckConstraint(
            "provider_account_reference IS NULL OR length(trim(provider_account_reference)) > 0",
            name="ck_outbound_messages_provider_account_reference_not_blank",
        ),
        CheckConstraint(
            "provider_route_key IS NULL OR length(trim(provider_route_key)) > 0",
            name="ck_outbound_messages_provider_route_key_not_blank",
        ),
        CheckConstraint(
            "message_template_id IS NULL OR workspace_id IS NOT NULL",
            name="ck_outbound_messages_template_workspace",
        ),
        CheckConstraint(
            "template_version IS NULL OR template_version >= 1",
            name="ck_outbound_messages_template_version_positive",
        ),
        CheckConstraint(
            "template_content_fingerprint IS NULL OR length(trim(template_content_fingerprint)) > 0",
            name="ck_outbound_messages_template_content_fingerprint_not_blank",
        ),
        CheckConstraint(
            "provider_template_id IS NULL OR length(trim(provider_template_id)) > 0",
            name="ck_outbound_messages_provider_template_id_not_blank",
        ),
        CheckConstraint(
            "rendering_version IS NULL OR length(trim(rendering_version)) > 0",
            name="ck_outbound_messages_rendering_version_not_blank",
        ),
        CheckConstraint(
            "rendering_version IS NULL OR rendering_version = 'restricted-components-v1'",
            name="ck_outbound_messages_rendering_version_supported",
        ),
        CheckConstraint(
            "rendered_components_fingerprint IS NULL OR "
            "length(trim(rendered_components_fingerprint)) > 0",
            name="ck_outbound_messages_rendered_components_fingerprint_not_blank",
        ),
        CheckConstraint(
            "rendered_components_fingerprint IS NULL OR length(rendered_components_fingerprint) = 64",
            name="ck_outbound_messages_rendered_components_fingerprint_length",
        ),
        CheckConstraint(
            "(rendering_version IS NULL AND rendered_components_fingerprint IS NULL) OR "
            "(rendering_version IS NOT NULL AND rendered_components_fingerprint IS NOT NULL)",
            name="ck_outbound_messages_rendering_bundle",
        ),
        CheckConstraint(
            "(message_template_id IS NULL AND template_version IS NULL AND template_content_fingerprint IS NULL) OR "
            "(message_template_id IS NOT NULL AND template_version IS NOT NULL AND "
            "template_content_fingerprint IS NOT NULL)",
            name="ck_outbound_messages_template_snapshot_bundle",
        ),
        ForeignKeyConstraint(
            ["workspace_id", "reminder_job_id"],
            ["reminder_jobs.workspace_id", "reminder_jobs.id"],
            name="fk_outbound_messages_workspace_reminder_job",
            use_alter=True,
        ),
        ForeignKeyConstraint(
            ["workspace_id", "message_template_id"],
            ["message_templates.workspace_id", "message_templates.id"],
            name="fk_outbound_messages_workspace_message_template",
        ),
        UniqueConstraint("workspace_id", "id", name="uq_outbound_messages_workspace_id_id"),
        UniqueConstraint("reminder_job_id", name="uq_outbound_messages_reminder_job_id"),
        Index("uq_outbound_messages_idempotency_key", "idempotency_key", unique=True),
        Index("ix_outbound_messages_workspace_id", "workspace_id"),
        Index("ix_outbound_messages_workspace_message_template", "workspace_id", "message_template_id"),
        Index(
            "ix_outbound_messages_workspace_status_next_attempt",
            "workspace_id",
            "status",
            "next_attempt_at",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    reminder_id: Mapped[int | None] = mapped_column(ForeignKey("reminders.id"), nullable=True)
    workspace_id: Mapped[int | None] = mapped_column(
        ForeignKey("workspaces.id", name="fk_outbound_messages_workspace_id_workspaces"),
        nullable=True,
    )
    reminder_job_id: Mapped[int | None] = mapped_column(nullable=True)
    message_template_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    phone_number: Mapped[str | None] = mapped_column(String(50), nullable=True)
    destination: Mapped[str | None] = mapped_column(String(255), nullable=True)
    recipient_role: Mapped[str | None] = mapped_column(String(50), nullable=True)
    destination_normalization_version: Mapped[str | None] = mapped_column(String(50), nullable=True)
    channel: Mapped[str] = mapped_column(String(20), nullable=False, default="whatsapp")
    environment: Mapped[str | None] = mapped_column(String(50), nullable=True)
    purpose: Mapped[str | None] = mapped_column(String(100), nullable=True)
    provider: Mapped[str | None] = mapped_column(String(50), nullable=True)
    provider_account_reference: Mapped[str | None] = mapped_column(String(255), nullable=True)
    provider_route_key: Mapped[str | None] = mapped_column(String(255), nullable=True)
    eligibility_evaluated_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)
    message_type: Mapped[str] = mapped_column(String(20), nullable=False)
    body: Mapped[str | None] = mapped_column(Text, nullable=True)
    template_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    template_language: Mapped[str | None] = mapped_column(String(20), nullable=True)
    template_version: Mapped[int | None] = mapped_column(Integer, nullable=True)
    template_content_fingerprint: Mapped[str | None] = mapped_column(String(255), nullable=True)
    provider_template_id: Mapped[str | None] = mapped_column(String(255), nullable=True)
    rendering_version: Mapped[str | None] = mapped_column(String(50), nullable=True)
    rendered_components_fingerprint: Mapped[str | None] = mapped_column(String(64), nullable=True)
    template_components: Mapped[list[dict[str, Any]] | None] = mapped_column(JSON, nullable=True)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="pending")
    attempt_count: Mapped[int] = mapped_column(default=0, nullable=False)
    max_attempts: Mapped[int] = mapped_column(default=3, nullable=False)
    next_attempt_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=now_utc, nullable=False)
    last_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    provider_message_id: Mapped[str | None] = mapped_column(String(255), nullable=True)
    idempotency_key: Mapped[str] = mapped_column(String(255), nullable=False)
    raw_payload: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=now_utc)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=now_utc, onupdate=now_utc)

    user = relationship("User", back_populates="outbound_messages")
    reminder = relationship("Reminder", back_populates="outbound_messages")
    message_template = relationship(
        "MessageTemplate",
        primaryjoin=(
            "and_(OutboundMessage.workspace_id == MessageTemplate.workspace_id, "
            "OutboundMessage.message_template_id == MessageTemplate.id)"
        ),
        foreign_keys="[OutboundMessage.workspace_id, OutboundMessage.message_template_id]",
        viewonly=True,
    )
    reminder_job = relationship(
        "ReminderJob",
        primaryjoin=(
            "and_(OutboundMessage.workspace_id == ReminderJob.workspace_id, "
            "OutboundMessage.reminder_job_id == ReminderJob.id)"
        ),
        foreign_keys="[OutboundMessage.workspace_id, OutboundMessage.reminder_job_id]",
        back_populates="prepared_outbound_message",
    )
    dispatch_attempts = relationship(
        "OutboundDispatchAttempt",
        back_populates="outbound_message",
        cascade="all, delete-orphan",
    )
