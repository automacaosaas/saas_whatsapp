from datetime import timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, func, select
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
from app.schemas.reminder import PendingReminderCreate
from app.services.event_service import EventService
from app.services.notification_recipient_service import NotificationRecipientService
from app.services.reminder_job_service import ReminderJobService
from app.services.reminder_rule_service import ReminderRuleService
from app.services.reminder_service import ReminderService
from app.services.scheduler_service import SchedulerService
from app.services.whatsapp_service import WhatsAppService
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


def _create_recipient(db: Session, workspace: Workspace, event: Event, **kwargs) -> NotificationRecipient:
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
        notification_recipient_id=recipient.id if recipient else kwargs.pop("notification_recipient_id", None),
        type=kwargs.pop("type", "before_event"),
        status=kwargs.pop("status", "active"),
        channel=kwargs.pop("channel", "whatsapp"),
        **kwargs,
    )


def _create_job_dependencies(db: Session, workspace_name: str = "Workspace pessoal"):
    workspace = _create_workspace(db, workspace_name)
    event = _create_event(db, workspace)
    recipient = _create_recipient(db, workspace, event)
    rule = _create_rule(db, workspace, event, recipient)
    return workspace, event, recipient, rule


def _create_job(
    service: ReminderJobService,
    workspace: Workspace,
    event: Event,
    recipient: NotificationRecipient,
    rule: ReminderRule,
    **kwargs,
) -> ReminderJob:
    return service.create_job(
        workspace_id=workspace.id,
        event_id=event.id,
        notification_recipient_id=recipient.id,
        reminder_rule_id=rule.id,
        status=kwargs.pop("status", "pending"),
        channel=kwargs.pop("channel", "whatsapp"),
        scheduled_for=kwargs.pop("scheduled_for", now_utc() + timedelta(hours=1)),
        **kwargs,
    )


def _create_direct_job(
    db: Session,
    workspace: Workspace,
    event: Event,
    recipient: NotificationRecipient,
    rule: ReminderRule,
    **kwargs,
) -> ReminderJob:
    scheduled_for = kwargs.pop("scheduled_for", now_utc() + timedelta(hours=1))
    job = ReminderJob(
        workspace_id=workspace.id,
        event_id=event.id,
        notification_recipient_id=recipient.id,
        reminder_rule_id=rule.id,
        status=kwargs.pop("status", "pending"),
        channel=kwargs.pop("channel", "whatsapp"),
        scheduled_for=scheduled_for,
        idempotency_key=kwargs.pop(
            "idempotency_key",
            f"workspace:{workspace.id}:event:{event.id}:rule:{rule.id}:recipient:{recipient.id}:scheduled:{scheduled_for.isoformat()}",
        ),
        **kwargs,
    )
    db.add(job)
    db.commit()
    db.refresh(job)
    return job


def _create_user(db: Session, whatsapp_id: str = "5511999999999") -> User:
    user = User(whatsapp_id=whatsapp_id, phone_number=whatsapp_id, name="Maria")
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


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


def _block_whatsapp_provider(monkeypatch):
    def fail_provider_call(*args, **kwargs):
        raise AssertionError("ReminderJob safety tests must not call WhatsApp provider.")

    monkeypatch.setattr(WhatsAppService, "send_text_message", fail_provider_call)
    monkeypatch.setattr(WhatsAppService, "send_template_message", fail_provider_call)


def test_direct_and_service_job_creation_never_create_outbox(monkeypatch):
    _block_whatsapp_provider(monkeypatch)
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace, event, recipient, rule = _create_job_dependencies(db)
            service = ReminderJobService(db)

            _create_direct_job(
                db,
                workspace,
                event,
                recipient,
                rule,
                idempotency_key="direct-whatsapp-template-flags",
                channel="whatsapp",
                template_key="appointment_reminder_24h",
                requires_consent=True,
                requires_opt_out_check=True,
                requires_template_approval=True,
            )
            _create_job(
                service,
                workspace,
                event,
                recipient,
                rule,
                idempotency_key="service-whatsapp-template-flags",
                channel="whatsapp",
                template_key="appointment_reminder_24h",
                requires_consent=True,
                requires_opt_out_check=True,
                requires_template_approval=True,
            )

            assert _count(db, ReminderJob) == 2
            assert _count(db, OutboundMessage) == 0
            assert _count(db, Reminder) == 0
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_due_reminder_job_is_not_processed_by_legacy_scheduler(monkeypatch):
    _block_whatsapp_provider(monkeypatch)
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace, event, recipient, rule = _create_job_dependencies(db)
            job = _create_job(
                ReminderJobService(db),
                workspace,
                event,
                recipient,
                rule,
                scheduled_for=now_utc() - timedelta(minutes=5),
                channel="whatsapp",
                template_key="appointment_reminder_24h",
                requires_consent=True,
                requires_opt_out_check=True,
                requires_template_approval=True,
            )
            job_id = job.id

        processed = SchedulerService(session_factory=testing_session_local).process_due_reminders()

        with testing_session_local() as db:
            saved_job = db.get(ReminderJob, job_id)

            assert processed == 0
            assert saved_job.status == "pending"
            assert saved_job.outbound_message_id is None
            assert _count(db, OutboundMessage) == 0
            assert _count(db, Reminder) == 0
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_due_job_listing_is_read_only_and_workspace_scoped(monkeypatch):
    _block_whatsapp_provider(monkeypatch)
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace_a, event_a, recipient_a, rule_a = _create_job_dependencies(db, "Workspace A")
            workspace_b, event_b, recipient_b, rule_b = _create_job_dependencies(db, "Workspace B")
            service = ReminderJobService(db)
            now = now_utc()

            due_a = _create_job(
                service,
                workspace_a,
                event_a,
                recipient_a,
                rule_a,
                idempotency_key="due-workspace-a",
                scheduled_for=now - timedelta(minutes=5),
            )
            _create_job(
                service,
                workspace_b,
                event_b,
                recipient_b,
                rule_b,
                idempotency_key="due-workspace-b",
                scheduled_for=now - timedelta(minutes=5),
            )

            assert service.list_due_jobs_for_workspace(workspace_a.id, now) == [due_a]
            assert service.list_pending_jobs_for_workspace(workspace_a.id) == [due_a]
            assert _count(db, OutboundMessage) == 0
            assert due_a.status == "pending"
            assert due_a.outbound_message_id is None
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_lock_and_retry_metadata_do_not_cross_workspace_or_execute_side_effects(monkeypatch):
    _block_whatsapp_provider(monkeypatch)
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace_a, event_a, recipient_a, rule_a = _create_job_dependencies(db, "Workspace A")
            workspace_b, event_b, recipient_b, rule_b = _create_job_dependencies(db, "Workspace B")
            service = ReminderJobService(db)
            job_a = _create_job(service, workspace_a, event_a, recipient_a, rule_a, idempotency_key="job-a")
            _create_job(service, workspace_b, event_b, recipient_b, rule_b, idempotency_key="job-b")
            locked_at = now_utc()
            next_attempt_at = now_utc() + timedelta(minutes=10)

            assert service.mark_job_locked(job_a.id, workspace_b.id, locked_by="wrong-worker", locked_at=locked_at) is None
            assert (
                service.update_retry_metadata(
                    job_a.id,
                    workspace_b.id,
                    attempt_count=3,
                    last_attempt_at=locked_at,
                    next_attempt_at=next_attempt_at,
                    failure_reason="wrong workspace",
                )
                is None
            )

            db.refresh(job_a)
            assert job_a.locked_at is None
            assert job_a.locked_by is None
            assert job_a.attempt_count is None
            assert job_a.next_attempt_at is None
            assert job_a.failure_reason is None
            assert _count(db, OutboundMessage) == 0

            locked = service.mark_job_locked(job_a.id, workspace_a.id, locked_by="worker-a", locked_at=locked_at)
            retried = service.update_retry_metadata(
                job_a.id,
                workspace_a.id,
                attempt_count=1,
                last_attempt_at=locked_at,
                next_attempt_at=next_attempt_at,
                failure_reason="metadata only",
            )

            assert locked.locked_by == "worker-a"
            assert retried.attempt_count == 1
            assert retried.status == "pending"
            assert retried.outbound_message_id is None
            assert _count(db, OutboundMessage) == 0
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_duplicate_idempotency_key_does_not_create_outbox_or_call_provider(monkeypatch):
    _block_whatsapp_provider(monkeypatch)
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace, event, recipient, rule = _create_job_dependencies(db)
            service = ReminderJobService(db)

            _create_job(service, workspace, event, recipient, rule, idempotency_key="same-job")
            with pytest.raises(IntegrityError):
                _create_job(service, workspace, event, recipient, rule, idempotency_key="same-job")

            db.rollback()
            assert _count(db, ReminderJob) == 1
            assert _count(db, OutboundMessage) == 0
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_event_recipient_and_rule_services_do_not_create_jobs_or_outbox(monkeypatch):
    _block_whatsapp_provider(monkeypatch)
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace = _create_workspace(db)
            event = _create_event(db, workspace)
            recipient = _create_recipient(db, workspace, event)
            _create_rule(
                db,
                workspace,
                event,
                recipient,
                template_key="appointment_reminder_24h",
                requires_response=True,
                max_attempts=3,
            )

            assert _count(db, Event) == 1
            assert _count(db, NotificationRecipient) == 1
            assert _count(db, ReminderRule) == 1
            assert _count(db, ReminderJob) == 0
            assert _count(db, OutboundMessage) == 0
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_job_creation_does_not_mutate_event_recipient_or_rule_metadata(monkeypatch):
    _block_whatsapp_provider(monkeypatch)
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace, event, recipient, rule = _create_job_dependencies(db)
            event_status = event.status
            recipient_status = recipient.status
            recipient_response_status = recipient.response_status
            rule_status = rule.status

            _create_job(
                ReminderJobService(db),
                workspace,
                event,
                recipient,
                rule,
                template_key="appointment_reminder_24h",
                requires_consent=True,
                requires_opt_out_check=True,
                requires_template_approval=True,
            )
            db.refresh(event)
            db.refresh(recipient)
            db.refresh(rule)

            assert event.status == event_status
            assert recipient.status == recipient_status
            assert recipient.response_status == recipient_response_status
            assert rule.status == rule_status
            assert _count(db, OutboundMessage) == 0
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_pending_confirmation_and_cancellation_do_not_create_jobs():
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            user = _create_user(db)
            reminder_service = ReminderService(db)
            first_pending = reminder_service.create_pending_reminder(
                PendingReminderCreate(
                    user_id=user.id,
                    description="tomar remedio",
                    pending_date=now_utc().date(),
                    pending_time="09:00",
                    state=ReminderService.STATE_AWAITING_CONFIRMATION,
                    original_message="Me lembre hoje as 9h de tomar remedio",
                )
            )
            reminder_service.confirm_pending_reminder(first_pending)
            second_pending = reminder_service.create_pending_reminder(
                PendingReminderCreate(
                    user_id=user.id,
                    description="beber agua",
                    pending_date=now_utc().date(),
                    pending_time="10:00",
                    state=ReminderService.STATE_AWAITING_CONFIRMATION,
                    original_message="Me lembre hoje as 10h de beber agua",
                )
            )
            reminder_service.reject_pending_reminder(second_pending)

            assert _count(db, PendingReminder) == 2
            assert _count(db, Reminder) == 1
            assert _count(db, ReminderJob) == 0
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_webhook_negative_confirmation_does_not_create_reminder_job():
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
            first = client.post("/webhook", json=_payload("wamid-job-safety-1", "Me lembre amanha cedo de tomar o remedio"))
            second = client.post("/webhook", json=_payload("wamid-job-safety-2", "nao"))

            assert first.status_code == 200
            assert second.status_code == 200

        with testing_session_local() as db:
            pending = db.execute(select(PendingReminder)).scalar_one()

            assert pending.status == "cancelled"
            assert _count(db, Reminder) == 0
            assert _count(db, ReminderJob) == 0
    finally:
        app.dependency_overrides.clear()
        settings.scheduler_enabled = original_scheduler_enabled
        Base.metadata.drop_all(bind=engine)
        engine.dispose()
