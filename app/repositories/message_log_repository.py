from sqlalchemy import desc
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.message_log import MessageLog


class MessageLogRepository:
    DUPLICATE_INDEX_NAME = "uq_message_logs_direction_whatsapp_message_id"

    def __init__(self, db: Session):
        self.db = db

    @classmethod
    def is_duplicate_whatsapp_message_error(cls, exc: IntegrityError) -> bool:
        details = " ".join(
            part for part in [str(exc), str(getattr(exc, "orig", ""))] if part
        ).lower()
        return cls.DUPLICATE_INDEX_NAME.lower() in details or (
            "message_logs.direction" in details
            and "message_logs.whatsapp_message_id" in details
        )

    def exists_inbound_message(self, whatsapp_message_id: str) -> bool:
        return self.exists_message("inbound", whatsapp_message_id)

    def exists_message(self, direction: str, whatsapp_message_id: str) -> bool:
        return (
            self.db.query(MessageLog.id)
            .filter(
                MessageLog.direction == direction,
                MessageLog.whatsapp_message_id == whatsapp_message_id,
            )
            .first()
            is not None
        )

    def get_last_inbound_created_at(self, user_id: int) -> MessageLog | None:
        return (
            self.db.query(MessageLog)
            .filter(
                MessageLog.user_id == user_id,
                MessageLog.direction == "inbound",
            )
            .order_by(desc(MessageLog.created_at), desc(MessageLog.id))
            .first()
        )

    def create(
        self,
        log: MessageLog,
        commit: bool = True,
    ) -> MessageLog:
        self.db.add(log)
        self.db.flush()
        if commit:
            self.db.commit()
            self.db.refresh(log)
        return log

    def get_recent_outbound_logs(self, user_id: int, limit: int = 20) -> list[MessageLog]:
        return (
            self.db.query(MessageLog)
            .filter(
                MessageLog.user_id == user_id,
                MessageLog.direction == "outbound",
            )
            .order_by(desc(MessageLog.created_at), desc(MessageLog.id))
            .limit(limit)
            .all()
        )
