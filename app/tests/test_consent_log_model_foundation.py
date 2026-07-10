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
from app.models.consent_log import ConsentLog
from app.models.contact import Contact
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
from app.services.whatsapp_service import WhatsAppService
from app.utils.datetime_utils import now_utc


VALID_CHANNELS = ["whatsapp", "sms", "email", "voice", "in_app"]
VALID_CONSENT_TYPES = ["transactional", "marketing", "reminder", "confirmation", "caregiver", "support"]
VALID_STATUSES = ["granted", "revoked", "expired", "unknown"]
VALID_SOURCES = ["manual", "web_form", "whatsapp_reply", "import", "api", "system"]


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


def _create_contact(db: Session, workspace: Workspace, phone: str = "550000000001") -> Contact:
    contact = Contact(
        workspace_id=workspace.id,
        name="Contato Teste",
        phone=phone,
        email="contato@example.com",
        kind="client",
    )
    db.add(contact)
    db.commit()
    db.refresh(contact)
    return contact


def _create_event(db: Session, workspace: Workspace) -> Event:
    return EventService(db).create_event(
        workspace_id=workspace.id,
        type="appointment",
        status="scheduled",
        title="Consulta",
        starts_at=now_utc() + timedelta(hours=1),
    )


def _create_recipient(db: Session, workspace: Workspace, event: Event, contact: Contact) -> NotificationRecipient:
    return NotificationRecipientService(db).create_recipient(
        workspace_id=workspace.id,
        event_id=event.id,
        contact_id=contact.id,
        role="patient",
        channel="whatsapp",
        status="active",
        requires_response=True,
        response_status="awaiting_response",
    )


def _create_rule(db: Session, workspace: Workspace, event: Event, recipient: NotificationRecipient) -> ReminderRule:
    return ReminderRuleService(db).create_rule(
        workspace_id=workspace.id,
        event_id=event.id,
        notification_recipient_id=recipient.id,
        type="before_event",
        status="active",
        channel="whatsapp",
    )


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


def _create_consent_log(
    db: Session,
    workspace: Workspace,
    contact: Contact,
    **kwargs,
) -> ConsentLog:
    consent_log = ConsentLog(
        workspace_id=workspace.id,
        contact_id=contact.id,
        channel=kwargs.pop("channel", "whatsapp"),
        destination=kwargs.pop("destination", contact.phone),
        consent_type=kwargs.pop("consent_type", "reminder"),
        status=kwargs.pop("status", "granted"),
        source=kwargs.pop("source", "manual"),
        source_reference=kwargs.pop("source_reference", None),
        captured_at=kwargs.pop("captured_at", now_utc()),
        revoked_at=kwargs.pop("revoked_at", None),
        expires_at=kwargs.pop("expires_at", None),
        metadata_payload=kwargs.pop("metadata_payload", None),
        **kwargs,
    )
    db.add(consent_log)
    db.commit()
    db.refresh(consent_log)
    return consent_log


def _minimum_values(workspace: Workspace, contact: Contact) -> dict:
    return {
        "workspace_id": workspace.id,
        "contact_id": contact.id,
        "channel": "whatsapp",
        "destination": contact.phone,
        "consent_type": "reminder",
        "status": "granted",
        "source": "manual",
        "captured_at": now_utc(),
        "created_at": now_utc(),
    }


def _count(db: Session, model) -> int:
    return db.execute(select(func.count()).select_from(model)).scalar_one()


def _block_whatsapp_provider(monkeypatch):
    def fail_provider_call(*args, **kwargs):
        raise AssertionError("ConsentLog foundation must not call WhatsApp provider.")

    monkeypatch.setattr(WhatsAppService, "send_text_message", fail_provider_call)
    monkeypatch.setattr(WhatsAppService, "send_template_message", fail_provider_call)


def test_consent_log_table_has_foundation_columns_foreign_keys_and_indexes():
    engine, _ = setup_db()

    try:
        inspector = inspect(engine)
        columns = {column["name"]: column for column in inspector.get_columns("consent_logs")}
        foreign_keys = {
            (tuple(fk["constrained_columns"]), fk["referred_table"], tuple(fk["referred_columns"]))
            for fk in inspector.get_foreign_keys("consent_logs")
        }
        indexes = {index["name"]: tuple(index["column_names"]) for index in inspector.get_indexes("consent_logs")}

        for column_name in [
            "id",
            "workspace_id",
            "contact_id",
            "channel",
            "destination",
            "consent_type",
            "status",
            "source",
            "source_reference",
            "captured_at",
            "revoked_at",
            "expires_at",
            "metadata",
            "created_at",
            "updated_at",
        ]:
            assert column_name in columns

        for required_column in [
            "workspace_id",
            "contact_id",
            "channel",
            "destination",
            "consent_type",
            "status",
            "source",
            "captured_at",
            "created_at",
        ]:
            assert columns[required_column]["nullable"] is False

        assert (("workspace_id",), "workspaces", ("id",)) in foreign_keys
        assert (("contact_id",), "contacts", ("id",)) in foreign_keys
        assert indexes["ix_consent_logs_workspace_contact_channel_destination"] == (
            "workspace_id",
            "contact_id",
            "channel",
            "destination",
        )
        assert indexes["ix_consent_logs_workspace_contact_channel_destination_status"] == (
            "workspace_id",
            "contact_id",
            "channel",
            "destination",
            "status",
        )
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_create_minimum_consent_log_and_relationships():
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace = _create_workspace(db)
            contact = _create_contact(db, workspace)

            consent_log = _create_consent_log(db, workspace, contact, metadata_payload={"origin": "unit_test"})
            saved = db.execute(select(ConsentLog).where(ConsentLog.id == consent_log.id)).scalar_one()

            assert saved.workspace_id == workspace.id
            assert saved.contact_id == contact.id
            assert saved.channel == "whatsapp"
            assert saved.destination == contact.phone
            assert saved.consent_type == "reminder"
            assert saved.status == "granted"
            assert saved.source == "manual"
            assert saved.metadata_payload == {"origin": "unit_test"}
            assert saved.workspace.id == workspace.id
            assert saved.contact.id == contact.id
            assert saved in workspace.consent_logs
            assert saved in contact.consent_logs
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


@pytest.mark.parametrize(
    "missing_field",
    ["workspace_id", "contact_id", "channel", "destination", "consent_type", "status", "source", "captured_at", "created_at"],
)
def test_required_consent_log_fields_are_enforced(missing_field: str):
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace = _create_workspace(db)
            contact = _create_contact(db, workspace)
            values = _minimum_values(workspace, contact)
            values[missing_field] = None

            with pytest.raises(IntegrityError):
                db.execute(ConsentLog.__table__.insert().values(**values))
                db.commit()
            db.rollback()
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


@pytest.mark.parametrize("status", VALID_STATUSES)
def test_valid_consent_log_statuses_are_accepted(status: str):
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace = _create_workspace(db)
            contact = _create_contact(db, workspace)

            consent_log = _create_consent_log(db, workspace, contact, status=status)

            assert consent_log.status == status
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_invalid_consent_log_status_is_rejected():
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace = _create_workspace(db)
            contact = _create_contact(db, workspace)

            with pytest.raises(IntegrityError):
                _create_consent_log(db, workspace, contact, status="approved")
            db.rollback()
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


@pytest.mark.parametrize("channel", VALID_CHANNELS)
def test_valid_consent_log_channels_are_accepted(channel: str):
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace = _create_workspace(db)
            contact = _create_contact(db, workspace)

            consent_log = _create_consent_log(db, workspace, contact, channel=channel)

            assert consent_log.channel == channel
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_invalid_consent_log_channel_is_rejected():
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace = _create_workspace(db)
            contact = _create_contact(db, workspace)

            with pytest.raises(IntegrityError):
                _create_consent_log(db, workspace, contact, channel="push")
            db.rollback()
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


@pytest.mark.parametrize("consent_type", VALID_CONSENT_TYPES)
def test_valid_consent_log_types_are_accepted(consent_type: str):
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace = _create_workspace(db)
            contact = _create_contact(db, workspace)

            consent_log = _create_consent_log(db, workspace, contact, consent_type=consent_type)

            assert consent_log.consent_type == consent_type
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_invalid_consent_log_type_is_rejected():
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace = _create_workspace(db)
            contact = _create_contact(db, workspace)

            with pytest.raises(IntegrityError):
                _create_consent_log(db, workspace, contact, consent_type="clinical_details")
            db.rollback()
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


@pytest.mark.parametrize("source", VALID_SOURCES)
def test_valid_consent_log_sources_are_accepted(source: str):
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace = _create_workspace(db)
            contact = _create_contact(db, workspace)

            consent_log = _create_consent_log(db, workspace, contact, source=source)

            assert consent_log.source == source
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_invalid_consent_log_source_is_rejected():
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace = _create_workspace(db)
            contact = _create_contact(db, workspace)

            with pytest.raises(IntegrityError):
                _create_consent_log(db, workspace, contact, source="unknown_source")
            db.rollback()
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_revoked_consent_log_can_store_revocation_metadata():
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace = _create_workspace(db)
            contact = _create_contact(db, workspace)
            revoked_at = now_utc()

            consent_log = _create_consent_log(
                db,
                workspace,
                contact,
                status="revoked",
                revoked_at=revoked_at,
                source="whatsapp_reply",
                source_reference="wamid-fake-revoke-1",
            )

            assert consent_log.status == "revoked"
            assert consent_log.revoked_at == revoked_at
            assert consent_log.source_reference == "wamid-fake-revoke-1"
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_expired_consent_log_can_store_expiration_metadata():
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace = _create_workspace(db)
            contact = _create_contact(db, workspace)
            expires_at = now_utc() - timedelta(days=1)

            consent_log = _create_consent_log(db, workspace, contact, status="expired", expires_at=expires_at)

            assert consent_log.status == "expired"
            assert consent_log.expires_at == expires_at
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_multiple_historical_consent_logs_are_allowed_for_same_scope():
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace = _create_workspace(db)
            contact = _create_contact(db, workspace)
            destination = contact.phone

            granted = _create_consent_log(
                db,
                workspace,
                contact,
                destination=destination,
                status="granted",
                captured_at=now_utc() - timedelta(days=2),
            )
            revoked = _create_consent_log(
                db,
                workspace,
                contact,
                destination=destination,
                status="revoked",
                captured_at=now_utc() - timedelta(days=1),
                revoked_at=now_utc() - timedelta(days=1),
            )

            logs = (
                db.execute(
                    select(ConsentLog)
                    .where(
                        ConsentLog.workspace_id == workspace.id,
                        ConsentLog.contact_id == contact.id,
                        ConsentLog.channel == "whatsapp",
                        ConsentLog.destination == destination,
                    )
                    .order_by(ConsentLog.captured_at)
                )
                .scalars()
                .all()
            )
            assert logs == [granted, revoked]
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_consent_log_queries_can_be_isolated_by_workspace():
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace_a = _create_workspace(db, "Workspace A")
            workspace_b = _create_workspace(db, "Workspace B")
            contact_a = _create_contact(db, workspace_a, "550000000001")
            contact_b = _create_contact(db, workspace_b, "550000000002")
            consent_a = _create_consent_log(db, workspace_a, contact_a)
            _create_consent_log(db, workspace_b, contact_b)

            logs = db.execute(select(ConsentLog).where(ConsentLog.workspace_id == workspace_a.id)).scalars().all()

            assert logs == [consent_a]
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_consent_log_creation_does_not_authorize_delivery_or_call_provider(monkeypatch):
    _block_whatsapp_provider(monkeypatch)
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace = _create_workspace(db)
            contact = _create_contact(db, workspace)
            real_send_enabled = settings.whatsapp_real_send_enabled

            _create_consent_log(db, workspace, contact, status="granted", channel="whatsapp")

            assert _count(db, ConsentLog) == 1
            assert _count(db, OutboundMessage) == 0
            assert _count(db, ReminderJob) == 0
            assert _count(db, Reminder) == 0
            assert settings.whatsapp_real_send_enabled is real_send_enabled
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_consent_log_does_not_affect_legacy_scheduler(monkeypatch):
    _block_whatsapp_provider(monkeypatch)
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace = _create_workspace(db)
            contact = _create_contact(db, workspace)
            _create_consent_log(db, workspace, contact)

        processed = SchedulerService(session_factory=testing_session_local).process_due_reminders()

        with testing_session_local() as db:
            assert processed == 0
            assert _count(db, ConsentLog) == 1
            assert _count(db, OutboundMessage) == 0
            assert _count(db, ReminderJob) == 0
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_consent_log_creation_does_not_create_reminder_job():
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace = _create_workspace(db)
            contact = _create_contact(db, workspace)
            _create_consent_log(db, workspace, contact)

            assert _count(db, ConsentLog) == 1
            assert _count(db, ReminderJob) == 0
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_reminder_job_creation_does_not_create_consent_log():
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace = _create_workspace(db)
            contact = _create_contact(db, workspace)
            event = _create_event(db, workspace)
            recipient = _create_recipient(db, workspace, event, contact)
            rule = _create_rule(db, workspace, event, recipient)

            ReminderJobService(db).create_job(
                workspace_id=workspace.id,
                event_id=event.id,
                notification_recipient_id=recipient.id,
                reminder_rule_id=rule.id,
                status="pending",
                channel="whatsapp",
                scheduled_for=now_utc() + timedelta(hours=1),
            )

            assert _count(db, ReminderJob) == 1
            assert _count(db, ConsentLog) == 0
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_legacy_reminder_creation_does_not_create_consent_log():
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
            assert _count(db, ConsentLog) == 0
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_pending_confirmation_does_not_create_consent_log():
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

            assert _count(db, PendingReminder) == 1
            assert _count(db, Reminder) == 1
            assert _count(db, ConsentLog) == 0
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_webhook_confirmation_flow_does_not_depend_on_consent_log():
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
            first = client.post("/webhook", json=_payload("wamid-consent-1", "Me lembre amanha cedo de tomar o remedio"))
            second = client.post("/webhook", json=_payload("wamid-consent-2", "sim"))

            assert first.status_code == 200
            assert second.status_code == 200

        with testing_session_local() as db:
            assert _count(db, Reminder) == 1
            assert _count(db, PendingReminder) == 1
            assert _count(db, ConsentLog) == 0
    finally:
        app.dependency_overrides.clear()
        settings.scheduler_enabled = original_scheduler_enabled
        Base.metadata.drop_all(bind=engine)
        engine.dispose()
