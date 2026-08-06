import pytest
from sqlalchemy import create_engine, event, inspect
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import app.models  # noqa: F401
from app.core.database import Base
from app.models.message_template import MessageTemplate
from app.models.notification_recipient import NotificationRecipient
from app.models.outbound_message import OutboundMessage
from app.tests.test_delivery_preparation_schema_foundation import (
    canonical_outbound_values,
    create_graph,
    create_job,
)
from app.tests.test_delivery_preparation_snapshot_schema_foundation import create_template


RENDERING_VERSION = "restricted-components-v1"
NORMALIZATION_VERSION = "whatsapp-e164-v1"
RENDERED_FINGERPRINT = "a" * 64
OUTBOUND_COLUMNS = {
    "recipient_role": ("VARCHAR(50)", True),
    "destination_normalization_version": ("VARCHAR(50)", True),
    "provider_template_id": ("VARCHAR(255)", True),
    "rendering_version": ("VARCHAR(50)", True),
    "rendered_components_fingerprint": ("VARCHAR(64)", True),
}


@pytest.fixture
def database():
    engine = create_engine(
        "sqlite:///:memory:",
        future=True,
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    @event.listens_for(engine, "connect")
    def enable_foreign_keys(dbapi_connection, _connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    session_local = sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)
    Base.metadata.create_all(bind=engine)
    try:
        with session_local() as db:
            yield engine, db
    finally:
        engine.dispose()


def outbound_for(db, suffix: str, **overrides) -> OutboundMessage:
    workspace, event_model, recipient, rule = create_graph(db, suffix)
    job = create_job(db, workspace, event_model, recipient, rule)
    outbound = OutboundMessage(
        **canonical_outbound_values(job, f"rendering:{suffix}", **overrides)
    )
    db.add(outbound)
    return outbound


def test_models_expose_only_the_seven_nullable_columns_without_defaults(database):
    engine, _db = database
    expected = {
        MessageTemplate.__table__: {"rendering_version": 50},
        NotificationRecipient.__table__: {"destination_normalization_version": 50},
        OutboundMessage.__table__: {
            "recipient_role": 50,
            "destination_normalization_version": 50,
            "provider_template_id": 255,
            "rendering_version": 50,
            "rendered_components_fingerprint": 64,
        },
    }
    for table, columns in expected.items():
        inspected = {column["name"]: column for column in inspect(engine).get_columns(table.name)}
        for name, length in columns.items():
            model_column = table.c[name]
            assert model_column.nullable
            assert model_column.default is None
            assert model_column.server_default is None
            assert model_column.type.length == length
            assert inspected[name]["nullable"]
            assert inspected[name]["default"] is None


def test_named_constraints_are_present(database):
    engine, _db = database
    inspector = inspect(engine)
    assert {
        "ck_message_templates_rendering_version_not_blank",
        "ck_message_templates_rendering_version_supported",
    } <= {item["name"] for item in inspector.get_check_constraints("message_templates")}
    assert {
        "ck_notification_recipients_dest_norm_version_not_blank",
        "ck_notification_recipients_dest_norm_version_supported",
        "ck_notification_recipients_destination_normalization_bundle",
    } <= {item["name"] for item in inspector.get_check_constraints("notification_recipients")}
    assert {
        "ck_outbound_messages_recipient_role",
        "ck_outbound_messages_dest_norm_version_not_blank",
        "ck_outbound_messages_dest_norm_version_supported",
        "ck_outbound_messages_destination_normalization_bundle",
        "ck_outbound_messages_provider_template_id_not_blank",
        "ck_outbound_messages_rendering_version_not_blank",
        "ck_outbound_messages_rendering_version_supported",
        "ck_outbound_messages_rendered_components_fingerprint_not_blank",
        "ck_outbound_messages_rendered_components_fingerprint_length",
        "ck_outbound_messages_rendering_bundle",
    } <= {item["name"] for item in inspector.get_check_constraints("outbound_messages")}


def test_legacy_rows_with_all_new_fields_null_remain_valid(database):
    _engine, db = database
    workspace, event_model, recipient, rule = create_graph(db, "legacy-rendering")
    template = create_template(db, workspace.id, "legacy-rendering")
    job = create_job(db, workspace, event_model, recipient, rule)
    outbound = OutboundMessage(**canonical_outbound_values(job, "rendering:legacy"))
    db.add(outbound)
    db.commit()

    assert template.rendering_version is None
    assert recipient.destination is not None
    assert recipient.destination_normalization_version is None
    assert (
        outbound.recipient_role,
        outbound.destination_normalization_version,
        outbound.provider_template_id,
        outbound.rendering_version,
        outbound.rendered_components_fingerprint,
    ) == (None, None, None, None, None)


def test_fully_bound_rows_are_accepted(database):
    _engine, db = database
    workspace, event_model, recipient, rule = create_graph(db, "fully-bound-rendering")
    recipient.destination_normalization_version = NORMALIZATION_VERSION
    template = create_template(
        db,
        workspace.id,
        "fully-bound-rendering",
        rendering_version=RENDERING_VERSION,
    )
    job = create_job(db, workspace, event_model, recipient, rule)
    outbound = OutboundMessage(
        **canonical_outbound_values(
            job,
            "rendering:fully-bound",
            recipient_role=recipient.role,
            destination_normalization_version=NORMALIZATION_VERSION,
            provider_template_id=template.provider_template_id,
            rendering_version=RENDERING_VERSION,
            rendered_components_fingerprint=RENDERED_FINGERPRINT,
        )
    )
    db.add(outbound)
    db.commit()

    assert outbound.recipient_role == recipient.role
    assert outbound.rendered_components_fingerprint == RENDERED_FINGERPRINT


@pytest.mark.parametrize("value", ["", " ", "unknown-v1"])
def test_template_rendering_version_rejects_blank_or_unknown(database, value):
    _engine, db = database
    workspace, _event_model, _recipient, _rule = create_graph(db, f"template-invalid-{len(value)}")
    with pytest.raises(IntegrityError):
        create_template(db, workspace.id, f"template-invalid-{len(value)}", rendering_version=value)
    db.rollback()


@pytest.mark.parametrize(
    "destination,channel,version",
    (
        ("+15550001111", "whatsapp", ""),
        ("+15550001111", "whatsapp", " "),
        ("+15550001111", "whatsapp", "unknown-v1"),
        ("user@example.invalid", "email", NORMALIZATION_VERSION),
        (None, "whatsapp", NORMALIZATION_VERSION),
    ),
)
def test_recipient_normalization_rejects_invalid_states(database, destination, channel, version):
    _engine, db = database
    _workspace, _event_model, recipient, _rule = create_graph(db, f"recipient-{len(version)}")
    recipient.destination = destination
    recipient.channel = channel
    recipient.destination_normalization_version = version
    with pytest.raises(IntegrityError):
        db.commit()
    db.rollback()


@pytest.mark.parametrize("role", ["all", "unknown", ""])
def test_outbound_rejects_non_concrete_recipient_role(database, role):
    _engine, db = database
    outbound_for(db, f"role-{role or 'empty'}", recipient_role=role)
    with pytest.raises(IntegrityError):
        db.commit()
    db.rollback()


@pytest.mark.parametrize("provider_template_id", ["", " "])
def test_provider_template_id_remains_nullable_but_never_blank(database, provider_template_id):
    _engine, db = database
    outbound_for(db, f"provider-{len(provider_template_id)}", provider_template_id=provider_template_id)
    with pytest.raises(IntegrityError):
        db.commit()
    db.rollback()

    valid = outbound_for(db, f"provider-null-{len(provider_template_id)}", provider_template_id=None)
    db.commit()
    assert valid.provider_template_id is None


@pytest.mark.parametrize(
    "overrides",
    (
        {"rendering_version": RENDERING_VERSION},
        {"rendered_components_fingerprint": RENDERED_FINGERPRINT},
        {"rendering_version": "unknown", "rendered_components_fingerprint": RENDERED_FINGERPRINT},
        {"rendering_version": RENDERING_VERSION, "rendered_components_fingerprint": " "},
        {"rendering_version": RENDERING_VERSION, "rendered_components_fingerprint": "a" * 63},
    ),
)
def test_rendering_bundle_rejects_partial_or_structurally_invalid_states(database, overrides):
    _engine, db = database
    outbound_for(db, f"bundle-{len(str(overrides))}", **overrides)
    with pytest.raises(IntegrityError):
        db.commit()
    db.rollback()


@pytest.mark.parametrize(
    "overrides",
    (
        {"destination": None, "destination_normalization_version": NORMALIZATION_VERSION},
        {"destination_normalization_version": ""},
        {"destination_normalization_version": "unknown-v1"},
    ),
)
def test_outbound_destination_normalization_rejects_invalid_states(database, overrides):
    _engine, db = database
    outbound_for(db, f"normalization-{len(str(overrides))}", **overrides)
    with pytest.raises(IntegrityError):
        db.commit()
    db.rollback()
