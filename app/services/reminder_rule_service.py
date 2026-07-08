from sqlalchemy.orm import Session

from app.models.event import Event
from app.models.notification_recipient import NotificationRecipient
from app.models.reminder_rule import ReminderRule
from app.models.workspace import Workspace


ALLOWED_REMINDER_RULE_TYPES = {
    "before_event",
    "at_event_time",
    "after_event",
    "if_no_response",
    "if_confirmed",
    "if_cancelled",
    "if_reschedule_requested",
    "custom",
}

ALLOWED_REMINDER_RULE_STATUSES = {
    "active",
    "paused",
    "cancelled",
    "completed",
    "failed",
}

ALLOWED_REMINDER_RULE_CHANNELS = {
    "whatsapp",
    "sms",
    "email",
    "voice",
    "in_app",
}


class ReminderRuleService:
    def __init__(self, db: Session):
        self.db = db

    def create_rule(
        self,
        *,
        workspace_id: int,
        event_id: int,
        type: str,
        status: str,
        channel: str,
        notification_recipient_id: int | None = None,
        offset_minutes: int | None = None,
        condition: str | None = None,
        requires_response: bool | None = None,
        template_key: str | None = None,
        max_attempts: int | None = None,
        priority: int | None = None,
        commit: bool = True,
    ) -> ReminderRule:
        self._validate_type(type)
        self._validate_status(status)
        self._validate_channel(channel)
        self._validate_workspace_exists(workspace_id)
        self._validate_event_in_workspace(event_id, workspace_id)
        self._validate_recipient_in_workspace_and_event(notification_recipient_id, workspace_id, event_id)

        rule = ReminderRule(
            workspace_id=workspace_id,
            event_id=event_id,
            notification_recipient_id=notification_recipient_id,
            type=type,
            status=status,
            channel=channel,
            offset_minutes=offset_minutes,
            condition=condition,
            requires_response=requires_response,
            template_key=template_key,
            max_attempts=max_attempts,
            priority=priority,
        )
        self.db.add(rule)
        self.db.flush()
        if commit:
            self.db.commit()
            self.db.refresh(rule)
        return rule

    def get_rule_by_id(self, rule_id: int) -> ReminderRule | None:
        return self.db.query(ReminderRule).filter(ReminderRule.id == rule_id).first()

    def get_rule_for_workspace(self, rule_id: int, workspace_id: int) -> ReminderRule | None:
        return (
            self.db.query(ReminderRule)
            .filter(
                ReminderRule.id == rule_id,
                ReminderRule.workspace_id == workspace_id,
            )
            .first()
        )

    def list_rules_for_event(self, workspace_id: int, event_id: int) -> list[ReminderRule]:
        self._validate_event_in_workspace(event_id, workspace_id)
        return (
            self.db.query(ReminderRule)
            .filter(
                ReminderRule.workspace_id == workspace_id,
                ReminderRule.event_id == event_id,
            )
            .order_by(ReminderRule.priority.asc(), ReminderRule.id.asc())
            .all()
        )

    def list_rules_for_workspace(self, workspace_id: int) -> list[ReminderRule]:
        return (
            self.db.query(ReminderRule)
            .filter(ReminderRule.workspace_id == workspace_id)
            .order_by(ReminderRule.event_id.asc(), ReminderRule.priority.asc(), ReminderRule.id.asc())
            .all()
        )

    def list_active_rules_for_event(self, workspace_id: int, event_id: int) -> list[ReminderRule]:
        self._validate_event_in_workspace(event_id, workspace_id)
        return (
            self.db.query(ReminderRule)
            .filter(
                ReminderRule.workspace_id == workspace_id,
                ReminderRule.event_id == event_id,
                ReminderRule.status == "active",
            )
            .order_by(ReminderRule.priority.asc(), ReminderRule.id.asc())
            .all()
        )

    def update_rule_status(
        self,
        rule_id: int,
        workspace_id: int,
        status: str,
        commit: bool = True,
    ) -> ReminderRule | None:
        self._validate_status(status)
        rule = self.get_rule_for_workspace(rule_id, workspace_id)
        if rule is None:
            return None

        rule.status = status
        self.db.flush()
        if commit:
            self.db.commit()
            self.db.refresh(rule)
        return rule

    def update_rule(
        self,
        rule_id: int,
        workspace_id: int,
        *,
        offset_minutes: int | None = None,
        condition: str | None = None,
        requires_response: bool | None = None,
        template_key: str | None = None,
        max_attempts: int | None = None,
        priority: int | None = None,
        commit: bool = True,
    ) -> ReminderRule | None:
        rule = self.get_rule_for_workspace(rule_id, workspace_id)
        if rule is None:
            return None

        rule.offset_minutes = offset_minutes
        rule.condition = condition
        rule.requires_response = requires_response
        rule.template_key = template_key
        rule.max_attempts = max_attempts
        rule.priority = priority
        self.db.flush()
        if commit:
            self.db.commit()
            self.db.refresh(rule)
        return rule

    def _validate_workspace_exists(self, workspace_id: int) -> None:
        exists = self.db.query(Workspace.id).filter(Workspace.id == workspace_id).first()
        if exists is None:
            raise ValueError("Workspace does not exist.")

    def _validate_event_in_workspace(self, event_id: int, workspace_id: int) -> None:
        event = self.db.query(Event).filter(Event.id == event_id).first()
        if event is None:
            raise ValueError("Event does not exist.")
        if event.workspace_id != workspace_id:
            raise ValueError("Event must belong to the rule workspace.")

    def _validate_recipient_in_workspace_and_event(
        self,
        notification_recipient_id: int | None,
        workspace_id: int,
        event_id: int,
    ) -> None:
        if notification_recipient_id is None:
            return

        recipient = self.db.query(NotificationRecipient).filter(NotificationRecipient.id == notification_recipient_id).first()
        if recipient is None:
            raise ValueError("Notification recipient does not exist.")
        if recipient.workspace_id != workspace_id:
            raise ValueError("Notification recipient must belong to the rule workspace.")
        if recipient.event_id != event_id:
            raise ValueError("Notification recipient must belong to the rule event.")

    def _validate_type(self, rule_type: str) -> None:
        if rule_type not in ALLOWED_REMINDER_RULE_TYPES:
            raise ValueError("Invalid reminder rule type.")

    def _validate_status(self, status: str) -> None:
        if status not in ALLOWED_REMINDER_RULE_STATUSES:
            raise ValueError("Invalid reminder rule status.")

    def _validate_channel(self, channel: str) -> None:
        if channel not in ALLOWED_REMINDER_RULE_CHANNELS:
            raise ValueError("Invalid reminder rule channel.")
