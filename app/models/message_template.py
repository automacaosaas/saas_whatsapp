from datetime import datetime
from typing import Any

from sqlalchemy import CheckConstraint, ForeignKey, Index, Integer, JSON, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.core.types import UTCDateTime
from app.utils.datetime_utils import now_utc


class MessageTemplate(Base):
    """Records an internal template version and its last known provider state.

    A record, including one marked active and approved, does not authorize
    delivery and does not call a provider.
    """

    __tablename__ = "message_templates"
    __table_args__ = (
        CheckConstraint(
            "channel IN ('whatsapp', 'sms', 'email', 'voice', 'in_app')",
            name="ck_message_templates_channel",
        ),
        CheckConstraint(
            "provider IN ('meta', 'twilio', 'sendgrid', 'internal', 'other')",
            name="ck_message_templates_provider",
        ),
        CheckConstraint(
            "category IN ('utility', 'marketing', 'authentication')",
            name="ck_message_templates_category",
        ),
        CheckConstraint(
            "purpose IN ('appointment_reminder', 'appointment_confirmation', 'reschedule', "
            "'follow_up', 'marketing_campaign', 'authentication')",
            name="ck_message_templates_purpose",
        ),
        CheckConstraint(
            "internal_status IN ('draft', 'active', 'paused', 'disabled', 'archived')",
            name="ck_message_templates_internal_status",
        ),
        CheckConstraint(
            "provider_status IN ('unknown', 'pending', 'approved', 'rejected', 'paused', 'disabled', 'deleted')",
            name="ck_message_templates_provider_status",
        ),
        CheckConstraint(
            "environment IN ('development', 'staging', 'production')",
            name="ck_message_templates_environment",
        ),
        CheckConstraint("version >= 1", name="ck_message_templates_version_positive"),
        CheckConstraint(
            "length(trim(template_key)) > 0",
            name="ck_message_templates_template_key_not_blank",
        ),
        CheckConstraint(
            "length(trim(language)) > 0",
            name="ck_message_templates_language_not_blank",
        ),
        CheckConstraint(
            "length(trim(provider_account_reference)) > 0",
            name="ck_message_templates_provider_account_reference_not_blank",
        ),
        CheckConstraint(
            "rendering_version IS NULL OR length(trim(rendering_version)) > 0",
            name="ck_message_templates_rendering_version_not_blank",
        ),
        CheckConstraint(
            "rendering_version IS NULL OR rendering_version = 'restricted-components-v1'",
            name="ck_message_templates_rendering_version_supported",
        ),
        CheckConstraint(
            "valid_until IS NULL OR valid_from IS NULL OR valid_until >= valid_from",
            name="ck_message_templates_validity_window",
        ),
        UniqueConstraint(
            "workspace_id",
            "channel",
            "provider",
            "template_key",
            "language",
            "version",
            "environment",
            "provider_account_reference",
            name="uq_message_templates_logical_identity",
        ),
        UniqueConstraint("workspace_id", "id", name="uq_message_templates_workspace_id_id"),
        Index("ix_message_templates_workspace_id", "workspace_id"),
        Index("ix_message_templates_template_key", "template_key"),
        Index("ix_message_templates_internal_status", "internal_status"),
        Index("ix_message_templates_provider_status", "provider_status"),
        Index("ix_message_templates_workspace_internal_status", "workspace_id", "internal_status"),
        Index("ix_message_templates_workspace_provider_status", "workspace_id", "provider_status"),
        Index("ix_message_templates_workspace_channel_provider", "workspace_id", "channel", "provider"),
        Index(
            "ix_message_templates_workspace_key_language",
            "workspace_id",
            "template_key",
            "language",
        ),
        Index("ix_message_templates_workspace_environment", "workspace_id", "environment"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    workspace_id: Mapped[int] = mapped_column(ForeignKey("workspaces.id"), nullable=False)
    channel: Mapped[str] = mapped_column(String(50), nullable=False)
    provider: Mapped[str] = mapped_column(String(50), nullable=False)
    template_key: Mapped[str] = mapped_column(String(255), nullable=False)
    provider_template_id: Mapped[str | None] = mapped_column(String(255), nullable=True)
    provider_template_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    language: Mapped[str] = mapped_column(String(20), nullable=False)
    category: Mapped[str] = mapped_column(String(50), nullable=False)
    purpose: Mapped[str] = mapped_column(String(100), nullable=False)
    version: Mapped[int] = mapped_column(Integer, nullable=False)
    internal_status: Mapped[str] = mapped_column(String(50), nullable=False)
    provider_status: Mapped[str] = mapped_column(String(50), nullable=False)
    environment: Mapped[str] = mapped_column(String(50), nullable=False)
    provider_account_reference: Mapped[str] = mapped_column(String(255), nullable=False)
    content_fingerprint: Mapped[str | None] = mapped_column(String(255), nullable=True)
    rendering_version: Mapped[str | None] = mapped_column(String(50), nullable=True)
    variable_schema: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    components: Mapped[list[dict[str, Any]] | None] = mapped_column(JSON, nullable=True)
    approved_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)
    rejected_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)
    paused_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)
    disabled_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)
    last_synced_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)
    valid_from: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)
    valid_until: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)
    metadata_payload: Mapped[dict[str, Any] | None] = mapped_column("metadata", JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=now_utc)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=now_utc, onupdate=now_utc)

    workspace = relationship("Workspace", back_populates="message_templates")
