from datetime import datetime

from sqlalchemy.orm import Session

from app.models.contact import Contact
from app.models.event import Event
from app.models.notification_recipient import NotificationRecipient
from app.models.workspace import Workspace


ALLOWED_NOTIFICATION_RECIPIENT_ROLES = {
    "primary",
    "self",
    "patient",
    "client",
    "reception",
    "caregiver",
    "family",
    "responsible",
    "staff",
    "admin",
    "observer",
}

ALLOWED_NOTIFICATION_RECIPIENT_CHANNELS = {
    "whatsapp",
    "sms",
    "email",
    "voice",
    "in_app",
}

ALLOWED_NOTIFICATION_RECIPIENT_STATUSES = {
    "active",
    "paused",
    "cancelled",
    "completed",
    "failed",
}

ALLOWED_NOTIFICATION_RECIPIENT_RESPONSE_STATUSES = {
    "not_required",
    "awaiting_response",
    "confirmed",
    "declined",
    "reschedule_requested",
    "no_response",
    "unknown",
}


class NotificationRecipientService:
    def __init__(self, db: Session):
        self.db = db

    def create_recipient(
        self,
        *,
        workspace_id: int,
        event_id: int,
        role: str,
        channel: str,
        status: str,
        requires_response: bool,
        response_status: str,
        contact_id: int | None = None,
        destination: str | None = None,
        priority: int | None = None,
        last_notified_at: datetime | None = None,
        commit: bool = True,
    ) -> NotificationRecipient:
        self._validate_role(role)
        self._validate_channel(channel)
        self._validate_status(status)
        self._validate_response_status(response_status)
        self._validate_workspace_exists(workspace_id)
        self._validate_event_in_workspace(event_id, workspace_id)
        self._validate_contact_in_workspace(contact_id, workspace_id)

        recipient = NotificationRecipient(
            workspace_id=workspace_id,
            event_id=event_id,
            contact_id=contact_id,
            role=role,
            channel=channel,
            destination=destination,
            status=status,
            priority=priority,
            requires_response=requires_response,
            response_status=response_status,
            last_notified_at=last_notified_at,
        )
        self.db.add(recipient)
        self.db.flush()
        if commit:
            self.db.commit()
            self.db.refresh(recipient)
        return recipient

    def get_recipient_by_id(self, recipient_id: int) -> NotificationRecipient | None:
        return self.db.query(NotificationRecipient).filter(NotificationRecipient.id == recipient_id).first()

    def get_recipient_for_workspace(self, recipient_id: int, workspace_id: int) -> NotificationRecipient | None:
        return (
            self.db.query(NotificationRecipient)
            .filter(
                NotificationRecipient.id == recipient_id,
                NotificationRecipient.workspace_id == workspace_id,
            )
            .first()
        )

    def list_recipients_for_event(self, workspace_id: int, event_id: int) -> list[NotificationRecipient]:
        self._validate_event_in_workspace(event_id, workspace_id)
        return (
            self.db.query(NotificationRecipient)
            .filter(
                NotificationRecipient.workspace_id == workspace_id,
                NotificationRecipient.event_id == event_id,
            )
            .order_by(NotificationRecipient.priority.asc(), NotificationRecipient.id.asc())
            .all()
        )

    def list_recipients_for_workspace(self, workspace_id: int) -> list[NotificationRecipient]:
        return (
            self.db.query(NotificationRecipient)
            .filter(NotificationRecipient.workspace_id == workspace_id)
            .order_by(NotificationRecipient.event_id.asc(), NotificationRecipient.priority.asc(), NotificationRecipient.id.asc())
            .all()
        )

    def list_active_recipients_for_event(self, workspace_id: int, event_id: int) -> list[NotificationRecipient]:
        self._validate_event_in_workspace(event_id, workspace_id)
        return (
            self.db.query(NotificationRecipient)
            .filter(
                NotificationRecipient.workspace_id == workspace_id,
                NotificationRecipient.event_id == event_id,
                NotificationRecipient.status == "active",
            )
            .order_by(NotificationRecipient.priority.asc(), NotificationRecipient.id.asc())
            .all()
        )

    def update_recipient_status(
        self,
        recipient_id: int,
        workspace_id: int,
        status: str,
        commit: bool = True,
    ) -> NotificationRecipient | None:
        self._validate_status(status)
        recipient = self.get_recipient_for_workspace(recipient_id, workspace_id)
        if recipient is None:
            return None

        recipient.status = status
        self.db.flush()
        if commit:
            self.db.commit()
            self.db.refresh(recipient)
        return recipient

    def update_recipient_response_status(
        self,
        recipient_id: int,
        workspace_id: int,
        response_status: str,
        commit: bool = True,
    ) -> NotificationRecipient | None:
        self._validate_response_status(response_status)
        recipient = self.get_recipient_for_workspace(recipient_id, workspace_id)
        if recipient is None:
            return None

        recipient.response_status = response_status
        self.db.flush()
        if commit:
            self.db.commit()
            self.db.refresh(recipient)
        return recipient

    def _validate_workspace_exists(self, workspace_id: int) -> None:
        exists = self.db.query(Workspace.id).filter(Workspace.id == workspace_id).first()
        if exists is None:
            raise ValueError("Workspace does not exist.")

    def _validate_event_in_workspace(self, event_id: int, workspace_id: int) -> None:
        event = self.db.query(Event).filter(Event.id == event_id).first()
        if event is None:
            raise ValueError("Event does not exist.")
        if event.workspace_id != workspace_id:
            raise ValueError("Event must belong to the recipient workspace.")

    def _validate_contact_in_workspace(self, contact_id: int | None, workspace_id: int) -> None:
        if contact_id is None:
            return

        contact = self.db.query(Contact).filter(Contact.id == contact_id).first()
        if contact is None:
            raise ValueError("Contact does not exist.")
        if contact.workspace_id != workspace_id:
            raise ValueError("Contact must belong to the recipient workspace.")

    def _validate_role(self, role: str) -> None:
        if role not in ALLOWED_NOTIFICATION_RECIPIENT_ROLES:
            raise ValueError("Invalid notification recipient role.")

    def _validate_channel(self, channel: str) -> None:
        if channel not in ALLOWED_NOTIFICATION_RECIPIENT_CHANNELS:
            raise ValueError("Invalid notification recipient channel.")

    def _validate_status(self, status: str) -> None:
        if status not in ALLOWED_NOTIFICATION_RECIPIENT_STATUSES:
            raise ValueError("Invalid notification recipient status.")

    def _validate_response_status(self, response_status: str) -> None:
        if response_status not in ALLOWED_NOTIFICATION_RECIPIENT_RESPONSE_STATUSES:
            raise ValueError("Invalid notification recipient response status.")
