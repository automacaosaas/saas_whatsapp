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
from app.schemas.reminder import PendingReminderCreate, ReminderCreate
from app.services.event_service import EventService
from app.services.notification_recipient_service import NotificationRecipientService
from app.services.reminder_job_service import ReminderJobService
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
        notification_recipient_id=recipient.id if recipient else kwargs.pop("notification_recipient_id", None),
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


def _create_job_dependencies(db: Session):
    workspace = _create_workspace(db)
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


def test_build_idempotency_key_is_deterministic_and_sensitive_to_inputs():
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            service = ReminderJobService(db)
            scheduled_for = now_utc().replace(microsecond=0)

            first = service.build_idempotency_key(
                workspace_id=1,
                event_id=2,
                reminder_rule_id=3,
                notification_recipient_id=4,
                scheduled_for=scheduled_for,
            )
            second = service.build_idempotency_key(
                workspace_id=1,
                event_id=2,
                reminder_rule_id=3,
                notification_recipient_id=4,
                scheduled_for=scheduled_for,
            )
            different = service.build_idempotency_key(
                workspace_id=1,
                event_id=2,
                reminder_rule_id=3,
                notification_recipient_id=5,
                scheduled_for=scheduled_for,
            )

            assert first == second
            assert first != different
            assert first == f"workspace:1:event:2:rule:3:recipient:4:scheduled:{scheduled_for.isoformat()}"
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_create_minimum_job_with_service():
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace, event, recipient, rule = _create_job_dependencies(db)
            service = ReminderJobService(db)

            job = _create_job(service, workspace, event, recipient, rule)

            assert job.id is not None
            assert job.workspace_id == workspace.id
            assert job.event_id == event.id
            assert job.notification_recipient_id == recipient.id
            assert job.reminder_rule_id == rule.id
            assert job.status == "pending"
            assert job.channel == "whatsapp"
            assert job.idempotency_key is not None
            assert _count(db, OutboundMessage) == 0
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_create_job_generates_idempotency_key_when_missing():
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace, event, recipient, rule = _create_job_dependencies(db)
            service = ReminderJobService(db)
            scheduled_for = now_utc().replace(microsecond=0)

            job = _create_job(service, workspace, event, recipient, rule, scheduled_for=scheduled_for)

            assert job.idempotency_key == service.build_idempotency_key(
                workspace_id=workspace.id,
                event_id=event.id,
                reminder_rule_id=rule.id,
                notification_recipient_id=recipient.id,
                scheduled_for=scheduled_for,
            )
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_duplicate_idempotency_key_fails_without_silent_duplicate():
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace, event, recipient, rule = _create_job_dependencies(db)
            service = ReminderJobService(db)
            _create_job(service, workspace, event, recipient, rule, idempotency_key="same-service-key")

            with pytest.raises(IntegrityError):
                _create_job(service, workspace, event, recipient, rule, idempotency_key="same-service-key")

            db.rollback()
            assert _count(db, ReminderJob) == 1
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_create_job_rejects_event_from_another_workspace():
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace_a, event_a, recipient_a, rule_a = _create_job_dependencies(db)
            workspace_b = _create_workspace(db, "Workspace B")
            service = ReminderJobService(db)

            with pytest.raises(ValueError, match="Event must belong"):
                service.create_job(
                    workspace_id=workspace_b.id,
                    event_id=event_a.id,
                    notification_recipient_id=recipient_a.id,
                    reminder_rule_id=rule_a.id,
                    status="pending",
                    channel="whatsapp",
                    scheduled_for=now_utc() + timedelta(hours=1),
                )
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_create_job_rejects_recipient_from_another_workspace():
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace_a = _create_workspace(db, "Workspace A")
            event_a = _create_event(db, workspace_a)
            rule_a = _create_rule(db, workspace_a, event_a)
            workspace_b = _create_workspace(db, "Workspace B")
            event_b = _create_event(db, workspace_b)
            recipient_b = _create_recipient(db, workspace_b, event_b)
            service = ReminderJobService(db)

            with pytest.raises(ValueError, match="recipient must belong to the job workspace"):
                service.create_job(
                    workspace_id=workspace_a.id,
                    event_id=event_a.id,
                    notification_recipient_id=recipient_b.id,
                    reminder_rule_id=rule_a.id,
                    status="pending",
                    channel="whatsapp",
                    scheduled_for=now_utc() + timedelta(hours=1),
                )
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_create_job_rejects_recipient_from_another_event():
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace = _create_workspace(db)
            event_a = _create_event(db, workspace, title="Evento A")
            event_b = _create_event(db, workspace, title="Evento B")
            recipient_b = _create_recipient(db, workspace, event_b)
            rule_a = _create_rule(db, workspace, event_a)
            service = ReminderJobService(db)

            with pytest.raises(ValueError, match="recipient must belong to the job event"):
                service.create_job(
                    workspace_id=workspace.id,
                    event_id=event_a.id,
                    notification_recipient_id=recipient_b.id,
                    reminder_rule_id=rule_a.id,
                    status="pending",
                    channel="whatsapp",
                    scheduled_for=now_utc() + timedelta(hours=1),
                )
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_create_job_rejects_rule_from_another_workspace():
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace_a, event_a, recipient_a, rule_a = _create_job_dependencies(db)
            workspace_b = _create_workspace(db, "Workspace B")
            event_b = _create_event(db, workspace_b)
            recipient_b = _create_recipient(db, workspace_b, event_b)
            service = ReminderJobService(db)

            with pytest.raises(ValueError, match="rule must belong to the job workspace"):
                service.create_job(
                    workspace_id=workspace_b.id,
                    event_id=event_b.id,
                    notification_recipient_id=recipient_b.id,
                    reminder_rule_id=rule_a.id,
                    status="pending",
                    channel="whatsapp",
                    scheduled_for=now_utc() + timedelta(hours=1),
                )
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_create_job_rejects_rule_from_another_event():
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace = _create_workspace(db)
            event_a = _create_event(db, workspace, title="Evento A")
            event_b = _create_event(db, workspace, title="Evento B")
            recipient_a = _create_recipient(db, workspace, event_a)
            rule_b = _create_rule(db, workspace, event_b)
            service = ReminderJobService(db)

            with pytest.raises(ValueError, match="rule must belong to the job event"):
                service.create_job(
                    workspace_id=workspace.id,
                    event_id=event_a.id,
                    notification_recipient_id=recipient_a.id,
                    reminder_rule_id=rule_b.id,
                    status="pending",
                    channel="whatsapp",
                    scheduled_for=now_utc() + timedelta(hours=1),
                )
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_create_job_rejects_rule_from_another_recipient_when_rule_is_bound():
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace = _create_workspace(db)
            event = _create_event(db, workspace)
            recipient_a = _create_recipient(db, workspace, event, priority=1)
            recipient_b = _create_recipient(db, workspace, event, priority=2)
            rule_b = _create_rule(db, workspace, event, recipient_b)
            service = ReminderJobService(db)

            with pytest.raises(ValueError, match="rule recipient must match"):
                service.create_job(
                    workspace_id=workspace.id,
                    event_id=event.id,
                    notification_recipient_id=recipient_a.id,
                    reminder_rule_id=rule_b.id,
                    status="pending",
                    channel="whatsapp",
                    scheduled_for=now_utc() + timedelta(hours=1),
                )
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_get_job_for_workspace_enforces_workspace_isolation():
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace_a, event_a, recipient_a, rule_a = _create_job_dependencies(db)
            workspace_b = _create_workspace(db, "Workspace B")
            service = ReminderJobService(db)
            job = _create_job(service, workspace_a, event_a, recipient_a, rule_a)

            assert service.get_job_by_id(job.id).id == job.id
            assert service.get_job_for_workspace(job.id, workspace_a.id).id == job.id
            assert service.get_job_for_workspace(job.id, workspace_b.id) is None
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_list_jobs_for_event_returns_only_event_jobs():
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace = _create_workspace(db)
            event_a = _create_event(db, workspace, title="Evento A")
            event_b = _create_event(db, workspace, title="Evento B")
            recipient_a = _create_recipient(db, workspace, event_a)
            recipient_b = _create_recipient(db, workspace, event_b)
            rule_a = _create_rule(db, workspace, event_a, recipient_a)
            rule_b = _create_rule(db, workspace, event_b, recipient_b)
            service = ReminderJobService(db)
            first = _create_job(service, workspace, event_a, recipient_a, rule_a, idempotency_key="event-a")
            _create_job(service, workspace, event_b, recipient_b, rule_b, idempotency_key="event-b")

            assert service.list_jobs_for_event(workspace.id, event_a.id) == [first]
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_list_jobs_for_workspace_returns_only_workspace_jobs():
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace_a, event_a, recipient_a, rule_a = _create_job_dependencies(db)
            workspace_b = _create_workspace(db, "Workspace B")
            event_b = _create_event(db, workspace_b)
            recipient_b = _create_recipient(db, workspace_b, event_b)
            rule_b = _create_rule(db, workspace_b, event_b, recipient_b)
            service = ReminderJobService(db)
            first = _create_job(service, workspace_a, event_a, recipient_a, rule_a, idempotency_key="workspace-a")
            _create_job(service, workspace_b, event_b, recipient_b, rule_b, idempotency_key="workspace-b")

            assert service.list_jobs_for_workspace(workspace_a.id) == [first]
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_list_pending_jobs_for_workspace_returns_only_pending():
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace, event, recipient, rule = _create_job_dependencies(db)
            service = ReminderJobService(db)
            pending = _create_job(service, workspace, event, recipient, rule, idempotency_key="pending", status="pending")
            _create_job(service, workspace, event, recipient, rule, idempotency_key="cancelled", status="cancelled")
            _create_job(service, workspace, event, recipient, rule, idempotency_key="failed", status="failed")

            assert service.list_pending_jobs_for_workspace(workspace.id) == [pending]
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_list_due_jobs_for_workspace_returns_due_pending_without_processing():
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace, event, recipient, rule = _create_job_dependencies(db)
            service = ReminderJobService(db)
            now = now_utc()
            due = _create_job(service, workspace, event, recipient, rule, idempotency_key="due", scheduled_for=now - timedelta(minutes=1))
            _create_job(service, workspace, event, recipient, rule, idempotency_key="future", scheduled_for=now + timedelta(minutes=10))
            _create_job(service, workspace, event, recipient, rule, idempotency_key="due-cancelled", status="cancelled", scheduled_for=now - timedelta(minutes=2))

            assert service.list_due_jobs_for_workspace(workspace.id, now) == [due]
            db.refresh(due)
            assert due.status == "pending"
            assert _count(db, OutboundMessage) == 0
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_update_job_status_updates_only_inside_workspace():
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace_a, event_a, recipient_a, rule_a = _create_job_dependencies(db)
            workspace_b = _create_workspace(db, "Workspace B")
            service = ReminderJobService(db)
            job = _create_job(service, workspace_a, event_a, recipient_a, rule_a)

            assert service.update_job_status(job.id, workspace_b.id, "cancelled") is None
            updated = service.update_job_status(job.id, workspace_a.id, "cancelled")

            assert updated.status == "cancelled"
            assert _count(db, OutboundMessage) == 0
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_update_job_status_rejects_invalid_status():
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace, event, recipient, rule = _create_job_dependencies(db)
            service = ReminderJobService(db)
            job = _create_job(service, workspace, event, recipient, rule)

            with pytest.raises(ValueError, match="Invalid reminder job status"):
                service.update_job_status(job.id, workspace.id, "processing")
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_mark_job_locked_updates_metadata_only():
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace, event, recipient, rule = _create_job_dependencies(db)
            service = ReminderJobService(db)
            job = _create_job(service, workspace, event, recipient, rule)
            locked_at = now_utc()

            locked = service.mark_job_locked(job.id, workspace.id, locked_by="worker-1", locked_at=locked_at)

            assert locked.locked_by == "worker-1"
            assert locked.locked_at == locked_at
            assert locked.status == "pending"
            assert _count(db, OutboundMessage) == 0
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_update_retry_metadata_does_not_execute_retry():
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace, event, recipient, rule = _create_job_dependencies(db)
            service = ReminderJobService(db)
            job = _create_job(service, workspace, event, recipient, rule)
            last_attempt_at = now_utc()
            next_attempt_at = now_utc() + timedelta(minutes=5)

            updated = service.update_retry_metadata(
                job.id,
                workspace.id,
                attempt_count=1,
                last_attempt_at=last_attempt_at,
                next_attempt_at=next_attempt_at,
                failure_reason="temporary failure",
            )

            assert updated.attempt_count == 1
            assert updated.last_attempt_at == last_attempt_at
            assert updated.next_attempt_at == next_attempt_at
            assert updated.failure_reason == "temporary failure"
            assert updated.status == "pending"
            assert _count(db, OutboundMessage) == 0
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_whatsapp_channel_does_not_generate_outbox_or_enable_real_send():
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace, event, recipient, rule = _create_job_dependencies(db)
            service = ReminderJobService(db)
            real_send_enabled = settings.whatsapp_real_send_enabled

            job = _create_job(service, workspace, event, recipient, rule, channel="whatsapp")

            assert job.channel == "whatsapp"
            assert settings.whatsapp_real_send_enabled is real_send_enabled
            assert _count(db, OutboundMessage) == 0
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_template_and_consent_flags_are_metadata_only():
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace, event, recipient, rule = _create_job_dependencies(db)
            service = ReminderJobService(db)

            job = _create_job(
                service,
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
            assert _count(db, OutboundMessage) == 0
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_create_job_via_service_does_not_create_legacy_reminder_or_outbox():
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace, event, recipient, rule = _create_job_dependencies(db)
            service = ReminderJobService(db)

            _create_job(service, workspace, event, recipient, rule)

            assert _count(db, ReminderJob) == 1
            assert _count(db, Reminder) == 0
            assert _count(db, PendingReminder) == 0
            assert _count(db, OutboundMessage) == 0
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_legacy_reminder_creation_does_not_create_service_job():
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


def test_pending_confirmation_does_not_create_service_job():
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


def test_webhook_confirmation_flow_does_not_depend_on_reminder_job_service():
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
            first = client.post("/webhook", json=_payload("wamid-job-service-1", "Me lembre amanha cedo de tomar o remedio"))
            second = client.post("/webhook", json=_payload("wamid-job-service-2", "sim"))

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


def test_scheduler_ignores_service_created_job_and_processes_only_legacy_reminder(monkeypatch):
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace, event, recipient, rule = _create_job_dependencies(db)
            service = ReminderJobService(db)
            job = _create_job(service, workspace, event, recipient, rule, scheduled_for=now_utc() - timedelta(minutes=1))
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
