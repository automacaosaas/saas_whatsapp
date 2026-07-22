from datetime import timedelta

import pytest
from sqlalchemy import create_engine, event, inspect, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

import app.models  # noqa: F401
from app.core.database import Base
from app.models.message_template import MessageTemplate
from app.models.outbound_message import OutboundMessage
from app.models.reminder_job import ReminderJob
from app.tests.test_delivery_preparation_schema_foundation import (
    canonical_outbound_values,
    create_graph,
    create_job,
)
from app.utils.datetime_utils import now_utc


ALLOWED_PREPARATION_PURPOSES = (
    "appointment_reminder",
    "appointment_confirmation",
    "reschedule",
    "follow_up",
    "marketing_campaign",
)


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


def create_template(db: Session, workspace_id: int, suffix: str = "a", **overrides) -> MessageTemplate:
    template = MessageTemplate(
        workspace_id=workspace_id,
        channel=overrides.pop("channel", "whatsapp"),
        provider=overrides.pop("provider", "meta"),
        template_key=overrides.pop("template_key", f"appointment-{suffix}"),
        provider_template_id=overrides.pop("provider_template_id", f"provider-template-{suffix}"),
        provider_template_name=overrides.pop("provider_template_name", f"appointment_{suffix}"),
        language=overrides.pop("language", "pt_BR"),
        category=overrides.pop("category", "utility"),
        purpose=overrides.pop("purpose", "appointment_reminder"),
        version=overrides.pop("version", 1),
        internal_status=overrides.pop("internal_status", "active"),
        provider_status=overrides.pop("provider_status", "approved"),
        environment=overrides.pop("environment", "staging"),
        provider_account_reference=overrides.pop("provider_account_reference", f"account-{suffix}"),
        content_fingerprint=overrides.pop("content_fingerprint", f"fingerprint-{suffix}"),
        **overrides,
    )
    db.add(template)
    db.commit()
    db.refresh(template)
    return template


def bound_job_values(template: MessageTemplate, **overrides) -> dict:
    values = {
        "environment": "staging",
        "purpose": "appointment_reminder",
        "message_template_id": template.id,
        "provider": "meta",
        "provider_account_reference": template.provider_account_reference,
        "provider_route_key": "meta-staging-primary",
    }
    values.update(overrides)
    return values


def snapshot_outbound_values(job: ReminderJob, template: MessageTemplate, key: str, **overrides) -> dict:
    values = canonical_outbound_values(
        job,
        key,
        message_template_id=template.id,
        template_version=template.version,
        template_content_fingerprint=template.content_fingerprint,
        message_type="template",
        body=None,
        template_name=template.provider_template_name,
        template_language=template.language,
        template_components=[],
    )
    values.update(overrides)
    return values


def test_schema_contains_snapshot_columns_constraints_foreign_keys_and_indexes(database):
    engine, _db = database
    inspector = inspect(engine)
    job_columns = {column["name"]: column for column in inspector.get_columns("reminder_jobs")}
    outbound_columns = {column["name"]: column for column in inspector.get_columns("outbound_messages")}
    job_checks = {constraint["name"] for constraint in inspector.get_check_constraints("reminder_jobs")}
    outbound_checks = {constraint["name"] for constraint in inspector.get_check_constraints("outbound_messages")}
    template_uniques = {
        constraint["name"]: tuple(constraint["column_names"])
        for constraint in inspector.get_unique_constraints("message_templates")
    }
    job_foreign_keys = {constraint["name"]: constraint for constraint in inspector.get_foreign_keys("reminder_jobs")}
    outbound_foreign_keys = {
        constraint["name"]: constraint for constraint in inspector.get_foreign_keys("outbound_messages")
    }
    job_indexes = {index["name"]: tuple(index["column_names"]) for index in inspector.get_indexes("reminder_jobs")}
    outbound_indexes = {
        index["name"]: tuple(index["column_names"])
        for index in inspector.get_indexes("outbound_messages")
    }

    assert {"purpose", "message_template_id", "provider", "provider_account_reference", "provider_route_key"} <= set(
        job_columns
    )
    assert {"message_template_id", "template_version", "template_content_fingerprint"} <= set(outbound_columns)
    assert all(job_columns[name]["nullable"] for name in bound_job_values(type("T", (), {"id": 1, "provider_account_reference": "a"})()))
    assert all(outbound_columns[name]["nullable"] for name in ("message_template_id", "template_version", "template_content_fingerprint"))
    assert {
        "ck_reminder_jobs_purpose",
        "ck_reminder_jobs_provider",
        "ck_reminder_jobs_provider_account_reference_not_blank",
        "ck_reminder_jobs_provider_route_key_not_blank",
        "ck_reminder_jobs_provider_route_bundle",
    } <= job_checks
    assert {
        "ck_outbound_messages_template_workspace",
        "ck_outbound_messages_template_version_positive",
        "ck_outbound_messages_template_content_fingerprint_not_blank",
        "ck_outbound_messages_template_snapshot_bundle",
    } <= outbound_checks
    assert template_uniques["uq_message_templates_workspace_id_id"] == ("workspace_id", "id")
    assert tuple(job_foreign_keys["fk_reminder_jobs_workspace_message_template"]["constrained_columns"]) == (
        "workspace_id",
        "message_template_id",
    )
    assert tuple(outbound_foreign_keys["fk_outbound_messages_workspace_message_template"]["constrained_columns"]) == (
        "workspace_id",
        "message_template_id",
    )
    assert job_indexes["ix_reminder_jobs_workspace_message_template"] == ("workspace_id", "message_template_id")
    assert outbound_indexes["ix_outbound_messages_workspace_message_template"] == (
        "workspace_id",
        "message_template_id",
    )


def test_legacy_null_bundles_remain_valid_without_defaults(database):
    engine, db = database
    workspace, event_model, recipient, rule = create_graph(db, "legacy-snapshot")
    job = create_job(db, workspace, event_model, recipient, rule)
    outbound = OutboundMessage(**canonical_outbound_values(job, "snapshot:legacy"))
    db.add(outbound)
    db.commit()

    assert (job.purpose, job.message_template_id, job.provider, job.provider_account_reference, job.provider_route_key) == (
        None,
        None,
        None,
        None,
        None,
    )
    assert (outbound.message_template_id, outbound.template_version, outbound.template_content_fingerprint) == (
        None,
        None,
        None,
    )
    for table, columns in {
        "reminder_jobs": ("purpose", "message_template_id", "provider", "provider_account_reference", "provider_route_key"),
        "outbound_messages": ("message_template_id", "template_version", "template_content_fingerprint"),
    }.items():
        inspected = {column["name"]: column for column in inspect(engine).get_columns(table)}
        assert all(inspected[column]["default"] is None for column in columns)


@pytest.mark.parametrize("purpose", ALLOWED_PREPARATION_PURPOSES)
def test_all_approved_preparation_purposes_are_persistable(database, purpose):
    _engine, db = database
    workspace, event_model, recipient, rule = create_graph(db, purpose)
    job = create_job(db, workspace, event_model, recipient, rule, purpose=purpose)
    assert job.purpose == purpose


@pytest.mark.parametrize("purpose", ("authentication", "", " ", "unknown"))
def test_invalid_or_unapproved_job_purpose_is_rejected(database, purpose):
    _engine, db = database
    workspace, event_model, recipient, rule = create_graph(db, f"invalid-{len(purpose)}")
    with pytest.raises(IntegrityError):
        create_job(db, workspace, event_model, recipient, rule, purpose=purpose)
    db.rollback()


@pytest.mark.parametrize(
    "overrides",
    (
        {"provider": "meta"},
        {"provider_account_reference": "account"},
        {"provider_route_key": "route"},
        {"provider": "meta", "provider_account_reference": "account"},
        {"provider": "meta", "provider_route_key": "route"},
        {"provider_account_reference": "account", "provider_route_key": "route"},
        {"provider": "meta", "provider_account_reference": "account", "provider_route_key": "route"},
        {"environment": "staging", "provider": "invalid", "provider_account_reference": "account", "provider_route_key": "route"},
        {"environment": "staging", "provider": "meta", "provider_account_reference": " ", "provider_route_key": "route"},
    ),
)
def test_partial_or_invalid_job_route_bundle_is_rejected(database, overrides):
    _engine, db = database
    workspace, event_model, recipient, rule = create_graph(db, f"route-{len(overrides)}")
    with pytest.raises(IntegrityError):
        create_job(db, workspace, event_model, recipient, rule, **overrides)
    db.rollback()


def test_fully_bound_job_and_outbound_snapshot_resolve_template_relationship(database):
    _engine, db = database
    workspace, event_model, recipient, rule = create_graph(db, "bound")
    template = create_template(db, workspace.id, "bound")
    job = create_job(db, workspace, event_model, recipient, rule, **bound_job_values(template))
    outbound = OutboundMessage(**snapshot_outbound_values(job, template, "snapshot:bound"))
    db.add(outbound)
    db.commit()
    db.expire_all()

    loaded_job = db.scalar(select(ReminderJob).where(ReminderJob.id == job.id))
    loaded_outbound = db.scalar(select(OutboundMessage).where(OutboundMessage.id == outbound.id))
    assert loaded_job.message_template.id == template.id
    assert loaded_outbound.message_template.id == template.id
    assert loaded_outbound.template_version == template.version
    assert loaded_outbound.template_content_fingerprint == template.content_fingerprint
    assert loaded_job.outbound_message_id is None


@pytest.mark.parametrize("target", ("job", "outbound"))
def test_template_binding_rejects_cross_workspace_identity(database, target):
    _engine, db = database
    workspace, event_model, recipient, rule = create_graph(db, "tenant-a")
    other_workspace, _other_event, _other_recipient, _other_rule = create_graph(db, "tenant-b")
    other_template = create_template(db, other_workspace.id, "tenant-b")
    if target == "job":
        with pytest.raises(IntegrityError):
            create_job(db, workspace, event_model, recipient, rule, **bound_job_values(other_template))
    else:
        job = create_job(db, workspace, event_model, recipient, rule)
        db.add(OutboundMessage(**snapshot_outbound_values(job, other_template, "snapshot:cross-tenant")))
        with pytest.raises(IntegrityError):
            db.commit()
    db.rollback()


@pytest.mark.parametrize(
    "overrides",
    (
        {"message_template_id": 1},
        {"template_version": 1},
        {"template_content_fingerprint": "fingerprint"},
        {"message_template_id": 1, "template_version": 1},
        {"message_template_id": 1, "template_content_fingerprint": "fingerprint"},
        {"template_version": 1, "template_content_fingerprint": "fingerprint"},
        {"message_template_id": 1, "template_version": 0, "template_content_fingerprint": "fingerprint"},
        {"message_template_id": 1, "template_version": 1, "template_content_fingerprint": " "},
    ),
)
def test_partial_or_invalid_outbound_template_snapshot_is_rejected(database, overrides):
    _engine, db = database
    workspace, event_model, recipient, rule = create_graph(db, f"snapshot-{len(overrides)}")
    job = create_job(db, workspace, event_model, recipient, rule)
    db.add(OutboundMessage(**canonical_outbound_values(job, f"snapshot:partial:{len(overrides)}", **overrides)))
    with pytest.raises(IntegrityError):
        db.commit()
    db.rollback()


def test_template_delete_is_restricted_without_cascade(database):
    _engine, db = database
    workspace, event_model, recipient, rule = create_graph(db, "delete")
    template = create_template(db, workspace.id, "delete")
    create_job(db, workspace, event_model, recipient, rule, **bound_job_values(template))
    db.delete(template)
    with pytest.raises(IntegrityError):
        db.commit()
    db.rollback()
