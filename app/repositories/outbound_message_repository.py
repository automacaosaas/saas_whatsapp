from datetime import datetime, timedelta

from sqlalchemy import asc, desc, or_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.outbound_message import OutboundMessage


class OutboundMessageRepository:
    DUPLICATE_INDEX_NAME = "uq_outbound_messages_idempotency_key"

    def __init__(self, db: Session):
        self.db = db

    @classmethod
    def is_duplicate_idempotency_error(cls, exc: IntegrityError) -> bool:
        details = " ".join(
            part for part in [str(exc), str(getattr(exc, "orig", ""))] if part
        ).lower()
        return cls.DUPLICATE_INDEX_NAME.lower() in details or "outbound_messages.idempotency_key" in details

    def create(self, message: OutboundMessage, commit: bool = True) -> OutboundMessage:
        self.db.add(message)
        self.db.flush()
        if commit:
            self.db.commit()
            self.db.refresh(message)
        return message

    def get_by_idempotency_key(self, idempotency_key: str) -> OutboundMessage | None:
        return (
            self.db.query(OutboundMessage)
            .filter(OutboundMessage.idempotency_key == idempotency_key)
            .first()
        )

    def get_by_provider_message_id(self, provider_message_id: str) -> OutboundMessage | None:
        return (
            self.db.query(OutboundMessage)
            .filter(OutboundMessage.provider_message_id == provider_message_id)
            .order_by(desc(OutboundMessage.updated_at), desc(OutboundMessage.id))
            .first()
        )

    def list_by_status(self, status: str, limit: int = 100) -> list[OutboundMessage]:
        return (
            self.db.query(OutboundMessage)
            .filter(OutboundMessage.status == status)
            .order_by(desc(OutboundMessage.created_at), desc(OutboundMessage.id))
            .limit(limit)
            .all()
        )

    def list_retry_candidates(self, now: datetime, limit: int = 100) -> list[OutboundMessage]:
        return (
            self.db.query(OutboundMessage)
            .filter(OutboundMessage.status.in_(["pending", "failed"]))
            .filter(OutboundMessage.attempt_count < OutboundMessage.max_attempts)
            .filter(
                or_(
                    OutboundMessage.next_attempt_at.is_(None),
                    OutboundMessage.next_attempt_at <= now,
                )
            )
            .order_by(asc(OutboundMessage.next_attempt_at), asc(OutboundMessage.id))
            .limit(limit)
            .all()
        )

    def list_stale_sending(
        self,
        now: datetime,
        stale_after_minutes: int,
        limit: int = 50,
    ) -> list[OutboundMessage]:
        cutoff = now - timedelta(minutes=stale_after_minutes)
        return (
            self.db.query(OutboundMessage)
            .filter(OutboundMessage.status == "sending")
            .filter(OutboundMessage.updated_at <= cutoff)
            .order_by(asc(OutboundMessage.updated_at), asc(OutboundMessage.id))
            .limit(limit)
            .all()
        )
