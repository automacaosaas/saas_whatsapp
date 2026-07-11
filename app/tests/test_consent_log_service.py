from datetime import timedelta

import pytest
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

import app.models  # noqa: F401
from app.core.database import Base
from app.models.consent_log import ConsentLog
from app.models.contact import Contact
from app.models.outbound_message import OutboundMessage
from app.models.reminder import Reminder
from app.models.reminder_job import ReminderJob
from app.models.workspace import Workspace
from app.services.consent_log_service import ConsentLogService, ConsentState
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


def _count(db: Session, model) -> int:
    return db.execute(select(func.count()).select_from(model)).scalar_one()


def _block_whatsapp_provider(monkeypatch):
    def fail_provider_call(*args, **kwargs):
        raise AssertionError("ConsentLogService must not call the WhatsApp provider.")

    monkeypatch.setattr(WhatsAppService, "send_text_message", fail_provider_call)
    monkeypatch.setattr(WhatsAppService, "send_template_message", fail_provider_call)


def _register_consent(service: ConsentLogService, workspace: Workspace, contact: Contact, **kwargs) -> ConsentLog:
    return service.register_consent(
        workspace_id=workspace.id,
        contact_id=contact.id,
        channel=kwargs.pop("channel", "whatsapp"),
        destination=kwargs.pop("destination", contact.phone),
        consent_type=kwargs.pop("consent_type", "reminder"),
        source=kwargs.pop("source", "manual"),
        **kwargs,
    )


def _register_revocation(service: ConsentLogService, workspace: Workspace, contact: Contact, **kwargs) -> ConsentLog:
    return service.register_revocation(
        workspace_id=workspace.id,
        contact_id=contact.id,
        channel=kwargs.pop("channel", "whatsapp"),
        destination=kwargs.pop("destination", contact.phone),
        consent_type=kwargs.pop("consent_type", "reminder"),
        source=kwargs.pop("source", "manual"),
        **kwargs,
    )


def test_register_consent_creates_granted_log_and_preserves_audit_fields():
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace = _create_workspace(db)
            contact = _create_contact(db, workspace)
            captured_at = now_utc() - timedelta(minutes=10)
            expires_at = now_utc() + timedelta(days=30)

            consent_log = _register_consent(
                ConsentLogService(db),
                workspace,
                contact,
                source_reference="form-123",
                captured_at=captured_at,
                expires_at=expires_at,
                metadata={"ip": "127.0.0.1"},
            )

            assert consent_log.workspace_id == workspace.id
            assert consent_log.contact_id == contact.id
            assert consent_log.channel == "whatsapp"
            assert consent_log.destination == contact.phone
            assert consent_log.consent_type == "reminder"
            assert consent_log.status == ConsentState.GRANTED.value
            assert consent_log.source == "manual"
            assert consent_log.source_reference == "form-123"
            assert consent_log.captured_at == captured_at
            assert consent_log.expires_at == expires_at
            assert consent_log.revoked_at is None
            assert consent_log.metadata_payload == {"ip": "127.0.0.1"}
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_register_consent_trims_destination_without_advanced_normalization():
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace = _create_workspace(db)
            contact = _create_contact(db, workspace)

            consent_log = _register_consent(ConsentLogService(db), workspace, contact, destination="  550000000001  ")

            assert consent_log.destination == "550000000001"
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_register_consent_is_append_only_for_same_scope():
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace = _create_workspace(db)
            contact = _create_contact(db, workspace)
            service = ConsentLogService(db)

            first = _register_consent(service, workspace, contact, captured_at=now_utc() - timedelta(days=1))
            second = _register_consent(service, workspace, contact, captured_at=now_utc())

            logs = service.list_consent_history(
                workspace_id=workspace.id,
                contact_id=contact.id,
                channel="whatsapp",
                destination=contact.phone,
                consent_type="reminder",
            )
            assert logs == [second, first]
            assert _count(db, ConsentLog) == 2
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_register_revocation_creates_revoked_log_without_requiring_prior_grant():
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace = _create_workspace(db)
            contact = _create_contact(db, workspace)
            captured_at = now_utc() - timedelta(minutes=5)
            revoked_at = now_utc()

            consent_log = _register_revocation(
                ConsentLogService(db),
                workspace,
                contact,
                source="whatsapp_reply",
                source_reference="wamid-revoke-1",
                captured_at=captured_at,
                revoked_at=revoked_at,
                metadata={"body": "pare"},
            )

            assert consent_log.status == ConsentState.REVOKED.value
            assert consent_log.source == "whatsapp_reply"
            assert consent_log.source_reference == "wamid-revoke-1"
            assert consent_log.captured_at == captured_at
            assert consent_log.revoked_at == revoked_at
            assert consent_log.expires_at is None
            assert consent_log.metadata_payload == {"body": "pare"}
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


@pytest.mark.parametrize(
    ("field", "value", "message"),
    [
        ("workspace_id", 999, "Workspace does not exist."),
        ("contact_id", 999, "Contact does not exist."),
        ("channel", "push", "Invalid consent channel."),
        ("destination", "   ", "Consent destination is required."),
        ("consent_type", "clinical_details", "Invalid consent type."),
        ("source", "unknown_source", "Invalid consent source."),
    ],
)
def test_register_consent_validates_scope_and_enums(field: str, value, message: str):
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace = _create_workspace(db)
            contact = _create_contact(db, workspace)
            payload = {
                "workspace_id": workspace.id,
                "contact_id": contact.id,
                "channel": "whatsapp",
                "destination": contact.phone,
                "consent_type": "reminder",
                "source": "manual",
            }
            payload[field] = value

            with pytest.raises(ValueError, match=message):
                ConsentLogService(db).register_consent(**payload)
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_register_consent_rejects_contact_from_other_workspace():
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace_a = _create_workspace(db, "Workspace A")
            workspace_b = _create_workspace(db, "Workspace B")
            contact_b = _create_contact(db, workspace_b, "550000000002")

            with pytest.raises(ValueError, match="Contact must belong to the consent workspace."):
                ConsentLogService(db).register_consent(
                    workspace_id=workspace_a.id,
                    contact_id=contact_b.id,
                    channel="whatsapp",
                    destination=contact_b.phone,
                    consent_type="reminder",
                    source="manual",
                )
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_get_consent_log_for_workspace_prevents_cross_workspace_read():
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace_a = _create_workspace(db, "Workspace A")
            workspace_b = _create_workspace(db, "Workspace B")
            contact_a = _create_contact(db, workspace_a, "550000000001")
            service = ConsentLogService(db)
            consent_log = _register_consent(service, workspace_a, contact_a)

            assert service.get_consent_log_by_id(consent_log.id) == consent_log
            assert service.get_consent_log_for_workspace(consent_log.id, workspace_a.id) == consent_log
            assert service.get_consent_log_for_workspace(consent_log.id, workspace_b.id) is None
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_list_history_filters_by_exact_scope_and_optional_type():
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace = _create_workspace(db)
            contact = _create_contact(db, workspace)
            other_contact = _create_contact(db, workspace, "550000000002")
            service = ConsentLogService(db)
            reminder = _register_consent(service, workspace, contact, consent_type="reminder")
            confirmation = _register_consent(service, workspace, contact, consent_type="confirmation")
            _register_consent(service, workspace, other_contact, consent_type="reminder")
            _register_consent(service, workspace, contact, channel="sms", destination="550000000001")
            _register_consent(service, workspace, contact, destination="550000000099")

            all_types = service.list_consent_history(
                workspace_id=workspace.id,
                contact_id=contact.id,
                channel="whatsapp",
                destination=contact.phone,
            )
            reminders = service.list_consent_history(
                workspace_id=workspace.id,
                contact_id=contact.id,
                channel="whatsapp",
                destination=contact.phone,
                consent_type="reminder",
            )

            assert all_types == [confirmation, reminder]
            assert reminders == [reminder]
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_get_latest_consent_log_uses_as_of_and_returns_none_without_history():
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace = _create_workspace(db)
            contact = _create_contact(db, workspace)
            service = ConsentLogService(db)
            older = _register_consent(service, workspace, contact, captured_at=now_utc() - timedelta(days=3))
            newer = _register_consent(service, workspace, contact, captured_at=now_utc() - timedelta(days=1))

            latest_now = service.get_latest_consent_log(
                workspace_id=workspace.id,
                contact_id=contact.id,
                channel="whatsapp",
                destination=contact.phone,
                consent_type="reminder",
            )
            latest_as_of = service.get_latest_consent_log(
                workspace_id=workspace.id,
                contact_id=contact.id,
                channel="whatsapp",
                destination=contact.phone,
                consent_type="reminder",
                as_of=now_utc() - timedelta(days=2),
            )
            missing = service.get_latest_consent_log(
                workspace_id=workspace.id,
                contact_id=contact.id,
                channel="email",
                destination="contato@example.com",
                consent_type="reminder",
            )

            assert latest_now == newer
            assert latest_as_of == older
            assert missing is None
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_resolve_consent_state_returns_unknown_without_history():
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace = _create_workspace(db)
            contact = _create_contact(db, workspace)

            state = ConsentLogService(db).resolve_consent_state(
                workspace_id=workspace.id,
                contact_id=contact.id,
                channel="whatsapp",
                destination=contact.phone,
                consent_type="reminder",
            )

            assert state == ConsentState.UNKNOWN
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_resolve_consent_state_handles_granted_expired_revoked_and_regranted():
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace = _create_workspace(db)
            contact = _create_contact(db, workspace)
            service = ConsentLogService(db)
            t1 = now_utc() - timedelta(days=5)
            t2 = now_utc() - timedelta(days=4)
            t3 = now_utc() - timedelta(days=3)
            t4 = now_utc() - timedelta(days=2)

            _register_consent(service, workspace, contact, captured_at=t1, expires_at=t2)
            assert service.resolve_consent_state(
                workspace_id=workspace.id,
                contact_id=contact.id,
                channel="whatsapp",
                destination=contact.phone,
                consent_type="reminder",
                as_of=t1 + timedelta(hours=1),
            ) == ConsentState.GRANTED
            assert service.resolve_consent_state(
                workspace_id=workspace.id,
                contact_id=contact.id,
                channel="whatsapp",
                destination=contact.phone,
                consent_type="reminder",
                as_of=t2 + timedelta(seconds=1),
            ) == ConsentState.EXPIRED

            _register_revocation(service, workspace, contact, captured_at=t3)
            assert service.resolve_consent_state(
                workspace_id=workspace.id,
                contact_id=contact.id,
                channel="whatsapp",
                destination=contact.phone,
                consent_type="reminder",
                as_of=t3 + timedelta(seconds=1),
            ) == ConsentState.REVOKED

            _register_consent(service, workspace, contact, captured_at=t4)
            assert service.resolve_consent_state(
                workspace_id=workspace.id,
                contact_id=contact.id,
                channel="whatsapp",
                destination=contact.phone,
                consent_type="reminder",
                as_of=t4 + timedelta(seconds=1),
            ) == ConsentState.GRANTED
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_resolve_consent_state_prefers_revocation_on_same_timestamp_tie():
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace = _create_workspace(db)
            contact = _create_contact(db, workspace)
            service = ConsentLogService(db)
            captured_at = now_utc() - timedelta(days=1)

            _register_revocation(service, workspace, contact, captured_at=captured_at)
            _register_consent(service, workspace, contact, captured_at=captured_at)

            state = service.resolve_consent_state(
                workspace_id=workspace.id,
                contact_id=contact.id,
                channel="whatsapp",
                destination=contact.phone,
                consent_type="reminder",
            )

            assert state == ConsentState.REVOKED
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_resolve_consent_state_does_not_mix_workspace_channel_destination_or_type():
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace_a = _create_workspace(db, "Workspace A")
            workspace_b = _create_workspace(db, "Workspace B")
            contact_a = _create_contact(db, workspace_a, "550000000001")
            contact_b = _create_contact(db, workspace_b, "550000000002")
            service = ConsentLogService(db)
            _register_consent(service, workspace_b, contact_b)
            _register_consent(service, workspace_a, contact_a, channel="sms", destination=contact_a.phone)
            _register_consent(service, workspace_a, contact_a, destination="550000000099")
            _register_consent(service, workspace_a, contact_a, consent_type="marketing")

            state = service.resolve_consent_state(
                workspace_id=workspace_a.id,
                contact_id=contact_a.id,
                channel="whatsapp",
                destination=contact_a.phone,
                consent_type="reminder",
            )

            assert state == ConsentState.UNKNOWN
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_read_operations_do_not_mutate_consent_log_history():
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace = _create_workspace(db)
            contact = _create_contact(db, workspace)
            service = ConsentLogService(db)
            consent_log = _register_consent(service, workspace, contact)

            service.get_consent_log_by_id(consent_log.id)
            service.get_consent_log_for_workspace(consent_log.id, workspace.id)
            service.list_consent_history(
                workspace_id=workspace.id,
                contact_id=contact.id,
                channel="whatsapp",
                destination=contact.phone,
            )
            service.get_latest_consent_log(
                workspace_id=workspace.id,
                contact_id=contact.id,
                channel="whatsapp",
                destination=contact.phone,
                consent_type="reminder",
            )
            service.resolve_consent_state(
                workspace_id=workspace.id,
                contact_id=contact.id,
                channel="whatsapp",
                destination=contact.phone,
                consent_type="reminder",
            )

            assert _count(db, ConsentLog) == 1
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_service_does_not_create_delivery_artifacts_or_call_provider(monkeypatch):
    _block_whatsapp_provider(monkeypatch)
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace = _create_workspace(db)
            contact = _create_contact(db, workspace)
            service = ConsentLogService(db)

            _register_consent(service, workspace, contact)
            _register_revocation(service, workspace, contact)
            service.resolve_consent_state(
                workspace_id=workspace.id,
                contact_id=contact.id,
                channel="whatsapp",
                destination=contact.phone,
                consent_type="reminder",
            )

            assert _count(db, ConsentLog) == 2
            assert _count(db, OutboundMessage) == 0
            assert _count(db, ReminderJob) == 0
            assert _count(db, Reminder) == 0
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()
