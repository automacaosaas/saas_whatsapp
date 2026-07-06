from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any

from app.models.reminder import Reminder


LEGACY_EVENT_SOURCE_TYPE_REMINDER = "reminder"


class LegacyEventType(str, Enum):
    PERSONAL_REMINDER = "legacy_personal_reminder"


@dataclass(frozen=True)
class LegacyEventView:
    source_type: str
    source_id: int
    event_type: LegacyEventType
    title: str | None
    description: str
    scheduled_at: datetime
    status: str
    created_at: datetime
    updated_at: datetime
    workspace_id: int | None = None
    contact_id: int | None = None
    metadata: dict[str, Any] = field(default_factory=dict)


class ReminderEventCompatibilityService:
    def from_reminder(self, reminder: Reminder) -> LegacyEventView:
        if reminder.id is None:
            raise ValueError("Reminder must be persisted before it can be exposed as a legacy event view.")

        return LegacyEventView(
            source_type=LEGACY_EVENT_SOURCE_TYPE_REMINDER,
            source_id=reminder.id,
            event_type=LegacyEventType.PERSONAL_REMINDER,
            title=reminder.title,
            description=reminder.description,
            scheduled_at=reminder.remind_at,
            status=reminder.status,
            created_at=reminder.created_at,
            updated_at=reminder.updated_at,
            workspace_id=None,
            contact_id=None,
            metadata={
                "user_id": reminder.user_id,
                "source_type": reminder.source_type,
                "original_message": reminder.original_message,
                "recurrence_rule": reminder.recurrence_rule,
                "sent_at": reminder.sent_at,
            },
        )

    def is_legacy_personal_reminder(self, event_view: LegacyEventView) -> bool:
        return (
            event_view.source_type == LEGACY_EVENT_SOURCE_TYPE_REMINDER
            and event_view.event_type == LegacyEventType.PERSONAL_REMINDER
        )

    def get_source_identity(self, event_view: LegacyEventView) -> tuple[str, int]:
        return event_view.source_type, event_view.source_id
