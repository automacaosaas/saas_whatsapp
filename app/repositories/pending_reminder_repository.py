from sqlalchemy.orm import Session

from app.models.pending_reminder import PendingReminder


class PendingReminderRepository:
    def __init__(self, db: Session):
        self.db = db

    def create(self, pending_reminder: PendingReminder, commit: bool = True) -> PendingReminder:
        self.db.add(pending_reminder)
        self.db.flush()
        if commit:
            self.db.commit()
            self.db.refresh(pending_reminder)
        return pending_reminder

    def get_latest_pending_by_user(self, user_id: int) -> PendingReminder | None:
        return (
            self.db.query(PendingReminder)
            .filter(
                PendingReminder.user_id == user_id,
                PendingReminder.status == "pending",
            )
            .order_by(PendingReminder.id.desc())
            .first()
        )

    def get_all_pending_by_user(self, user_id: int) -> list[PendingReminder]:
        return (
            self.db.query(PendingReminder)
            .filter(
                PendingReminder.user_id == user_id,
                PendingReminder.status == "pending",
            )
            .order_by(PendingReminder.id.desc())
            .all()
        )
