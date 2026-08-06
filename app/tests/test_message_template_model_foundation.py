from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import create_engine, event, func, inspect, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

import app.models  # noqa: F401
from app.core.database import Base
from app.models.consent_log import ConsentLog
from app.models.message_template import MessageTemplate
from app.models.opt_out_log import OptOutLog
from app.models.outbound_message import OutboundMessage
from app.models.reminder_job import ReminderJob
from app.models.reminder_rule import ReminderRule
from app.models.workspace import Workspace
from app.services.whatsapp_service import WhatsAppService


VALID_CHANNELS = ["whatsapp", "sms", "email", "voice", "in_app"]
VALID_PROVIDERS = ["meta", "twilio", "sendgrid", "internal", "other"]
VALID_CATEGORIES = ["utility", "marketing", "authentication"]
VALID_PURPOSES = [
    "appointment_reminder",
    "appointment_confirmation",
    "reschedule",
    "follow_up",
    "marketing_campaign",
    "authentication",
]
VALID_INTERNAL_STATUSES = ["draft", "active", "paused", "disabled", "archived"]
VALID_PROVIDER_STATUSES = ["unknown", "pending", "approved", "rejected", "paused", "disabled", "deleted"]
VALID_ENVIRONMENTS = ["development", "staging", "production"]
FIXED_TIME = datetime(2026, 7, 13, 12, 0, tzinfo=timezone.utc)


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


def _create_workspace(db: Session, name: str = "workspace-template-test") -> Workspace:
    workspace = Workspace(name=name, type="clinic")
    db.add(workspace)
    db.commit()
    db.refresh(workspace)
    return workspace


def _minimum_values(workspace: Workspace) -> dict:
    return {
        "workspace_id": workspace.id,
        "channel": "whatsapp",
        "provider": "meta",
        "template_key": "appointment_reminder",
        "language": "pt-BR",
        "category": "utility",
        "purpose": "appointment_reminder",
        "version": 1,
        "internal_status": "draft",
        "provider_status": "unknown",
        "environment": "staging",
        "provider_account_reference": "meta-account-test",
    }


def _create_template(db: Session, workspace: Workspace, **kwargs) -> MessageTemplate:
    values = _minimum_values(workspace)
    values.update(kwargs)
    template = MessageTemplate(**values)
    db.add(template)
    db.commit()
    db.refresh(template)
    return template


def _count(db: Session, model) -> int:
    return db.execute(select(func.count()).select_from(model)).scalar_one()


def _block_whatsapp_provider(monkeypatch) -> None:
    def fail_provider_call(*args, **kwargs):
        raise AssertionError("MessageTemplate model must not call the WhatsApp provider.")

    monkeypatch.setattr(WhatsAppService, "send_text_message", fail_provider_call)
    monkeypatch.setattr(WhatsAppService, "send_template_message", fail_provider_call)


def test_message_template_table_has_expected_schema_constraints_indexes_and_identity():
    engine, _ = setup_db()

    try:
        inspector = inspect(engine)
        columns = {column["name"]: column for column in inspector.get_columns("message_templates")}
        foreign_keys = {
            (tuple(foreign_key["constrained_columns"]), foreign_key["referred_table"])
            for foreign_key in inspector.get_foreign_keys("message_templates")
        }
        checks = {constraint["name"] for constraint in inspector.get_check_constraints("message_templates")}
        indexes = {index["name"]: tuple(index["column_names"]) for index in inspector.get_indexes("message_templates")}
        uniques = {
            constraint["name"]: tuple(constraint["column_names"])
            for constraint in inspector.get_unique_constraints("message_templates")
        }

        assert set(columns) == {
            "id",
            "workspace_id",
            "channel",
            "provider",
            "template_key",
            "provider_template_id",
            "provider_template_name",
            "language",
            "category",
            "purpose",
            "version",
            "internal_status",
            "provider_status",
            "environment",
            "provider_account_reference",
            "content_fingerprint",
            "rendering_version",
            "variable_schema",
            "components",
            "approved_at",
            "rejected_at",
            "paused_at",
            "disabled_at",
            "last_synced_at",
            "valid_from",
            "valid_until",
            "metadata",
            "created_at",
            "updated_at",
        }
        for field in (
            "workspace_id",
            "channel",
            "provider",
            "template_key",
            "language",
            "category",
            "purpose",
            "version",
            "internal_status",
            "provider_status",
            "environment",
            "provider_account_reference",
        ):
            assert columns[field]["nullable"] is False
        assert (("workspace_id",), "workspaces") in foreign_keys
        assert checks == {
            "ck_message_templates_channel",
            "ck_message_templates_provider",
            "ck_message_templates_category",
            "ck_message_templates_purpose",
            "ck_message_templates_internal_status",
            "ck_message_templates_provider_status",
            "ck_message_templates_environment",
            "ck_message_templates_version_positive",
            "ck_message_templates_template_key_not_blank",
            "ck_message_templates_language_not_blank",
            "ck_message_templates_provider_account_reference_not_blank",
            "ck_message_templates_rendering_version_not_blank",
            "ck_message_templates_rendering_version_supported",
            "ck_message_templates_validity_window",
        }
        assert uniques["uq_message_templates_logical_identity"] == (
            "workspace_id",
            "channel",
            "provider",
            "template_key",
            "language",
            "version",
            "environment",
            "provider_account_reference",
        )
        assert indexes["ix_message_templates_workspace_id"] == ("workspace_id",)
        assert indexes["ix_message_templates_template_key"] == ("template_key",)
        assert indexes["ix_message_templates_internal_status"] == ("internal_status",)
        assert indexes["ix_message_templates_provider_status"] == ("provider_status",)
        assert indexes["ix_message_templates_workspace_internal_status"] == ("workspace_id", "internal_status")
        assert indexes["ix_message_templates_workspace_provider_status"] == ("workspace_id", "provider_status")
        assert indexes["ix_message_templates_workspace_channel_provider"] == ("workspace_id", "channel", "provider")
        assert indexes["ix_message_templates_workspace_key_language"] == ("workspace_id", "template_key", "language")
        assert indexes["ix_message_templates_workspace_environment"] == ("workspace_id", "environment")
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_message_template_persists_all_foundation_fields_and_relationships():
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace = _create_workspace(db)
            template = _create_template(
                db,
                workspace,
                provider_template_id="meta-template-fake-id",
                provider_template_name="meta_template_fake_name",
                internal_status="active",
                provider_status="approved",
                content_fingerprint="fake-fingerprint-v1",
                variable_schema={
                    "body": [{"name": "appointment_date", "type": "string", "required": True}]
                },
                components=[{"type": "body", "schema_only": True}],
                approved_at=FIXED_TIME,
                rejected_at=FIXED_TIME + timedelta(minutes=1),
                paused_at=FIXED_TIME + timedelta(minutes=2),
                disabled_at=FIXED_TIME + timedelta(minutes=3),
                last_synced_at=FIXED_TIME + timedelta(minutes=4),
                valid_from=FIXED_TIME,
                valid_until=FIXED_TIME + timedelta(days=30),
                metadata_payload={"source": "test-only", "approved": True},
            )

            assert template.id is not None
            assert template.workspace_id == workspace.id
            assert template.channel == "whatsapp"
            assert template.provider == "meta"
            assert template.template_key == "appointment_reminder"
            assert template.provider_template_id == "meta-template-fake-id"
            assert template.provider_template_name == "meta_template_fake_name"
            assert template.language == "pt-BR"
            assert template.category == "utility"
            assert template.purpose == "appointment_reminder"
            assert template.version == 1
            assert template.internal_status == "active"
            assert template.provider_status == "approved"
            assert template.environment == "staging"
            assert template.provider_account_reference == "meta-account-test"
            assert template.content_fingerprint == "fake-fingerprint-v1"
            assert template.variable_schema["body"][0]["name"] == "appointment_date"
            assert template.components == [{"type": "body", "schema_only": True}]
            assert template.approved_at == FIXED_TIME
            assert template.rejected_at == FIXED_TIME + timedelta(minutes=1)
            assert template.paused_at == FIXED_TIME + timedelta(minutes=2)
            assert template.disabled_at == FIXED_TIME + timedelta(minutes=3)
            assert template.last_synced_at == FIXED_TIME + timedelta(minutes=4)
            assert template.valid_from == FIXED_TIME
            assert template.valid_until == FIXED_TIME + timedelta(days=30)
            assert template.metadata_payload == {"source": "test-only", "approved": True}
            assert template.created_at is not None
            assert template.updated_at is not None
            assert template.workspace == workspace
            assert workspace.message_templates == [template]
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_draft_template_accepts_optional_provider_and_lifecycle_fields_as_none():
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace = _create_workspace(db)
            template = _create_template(db, workspace)

            assert template.internal_status == "draft"
            assert template.provider_status == "unknown"
            assert template.provider_template_id is None
            assert template.provider_template_name is None
            assert template.content_fingerprint is None
            assert template.variable_schema is None
            assert template.components is None
            assert template.approved_at is None
            assert template.last_synced_at is None
            assert template.valid_from is None
            assert template.valid_until is None
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


@pytest.mark.parametrize("channel", VALID_CHANNELS)
def test_valid_channels_are_accepted(channel: str):
    _assert_valid_domain_value("channel", channel)


@pytest.mark.parametrize("provider", VALID_PROVIDERS)
def test_valid_providers_are_accepted(provider: str):
    _assert_valid_domain_value("provider", provider)


@pytest.mark.parametrize("category", VALID_CATEGORIES)
def test_valid_categories_are_accepted(category: str):
    _assert_valid_domain_value("category", category)


@pytest.mark.parametrize("purpose", VALID_PURPOSES)
def test_valid_purposes_are_accepted(purpose: str):
    _assert_valid_domain_value("purpose", purpose)


@pytest.mark.parametrize("internal_status", VALID_INTERNAL_STATUSES)
def test_valid_internal_statuses_are_accepted(internal_status: str):
    _assert_valid_domain_value("internal_status", internal_status)


@pytest.mark.parametrize("provider_status", VALID_PROVIDER_STATUSES)
def test_valid_provider_statuses_are_accepted(provider_status: str):
    _assert_valid_domain_value("provider_status", provider_status)


@pytest.mark.parametrize("environment", VALID_ENVIRONMENTS)
def test_valid_environments_are_accepted(environment: str):
    _assert_valid_domain_value("environment", environment)


def _assert_valid_domain_value(field: str, value: str) -> None:
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace = _create_workspace(db)
            template = _create_template(db, workspace, **{field: value})
            assert getattr(template, field) == value
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("channel", "fax"),
        ("provider", "unknown-provider"),
        ("category", "other"),
        ("purpose", "unknown-purpose"),
        ("internal_status", "sent"),
        ("provider_status", "active"),
        ("environment", "live"),
    ],
)
def test_invalid_domain_values_are_rejected(field: str, value: str):
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace = _create_workspace(db)
            db.add(MessageTemplate(**(_minimum_values(workspace) | {field: value})))
            with pytest.raises(IntegrityError):
                db.commit()
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


@pytest.mark.parametrize("version", [0, -1])
def test_non_positive_versions_are_rejected(version: int):
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace = _create_workspace(db)
            db.add(MessageTemplate(**(_minimum_values(workspace) | {"version": version})))
            with pytest.raises(IntegrityError):
                db.commit()
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


@pytest.mark.parametrize("field", ["template_key", "language", "provider_account_reference"])
@pytest.mark.parametrize("value", ["", "   "])
def test_blank_identity_fields_are_rejected(field: str, value: str):
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace = _create_workspace(db)
            db.add(MessageTemplate(**(_minimum_values(workspace) | {field: value})))
            with pytest.raises(IntegrityError):
                db.commit()
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


@pytest.mark.parametrize(
    "field",
    [
        "workspace_id",
        "channel",
        "provider",
        "template_key",
        "language",
        "category",
        "purpose",
        "version",
        "internal_status",
        "provider_status",
        "environment",
        "provider_account_reference",
    ],
)
def test_required_fields_are_rejected_when_missing(field: str):
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace = _create_workspace(db)
            values = _minimum_values(workspace)
            values.pop(field)
            db.add(MessageTemplate(**values))
            with pytest.raises(IntegrityError):
                db.commit()
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_invalid_workspace_foreign_key_is_rejected():
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            values = _minimum_values(Workspace(id=999999))
            db.add(MessageTemplate(**values))
            with pytest.raises(IntegrityError):
                db.commit()
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_workspace_delete_does_not_cascade_destroy_templates():
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace = _create_workspace(db)
            template = _create_template(db, workspace)
            template_id = template.id

            db.delete(workspace)
            with pytest.raises(IntegrityError):
                db.commit()
            db.rollback()

            assert db.get(MessageTemplate, template_id) is not None
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_incoherent_validity_window_is_rejected():
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace = _create_workspace(db)
            values = _minimum_values(workspace) | {
                "valid_from": FIXED_TIME + timedelta(days=1),
                "valid_until": FIXED_TIME,
            }
            db.add(MessageTemplate(**values))
            with pytest.raises(IntegrityError):
                db.commit()
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_exact_logical_identity_cannot_be_duplicated():
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace = _create_workspace(db)
            _create_template(db, workspace)
            db.add(MessageTemplate(**_minimum_values(workspace)))
            with pytest.raises(IntegrityError):
                db.commit()
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("channel", "sms"),
        ("provider", "twilio"),
        ("language", "en-US"),
        ("version", 2),
        ("environment", "production"),
        ("provider_account_reference", "meta-account-test-b"),
    ],
)
def test_logical_identity_allows_expected_variants(field: str, value):
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace = _create_workspace(db)
            _create_template(db, workspace)
            second = _create_template(db, workspace, **{field: value})
            assert second.id is not None
            assert _count(db, MessageTemplate) == 2
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_same_key_is_isolated_by_workspace():
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            first_workspace = _create_workspace(db, "workspace-template-a")
            second_workspace = _create_workspace(db, "workspace-template-b")
            first = _create_template(db, first_workspace)
            second = _create_template(db, second_workspace)

            assert first.template_key == second.template_key
            assert first.workspace_id != second.workspace_id
            assert _count(db, MessageTemplate) == 2
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_provider_template_name_is_not_a_global_identity():
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace = _create_workspace(db)
            first = _create_template(db, workspace, provider_template_name="meta_template_fake_name")
            second = _create_template(
                db,
                workspace,
                template_key="appointment_confirmation",
                purpose="appointment_confirmation",
                provider_template_name="meta_template_fake_name",
            )

            assert first.provider_template_name == second.provider_template_name
            assert _count(db, MessageTemplate) == 2
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_active_approved_template_and_audit_metadata_create_no_delivery_effects(monkeypatch):
    _block_whatsapp_provider(monkeypatch)
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace = _create_workspace(db)
            template = _create_template(
                db,
                workspace,
                internal_status="active",
                provider_status="approved",
                environment="production",
                provider_template_id="meta-template-fake-id",
                content_fingerprint="fake-fingerprint",
                metadata_payload={"approved": True, "can_send": True},
                variable_schema={"body": [{"name": "test_value", "required": True}]},
            )

            assert template.internal_status == "active"
            assert template.provider_status == "approved"
            assert template.metadata_payload["can_send"] is True
            assert _count(db, ReminderRule) == 0
            assert _count(db, ReminderJob) == 0
            assert _count(db, OutboundMessage) == 0
            assert _count(db, ConsentLog) == 0
            assert _count(db, OptOutLog) == 0
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_template_model_has_no_delivery_rendering_or_sync_methods():
    forbidden_methods = {
        "can_send",
        "is_approved_for_delivery",
        "render",
        "send",
        "sync",
        "create_outbox",
    }

    assert forbidden_methods.isdisjoint(set(vars(MessageTemplate)))


def test_variable_schema_and_components_are_stored_without_rendering_or_mutation():
    engine, testing_session_local = setup_db()

    try:
        with testing_session_local() as db:
            workspace = _create_workspace(db)
            variable_schema = {"body": [{"name": "appointment_date", "type": "string", "required": True}]}
            components = [{"type": "body", "schema": "test-only"}]
            template = _create_template(
                db,
                workspace,
                variable_schema=variable_schema,
                components=components,
            )

            assert template.variable_schema == variable_schema
            assert template.components == components
            assert _count(db, OutboundMessage) == 0
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()
