from inspect import signature
from pathlib import Path

import pytest
from sqlalchemy import create_engine, event, inspect, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import app.models  # noqa: F401
from app.core.database import Base
from app.models.outbound_message import OutboundMessage
from app.models.reminder_job import ReminderJob
from app.services.delivery_guard import DeliveryGuard
from app.services.delivery_preparation_service import DeliveryPreparationService
from app.services.reminder_job_claim_service import ReminderJobClaimService
from app.services.reminder_job_service import ReminderJobService
from app.tests.test_delivery_preparation_schema_foundation import canonical_outbound_values, create_graph, create_job
from app.tests.test_delivery_preparation_snapshot_schema_foundation import (
    bound_job_values,
    create_template,
    snapshot_outbound_values,
)
from app.utils.datetime_utils import now_utc


PROJECT_ROOT = Path(__file__).resolve().parents[2]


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


def test_existing_domain_service_signatures_do_not_gain_binding_inputs():
    create_parameters = set(signature(ReminderJobService.create_job).parameters)
    assert {
        "purpose",
        "message_template_id",
        "provider",
        "provider_account_reference",
        "provider_route_key",
    }.isdisjoint(create_parameters)
    assert "prepare_claimed_job" in vars(DeliveryPreparationService)
    assert "claim_due_jobs" in vars(ReminderJobClaimService)
    assert "evaluate" in vars(DeliveryGuard)


def test_reminder_job_service_creates_only_legacy_unbound_job(database):
    _engine, db = database
    workspace, event_model, recipient, rule = create_graph(db, "service-unbound")
    service = ReminderJobService(db)
    job = service.create_job(
        workspace_id=workspace.id,
        event_id=event_model.id,
        notification_recipient_id=recipient.id,
        reminder_rule_id=rule.id,
        status="pending",
        channel="whatsapp",
        scheduled_for=now_utc(),
    )

    assert (job.purpose, job.message_template_id, job.provider, job.provider_account_reference, job.provider_route_key) == (
        None,
        None,
        None,
        None,
        None,
    )
    assert (job.attempt_count, job.locked_at, job.locked_by, job.lock_expires_at, job.lock_token) == (
        None,
        None,
        None,
        None,
        None,
    )
    assert db.query(OutboundMessage).count() == 0


def test_new_columns_have_no_python_or_server_defaults():
    for table, names in {
        ReminderJob.__table__: {
            "purpose",
            "message_template_id",
            "provider",
            "provider_account_reference",
            "provider_route_key",
        },
        OutboundMessage.__table__: {
            "message_template_id",
            "template_version",
            "template_content_fingerprint",
        },
    }.items():
        for name in names:
            column = table.c[name]
            assert column.default is None
            assert column.server_default is None
            assert column.nullable


def test_binding_columns_do_not_change_attempts_lease_or_legacy_link(database):
    _engine, db = database
    workspace, event_model, recipient, rule = create_graph(db, "state")
    template = create_template(db, workspace.id, "state")
    job = create_job(
        db,
        workspace,
        event_model,
        recipient,
        rule,
        attempt_count=2,
        max_attempts=4,
        **bound_job_values(template),
    )
    outbound = OutboundMessage(**snapshot_outbound_values(job, template, "snapshot:state"))
    db.add(outbound)
    db.commit()

    assert (job.attempt_count, job.max_attempts) == (2, 4)
    assert (job.locked_at, job.locked_by, job.lock_expires_at, job.lock_token) == (None, None, None, None)
    assert job.outbound_message_id is None
    assert outbound.reminder_job_id == job.id


def test_snapshot_bundle_cannot_be_completed_with_missing_template_identity(database):
    _engine, db = database
    workspace, event_model, recipient, rule = create_graph(db, "missing-template")
    job = create_job(db, workspace, event_model, recipient, rule)
    outbound = OutboundMessage(
        **canonical_outbound_values(
            job,
            "snapshot:missing-template",
            message_template_id=999_999,
            template_version=1,
            template_content_fingerprint="opaque-fingerprint",
        )
    )
    db.add(outbound)
    with pytest.raises(IntegrityError):
        db.commit()
    db.rollback()
    assert db.scalar(select(OutboundMessage).where(OutboundMessage.idempotency_key == "snapshot:missing-template")) is None


def test_route_bundle_rejects_production_fallback_and_keeps_environment_explicit(database):
    _engine, db = database
    workspace, event_model, recipient, rule = create_graph(db, "environment")
    with pytest.raises(IntegrityError):
        create_job(
            db,
            workspace,
            event_model,
            recipient,
            rule,
            provider="meta",
            provider_account_reference="account",
            provider_route_key="route",
        )
    db.rollback()

    job = create_job(
        db,
        workspace,
        event_model,
        recipient,
        rule,
        environment="production",
        provider="meta",
        provider_account_reference="account",
        provider_route_key="route",
        idempotency_key="environment:explicit-production",
    )
    assert job.environment == "production"
    assert job.status == "pending"
    assert db.query(OutboundMessage).count() == 0


def test_schema_has_no_new_secret_or_payload_columns(database):
    engine, _db = database
    new_columns = {
        "purpose",
        "message_template_id",
        "provider",
        "provider_account_reference",
        "provider_route_key",
        "template_version",
        "template_content_fingerprint",
    }
    all_columns = {
        column["name"]
        for table in ("reminder_jobs", "outbound_messages")
        for column in inspect(engine).get_columns(table)
    }
    assert new_columns <= all_columns
    assert not any(
        forbidden in name.lower()
        for name in new_columns
        for forbidden in ("password", "secret", "access_token", "bearer", "private_key", "payload")
    )


def test_migration_contains_no_semantic_backfill_or_credentials():
    migration = (
        PROJECT_ROOT / "alembic/versions/0016_delivery_preparation_snapshot_schema_foundation.py"
    ).read_text(encoding="utf-8")
    lowered = migration.lower()
    assert "update reminder_jobs" not in lowered
    assert "update outbound_messages" not in lowered
    assert "postgresql://" not in lowered
    assert "password" not in lowered
    assert "access_token" not in lowered
    assert "bearer" not in lowered
