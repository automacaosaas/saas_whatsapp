import os

import pytest
from sqlalchemy import create_engine, inspect, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import sessionmaker

import app.models  # noqa: F401
from app.models.outbound_message import OutboundMessage
from app.tests.test_delivery_preparation_postgresql import _run_alembic, isolated_postgresql
from app.tests.test_delivery_preparation_schema_foundation import canonical_outbound_values, create_graph, create_job
from app.tests.test_delivery_preparation_snapshot_schema_foundation import (
    bound_job_values,
    create_template,
    snapshot_outbound_values,
)


REVISION_0015 = "0015_delivery_preparation_schema_foundation"
REVISION_0016 = "0016_delivery_preparation_snapshot_schema_foundation"
REVISION_0017 = "0017_template_rendering_provider_component_schema_foundation"
REVISION_0018 = "0018_send_time_dispatch_claim_decision_schema_foundation"
REVISION_0019 = "0019_inbound_event_message_schema_foundation"
REVISION_0020 = "0020_inbound_processing_claim_schema_foundation"
CURRENT_HEAD = "0021_business_agent_foundation"
POSTGRESQL_URL = os.getenv("DELIVERY_PREPARATION_POSTGRESQL_URL")
POSTGRESQL_REQUIRED = os.getenv("REQUIRE_DELIVERY_PREPARATION_POSTGRESQL") == "1"

if POSTGRESQL_REQUIRED and not POSTGRESQL_URL:
    raise RuntimeError(
        "REQUIRE_DELIVERY_PREPARATION_POSTGRESQL=1 requires DELIVERY_PREPARATION_POSTGRESQL_URL."
    )

pytestmark = pytest.mark.skipif(
    not POSTGRESQL_URL,
    reason="PostgreSQL snapshot schema validation requires explicit DELIVERY_PREPARATION_POSTGRESQL_URL.",
)


@pytest.fixture
def postgresql_head(isolated_postgresql):
    _run_alembic(isolated_postgresql.url, "upgrade", "head")
    engine = create_engine(isolated_postgresql.url, future=True)
    try:
        yield engine
    finally:
        engine.dispose()


def test_postgresql_snapshot_schema_introspection(postgresql_head):
    inspector = inspect(postgresql_head)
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

    assert {"purpose", "message_template_id", "provider", "provider_account_reference", "provider_route_key"} <= set(
        job_columns
    )
    assert {"message_template_id", "template_version", "template_content_fingerprint"} <= set(outbound_columns)
    assert "ck_reminder_jobs_provider_route_bundle" in job_checks
    assert "ck_outbound_messages_template_snapshot_bundle" in outbound_checks
    assert template_uniques["uq_message_templates_workspace_id_id"] == ("workspace_id", "id")
    assert tuple(job_foreign_keys["fk_reminder_jobs_workspace_message_template"]["constrained_columns"]) == (
        "workspace_id",
        "message_template_id",
    )
    assert tuple(outbound_foreign_keys["fk_outbound_messages_workspace_message_template"]["constrained_columns"]) == (
        "workspace_id",
        "message_template_id",
    )


def test_postgresql_template_bindings_are_tenant_scoped(postgresql_head):
    session_local = sessionmaker(bind=postgresql_head, expire_on_commit=False, future=True)
    with session_local() as db:
        workspace, event_model, recipient, rule = create_graph(db, "pg-a")
        other_workspace, _other_event, _other_recipient, _other_rule = create_graph(db, "pg-b")
        template = create_template(db, workspace.id, "pg-a")
        other_template = create_template(db, other_workspace.id, "pg-b")
        job = create_job(db, workspace, event_model, recipient, rule, **bound_job_values(template))
        outbound = OutboundMessage(**snapshot_outbound_values(job, template, "snapshot:pg-valid"))
        db.add(outbound)
        db.commit()
        assert db.scalar(select(OutboundMessage).where(OutboundMessage.id == outbound.id)).message_template_id == template.id

        with pytest.raises(IntegrityError):
            create_job(
                db,
                workspace,
                event_model,
                recipient,
                rule,
                idempotency_key="snapshot:pg-cross-job",
                **bound_job_values(other_template),
            )
        db.rollback()

        second_job = create_job(
            db,
            workspace,
            event_model,
            recipient,
            rule,
            idempotency_key="snapshot:pg-second-job",
        )
        db.add(OutboundMessage(**snapshot_outbound_values(second_job, other_template, "snapshot:pg-cross-outbox")))
        with pytest.raises(IntegrityError):
            db.commit()
        db.rollback()


@pytest.mark.parametrize(
    "target",
    ("purpose", "route", "snapshot"),
)
def test_postgresql_checks_reject_invalid_structural_state(postgresql_head, target):
    session_local = sessionmaker(bind=postgresql_head, expire_on_commit=False, future=True)
    with session_local() as db:
        workspace, event_model, recipient, rule = create_graph(db, f"pg-check-{target}")
        if target == "purpose":
            with pytest.raises(IntegrityError):
                create_job(db, workspace, event_model, recipient, rule, purpose="authentication")
        elif target == "route":
            with pytest.raises(IntegrityError):
                create_job(db, workspace, event_model, recipient, rule, provider="meta")
        else:
            job = create_job(db, workspace, event_model, recipient, rule)
            db.add(
                OutboundMessage(
                    **canonical_outbound_values(
                        job,
                        "snapshot:pg-partial",
                        template_version=1,
                    )
                )
            )
            with pytest.raises(IntegrityError):
                db.commit()
        db.rollback()


def insert_0015_legacy_graph(engine) -> None:
    with engine.begin() as connection:
        connection.execute(
            text(
                """
                INSERT INTO workspaces (id, name, type, created_at, updated_at)
                VALUES (1, 'Workspace', 'personal', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
                """
            )
        )
        connection.execute(
            text(
                """
                INSERT INTO events (id, workspace_id, type, status, title, starts_at, created_at, updated_at)
                VALUES (1, 1, 'appointment', 'scheduled', 'Consulta', CURRENT_TIMESTAMP,
                        CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
                """
            )
        )
        connection.execute(
            text(
                """
                INSERT INTO notification_recipients (
                    id, workspace_id, event_id, role, channel, destination, status,
                    requires_response, response_status, created_at, updated_at
                ) VALUES (
                    1, 1, 1, 'patient', 'whatsapp', '+15550001111', 'active',
                    true, 'awaiting_response', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP
                )
                """
            )
        )
        connection.execute(
            text(
                """
                INSERT INTO reminder_rules (
                    id, workspace_id, event_id, notification_recipient_id, type,
                    status, channel, max_attempts, created_at, updated_at
                ) VALUES (
                    1, 1, 1, 1, 'before_event', 'active', 'whatsapp', 3,
                    CURRENT_TIMESTAMP, CURRENT_TIMESTAMP
                )
                """
            )
        )
        connection.execute(
            text(
                """
                INSERT INTO message_templates (
                    id, workspace_id, channel, provider, template_key, language,
                    category, purpose, version, internal_status, provider_status,
                    environment, provider_account_reference, content_fingerprint,
                    created_at, updated_at
                ) VALUES (
                    1, 1, 'whatsapp', 'meta', 'appointment', 'pt_BR', 'utility',
                    'appointment_reminder', 1, 'active', 'approved', 'staging',
                    'account', 'fingerprint', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP
                )
                """
            )
        )
        connection.execute(
            text(
                """
                INSERT INTO reminder_jobs (
                    id, workspace_id, event_id, notification_recipient_id,
                    reminder_rule_id, status, channel, scheduled_for, environment,
                    attempt_count, max_attempts, idempotency_key, created_at, updated_at
                ) VALUES (
                    1, 1, 1, 1, 1, 'pending', 'whatsapp', CURRENT_TIMESTAMP,
                    'staging', 0, 3, 'legacy-pg-job', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP
                )
                """
            )
        )
        connection.execute(
            text(
                """
                INSERT INTO outbound_messages (
                    id, workspace_id, reminder_job_id, destination, channel,
                    environment, purpose, provider, provider_account_reference,
                    provider_route_key, eligibility_evaluated_at, message_type,
                    body, status, attempt_count, max_attempts, next_attempt_at,
                    idempotency_key, created_at, updated_at
                ) VALUES (
                    1, 1, 1, '+15550001111', 'whatsapp', 'staging',
                    'appointment_reminder', 'meta', 'account', 'route',
                    CURRENT_TIMESTAMP, 'text', 'Lembrete', 'pending', 0, 3,
                    CURRENT_TIMESTAMP, 'legacy-pg-outbox', CURRENT_TIMESTAMP,
                    CURRENT_TIMESTAMP
                )
                """
            )
        )


def test_postgresql_0015_0016_downgrade_reupgrade_preserves_legacy(isolated_postgresql):
    _run_alembic(isolated_postgresql.url, "upgrade", REVISION_0015)
    engine = create_engine(isolated_postgresql.url, future=True)
    try:
        insert_0015_legacy_graph(engine)
        _run_alembic(isolated_postgresql.url, "upgrade", REVISION_0016)
        with engine.connect() as connection:
            assert connection.execute(
                text(
                    """
                    SELECT purpose, message_template_id, provider, provider_account_reference,
                           provider_route_key FROM reminder_jobs WHERE id = 1
                    """
                )
            ).one() == (None, None, None, None, None)
            assert connection.execute(
                text(
                    """
                    SELECT message_template_id, template_version,
                           template_content_fingerprint FROM outbound_messages WHERE id = 1
                    """
                )
            ).one() == (None, None, None)

        _run_alembic(isolated_postgresql.url, "downgrade", REVISION_0015)
        assert "message_template_id" not in {
            column["name"] for column in inspect(engine).get_columns("reminder_jobs")
        }
        _run_alembic(isolated_postgresql.url, "upgrade", REVISION_0016)
        assert "message_template_id" in {
            column["name"] for column in inspect(engine).get_columns("reminder_jobs")
        }
    finally:
        engine.dispose()


def test_postgresql_base_to_head_and_no_new_snapshot_drift(isolated_postgresql):
    _run_alembic(isolated_postgresql.url, "upgrade", "head")
    current = _run_alembic(isolated_postgresql.url, "current")
    assert f"{CURRENT_HEAD} (head)" in current.stdout
    check = _run_alembic(isolated_postgresql.url, "check", check=False)
    combined = f"{check.stdout}\n{check.stderr}"
    assert "reminder_jobs.purpose" not in combined
    assert "reminder_jobs.message_template_id" not in combined
    assert "outbound_messages.message_template_id" not in combined
    assert "template_content_fingerprint" not in combined
