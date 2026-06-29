from datetime import datetime

from sqlalchemy.orm import Session

from app.models.reminder import Reminder
from app.utils.text_utils import normalize_text


class ReminderRepository:
    def __init__(self, db: Session):
        self.db = db

    def create(self, reminder: Reminder, commit: bool = True) -> Reminder:
        self.db.add(reminder)
        self.db.flush()
        if commit:
            self.db.commit()
            self.db.refresh(reminder)
        return reminder

    def get_pending_due(self, now: datetime) -> list[Reminder]:
        return (
            self.db.query(Reminder)
            .filter(Reminder.status == "scheduled", Reminder.remind_at <= now)
            .all()
        )

    def list_upcoming_for_user(self, user_id: int, now: datetime, limit: int = 10) -> list[Reminder]:
        return (
            self.db.query(Reminder)
            .filter(
                Reminder.user_id == user_id,
                Reminder.status == "scheduled",
                Reminder.remind_at >= now,
            )
            .order_by(Reminder.remind_at.asc())
            .limit(limit)
            .all()
        )

    def count_upcoming_for_user(self, user_id: int, now: datetime) -> int:
        return (
            self.db.query(Reminder)
            .filter(
                Reminder.user_id == user_id,
                Reminder.status == "scheduled",
                Reminder.remind_at >= now,
            )
            .count()
        )

    def get_by_id_for_user(self, reminder_id: int, user_id: int) -> Reminder | None:
        return (
            self.db.query(Reminder)
            .filter(
                Reminder.id == reminder_id,
                Reminder.user_id == user_id,
            )
            .first()
        )

    def search_scheduled_for_user(
        self,
        user_id: int,
        query: str,
        now: datetime,
        limit: int = 10,
    ) -> list[Reminder]:
        normalized_query = normalize_text(query).strip()
        if not normalized_query:
            return []

        candidates = (
            self.db.query(Reminder)
            .filter(
                Reminder.user_id == user_id,
                Reminder.status == "scheduled",
                Reminder.remind_at >= now,
            )
            .order_by(Reminder.remind_at.asc())
            .limit(max(limit, 1) * 5)
            .all()
        )

        matches: list[Reminder] = []
        for reminder in candidates:
            haystack = normalize_text(f"{reminder.title or ''} {reminder.description or ''}").strip()
            if normalized_query in haystack:
                matches.append(reminder)
            if len(matches) >= limit:
                break
        return matches
