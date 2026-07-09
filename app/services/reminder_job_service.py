from datetime import datetime

from sqlalchemy.orm import Session

from app.models.event import Event
from app.models.notification_recipient import NotificationRecipient
from app.models.reminder_job import ReminderJob
from app.models.reminder_rule import ReminderRule
from app.models.workspace import Workspace


ALLOWED_REMINDER_JOB_STATUSES = {
    "pending",
    "locked",
    "ready",
    "sent_to_outbox",
    "sent",
    "skipped",
    "cancelled",
    "failed",
    "expired",
}

ALLOWED_REMINDER_JOB_CHANNELS = {
    "whatsapp",
    "sms",
    "email",
    "voice",
    "in_app",
}


class ReminderJobService:
    def __init__(self, db: Session):
        self.db = db

    def build_idempotency_key(
        self,
        *,
        workspace_id: int,
        event_id: int,
        reminder_rule_id: int,
        notification_recipient_id: int,
        scheduled_for: datetime,
    ) -> str:
        return (
            f"workspace:{workspace_id}:event:{event_id}:rule:{reminder_rule_id}:"
            f"recipient:{notification_recipient_id}:scheduled:{scheduled_for.isoformat()}"
        )

    def create_job(
        self,
        *,
        workspace_id: int,
        event_id: int,
        notification_recipient_id: int,
        reminder_rule_id: int,
        status: str,
        channel: str,
        scheduled_for: datetime,
        idempotency_key: str | None = None,
        locked_at: datetime | None = None,
        locked_by: str | None = None,
        attempt_count: int | None = None,
        max_attempts: int | None = None,
        last_attempt_at: datetime | None = None,
        next_attempt_at: datetime | None = None,
        outbound_message_id: int | None = None,
        template_key: str | None = None,
        requires_consent: bool | None = None,
        requires_opt_out_check: bool | None = None,
        requires_template_approval: bool | None = None,
        cancelled_reason: str | None = None,
        failure_reason: str | None = None,
        commit: bool = True,
    ) -> ReminderJob:
        self._validate_status(status)
        self._validate_channel(channel)
        self._validate_workspace_exists(workspace_id)
        self._validate_event_in_workspace(event_id, workspace_id)
        self._validate_recipient_in_workspace_and_event(notification_recipient_id, workspace_id, event_id)
        self._validate_rule_in_workspace_event_and_recipient(reminder_rule_id, workspace_id, event_id, notification_recipient_id)

        if idempotency_key is None:
            idempotency_key = self.build_idempotency_key(
                workspace_id=workspace_id,
                event_id=event_id,
                reminder_rule_id=reminder_rule_id,
                notification_recipient_id=notification_recipient_id,
                scheduled_for=scheduled_for,
            )

        job = ReminderJob(
            workspace_id=workspace_id,
            event_id=event_id,
            notification_recipient_id=notification_recipient_id,
            reminder_rule_id=reminder_rule_id,
            status=status,
            channel=channel,
            scheduled_for=scheduled_for,
            locked_at=locked_at,
            locked_by=locked_by,
            attempt_count=attempt_count,
            max_attempts=max_attempts,
            last_attempt_at=last_attempt_at,
            next_attempt_at=next_attempt_at,
            outbound_message_id=outbound_message_id,
            idempotency_key=idempotency_key,
            template_key=template_key,
            requires_consent=requires_consent,
            requires_opt_out_check=requires_opt_out_check,
            requires_template_approval=requires_template_approval,
            cancelled_reason=cancelled_reason,
            failure_reason=failure_reason,
        )
        self.db.add(job)
        self.db.flush()
        if commit:
            self.db.commit()
            self.db.refresh(job)
        return job

    def get_job_by_id(self, job_id: int) -> ReminderJob | None:
        return self.db.query(ReminderJob).filter(ReminderJob.id == job_id).first()

    def get_job_for_workspace(self, job_id: int, workspace_id: int) -> ReminderJob | None:
        return (
            self.db.query(ReminderJob)
            .filter(
                ReminderJob.id == job_id,
                ReminderJob.workspace_id == workspace_id,
            )
            .first()
        )

    def list_jobs_for_event(self, workspace_id: int, event_id: int) -> list[ReminderJob]:
        self._validate_event_in_workspace(event_id, workspace_id)
        return (
            self.db.query(ReminderJob)
            .filter(
                ReminderJob.workspace_id == workspace_id,
                ReminderJob.event_id == event_id,
            )
            .order_by(ReminderJob.scheduled_for.asc(), ReminderJob.id.asc())
            .all()
        )

    def list_jobs_for_workspace(self, workspace_id: int) -> list[ReminderJob]:
        return (
            self.db.query(ReminderJob)
            .filter(ReminderJob.workspace_id == workspace_id)
            .order_by(ReminderJob.scheduled_for.asc(), ReminderJob.id.asc())
            .all()
        )

    def list_pending_jobs_for_workspace(self, workspace_id: int) -> list[ReminderJob]:
        return (
            self.db.query(ReminderJob)
            .filter(
                ReminderJob.workspace_id == workspace_id,
                ReminderJob.status == "pending",
            )
            .order_by(ReminderJob.scheduled_for.asc(), ReminderJob.id.asc())
            .all()
        )

    def list_due_jobs_for_workspace(self, workspace_id: int, now: datetime) -> list[ReminderJob]:
        return (
            self.db.query(ReminderJob)
            .filter(
                ReminderJob.workspace_id == workspace_id,
                ReminderJob.status == "pending",
                ReminderJob.scheduled_for <= now,
            )
            .order_by(ReminderJob.scheduled_for.asc(), ReminderJob.id.asc())
            .all()
        )

    def update_job_status(
        self,
        job_id: int,
        workspace_id: int,
        status: str,
        commit: bool = True,
    ) -> ReminderJob | None:
        self._validate_status(status)
        job = self.get_job_for_workspace(job_id, workspace_id)
        if job is None:
            return None

        job.status = status
        self.db.flush()
        if commit:
            self.db.commit()
            self.db.refresh(job)
        return job

    def mark_job_locked(
        self,
        job_id: int,
        workspace_id: int,
        *,
        locked_by: str,
        locked_at: datetime,
        commit: bool = True,
    ) -> ReminderJob | None:
        job = self.get_job_for_workspace(job_id, workspace_id)
        if job is None:
            return None

        job.locked_by = locked_by
        job.locked_at = locked_at
        self.db.flush()
        if commit:
            self.db.commit()
            self.db.refresh(job)
        return job

    def update_retry_metadata(
        self,
        job_id: int,
        workspace_id: int,
        *,
        attempt_count: int | None = None,
        last_attempt_at: datetime | None = None,
        next_attempt_at: datetime | None = None,
        failure_reason: str | None = None,
        commit: bool = True,
    ) -> ReminderJob | None:
        job = self.get_job_for_workspace(job_id, workspace_id)
        if job is None:
            return None

        job.attempt_count = attempt_count
        job.last_attempt_at = last_attempt_at
        job.next_attempt_at = next_attempt_at
        job.failure_reason = failure_reason
        self.db.flush()
        if commit:
            self.db.commit()
            self.db.refresh(job)
        return job

    def _validate_workspace_exists(self, workspace_id: int) -> None:
        exists = self.db.query(Workspace.id).filter(Workspace.id == workspace_id).first()
        if exists is None:
            raise ValueError("Workspace does not exist.")

    def _validate_event_in_workspace(self, event_id: int, workspace_id: int) -> None:
        event = self.db.query(Event).filter(Event.id == event_id).first()
        if event is None:
            raise ValueError("Event does not exist.")
        if event.workspace_id != workspace_id:
            raise ValueError("Event must belong to the job workspace.")

    def _validate_recipient_in_workspace_and_event(
        self,
        notification_recipient_id: int,
        workspace_id: int,
        event_id: int,
    ) -> None:
        recipient = self.db.query(NotificationRecipient).filter(NotificationRecipient.id == notification_recipient_id).first()
        if recipient is None:
            raise ValueError("Notification recipient does not exist.")
        if recipient.workspace_id != workspace_id:
            raise ValueError("Notification recipient must belong to the job workspace.")
        if recipient.event_id != event_id:
            raise ValueError("Notification recipient must belong to the job event.")

    def _validate_rule_in_workspace_event_and_recipient(
        self,
        reminder_rule_id: int,
        workspace_id: int,
        event_id: int,
        notification_recipient_id: int,
    ) -> None:
        rule = self.db.query(ReminderRule).filter(ReminderRule.id == reminder_rule_id).first()
        if rule is None:
            raise ValueError("Reminder rule does not exist.")
        if rule.workspace_id != workspace_id:
            raise ValueError("Reminder rule must belong to the job workspace.")
        if rule.event_id != event_id:
            raise ValueError("Reminder rule must belong to the job event.")
        if rule.notification_recipient_id is not None and rule.notification_recipient_id != notification_recipient_id:
            raise ValueError("Reminder rule recipient must match the job recipient.")

    def _validate_status(self, status: str) -> None:
        if status not in ALLOWED_REMINDER_JOB_STATUSES:
            raise ValueError("Invalid reminder job status.")

    def _validate_channel(self, channel: str) -> None:
        if channel not in ALLOWED_REMINDER_JOB_CHANNELS:
            raise ValueError("Invalid reminder job channel.")
