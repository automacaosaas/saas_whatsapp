from datetime import datetime

from sqlalchemy.orm import Session

from app.models.contact import Contact
from app.models.event import Event
from app.models.workspace import Workspace
from app.utils.datetime_utils import now_utc


ALLOWED_EVENT_TYPES = {
    "personal_reminder",
    "appointment",
    "follow_up",
    "task",
    "payment_due",
    "medication",
    "custom",
}

ALLOWED_EVENT_STATUSES = {
    "draft",
    "scheduled",
    "awaiting_confirmation",
    "confirmed",
    "reschedule_requested",
    "cancelled",
    "completed",
    "missed",
    "failed",
}


class EventService:
    def __init__(self, db: Session):
        self.db = db

    def create_event(
        self,
        *,
        workspace_id: int,
        type: str,
        status: str,
        title: str,
        starts_at: datetime,
        created_by_user_id: int | None = None,
        primary_contact_id: int | None = None,
        description: str | None = None,
        ends_at: datetime | None = None,
        timezone: str | None = None,
        source_type: str | None = None,
        source_id: int | None = None,
        commit: bool = True,
    ) -> Event:
        self._validate_type(type)
        self._validate_status(status)
        self._validate_workspace_exists(workspace_id)
        self._validate_contact_in_workspace(primary_contact_id, workspace_id)

        event = Event(
            workspace_id=workspace_id,
            created_by_user_id=created_by_user_id,
            primary_contact_id=primary_contact_id,
            type=type,
            status=status,
            title=title,
            description=description,
            starts_at=starts_at,
            ends_at=ends_at,
            timezone=timezone,
            source_type=source_type,
            source_id=source_id,
        )
        self.db.add(event)
        self.db.flush()
        if commit:
            self.db.commit()
            self.db.refresh(event)
        return event

    def get_event_by_id(self, event_id: int) -> Event | None:
        return self.db.query(Event).filter(Event.id == event_id).first()

    def get_event_for_workspace(self, event_id: int, workspace_id: int) -> Event | None:
        return (
            self.db.query(Event)
            .filter(
                Event.id == event_id,
                Event.workspace_id == workspace_id,
            )
            .first()
        )

    def list_events_for_workspace(self, workspace_id: int) -> list[Event]:
        return (
            self.db.query(Event)
            .filter(Event.workspace_id == workspace_id)
            .order_by(Event.starts_at.asc(), Event.id.asc())
            .all()
        )

    def list_upcoming_events_for_workspace(self, workspace_id: int, limit: int | None = None) -> list[Event]:
        query = (
            self.db.query(Event)
            .filter(
                Event.workspace_id == workspace_id,
                Event.starts_at >= now_utc(),
            )
            .order_by(Event.starts_at.asc(), Event.id.asc())
        )
        if limit is not None:
            query = query.limit(limit)
        return query.all()

    def update_event_status(
        self,
        event_id: int,
        workspace_id: int,
        status: str,
        commit: bool = True,
    ) -> Event | None:
        self._validate_status(status)
        event = self.get_event_for_workspace(event_id, workspace_id)
        if event is None:
            return None

        event.status = status
        self.db.flush()
        if commit:
            self.db.commit()
            self.db.refresh(event)
        return event

    def _validate_workspace_exists(self, workspace_id: int) -> None:
        exists = self.db.query(Workspace.id).filter(Workspace.id == workspace_id).first()
        if exists is None:
            raise ValueError("Workspace does not exist.")

    def _validate_contact_in_workspace(self, contact_id: int | None, workspace_id: int) -> None:
        if contact_id is None:
            return

        contact = self.db.query(Contact).filter(Contact.id == contact_id).first()
        if contact is None:
            raise ValueError("Primary contact does not exist.")
        if contact.workspace_id != workspace_id:
            raise ValueError("Primary contact must belong to the event workspace.")

    def _validate_type(self, event_type: str) -> None:
        if event_type not in ALLOWED_EVENT_TYPES:
            raise ValueError("Invalid event type.")

    def _validate_status(self, status: str) -> None:
        if status not in ALLOWED_EVENT_STATUSES:
            raise ValueError("Invalid event status.")
