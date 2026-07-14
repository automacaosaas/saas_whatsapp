from datetime import datetime
from typing import Any

from sqlalchemy import CheckConstraint, ForeignKey, Index, JSON, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.core.types import UTCDateTime
from app.utils.datetime_utils import now_utc


class ChannelPolicyRule(Base):
    """Stores one internal channel allow or deny rule for a workspace.

    An allow rule does not authorize complete delivery, and a deny rule does
    not execute operational blocking by itself.
    """

    __tablename__ = "channel_policy_rules"
    __table_args__ = (
        CheckConstraint(
            "channel IN ('whatsapp', 'sms', 'email', 'voice', 'in_app')",
            name="ck_channel_policy_rules_channel",
        ),
        CheckConstraint(
            "purpose IN ('appointment_reminder', 'appointment_confirmation', 'reschedule', "
            "'follow_up', 'marketing_campaign', 'authentication', 'all')",
            name="ck_channel_policy_rules_purpose",
        ),
        CheckConstraint(
            "recipient_role IN ('primary', 'self', 'patient', 'client', 'reception', 'caregiver', "
            "'family', 'responsible', 'staff', 'admin', 'observer', 'all')",
            name="ck_channel_policy_rules_recipient_role",
        ),
        CheckConstraint(
            "environment IN ('development', 'staging', 'production')",
            name="ck_channel_policy_rules_environment",
        ),
        CheckConstraint(
            "effect IN ('allow', 'deny')",
            name="ck_channel_policy_rules_effect",
        ),
        CheckConstraint(
            "status IN ('draft', 'active', 'disabled', 'archived')",
            name="ck_channel_policy_rules_status",
        ),
        CheckConstraint("length(trim(channel)) > 0", name="ck_channel_policy_rules_channel_not_blank"),
        CheckConstraint("length(trim(purpose)) > 0", name="ck_channel_policy_rules_purpose_not_blank"),
        CheckConstraint(
            "length(trim(recipient_role)) > 0",
            name="ck_channel_policy_rules_recipient_role_not_blank",
        ),
        CheckConstraint(
            "length(trim(environment)) > 0",
            name="ck_channel_policy_rules_environment_not_blank",
        ),
        CheckConstraint("length(trim(effect)) > 0", name="ck_channel_policy_rules_effect_not_blank"),
        CheckConstraint("length(trim(status)) > 0", name="ck_channel_policy_rules_status_not_blank"),
        CheckConstraint(
            "source IS NULL OR length(trim(source)) > 0",
            name="ck_channel_policy_rules_source_not_blank",
        ),
        CheckConstraint(
            "reason IS NULL OR length(reason) <= 1000",
            name="ck_channel_policy_rules_reason_length",
        ),
        CheckConstraint(
            "effective_until IS NULL OR effective_from IS NULL OR effective_until >= effective_from",
            name="ck_channel_policy_rules_effective_period",
        ),
        Index("ix_channel_policy_rules_workspace_id", "workspace_id"),
        Index(
            "ix_channel_policy_rules_workspace_channel_environment",
            "workspace_id",
            "channel",
            "environment",
        ),
        Index("ix_channel_policy_rules_workspace_status", "workspace_id", "status"),
        Index(
            "ix_channel_policy_rules_workspace_match",
            "workspace_id",
            "channel",
            "purpose",
            "recipient_role",
            "environment",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    workspace_id: Mapped[int] = mapped_column(ForeignKey("workspaces.id"), nullable=False)
    channel: Mapped[str] = mapped_column(String(50), nullable=False)
    purpose: Mapped[str] = mapped_column(String(100), nullable=False)
    recipient_role: Mapped[str] = mapped_column(String(50), nullable=False)
    environment: Mapped[str] = mapped_column(String(50), nullable=False)
    effect: Mapped[str] = mapped_column(String(20), nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False)
    effective_from: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)
    effective_until: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)
    source: Mapped[str | None] = mapped_column(String(100), nullable=True)
    reason: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    metadata_payload: Mapped[dict[str, Any] | None] = mapped_column("metadata", JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=now_utc)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=now_utc, onupdate=now_utc)

    workspace = relationship("Workspace", back_populates="channel_policy_rules")
