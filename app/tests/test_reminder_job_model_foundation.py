from datetime import timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, func, inspect, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

import app.models  # noqa: F401
from app.core.config import settings
from app.core.database import Base, get_db
from app.main import app
from app.models.event import Event
from app.models.notification_recipient import NotificationRecipient
from app.models.outbound_message import OutboundMessage
from app.models.pending_reminder import PendingReminder
from app.models.reminder import Reminder
from app.models.reminder_job import ReminderJob
from app.models.reminder_rule import ReminderRule
from app.models.user import User
from app.models.workspace import Workspace
from app.schemas.reminder import PendingReminderCreate, ReminderCreate
from app.services.event_service import EventService
from app.services.notification_recipient_service import NotificationRecipientService
from app.services.reminder_rule_service import ReminderRuleService
from app.services.reminder_service import ReminderService
from app.services.scheduler_service import SchedulerService
from app.utils.datetime_utils import now_utc


def setup_db():
    engine = create_engine(
        "sqlite:///:memory:",
        future=True,
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    testing_session_local = sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)
    Base.metadata.create_all(bind=engine)
    return engine, testing_session_local


def _create_workspace(db: Session, name: str = "Workspace pessoal") -> Workspace:
    workspace = Workspace(name=name, type="personal")
    db.add(workspace)
    db.commit()
    db.refresh(workspace)
    return workspace


def _create_event(db: Session, workspace: Workspace, **kwargs) -> Event:
    return EventService(db).create_event(
        workspace_id=workspace.id,
        type=kwargs.pop("type", "appointment"),
        status=kwargs.pop("status", "scheduled"),
        title=kwargs.pop("title", "Consulta"),
        starts_at=kwargs.pop("starts_at", now_utc() + timedelta(hours=1)),
        **kwargs,
    )


def _create_recipient(
    db: Session,
    workspace: Workspace,
    event: Event,
    **kwargs,
) -> NotificationRecipient:
    return NotificationRecipientService(db).create_recipient(
        workspace_id=workspace.id,
        event_id=event.id,
        role=kwargs.pop("role", "patient"),
        channel=kwargs.pop("channel", "whatsapp"),
        status=kwargs.pop("status", "active"),
        requires_response=kwargs.pop("requires_response", True),
        response_status=kwargs.pop("response_status", "awaiting_response"),
        **kwargs,
    )


def _create_rule(
    db: Session,
    workspace: Workspace,
    event: Event,
    recipient: NotificationRecipient | None = None,
    **kwargs,
) -> ReminderRule:
    return ReminderRuleService(db).create_rule(
        workspace_id=workspace.id,
        event_id=event.id,
        notification_recipient_id=recipient.id if recipient else None,
        type=kwargs.pop("type", "before_event"),
        status=kwargs.pop("status", "active"),
        channel=kwargs.pop("channel", "whatsapp"),
        **kwargs,
    )


def _create_user(db: Session, whatsapp_id: str = "5511999999999") -> User:
    user = User(whatsapp_id=whatsapp_id, phone_number=whatsapp_id, name="Maria")
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def _create_job(
    db: Session,
    workspace: Workspace,
    event: Event,
    recipient: NotificationRecipient,
    rule: ReminderRule,
    **kwargs,
) -> ReminderJob:
    job = ReminderJob(
        workspace_id=kwargs.pop("workspace_id", workspace.id),
        event_id=kwargs.pop("event_id", event.id),
        notification_recipient_id=kwargs.pop("notification_recipient_id", recipient.id),
        reminder_rule_id=kwargs.pop("reminder_rule_id", rule.id),
        status=kwargs.pop("status", "pending"),
        channel=kwargs.pop("channel", "whatsapp"),
        scheduled_for=kwargs.pop("scheduled_for", now_utc() + timedelta(hours=1)),
        idempotency_key=kwargs.pop(
            "idempotency_key",
            f"workspace:{workspace.id}:event:{event.id}:rule:{rule.id}:recipient:{recipient.id}:scheduled:default",
        ),
        **kwargs,
    )
    db.add(job)
    db.commit()
    db.refresh(job)
    return job


def _create_job_dependencies(db: Session):
    workspace = _create_workspace(db)
    event = _create_event(db, workspace)
    recipient = _create_recipient(db, workspace, event)
    rule = _create_rule(db, workspace, event, recipient)
    return workspace, event, recipient, rule


def _payload(message_id: str, body: str, wa_id: str = "5511999999999") -> dict:
    return {
        "object": "whatsapp_business_account",
        "entry": [
            {
                "changes": [
                    {
                        "value": {
                            "contacts": [{"wa_id": wa_id, "profile": {"name": "Maria"}}],
                            "messages": [
                                {
                                    "id": message_id,
                                    "from": wa_id,
                                    "type": "text",
                                    "text": {"body": body},
                                }
                            ],
                        }
                    }
                ]
            }
        ],
    }


def _count(db: Session, model) -> int:
    return db.execute(select(func.count()).select_from(model)).scalar_one()


def test_reminder_job_table_has_foundation_columns_and_foreign_keys():
    columns = {column.name for column in inspect(ReminderJob).columns}
    foreign_keys = {
        (fk.parent.name, fk.column.table.name, fk.column.name)
        for column in inspect(ReminderJob).columns
        for fk in column.foreign_keys
    }

    assert {
        "id",
        "workspace_id",
        "event_id",
        "notification_recipient_id",
        "reminder_rule_id",
        "status",
        "channel",
        "scheduled_for",
        "locked_at",
        "locked_by",
        "attempt_count",
        "max_attempts",
        "last_attempt_at",
        "next_attempt_at",
        "outbound_message_id",
        "idempotency_key",
        "template_key",
        "requires_consent",
        "requires_opt_out_check",
        "requires_template_approval",
        "cancelled_reason",
        "failure_reason",
        "created_at",
        "updated_at",
    }.issubset(columns)
    assert {
        ("workspace_id", "workspaces", "id"),
        ("event_id", "events", "id"),
        ("notification_recipient_id", "notification_recipients", "id"),
        ("reminder_rule_id", "reminder_rules", "id"),
        ("outbound_message_id", "outbound_messages", "id"),
    }.issubset(foreign_keys)


def test_create_minimum_reminder_job_and_relationships():
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace, event, recipient, rule = _create_job_dependencies(db)

            job = _create_job(db, workspace, event, recipient, rule)

            saved = db.execute(select(ReminderJob).where(ReminderJob.id == job.id)).scalar_one()
            assert saved.workspace.id == workspace.id
            assert saved.event.id == event.id
            assert saved.notification_recipient.id == recipient.id
            assert saved.reminder_rule.id == rule.id
            assert saved.status == "pending"
            assert saved.channel == "whatsapp"
            assert saved.idempotency_key is not None
            assert saved.created_at is not None
            assert saved.updated_at is not None
            assert saved in workspace.reminder_jobs
            assert saved in event.reminder_jobs
            assert saved in recipient.reminder_jobs
            assert saved in rule.reminder_jobs
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


@pytest.mark.parametrize(
    "missing_field",
    [
        "workspace_id",
        "event_id",
        "notification_recipient_id",
        "reminder_rule_id",
        "status",
        "channel",
        "scheduled_for",
        "idempotency_key",
    ],
)
def test_required_reminder_job_fields_are_enforced(missing_field: str):
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace, event, recipient, rule = _create_job_dependencies(db)
            values = {
                "workspace_id": workspace.id,
                "event_id": event.id,
                "notification_recipient_id": recipient.id,
                "reminder_rule_id": rule.id,
                "status": "pending",
                "channel": "whatsapp",
                "scheduled_for": now_utc() + timedelta(hours=1),
                "idempotency_key": "required-field-test",
            }
            values[missing_field] = None
            job = ReminderJob(**values)
            db.add(job)

            with pytest.raises(IntegrityError):
                db.commit()
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_idempotency_key_must_be_unique():
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace, event, recipient, rule = _create_job_dependencies(db)
            _create_job(db, workspace, event, recipient, rule, idempotency_key="same-job-key")

            duplicate = ReminderJob(
                workspace_id=workspace.id,
                event_id=event.id,
                notification_recipient_id=recipient.id,
                reminder_rule_id=rule.id,
                status="pending",
                channel="whatsapp",
                scheduled_for=now_utc() + timedelta(hours=2),
                idempotency_key="same-job-key",
            )
            db.add(duplicate)

            with pytest.raises(IntegrityError):
                db.commit()
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_event_can_have_multiple_reminder_jobs_with_different_idempotency_keys():
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace, event, recipient, rule = _create_job_dependencies(db)

            first = _create_job(db, workspace, event, recipient, rule, idempotency_key="job-24h", scheduled_for=event.starts_at - timedelta(hours=24))
            second = _create_job(db, workspace, event, recipient, rule, idempotency_key="job-2h", scheduled_for=event.starts_at - timedelta(hours=2))
            third = _create_job(db, workspace, event, recipient, rule, idempotency_key="job-at-time", scheduled_for=event.starts_at)

            jobs = db.execute(select(ReminderJob).where(ReminderJob.event_id == event.id).order_by(ReminderJob.scheduled_for)).scalars().all()
            assert [job.id for job in jobs] == [first.id, second.id, third.id]
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


@pytest.mark.parametrize(
    "status",
    ["pending", "locked", "ready", "sent_to_outbox", "sent", "skipped", "cancelled", "failed", "expired"],
)
def test_valid_reminder_job_statuses_are_accepted(status: str):
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace, event, recipient, rule = _create_job_dependencies(db)

            job = _create_job(db, workspace, event, recipient, rule, status=status, idempotency_key=f"status-{status}")

            assert job.status == status
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_invalid_reminder_job_status_is_rejected():
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace, event, recipient, rule = _create_job_dependencies(db)
            job = ReminderJob(
                workspace_id=workspace.id,
                event_id=event.id,
                notification_recipient_id=recipient.id,
                reminder_rule_id=rule.id,
                status="processing",
                channel="whatsapp",
                scheduled_for=now_utc() + timedelta(hours=1),
                idempotency_key="invalid-status",
            )
            db.add(job)

            with pytest.raises(IntegrityError):
                db.commit()
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


@pytest.mark.parametrize("channel", ["whatsapp", "sms", "email", "voice", "in_app"])
def test_valid_reminder_job_channels_are_accepted(channel: str):
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace, event, recipient, rule = _create_job_dependencies(db)

            job = _create_job(db, workspace, event, recipient, rule, channel=channel, idempotency_key=f"channel-{channel}")

            assert job.channel == channel
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_invalid_reminder_job_channel_is_rejected():
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace, event, recipient, rule = _create_job_dependencies(db)
            job = ReminderJob(
                workspace_id=workspace.id,
                event_id=event.id,
                notification_recipient_id=recipient.id,
                reminder_rule_id=rule.id,
                status="pending",
                channel="push",
                scheduled_for=now_utc() + timedelta(hours=1),
                idempotency_key="invalid-channel",
            )
            db.add(job)

            with pytest.raises(IntegrityError):
                db.commit()
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_lock_fields_are_optional_metadata_only():
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace, event, recipient, rule = _create_job_dependencies(db)
            unlocked = _create_job(db, workspace, event, recipient, rule, idempotency_key="unlocked")
            locked_at = now_utc()
            locked = _create_job(
                db,
                workspace,
                event,
                recipient,
                rule,
                idempotency_key="locked",
                locked_at=locked_at,
                locked_by="worker-1",
            )

            assert unlocked.locked_at is None
            assert unlocked.locked_by is None
            assert locked.locked_at == locked_at
            assert locked.locked_by == "worker-1"
            assert _count(db, OutboundMessage) == 0
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_retry_backoff_fields_are_optional_metadata_only():
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace, event, recipient, rule = _create_job_dependencies(db)
            last_attempt_at = now_utc() - timedelta(minutes=5)
            next_attempt_at = now_utc() + timedelta(minutes=10)

            job = _create_job(
                db,
                workspace,
                event,
                recipient,
                rule,
                attempt_count=1,
                max_attempts=3,
                last_attempt_at=last_attempt_at,
                next_attempt_at=next_attempt_at,
                failure_reason="provider timeout",
            )

            assert job.attempt_count == 1
            assert job.max_attempts == 3
            assert job.last_attempt_at == last_attempt_at
            assert job.next_attempt_at == next_attempt_at
            assert job.failure_reason == "provider timeout"
            assert _count(db, OutboundMessage) == 0
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_template_consent_flags_are_metadata_only():
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace, event, recipient, rule = _create_job_dependencies(db)
            real_send_enabled = settings.whatsapp_real_send_enabled

            job = _create_job(
                db,
                workspace,
                event,
                recipient,
                rule,
                template_key="appointment_reminder_24h",
                requires_consent=True,
                requires_opt_out_check=True,
                requires_template_approval=True,
            )

            assert job.template_key == "appointment_reminder_24h"
            assert job.requires_consent is True
            assert job.requires_opt_out_check is True
            assert job.requires_template_approval is True
            assert settings.whatsapp_real_send_enabled is real_send_enabled
            assert _count(db, OutboundMessage) == 0
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_outbound_message_reference_is_optional_and_not_created_automatically():
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace, event, recipient, rule = _create_job_dependencies(db)

            job = _create_job(db, workspace, event, recipient, rule)

            assert job.outbound_message_id is None
            assert job.outbound_message is None
            assert _count(db, OutboundMessage) == 0
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_reminder_job_creation_does_not_create_legacy_reminder_or_outbox():
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace, event, recipient, rule = _create_job_dependencies(db)

            _create_job(db, workspace, event, recipient, rule, channel="whatsapp", template_key="appointment_reminder_24h")

            assert _count(db, ReminderJob) == 1
            assert _count(db, Reminder) == 0
            assert _count(db, PendingReminder) == 0
            assert _count(db, OutboundMessage) == 0
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_legacy_reminder_creation_does_not_create_reminder_job():
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            user = _create_user(db)

            ReminderService(db).create_reminder(
                ReminderCreate(
                    user_id=user.id,
                    description="tomar remedio",
                    remind_at=now_utc() + timedelta(hours=1),
                )
            )

            assert _count(db, Reminder) == 1
            assert _count(db, ReminderJob) == 0
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_pending_confirmation_does_not_create_reminder_job():
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            user = _create_user(db)
            reminder_service = ReminderService(db)
            pending = reminder_service.create_pending_reminder(
                PendingReminderCreate(
                    user_id=user.id,
                    description="tomar remedio",
                    pending_date=now_utc().date(),
                    pending_time="09:00",
                    state=ReminderService.STATE_AWAITING_CONFIRMATION,
                    original_message="Me lembre hoje as 9h de tomar remedio",
                )
            )

            reminder_service.confirm_pending_reminder(pending)

            assert _count(db, Reminder) == 1
            assert _count(db, PendingReminder) == 1
            assert _count(db, ReminderJob) == 0
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_webhook_confirmation_flow_does_not_depend_on_reminder_job():
    engine, testing_session_local = setup_db()

    def override_get_db():
        db = testing_session_local()
        try:
            yield db
        finally:
            db.close()

    original_scheduler_enabled = settings.scheduler_enabled
    settings.scheduler_enabled = False
    app.dependency_overrides[get_db] = override_get_db

    try:
        with TestClient(app) as client:
            first = client.post("/webhook", json=_payload("wamid-job-1", "Me lembre amanha cedo de tomar o remedio"))
            second = client.post("/webhook", json=_payload("wamid-job-2", "sim"))

            assert first.status_code == 200
            assert second.status_code == 200

        with testing_session_local() as db:
            assert _count(db, Reminder) == 1
            assert _count(db, PendingReminder) == 1
            assert _count(db, ReminderJob) == 0
    finally:
        app.dependency_overrides.clear()
        settings.scheduler_enabled = original_scheduler_enabled
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_scheduler_ignores_reminder_job_and_processes_only_legacy_reminder(monkeypatch):
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace, event, recipient, rule = _create_job_dependencies(db)
            job = _create_job(db, workspace, event, recipient, rule, scheduled_for=now_utc() - timedelta(minutes=1))
            job_id = job.id
            user = _create_user(db)
            ReminderService(db).create_reminder(
                ReminderCreate(
                    user_id=user.id,
                    description="tomar remedio",
                    remind_at=now_utc() - timedelta(minutes=1),
                )
            )

        monkeypatch.setattr(settings, "whatsapp_allow_freeform_outside_window", True)
        processed = SchedulerService(session_factory=testing_session_local).process_due_reminders()

        with testing_session_local() as db:
            saved_job = db.get(ReminderJob, job_id)
            reminder = db.execute(select(Reminder)).scalar_one()
            outbox = db.execute(select(OutboundMessage)).scalar_one()

            assert processed == 1
            assert saved_job.status == "pending"
            assert saved_job.outbound_message_id is None
            assert reminder.status == "sent"
            assert outbox.reminder_id == reminder.id
            assert _count(db, ReminderJob) == 1
            assert _count(db, OutboundMessage) == 1
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()
