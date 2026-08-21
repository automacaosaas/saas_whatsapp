from datetime import datetime

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    ForeignKeyConstraint,
    Index,
    Integer,
    String,
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.core.types import UTCDateTime
from app.utils.datetime_utils import now_utc


class OutboundDispatchAttempt(Base):
    __tablename__ = "outbound_dispatch_attempts"
    __table_args__ = (
        CheckConstraint(
            "length(trim(attempt_id)) = 36",
            name="ck_outbound_dispatch_attempts_attempt_id_length",
        ),
        CheckConstraint(
            "length(trim(provider_request_id)) > 0",
            name="ck_outbound_dispatch_attempts_request_id_not_blank",
        ),
        CheckConstraint(
            "length(trim(dispatch_owner)) > 0",
            name="ck_outbound_dispatch_attempts_owner_not_blank",
        ),
        CheckConstraint(
            "length(trim(dispatch_token)) = 36",
            name="ck_outbound_dispatch_attempts_token_length",
        ),
        CheckConstraint(
            "dispatch_lock_expires_at > dispatch_locked_at",
            name="ck_outbound_dispatch_attempts_lease_window",
        ),
        CheckConstraint(
            "claim_status IN ('active', 'released', 'lost')",
            name="ck_outbound_dispatch_attempts_claim_status",
        ),
        CheckConstraint(
            "(claim_status = 'active' AND claim_ended_at IS NULL AND claim_end_reason IS NULL) OR "
            "(claim_status IN ('released', 'lost') AND claim_ended_at IS NOT NULL AND "
            "claim_end_reason IS NOT NULL AND length(trim(claim_end_reason)) > 0 AND "
            "claim_ended_at >= dispatch_locked_at)",
            name="ck_outbound_dispatch_attempts_claim_end_bundle",
        ),
        CheckConstraint(
            "(revalidation_decision IS NULL AND revalidation_primary_reason IS NULL AND "
            "revalidation_reason_codes IS NULL AND revalidation_evaluated_at IS NULL AND "
            "revalidation_valid_until IS NULL AND revalidation_retryable IS NULL) OR "
            "(revalidation_decision IN ('passed', 'blocked', 'indeterminate') AND "
            "revalidation_primary_reason IS NOT NULL AND "
            "length(trim(revalidation_primary_reason)) > 0 AND "
            "revalidation_reason_codes IS NOT NULL AND revalidation_evaluated_at IS NOT NULL AND "
            "revalidation_valid_until IS NOT NULL AND revalidation_retryable IS NOT NULL AND "
            "revalidation_valid_until > revalidation_evaluated_at)",
            name="ck_outbound_dispatch_attempts_revalidation_bundle",
        ),
        CheckConstraint(
            "provider_outcome IN ('not_started', 'in_flight', 'accepted', 'rejected', 'unknown')",
            name="ck_outbound_dispatch_attempts_provider_outcome",
        ),
        CheckConstraint(
            "(provider_outcome = 'not_started' AND provider_invoked_at IS NULL AND "
            "provider_outcome_recorded_at IS NULL AND provider_message_id IS NULL AND "
            "provider_reason_code IS NULL) OR "
            "(provider_outcome = 'in_flight' AND provider_invoked_at IS NOT NULL AND "
            "provider_outcome_recorded_at IS NULL AND provider_message_id IS NULL AND "
            "provider_reason_code IS NULL) OR "
            "(provider_outcome = 'accepted' AND provider_invoked_at IS NOT NULL AND "
            "provider_outcome_recorded_at IS NOT NULL AND provider_message_id IS NOT NULL AND "
            "length(trim(provider_message_id)) > 0 AND provider_reason_code IS NULL) OR "
            "(provider_outcome IN ('rejected', 'unknown') AND provider_invoked_at IS NOT NULL AND "
            "provider_outcome_recorded_at IS NOT NULL AND provider_message_id IS NULL AND "
            "provider_reason_code IS NOT NULL AND length(trim(provider_reason_code)) > 0)",
            name="ck_outbound_dispatch_attempts_provider_outcome_bundle",
        ),
        CheckConstraint(
            "provider_outcome = 'not_started' OR "
            "(revalidation_decision = 'passed' AND revalidation_valid_until IS NOT NULL AND "
            "provider_invoked_at IS NOT NULL AND provider_invoked_at <= revalidation_valid_until)",
            name="ck_outbound_dispatch_attempts_provider_requires_passed",
        ),
        CheckConstraint(
            "claim_status != 'released' OR provider_outcome NOT IN ('in_flight', 'unknown')",
            name="ck_outbound_dispatch_attempts_release_resolved",
        ),
        CheckConstraint(
            "claim_status != 'lost' OR provider_outcome IN ('in_flight', 'unknown')",
            name="ck_outbound_dispatch_attempts_lost_unresolved",
        ),
        ForeignKeyConstraint(
            ["workspace_id", "outbound_message_id"],
            ["outbound_messages.workspace_id", "outbound_messages.id"],
            name="fk_dispatch_attempts_workspace_outbound",
            ondelete="CASCADE",
        ),
        UniqueConstraint("attempt_id", name="uq_outbound_dispatch_attempts_attempt_id"),
        UniqueConstraint(
            "provider_request_id",
            name="uq_outbound_dispatch_attempts_provider_request_id",
        ),
        UniqueConstraint("dispatch_token", name="uq_outbound_dispatch_attempts_dispatch_token"),
        Index(
            "uq_dispatch_attempts_unresolved_outbound",
            "outbound_message_id",
            unique=True,
            sqlite_where=text("claim_status IN ('active', 'lost')"),
            postgresql_where=text("claim_status IN ('active', 'lost')"),
        ),
        Index(
            "ix_dispatch_attempts_workspace_claim_lease",
            "workspace_id",
            "claim_status",
            "dispatch_lock_expires_at",
        ),
        Index(
            "ix_dispatch_attempts_workspace_outbound",
            "workspace_id",
            "outbound_message_id",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    workspace_id: Mapped[int] = mapped_column(Integer, nullable=False)
    outbound_message_id: Mapped[int] = mapped_column(Integer, nullable=False)
    attempt_id: Mapped[str] = mapped_column(String(36), nullable=False)
    provider_request_id: Mapped[str] = mapped_column(String(255), nullable=False)
    dispatch_owner: Mapped[str] = mapped_column(String(255), nullable=False)
    dispatch_token: Mapped[str] = mapped_column(String(36), nullable=False)
    dispatch_locked_at: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False)
    dispatch_lock_expires_at: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False)
    claim_status: Mapped[str] = mapped_column(String(20), nullable=False)
    claim_ended_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)
    claim_end_reason: Mapped[str | None] = mapped_column(String(100), nullable=True)
    revalidation_decision: Mapped[str | None] = mapped_column(String(20), nullable=True)
    revalidation_primary_reason: Mapped[str | None] = mapped_column(String(100), nullable=True)
    revalidation_reason_codes: Mapped[list[str] | None] = mapped_column(
        JSON(none_as_null=True),
        nullable=True,
    )
    revalidation_evaluated_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)
    revalidation_valid_until: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)
    revalidation_retryable: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    provider_outcome: Mapped[str] = mapped_column(String(20), nullable=False)
    provider_invoked_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)
    provider_outcome_recorded_at: Mapped[datetime | None] = mapped_column(
        UTCDateTime(),
        nullable=True,
    )
    provider_message_id: Mapped[str | None] = mapped_column(String(255), nullable=True)
    provider_reason_code: Mapped[str | None] = mapped_column(String(100), nullable=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=now_utc, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        UTCDateTime(),
        default=now_utc,
        onupdate=now_utc,
        nullable=False,
    )

    outbound_message = relationship("OutboundMessage", back_populates="dispatch_attempts")
