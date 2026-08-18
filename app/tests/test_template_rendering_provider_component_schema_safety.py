import os
from inspect import signature
from pathlib import Path

import pytest
from sqlalchemy import create_engine, event
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import app.models  # noqa: F401
from app.core.database import Base
from app.models.outbound_message import OutboundMessage
from app.models.reminder_job import ReminderJob
from app.services.delivery_preparation_context_resolver import DeliveryPreparationContextResolver
from app.services.delivery_preparation_service import DeliveryPreparationService
from app.services.delivery_preparation_snapshot_builder import (
    DeliveryPreparationSnapshotBuilder,
    PreparedOutboundSnapshot,
)
from app.tests.test_delivery_preparation_schema_foundation import (
    canonical_outbound_values,
    create_graph,
    create_job,
)


PROJECT_ROOT = Path(__file__).resolve().parents[2]
MIGRATION_PATH = (
    PROJECT_ROOT
    / "alembic/versions/0017_template_rendering_provider_component_schema_foundation.py"
)
SERVICE_PATHS = (
    PROJECT_ROOT / "app/services/delivery_preparation_service.py",
    PROJECT_ROOT / "app/services/delivery_preparation_context_resolver.py",
    PROJECT_ROOT / "app/services/delivery_preparation_snapshot_builder.py",
)
NEW_COLUMNS = {
    "rendering_version",
    "destination_normalization_version",
    "recipient_role",
    "provider_template_id",
    "rendered_components_fingerprint",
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
            yield db
    finally:
        engine.dispose()


def test_preparation_public_contract_is_stable_and_snapshot_receives_components():
    assert set(signature(DeliveryPreparationService.prepare_claimed_job).parameters) == {
        "self",
        "workspace_id",
        "job_id",
        "owner",
        "lock_token",
        "environment",
    }
    assert set(signature(DeliveryPreparationContextResolver.resolve).parameters) == {
        "self",
        "workspace_id",
        "job",
        "environment",
        "evaluated_at",
    }
    assert set(signature(DeliveryPreparationSnapshotBuilder.build).parameters) == {
        "self",
        "context",
        "eligibility_result",
        "guard_result",
        "provider_template_components",
        "evaluated_at",
    }
    assert NEW_COLUMNS <= set(PreparedOutboundSnapshot.__dataclass_fields__)


def test_services_explicitly_bind_rendering_and_normalization_snapshot_fields():
    required_by_file = {
        "delivery_preparation_service.py": NEW_COLUMNS,
        "delivery_preparation_context_resolver.py": {
            "destination_normalization_version",
            "provider_template_id",
            "rendering_version",
        },
        "delivery_preparation_snapshot_builder.py": NEW_COLUMNS,
    }
    for path in SERVICE_PATHS:
        source = path.read_text(encoding="utf-8")
        required = required_by_file[path.name]
        assert required <= {name for name in required if name in source}


def test_migration_does_not_touch_operational_state_or_workarounds():
    source = MIGRATION_PATH.read_text(encoding="utf-8")
    lowered = source.lower()
    for forbidden in (
        "attempt_count",
        "max_attempts",
        "locked_at",
        "locked_by",
        "lock_expires_at",
        "lock_token",
        "idempotency_key",
        "status",
        "reminder_job_id",
        "outbound_message_id",
        "body",
        "raw_payload",
        "template_components",
        "http",
        "meta cloud",
        "scheduler",
        "dispatcher",
    ):
        assert forbidden not in lowered


def test_existing_attempt_lease_status_and_dual_fk_contracts_remain_present():
    job_columns = ReminderJob.__table__.c
    outbound_columns = OutboundMessage.__table__.c
    assert {
        "attempt_count",
        "max_attempts",
        "locked_at",
        "locked_by",
        "lock_expires_at",
        "lock_token",
        "status",
        "outbound_message_id",
    } <= set(job_columns.keys())
    assert {
        "attempt_count",
        "max_attempts",
        "status",
        "idempotency_key",
        "reminder_job_id",
        "body",
        "raw_payload",
        "template_components",
    } <= set(outbound_columns.keys())


def test_new_columns_do_not_duplicate_variables_payload_or_credentials():
    assert not any(
        forbidden in column
        for column in NEW_COLUMNS
        for forbidden in (
            "password",
            "secret",
            "access_token",
            "bearer",
            "private_key",
            "variables",
            "payload",
            "headers",
        )
    )
    assert "template_components" in OutboundMessage.__table__.c
    assert "raw_payload" in OutboundMessage.__table__.c


def test_constraint_error_does_not_echo_destination_or_provider_identity(database):
    db = database
    workspace, event_model, recipient, rule = create_graph(db, "safe-error")
    job = create_job(db, workspace, event_model, recipient, rule)
    destination = "+15550009999"
    provider_template_id = "provider-sensitive-reference"
    db.add(
        OutboundMessage(
            **canonical_outbound_values(
                job,
                "rendering:safe-error",
                destination=destination,
                recipient_role="all",
                provider_template_id=provider_template_id,
            )
        )
    )
    with pytest.raises(IntegrityError) as error:
        db.commit()
    db.rollback()

    message = str(error.value.orig)
    assert destination not in message
    assert provider_template_id not in message


def test_production_and_real_send_remain_disabled():
    assert os.environ.get("WHATSAPP_REAL_SEND_ENABLED", "").strip().lower() not in {
        "1",
        "true",
        "yes",
        "on",
    }
