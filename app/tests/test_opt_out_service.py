from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

import app.models  # noqa: F401
from app.core.database import Base
from app.models.consent_log import ConsentLog
from app.models.contact import Contact
from app.models.opt_out_log import OptOutLog
from app.models.outbound_message import OutboundMessage
from app.models.reminder_job import ReminderJob
from app.models.workspace import Workspace
from app.services.opt_out_service import OptOutService, OptOutState
from app.services.whatsapp_service import WhatsAppService


AS_OF = datetime(2026, 7, 11, 12, 0, tzinfo=timezone.utc)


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


def _create_workspace(db: Session, name: str = "workspace-optout-test") -> Workspace:
    workspace = Workspace(name=name, type="personal")
    db.add(workspace)
    db.commit()
    db.refresh(workspace)
    return workspace


def _create_contact(db: Session, workspace: Workspace, phone: str = "+15550002001") -> Contact:
    contact = Contact(
        workspace_id=workspace.id,
        name="Test Contact",
        phone=phone,
        email="optout@example.invalid",
        kind="client",
    )
    db.add(contact)
    db.commit()
    db.refresh(contact)
    return contact


def _register_opt_out(service: OptOutService, workspace: Workspace, contact: Contact, **kwargs) -> OptOutLog:
    return service.register_opt_out(
        workspace_id=workspace.id,
        contact_id=contact.id,
        channel=kwargs.pop("channel", "whatsapp"),
        destination=kwargs.pop("destination", contact.phone),
        scope=kwargs.pop("scope", "reminder"),
        source=kwargs.pop("source", "manual"),
        **kwargs,
    )


def _register_resubscription(service: OptOutService, workspace: Workspace, contact: Contact, **kwargs) -> OptOutLog:
    return service.register_resubscription(
        workspace_id=workspace.id,
        contact_id=contact.id,
        channel=kwargs.pop("channel", "whatsapp"),
        destination=kwargs.pop("destination", contact.phone),
        scope=kwargs.pop("scope", "reminder"),
        source=kwargs.pop("source", "manual"),
        **kwargs,
    )


def _count(db: Session, model) -> int:
    return db.execute(select(func.count()).select_from(model)).scalar_one()


def _block_whatsapp_provider(monkeypatch) -> None:
    def fail_provider_call(*args, **kwargs):
        raise AssertionError("OptOutService must not call the WhatsApp provider.")

    monkeypatch.setattr(WhatsAppService, "send_text_message", fail_provider_call)
    monkeypatch.setattr(WhatsAppService, "send_template_message", fail_provider_call)


def test_register_opt_out_persists_auditable_fact_and_uses_captured_time_as_default_effective_time():
    engine, testing_session_local = setup_db()
    captured_at = AS_OF - timedelta(hours=1)

    try:
        with testing_session_local() as db:
            workspace = _create_workspace(db)
            contact = _create_contact(db, workspace)
            opt_out_log = _register_opt_out(
                OptOutService(db),
                workspace,
                contact,
                destination="  +15550002001  ",
                source_reference="message-test-001",
                reason="test-only",
                captured_at=captured_at,
                metadata={"note": "test-only"},
            )

            assert opt_out_log.workspace_id == workspace.id
            assert opt_out_log.contact_id == contact.id
            assert opt_out_log.channel == "whatsapp"
            assert opt_out_log.destination == "+15550002001"
            assert opt_out_log.scope == "reminder"
            assert opt_out_log.action == OptOutState.OPTED_OUT.value
            assert opt_out_log.source == "manual"
            assert opt_out_log.source_reference == "message-test-001"
            assert opt_out_log.reason == "test-only"
            assert opt_out_log.captured_at == captured_at
            assert opt_out_log.effective_at == captured_at
            assert opt_out_log.metadata_payload == {"note": "test-only"}
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_register_opt_out_preserves_explicit_and_naive_timestamps_as_utc():
    engine, testing_session_local = setup_db()
    captured_at = datetime(2026, 7, 11, 9, 0)
    effective_at = datetime(2026, 7, 10, 18, 0, tzinfo=timezone.utc)

    try:
        with testing_session_local() as db:
            workspace = _create_workspace(db)
            contact = _create_contact(db, workspace)
            opt_out_log = _register_opt_out(
                OptOutService(db),
                workspace,
                contact,
                captured_at=captured_at,
                effective_at=effective_at,
            )

            assert opt_out_log.captured_at == captured_at.replace(tzinfo=timezone.utc)
            assert opt_out_log.effective_at == effective_at
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_register_resubscription_creates_independent_fact_without_consent():
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace = _create_workspace(db)
            contact = _create_contact(db, workspace)
            service = OptOutService(db)
            opt_out_log = _register_opt_out(service, workspace, contact, metadata={"note": "first"})
            resubscription = _register_resubscription(
                service,
                workspace,
                contact,
                source_reference="message-test-002",
                captured_at=AS_OF,
                effective_at=AS_OF,
            )

            assert opt_out_log.id != resubscription.id
            assert opt_out_log.action == OptOutState.OPTED_OUT.value
            assert resubscription.action == OptOutState.RESUBSCRIBED.value
            assert _count(db, OptOutLog) == 2
            assert _count(db, ConsentLog) == 0
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


@pytest.mark.parametrize(
    ("field", "value", "message"),
    [
        ("workspace_id", 999999, "Workspace does not exist."),
        ("contact_id", 999999, "Contact does not exist."),
        ("channel", "push", "Invalid opt-out channel."),
        ("destination", "   ", "Opt-out destination is required."),
        ("scope", "clinical", "Invalid opt-out scope."),
        ("source", "provider", "Invalid opt-out source."),
        ("reason", "x" * 1001, "Opt-out reason must be at most 1000 characters."),
        ("source_reference", "x" * 256, "Opt-out source reference must be at most 255 characters."),
        ("metadata", ["not", "a", "dictionary"], "Opt-out metadata must be a dictionary."),
        ("captured_at", "invalid", "Opt-out timestamp must be a datetime."),
        ("effective_at", "invalid", "Opt-out timestamp must be a datetime."),
    ],
)
def test_register_opt_out_validates_inputs(field: str, value, message: str):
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
                "scope": "reminder",
                "source": "manual",
            }
            payload[field] = value

            with pytest.raises(ValueError, match=message):
                OptOutService(db).register_opt_out(**payload)
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_register_opt_out_rejects_contact_from_other_workspace():
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace_a = _create_workspace(db, "workspace-optout-a")
            workspace_b = _create_workspace(db, "workspace-optout-b")
            contact_b = _create_contact(db, workspace_b, "+15550002002")

            with pytest.raises(ValueError, match="Contact must belong to the opt-out workspace."):
                OptOutService(db).register_opt_out(
                    workspace_id=workspace_a.id,
                    contact_id=contact_b.id,
                    channel="whatsapp",
                    destination=contact_b.phone,
                    scope="reminder",
                    source="manual",
                )
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_workspace_scoped_lookup_prevents_cross_workspace_read():
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace_a = _create_workspace(db, "workspace-optout-a")
            workspace_b = _create_workspace(db, "workspace-optout-b")
            contact_a = _create_contact(db, workspace_a)
            service = OptOutService(db)
            opt_out_log = _register_opt_out(service, workspace_a, contact_a)

            assert service.get_opt_out_log_by_id(opt_out_log.id) == opt_out_log
            assert service.get_opt_out_log_for_workspace(opt_out_log.id, workspace_a.id) == opt_out_log
            assert service.get_opt_out_log_for_workspace(opt_out_log.id, workspace_b.id) is None
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_list_history_is_exact_scope_ordered_and_read_only():
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace = _create_workspace(db)
            contact = _create_contact(db, workspace)
            other_contact = _create_contact(db, workspace, "+15550002002")
            service = OptOutService(db)
            first = _register_opt_out(
                service,
                workspace,
                contact,
                captured_at=AS_OF - timedelta(hours=2),
                effective_at=AS_OF - timedelta(hours=2),
            )
            second = _register_resubscription(
                service,
                workspace,
                contact,
                captured_at=AS_OF - timedelta(hours=1),
                effective_at=AS_OF - timedelta(hours=1),
            )
            _register_opt_out(service, workspace, contact, channel="sms")
            _register_opt_out(service, workspace, contact, destination="+15550002009")
            _register_opt_out(service, workspace, contact, scope="marketing")
            _register_opt_out(service, workspace, other_contact)

            history = service.list_opt_out_history(
                workspace_id=workspace.id,
                contact_id=contact.id,
                channel="whatsapp",
                destination=contact.phone,
                scope="reminder",
            )

            assert history == [second, first]
            assert _count(db, OptOutLog) == 6
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_get_latest_uses_as_of_and_ignores_future_records():
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace = _create_workspace(db)
            contact = _create_contact(db, workspace)
            service = OptOutService(db)
            first = _register_opt_out(
                service,
                workspace,
                contact,
                captured_at=AS_OF - timedelta(hours=2),
                effective_at=AS_OF - timedelta(hours=2),
            )
            future = _register_resubscription(
                service,
                workspace,
                contact,
                captured_at=AS_OF + timedelta(hours=1),
                effective_at=AS_OF + timedelta(hours=1),
            )

            assert service.get_latest_opt_out_log(
                workspace_id=workspace.id,
                contact_id=contact.id,
                channel="whatsapp",
                destination=contact.phone,
                scope="reminder",
                as_of=AS_OF,
            ) == first
            assert service.get_latest_opt_out_log(
                workspace_id=workspace.id,
                contact_id=contact.id,
                channel="email",
                destination="optout@example.invalid",
                scope="reminder",
                as_of=AS_OF,
            ) is None
            assert future.id != first.id
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_resolve_state_handles_unknown_timeline_and_exact_as_of_boundary():
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace = _create_workspace(db)
            contact = _create_contact(db, workspace)
            service = OptOutService(db)
            first_time = AS_OF - timedelta(hours=2)
            second_time = AS_OF - timedelta(hours=1)

            assert service.resolve_opt_out_state(
                workspace_id=workspace.id,
                contact_id=contact.id,
                channel="whatsapp",
                destination=contact.phone,
                scope="reminder",
                as_of=first_time,
            ) == OptOutState.UNKNOWN

            _register_opt_out(service, workspace, contact, captured_at=first_time, effective_at=first_time)
            _register_resubscription(service, workspace, contact, captured_at=second_time, effective_at=second_time)

            assert service.resolve_opt_out_state(
                workspace_id=workspace.id,
                contact_id=contact.id,
                channel="whatsapp",
                destination=contact.phone,
                scope="reminder",
                as_of=first_time,
            ) == OptOutState.OPTED_OUT
            assert service.resolve_opt_out_state(
                workspace_id=workspace.id,
                contact_id=contact.id,
                channel="whatsapp",
                destination=contact.phone,
                scope="reminder",
                as_of=second_time,
            ) == OptOutState.RESUBSCRIBED
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_opt_out_wins_same_effective_time_tie_without_mutation():
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace = _create_workspace(db)
            contact = _create_contact(db, workspace)
            service = OptOutService(db)
            _register_resubscription(service, workspace, contact, captured_at=AS_OF, effective_at=AS_OF)
            _register_opt_out(
                service,
                workspace,
                contact,
                captured_at=AS_OF + timedelta(minutes=1),
                effective_at=AS_OF,
            )

            assert service.resolve_opt_out_state(
                workspace_id=workspace.id,
                contact_id=contact.id,
                channel="whatsapp",
                destination=contact.phone,
                scope="reminder",
                as_of=AS_OF + timedelta(hours=1),
            ) == OptOutState.OPTED_OUT
            assert _count(db, OptOutLog) == 2
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_resolve_state_does_not_mix_all_scope_with_specific_scope():
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace = _create_workspace(db)
            contact = _create_contact(db, workspace)
            service = OptOutService(db)
            _register_opt_out(service, workspace, contact, scope="all", captured_at=AS_OF, effective_at=AS_OF)

            assert service.resolve_opt_out_state(
                workspace_id=workspace.id,
                contact_id=contact.id,
                channel="whatsapp",
                destination=contact.phone,
                scope="reminder",
                as_of=AS_OF,
            ) == OptOutState.UNKNOWN
            assert service.resolve_opt_out_state(
                workspace_id=workspace.id,
                contact_id=contact.id,
                channel="whatsapp",
                destination=contact.phone,
                scope="all",
                as_of=AS_OF,
            ) == OptOutState.OPTED_OUT
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_cross_workspace_channel_and_destination_records_do_not_change_target_state():
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace_a = _create_workspace(db, "workspace-optout-a")
            workspace_b = _create_workspace(db, "workspace-optout-b")
            contact_a = _create_contact(db, workspace_a, "+15550002001")
            contact_b = _create_contact(db, workspace_b, "+15550002001")
            service = OptOutService(db)
            _register_opt_out(service, workspace_b, contact_b, captured_at=AS_OF, effective_at=AS_OF)
            _register_opt_out(service, workspace_a, contact_a, channel="sms", captured_at=AS_OF, effective_at=AS_OF)
            _register_opt_out(
                service,
                workspace_a,
                contact_a,
                destination="+15550002009",
                captured_at=AS_OF,
                effective_at=AS_OF,
            )

            assert service.resolve_opt_out_state(
                workspace_id=workspace_a.id,
                contact_id=contact_a.id,
                channel="whatsapp",
                destination=contact_a.phone,
                scope="reminder",
                as_of=AS_OF,
            ) == OptOutState.UNKNOWN
            with pytest.raises(ValueError, match="Contact must belong to the opt-out workspace."):
                service.list_opt_out_history(
                    workspace_id=workspace_b.id,
                    contact_id=contact_a.id,
                    channel="whatsapp",
                    destination=contact_a.phone,
                    scope="reminder",
                )
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_reads_and_duplicate_source_references_preserve_append_only_history():
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace = _create_workspace(db)
            contact = _create_contact(db, workspace)
            service = OptOutService(db)
            first = _register_opt_out(
                service,
                workspace,
                contact,
                source_reference="message-test-003",
                reason="first-test-reason",
                metadata={"note": "first"},
                captured_at=AS_OF - timedelta(hours=1),
                effective_at=AS_OF - timedelta(hours=1),
            )
            original_updated_at = first.updated_at
            second = _register_resubscription(
                service,
                workspace,
                contact,
                source_reference="message-test-003",
                captured_at=AS_OF,
                effective_at=AS_OF,
            )

            service.get_opt_out_log_by_id(first.id)
            service.get_opt_out_log_for_workspace(first.id, workspace.id)
            service.list_opt_out_history(
                workspace_id=workspace.id,
                contact_id=contact.id,
                channel="whatsapp",
                destination=contact.phone,
                scope="reminder",
            )
            service.get_latest_opt_out_log(
                workspace_id=workspace.id,
                contact_id=contact.id,
                channel="whatsapp",
                destination=contact.phone,
                scope="reminder",
                as_of=AS_OF,
            )
            service.resolve_opt_out_state(
                workspace_id=workspace.id,
                contact_id=contact.id,
                channel="whatsapp",
                destination=contact.phone,
                scope="reminder",
                as_of=AS_OF,
            )

            db.refresh(first)
            assert first.id != second.id
            assert first.reason == "first-test-reason"
            assert first.metadata_payload == {"note": "first"}
            assert first.updated_at == original_updated_at
            assert _count(db, OptOutLog) == 2
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_service_operations_do_not_create_delivery_artifacts_or_call_provider(monkeypatch):
    _block_whatsapp_provider(monkeypatch)
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace = _create_workspace(db)
            contact = _create_contact(db, workspace)
            service = OptOutService(db)
            _register_opt_out(service, workspace, contact, captured_at=AS_OF, effective_at=AS_OF)
            _register_resubscription(
                service,
                workspace,
                contact,
                captured_at=AS_OF + timedelta(hours=1),
                effective_at=AS_OF + timedelta(hours=1),
            )
            service.resolve_opt_out_state(
                workspace_id=workspace.id,
                contact_id=contact.id,
                channel="whatsapp",
                destination=contact.phone,
                scope="reminder",
                as_of=AS_OF + timedelta(hours=1),
            )

            assert _count(db, OptOutLog) == 2
            assert _count(db, ConsentLog) == 0
            assert _count(db, ReminderJob) == 0
            assert _count(db, OutboundMessage) == 0
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()
