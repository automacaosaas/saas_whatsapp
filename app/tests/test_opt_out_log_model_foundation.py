from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import create_engine, event, func, inspect, select
from sqlalchemy.exc import IntegrityError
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
from app.services.whatsapp_service import WhatsAppService


VALID_CHANNELS = ["whatsapp", "sms", "email", "voice", "in_app"]
VALID_SCOPES = ["all", "transactional", "reminder", "marketing"]
VALID_ACTIONS = ["opted_out", "resubscribed"]
VALID_SOURCES = ["manual", "webhook", "user_message", "import", "api", "system"]
FIXED_CAPTURED_AT = datetime(2026, 7, 11, 12, 0, tzinfo=timezone.utc)
FIXED_EFFECTIVE_AT = datetime(2026, 7, 11, 12, 5, tzinfo=timezone.utc)


def setup_db():
    engine = create_engine(
        "sqlite:///:memory:",
        future=True,
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    @event.listens_for(engine, "connect")
    def enable_sqlite_foreign_keys(dbapi_connection, connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    testing_session_local = sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)
    Base.metadata.create_all(bind=engine)
    return engine, testing_session_local


def _create_workspace(db: Session, name: str = "workspace-test") -> Workspace:
    workspace = Workspace(name=name, type="personal")
    db.add(workspace)
    db.commit()
    db.refresh(workspace)
    return workspace


def _create_contact(db: Session, workspace: Workspace, phone: str = "+15550001001") -> Contact:
    contact = Contact(
        workspace_id=workspace.id,
        name="Test Contact",
        phone=phone,
        email="test@example.invalid",
        kind="client",
    )
    db.add(contact)
    db.commit()
    db.refresh(contact)
    return contact


def _minimum_values(workspace: Workspace, contact: Contact) -> dict:
    return {
        "workspace_id": workspace.id,
        "contact_id": contact.id,
        "channel": "whatsapp",
        "destination": contact.phone,
        "scope": "reminder",
        "action": "opted_out",
        "source": "manual",
        "captured_at": FIXED_CAPTURED_AT,
        "effective_at": FIXED_EFFECTIVE_AT,
    }


def _create_opt_out_log(db: Session, workspace: Workspace, contact: Contact, **kwargs) -> OptOutLog:
    values = _minimum_values(workspace, contact)
    values.update(kwargs)
    opt_out_log = OptOutLog(**values)
    db.add(opt_out_log)
    db.commit()
    db.refresh(opt_out_log)
    return opt_out_log


def _count(db: Session, model) -> int:
    return db.execute(select(func.count()).select_from(model)).scalar_one()


def _block_whatsapp_provider(monkeypatch) -> None:
    def fail_provider_call(*args, **kwargs):
        raise AssertionError("OptOutLog model must not call the WhatsApp provider.")

    monkeypatch.setattr(WhatsAppService, "send_text_message", fail_provider_call)
    monkeypatch.setattr(WhatsAppService, "send_template_message", fail_provider_call)


def test_opt_out_log_table_has_expected_columns_foreign_keys_constraints_and_indexes():
    engine, testing_session_local = setup_db()

    try:
        inspector = inspect(engine)
        columns = {column["name"]: column for column in inspector.get_columns("opt_out_logs")}
        foreign_keys = {
            (tuple(foreign_key["constrained_columns"]), foreign_key["referred_table"])
            for foreign_key in inspector.get_foreign_keys("opt_out_logs")
        }
        checks = {constraint["name"] for constraint in inspector.get_check_constraints("opt_out_logs")}
        indexes = {index["name"]: tuple(index["column_names"]) for index in inspector.get_indexes("opt_out_logs")}

        assert set(columns) == {
            "id",
            "workspace_id",
            "contact_id",
            "channel",
            "destination",
            "scope",
            "action",
            "source",
            "source_reference",
            "reason",
            "captured_at",
            "effective_at",
            "metadata",
            "created_at",
            "updated_at",
        }
        assert columns["workspace_id"]["nullable"] is False
        assert columns["contact_id"]["nullable"] is False
        assert columns["destination"]["nullable"] is False
        assert columns["captured_at"]["nullable"] is False
        assert columns["effective_at"]["nullable"] is False
        assert (("workspace_id",), "workspaces") in foreign_keys
        assert (("contact_id",), "contacts") in foreign_keys
        assert checks == {
            "ck_opt_out_logs_channel",
            "ck_opt_out_logs_scope",
            "ck_opt_out_logs_action",
            "ck_opt_out_logs_source",
            "ck_opt_out_logs_destination_not_blank",
        }
        assert indexes["ix_opt_out_logs_workspace_id"] == ("workspace_id",)
        assert indexes["ix_opt_out_logs_contact_id"] == ("contact_id",)
        assert indexes["ix_opt_out_logs_channel"] == ("channel",)
        assert indexes["ix_opt_out_logs_destination"] == ("destination",)
        assert indexes["ix_opt_out_logs_action"] == ("action",)
        assert indexes["ix_opt_out_logs_captured_at"] == ("captured_at",)
        assert indexes["ix_opt_out_logs_effective_at"] == ("effective_at",)
        assert indexes["ix_opt_out_logs_workspace_action"] == ("workspace_id", "action")
        assert indexes["ix_opt_out_logs_workspace_contact_channel_destination_scope"] == (
            "workspace_id",
            "contact_id",
            "channel",
            "destination",
            "scope",
        )
        assert inspector.get_unique_constraints("opt_out_logs") == []
        assert all(not index["unique"] for index in inspector.get_indexes("opt_out_logs"))
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_opt_out_log_persists_audit_fields_timestamps_and_relationships():
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace = _create_workspace(db)
            contact = _create_contact(db, workspace)
            opt_out_log = _create_opt_out_log(
                db,
                workspace,
                contact,
                source_reference="manual-test-reference",
                reason="test-only",
                metadata_payload={"note": "test-only"},
            )

            assert opt_out_log.id is not None
            assert opt_out_log.workspace_id == workspace.id
            assert opt_out_log.contact_id == contact.id
            assert opt_out_log.channel == "whatsapp"
            assert opt_out_log.destination == "+15550001001"
            assert opt_out_log.scope == "reminder"
            assert opt_out_log.action == "opted_out"
            assert opt_out_log.source == "manual"
            assert opt_out_log.source_reference == "manual-test-reference"
            assert opt_out_log.reason == "test-only"
            assert opt_out_log.captured_at == FIXED_CAPTURED_AT
            assert opt_out_log.effective_at == FIXED_EFFECTIVE_AT
            assert opt_out_log.metadata_payload == {"note": "test-only"}
            assert opt_out_log.created_at is not None
            assert opt_out_log.updated_at is not None
            assert opt_out_log.workspace == workspace
            assert opt_out_log.contact == contact
            assert workspace.opt_out_logs == [opt_out_log]
            assert contact.opt_out_logs == [opt_out_log]
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


@pytest.mark.parametrize("channel", VALID_CHANNELS)
def test_valid_channels_are_accepted(channel: str):
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace = _create_workspace(db)
            contact = _create_contact(db, workspace)
            opt_out_log = _create_opt_out_log(db, workspace, contact, channel=channel)

            assert opt_out_log.channel == channel
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


@pytest.mark.parametrize("scope", VALID_SCOPES)
def test_valid_scopes_are_accepted(scope: str):
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace = _create_workspace(db)
            contact = _create_contact(db, workspace)
            opt_out_log = _create_opt_out_log(db, workspace, contact, scope=scope)

            assert opt_out_log.scope == scope
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


@pytest.mark.parametrize("action", VALID_ACTIONS)
def test_valid_actions_are_accepted(action: str):
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace = _create_workspace(db)
            contact = _create_contact(db, workspace)
            opt_out_log = _create_opt_out_log(db, workspace, contact, action=action)

            assert opt_out_log.action == action
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


@pytest.mark.parametrize("source", VALID_SOURCES)
def test_valid_sources_are_accepted(source: str):
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace = _create_workspace(db)
            contact = _create_contact(db, workspace)
            opt_out_log = _create_opt_out_log(db, workspace, contact, source=source)

            assert opt_out_log.source == source
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("channel", "push"),
        ("scope", "clinical"),
        ("action", "enabled"),
        ("source", "provider"),
    ],
)
def test_invalid_domain_values_are_rejected(field: str, value: str):
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace = _create_workspace(db)
            contact = _create_contact(db, workspace)
            values = _minimum_values(workspace, contact)
            values[field] = value
            db.add(OptOutLog(**values))

            with pytest.raises(IntegrityError):
                db.commit()
            db.rollback()
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


@pytest.mark.parametrize(
    "field",
    [
        "workspace_id",
        "contact_id",
        "channel",
        "destination",
        "scope",
        "action",
        "source",
        "captured_at",
        "effective_at",
    ],
)
def test_required_fields_are_rejected_when_missing(field: str):
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace = _create_workspace(db)
            contact = _create_contact(db, workspace)
            values = _minimum_values(workspace, contact)
            values.pop(field)
            db.add(OptOutLog(**values))

            with pytest.raises(IntegrityError):
                db.commit()
            db.rollback()
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_blank_destination_is_rejected():
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace = _create_workspace(db)
            contact = _create_contact(db, workspace)
            values = _minimum_values(workspace, contact)
            values["destination"] = "   "
            db.add(OptOutLog(**values))

            with pytest.raises(IntegrityError):
                db.commit()
            db.rollback()
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


@pytest.mark.parametrize("field", ["workspace_id", "contact_id"])
def test_invalid_foreign_keys_are_rejected(field: str):
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace = _create_workspace(db)
            contact = _create_contact(db, workspace)
            values = _minimum_values(workspace, contact)
            values[field] = 999999
            db.add(OptOutLog(**values))

            with pytest.raises(IntegrityError):
                db.commit()
            db.rollback()
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_append_only_history_allows_repeated_actions_without_mutating_previous_records():
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace = _create_workspace(db)
            contact = _create_contact(db, workspace)
            first = _create_opt_out_log(
                db,
                workspace,
                contact,
                action="opted_out",
                reason="first-test-reason",
                metadata_payload={"note": "first"},
            )
            second = _create_opt_out_log(
                db,
                workspace,
                contact,
                action="resubscribed",
                captured_at=FIXED_CAPTURED_AT + timedelta(hours=1),
                effective_at=FIXED_EFFECTIVE_AT + timedelta(hours=1),
            )
            third = _create_opt_out_log(
                db,
                workspace,
                contact,
                action="opted_out",
                captured_at=FIXED_CAPTURED_AT + timedelta(hours=2),
                effective_at=FIXED_EFFECTIVE_AT + timedelta(hours=2),
            )
            fourth = _create_opt_out_log(
                db,
                workspace,
                contact,
                action="resubscribed",
                captured_at=FIXED_CAPTURED_AT + timedelta(hours=3),
                effective_at=FIXED_EFFECTIVE_AT + timedelta(hours=3),
            )

            logs = db.execute(select(OptOutLog).order_by(OptOutLog.id)).scalars().all()

            assert logs == [first, second, third, fourth]
            assert len({item.id for item in logs}) == 4
            assert first.action == "opted_out"
            assert first.reason == "first-test-reason"
            assert first.metadata_payload == {"note": "first"}
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_same_destination_and_scope_remain_isolated_by_workspace():
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace_a = _create_workspace(db, "workspace-test-a")
            workspace_b = _create_workspace(db, "workspace-test-b")
            contact_a = _create_contact(db, workspace_a, "+15550001001")
            contact_b = _create_contact(db, workspace_b, "+15550001001")
            log_a = _create_opt_out_log(db, workspace_a, contact_a)
            log_b = _create_opt_out_log(db, workspace_b, contact_b)

            logs_a = db.execute(select(OptOutLog).where(OptOutLog.workspace_id == workspace_a.id)).scalars().all()
            logs_b = db.execute(select(OptOutLog).where(OptOutLog.workspace_id == workspace_b.id)).scalars().all()

            assert logs_a == [log_a]
            assert logs_b == [log_b]
            assert log_a.destination == log_b.destination
            assert log_a.scope == log_b.scope
            assert log_a.workspace_id != log_b.workspace_id
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_opt_out_log_creation_has_no_delivery_or_consent_side_effects(monkeypatch):
    _block_whatsapp_provider(monkeypatch)
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace = _create_workspace(db)
            contact = _create_contact(db, workspace)
            _create_opt_out_log(
                db,
                workspace,
                contact,
                action="opted_out",
                channel="whatsapp",
                metadata_payload={"allowed": True},
            )
            _create_opt_out_log(
                db,
                workspace,
                contact,
                action="resubscribed",
                captured_at=FIXED_CAPTURED_AT + timedelta(hours=1),
                effective_at=FIXED_EFFECTIVE_AT + timedelta(hours=1),
            )

            assert _count(db, OptOutLog) == 2
            assert _count(db, ConsentLog) == 0
            assert _count(db, ReminderJob) == 0
            assert _count(db, OutboundMessage) == 0
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()
