from datetime import datetime

from sqlalchemy import CheckConstraint, ForeignKeyConstraint, Index, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.core.types import UTCDateTime
from app.utils.datetime_utils import now_utc


class InboundMessage(Base):
    __tablename__ = "inbound_messages"
    __table_args__ = (
        CheckConstraint(
            "environment IN ('development', 'staging', 'production')",
            name="ck_inbound_messages_environment",
        ),
        CheckConstraint(
            "length(trim(provider)) > 0",
            name="ck_inbound_messages_provider_not_blank",
        ),
        CheckConstraint(
            "length(trim(provider_account_reference)) > 0",
            name="ck_inbound_messages_account_reference_not_blank",
        ),
        CheckConstraint(
            "length(trim(provider_message_id)) > 0",
            name="ck_inbound_messages_provider_message_id_not_blank",
        ),
        CheckConstraint(
            "length(trim(channel)) > 0",
            name="ck_inbound_messages_channel_not_blank",
        ),
        CheckConstraint(
            "length(trim(sender_external_id)) > 0",
            name="ck_inbound_messages_sender_external_id_not_blank",
        ),
        CheckConstraint(
            "sender_identity_normalization_version IS NULL OR "
            "length(trim(sender_identity_normalization_version)) > 0",
            name="ck_inbound_messages_sender_norm_version_not_blank",
        ),
        CheckConstraint(
            "length(trim(message_type)) > 0",
            name="ck_inbound_messages_message_type_not_blank",
        ),
        CheckConstraint(
            "ordering_key IS NULL OR length(trim(ordering_key)) > 0",
            name="ck_inbound_messages_ordering_key_not_blank",
        ),
        CheckConstraint(
            "provider_sequence IS NULL OR length(trim(provider_sequence)) > 0",
            name="ck_inbound_messages_provider_sequence_not_blank",
        ),
        CheckConstraint(
            "content_reference IS NULL OR length(trim(content_reference)) > 0",
            name="ck_inbound_messages_content_reference_not_blank",
        ),
        CheckConstraint(
            "content_fingerprint IS NULL OR length(trim(content_fingerprint)) = 64",
            name="ck_inbound_messages_content_fingerprint_length",
        ),
        CheckConstraint(
            "processing_state IN ('pending', 'processing', 'processed', "
            "'retryable_failed', 'manual_review', 'dead_letter')",
            name="ck_inbound_messages_processing_state",
        ),
        CheckConstraint(
            "length(trim(processing_version)) > 0",
            name="ck_inbound_messages_processing_version_not_blank",
        ),
        CheckConstraint(
            "(processing_state = 'processed' AND processed_at IS NOT NULL) OR "
            "(processing_state != 'processed' AND processed_at IS NULL)",
            name="ck_inbound_messages_processing_bundle",
        ),
        CheckConstraint(
            "reply_to_provider_message_id IS NULL OR "
            "length(trim(reply_to_provider_message_id)) > 0",
            name="ck_inbound_messages_reply_to_not_blank",
        ),
        ForeignKeyConstraint(
            [
                "workspace_id",
                "environment",
                "provider",
                "provider_account_reference",
                "inbound_event_id",
            ],
            [
                "inbound_events.workspace_id",
                "inbound_events.environment",
                "inbound_events.provider",
                "inbound_events.provider_account_reference",
                "inbound_events.id",
            ],
            name="fk_inbound_messages_scoped_event",
            ondelete="CASCADE",
        ),
        UniqueConstraint(
            "workspace_id",
            "environment",
            "provider",
            "provider_account_reference",
            "provider_message_id",
            name="uq_inbound_messages_external_identity",
        ),
        Index("ix_inbound_messages_event_id", "inbound_event_id"),
        Index(
            "ix_inbound_messages_workspace_processing",
            "workspace_id",
            "environment",
            "processing_state",
        ),
        Index(
            "ix_inbound_messages_workspace_received_at",
            "workspace_id",
            "environment",
            "received_at",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    workspace_id: Mapped[int] = mapped_column(Integer, nullable=False)
    environment: Mapped[str] = mapped_column(String(20), nullable=False)
    provider: Mapped[str] = mapped_column(String(50), nullable=False)
    provider_account_reference: Mapped[str] = mapped_column(String(255), nullable=False)
    inbound_event_id: Mapped[int] = mapped_column(Integer, nullable=False)
    provider_message_id: Mapped[str] = mapped_column(String(255), nullable=False)
    channel: Mapped[str] = mapped_column(String(50), nullable=False)
    sender_external_id: Mapped[str] = mapped_column(String(255), nullable=False)
    sender_identity_normalization_version: Mapped[str | None] = mapped_column(
        String(50),
        nullable=True,
    )
    message_type: Mapped[str] = mapped_column(String(50), nullable=False)
    provider_occurred_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)
    received_at: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False)
    ordering_key: Mapped[str | None] = mapped_column(String(255), nullable=True)
    provider_sequence: Mapped[str | None] = mapped_column(String(255), nullable=True)
    content_reference: Mapped[str | None] = mapped_column(String(500), nullable=True)
    content_fingerprint: Mapped[str | None] = mapped_column(String(64), nullable=True)
    processing_state: Mapped[str] = mapped_column(String(30), default="pending", nullable=False)
    processing_version: Mapped[str] = mapped_column(String(50), nullable=False)
    processed_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)
    reply_to_provider_message_id: Mapped[str | None] = mapped_column(String(255), nullable=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=now_utc, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        UTCDateTime(),
        default=now_utc,
        onupdate=now_utc,
        nullable=False,
    )

    inbound_event = relationship("InboundEvent", back_populates="messages")
