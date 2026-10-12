from datetime import datetime

from sqlalchemy import BigInteger, CheckConstraint, ForeignKey, Index, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.core.types import UTCDateTime
from app.utils.datetime_utils import now_utc


class InboundEvent(Base):
    __tablename__ = "inbound_events"
    __table_args__ = (
        CheckConstraint(
            "environment IN ('development', 'staging', 'production')",
            name="ck_inbound_events_environment",
        ),
        CheckConstraint(
            "length(trim(provider)) > 0",
            name="ck_inbound_events_provider_not_blank",
        ),
        CheckConstraint(
            "length(trim(provider_account_reference)) > 0",
            name="ck_inbound_events_account_reference_not_blank",
        ),
        CheckConstraint(
            "length(trim(provider_event_id)) > 0",
            name="ck_inbound_events_provider_event_id_not_blank",
        ),
        CheckConstraint(
            "length(trim(event_kind)) > 0",
            name="ck_inbound_events_event_kind_not_blank",
        ),
        CheckConstraint(
            "length(trim(schema_version)) > 0",
            name="ck_inbound_events_schema_version_not_blank",
        ),
        CheckConstraint(
            "authenticity_result IN ('verified', 'failed', 'indeterminate')",
            name="ck_inbound_events_authenticity_result",
        ),
        CheckConstraint(
            "payload_reference IS NULL OR length(trim(payload_reference)) > 0",
            name="ck_inbound_events_payload_reference_not_blank",
        ),
        CheckConstraint(
            "payload_fingerprint IS NULL OR length(trim(payload_fingerprint)) = 64",
            name="ck_inbound_events_payload_fingerprint_length",
        ),
        CheckConstraint(
            "processing_state IN ('pending', 'processing', 'processed', "
            "'retryable_failed', 'manual_review', 'dead_letter')",
            name="ck_inbound_events_processing_state",
        ),
        CheckConstraint(
            "attempt_count >= 0",
            name="ck_inbound_events_attempt_count_nonnegative",
        ),
        CheckConstraint(
            "processing_locked_by IS NULL OR length(trim(processing_locked_by)) > 0",
            name="ck_inbound_events_claim_owner_not_blank",
        ),
        CheckConstraint(
            "processing_lock_token IS NULL OR length(trim(processing_lock_token)) = 36",
            name="ck_inbound_events_claim_token_length",
        ),
        CheckConstraint(
            "processing_version IS NULL OR length(trim(processing_version)) > 0",
            name="ck_inbound_events_claim_version_not_blank",
        ),
        CheckConstraint(
            "processing_fence IS NULL OR processing_fence >= 0",
            name="ck_inbound_events_claim_fence_nonnegative",
        ),
        CheckConstraint(
            "max_attempts IS NULL OR max_attempts > 0",
            name="ck_inbound_events_claim_max_attempts_positive",
        ),
        CheckConstraint(
            "max_attempts IS NULL OR attempt_count <= max_attempts",
            name="ck_inbound_events_claim_attempt_limit",
        ),
        CheckConstraint(
            "(processing_locked_at IS NULL AND processing_lock_expires_at IS NULL) OR "
            "(processing_locked_at IS NOT NULL AND processing_lock_expires_at IS NOT NULL AND "
            "processing_lock_expires_at > processing_locked_at)",
            name="ck_inbound_events_claim_lease_window",
        ),
        CheckConstraint(
            "(processing_locked_by IS NULL AND processing_lock_token IS NULL AND "
            "processing_locked_at IS NULL AND processing_lock_expires_at IS NULL AND "
            "processing_fence IS NULL AND last_attempt_at IS NULL AND "
            "max_attempts IS NULL AND processing_version IS NULL) OR "
            "(processing_fence IS NOT NULL AND max_attempts IS NOT NULL AND "
            "processing_version IS NOT NULL AND length(trim(processing_version)) > 0 AND "
            "attempt_count <= max_attempts AND "
            "((attempt_count = 0 AND processing_fence = 0 AND last_attempt_at IS NULL) OR "
            "(attempt_count > 0 AND processing_fence > 0 AND last_attempt_at IS NOT NULL)) AND "
            "((processing_state = 'processing' AND processing_locked_by IS NOT NULL AND "
            "processing_lock_token IS NOT NULL AND processing_locked_at IS NOT NULL AND "
            "processing_lock_expires_at IS NOT NULL) OR "
            "(processing_state != 'processing' AND processing_locked_by IS NULL AND "
            "processing_lock_token IS NULL AND processing_locked_at IS NULL AND "
            "processing_lock_expires_at IS NULL)))",
            name="ck_inbound_events_claim_bundle",
        ),
        CheckConstraint(
            "(processing_state = 'processed' AND processed_at IS NOT NULL AND "
            "next_attempt_at IS NULL AND last_failure_code IS NULL) OR "
            "(processing_state = 'retryable_failed' AND processed_at IS NULL AND "
            "next_attempt_at IS NOT NULL AND last_failure_code IS NOT NULL AND "
            "length(trim(last_failure_code)) > 0) OR "
            "(processing_state IN ('manual_review', 'dead_letter') AND "
            "processed_at IS NULL AND next_attempt_at IS NULL AND "
            "last_failure_code IS NOT NULL AND length(trim(last_failure_code)) > 0) OR "
            "(processing_state IN ('pending', 'processing') AND processed_at IS NULL AND "
            "next_attempt_at IS NULL AND last_failure_code IS NULL)",
            name="ck_inbound_events_processing_bundle",
        ),
        UniqueConstraint(
            "workspace_id",
            "environment",
            "provider",
            "provider_account_reference",
            "provider_event_id",
            name="uq_inbound_events_external_identity",
        ),
        UniqueConstraint(
            "workspace_id",
            "environment",
            "provider",
            "provider_account_reference",
            "id",
            name="uq_inbound_events_scope_id",
        ),
        Index(
            "ix_inbound_events_workspace_processing_due",
            "workspace_id",
            "environment",
            "processing_state",
            "next_attempt_at",
        ),
        Index(
            "ix_inbound_events_workspace_claim_selection",
            "workspace_id",
            "environment",
            "processing_state",
            "next_attempt_at",
            "received_at",
            "id",
        ),
        Index(
            "ix_inbound_events_workspace_claim_lease",
            "workspace_id",
            "environment",
            "processing_state",
            "processing_lock_expires_at",
        ),
        Index(
            "ix_inbound_events_workspace_received_at",
            "workspace_id",
            "environment",
            "received_at",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    workspace_id: Mapped[int] = mapped_column(
        ForeignKey("workspaces.id", ondelete="CASCADE"),
        nullable=False,
    )
    environment: Mapped[str] = mapped_column(String(20), nullable=False)
    provider: Mapped[str] = mapped_column(String(50), nullable=False)
    provider_account_reference: Mapped[str] = mapped_column(String(255), nullable=False)
    provider_event_id: Mapped[str] = mapped_column(String(255), nullable=False)
    event_kind: Mapped[str] = mapped_column(String(100), nullable=False)
    schema_version: Mapped[str] = mapped_column(String(50), nullable=False)
    authenticity_result: Mapped[str] = mapped_column(String(20), nullable=False)
    received_at: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False)
    provider_occurred_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)
    payload_reference: Mapped[str | None] = mapped_column(String(500), nullable=True)
    payload_fingerprint: Mapped[str | None] = mapped_column(String(64), nullable=True)
    processing_state: Mapped[str] = mapped_column(String(30), default="pending", nullable=False)
    attempt_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    next_attempt_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)
    processed_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)
    last_failure_code: Mapped[str | None] = mapped_column(String(100), nullable=True)
    processing_locked_by: Mapped[str | None] = mapped_column(String(255), nullable=True)
    processing_lock_token: Mapped[str | None] = mapped_column(String(36), nullable=True)
    processing_locked_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)
    processing_lock_expires_at: Mapped[datetime | None] = mapped_column(
        UTCDateTime(),
        nullable=True,
    )
    processing_fence: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    last_attempt_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)
    max_attempts: Mapped[int | None] = mapped_column(Integer, nullable=True)
    processing_version: Mapped[str | None] = mapped_column(String(50), nullable=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=now_utc, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        UTCDateTime(),
        default=now_utc,
        onupdate=now_utc,
        nullable=False,
    )

    workspace = relationship("Workspace")
    messages = relationship(
        "InboundMessage",
        back_populates="inbound_event",
        cascade="all, delete-orphan",
    )
