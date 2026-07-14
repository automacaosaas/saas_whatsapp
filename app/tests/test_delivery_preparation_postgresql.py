import os
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path
import subprocess
import sys
from threading import Barrier
from uuid import uuid4

import pytest
from sqlalchemy import create_engine, inspect, select, text
from sqlalchemy.engine import URL, make_url
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

import app.models  # noqa: F401
from app.models.outbound_message import OutboundMessage
from app.models.reminder_job import ReminderJob
from app.tests.test_delivery_preparation_schema_foundation import (
    canonical_outbound_values,
    create_graph,
    create_job,
)


PROJECT_ROOT = Path(__file__).resolve().parents[2]
REVISION_0014 = "0014_channel_policy_rule_foundation"
REVISION_0015 = "0015_delivery_preparation_schema_foundation"
POSTGRESQL_URL = os.getenv("DELIVERY_PREPARATION_POSTGRESQL_URL")
POSTGRESQL_REQUIRED = os.getenv("REQUIRE_DELIVERY_PREPARATION_POSTGRESQL") == "1"

if POSTGRESQL_REQUIRED and not POSTGRESQL_URL:
    raise RuntimeError(
        "REQUIRE_DELIVERY_PREPARATION_POSTGRESQL=1 requires DELIVERY_PREPARATION_POSTGRESQL_URL."
    )

pytestmark = pytest.mark.skipif(
    not POSTGRESQL_URL,
    reason="PostgreSQL safety validation requires explicit DELIVERY_PREPARATION_POSTGRESQL_URL.",
)


@dataclass(frozen=True)
class IsolatedPostgreSQL:
    url: "RedactedPostgreSQLURL"
    schema: str


class RedactedPostgreSQLURL(str):
    def __repr__(self) -> str:
        return "'<redacted PostgreSQL test URL>'"


def _safe_test_url(raw_url: str) -> URL:
    url = make_url(raw_url)
    if url.get_backend_name() != "postgresql":
        raise ValueError("Delivery preparation PostgreSQL tests require a PostgreSQL URL.")
    if not url.database or "test" not in url.database.lower():
        raise ValueError("Refusing PostgreSQL database whose name does not explicitly contain 'test'.")
    return url


def _schema_url(url: URL, schema: str) -> URL:
    query = dict(url.query)
    query["options"] = f"-csearch_path={schema}"
    return url.set(query=query)


def _run_alembic(database_url: str, *arguments: str, check: bool = True) -> subprocess.CompletedProcess[str]:
    environment = os.environ.copy()
    environment["DATABASE_URL"] = database_url
    result = subprocess.run(
        [sys.executable, "-m", "alembic", *arguments],
        cwd=PROJECT_ROOT,
        env=environment,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=180,
        check=False,
    )
    if check and result.returncode != 0:
        pytest.fail(
            f"Alembic PostgreSQL command failed: {' '.join(arguments)}\n"
            f"STDOUT:\n{result.stdout}\nSTDERR:\n{result.stderr}"
        )
    return result


@pytest.fixture
def isolated_postgresql():
    assert POSTGRESQL_URL is not None
    base_url = _safe_test_url(RedactedPostgreSQLURL(POSTGRESQL_URL))
    schema = f"delivery_preparation_test_{uuid4().hex}"
    admin_engine = create_engine(base_url, future=True)
    with admin_engine.begin() as connection:
        connection.execute(text(f'CREATE SCHEMA "{schema}"'))
    isolated_url = _schema_url(base_url, schema)
    try:
        yield IsolatedPostgreSQL(
            url=RedactedPostgreSQLURL(isolated_url.render_as_string(hide_password=False)),
            schema=schema,
        )
    finally:
        with admin_engine.begin() as connection:
            connection.execute(text(f'DROP SCHEMA IF EXISTS "{schema}" CASCADE'))
        admin_engine.dispose()


@pytest.fixture
def postgresql_head(isolated_postgresql):
    _run_alembic(isolated_postgresql.url, "upgrade", "head")
    engine = create_engine(isolated_postgresql.url, future=True)
    try:
        yield engine
    finally:
        engine.dispose()


def test_postgresql_clean_upgrade_constraints_and_null_unique_semantics(postgresql_head):
    inspector = inspect(postgresql_head)
    assert inspector.has_table("reminder_jobs")
    assert inspector.has_table("outbound_messages")
    assert {
        item["name"] for item in inspector.get_unique_constraints("outbound_messages")
    } >= {"uq_outbound_messages_reminder_job_id"}
    assert {
        item["name"] for item in inspector.get_foreign_keys("outbound_messages")
    } >= {
        "fk_outbound_messages_workspace_id_workspaces",
        "fk_outbound_messages_workspace_reminder_job",
    }

    session_local = sessionmaker(bind=postgresql_head, future=True)
    with session_local() as db:
        workspace, event_model, recipient, rule = create_graph(db, "pg-null")
        first_job = create_job(db, workspace, event_model, recipient, rule, idempotency_key="pg:null:job-1")
        second_job = create_job(db, workspace, event_model, recipient, rule, idempotency_key="pg:null:job-2")
        db.add_all(
            [
                OutboundMessage(
                    user_id=None,
                    phone_number=None,
                    channel="whatsapp",
                    message_type="text",
                    body="Legacy nullable outbox",
                    status="pending",
                    attempt_count=0,
                    max_attempts=3,
                    idempotency_key=f"pg:null:legacy:{index}",
                )
                for index in range(2)
            ]
            + [
                OutboundMessage(**canonical_outbound_values(first_job, "pg:null:canonical-1")),
                OutboundMessage(**canonical_outbound_values(second_job, "pg:null:canonical-2")),
            ]
        )
        db.commit()
        assert db.query(OutboundMessage).filter(OutboundMessage.reminder_job_id.is_(None)).count() == 2


def test_postgresql_composite_foreign_key_rejects_cross_workspace(postgresql_head):
    session_local = sessionmaker(bind=postgresql_head, future=True)
    with session_local() as db:
        workspace, event_model, recipient, rule = create_graph(db, "pg-fk-a")
        other_workspace, _other_event, _other_recipient, _other_rule = create_graph(db, "pg-fk-b")
        job = create_job(db, workspace, event_model, recipient, rule)
        db.add(
            OutboundMessage(
                **canonical_outbound_values(
                    job,
                    "pg:fk:cross-workspace",
                    workspace_id=other_workspace.id,
                )
            )
        )
        with pytest.raises(IntegrityError) as error:
            db.commit()
        db.rollback()
        assert getattr(error.value.orig.diag, "constraint_name", None) == "fk_outbound_messages_workspace_reminder_job"
        assert db.scalar(select(ReminderJob).where(ReminderJob.id == job.id)) is job
        assert db.query(OutboundMessage).count() == 0


def test_postgresql_concurrent_insert_allows_exactly_one_outbox(postgresql_head):
    session_local = sessionmaker(bind=postgresql_head, expire_on_commit=False, future=True)
    with session_local() as db:
        workspace, event_model, recipient, rule = create_graph(db, "pg-race")
        job = create_job(db, workspace, event_model, recipient, rule)
        job_id = job.id
        workspace_id = workspace.id

    barrier = Barrier(2, timeout=10)

    def insert_outbox(index: int) -> tuple[str, str | None]:
        with session_local() as db:
            observed = db.scalar(
                select(OutboundMessage.id).where(OutboundMessage.reminder_job_id == job_id)
            )
            assert observed is None
            barrier.wait()
            db.add(
                OutboundMessage(
                    workspace_id=workspace_id,
                    reminder_job_id=job_id,
                    destination=f"+1555000000{index}",
                    channel="whatsapp",
                    environment="staging",
                    purpose="appointment_reminder",
                    provider="meta",
                    provider_account_reference="account-reference",
                    provider_route_key="route-primary",
                    message_type="text",
                    body=f"Concurrent message {index}",
                    status="pending",
                    attempt_count=0,
                    max_attempts=3,
                    idempotency_key=f"pg:race:{index}",
                )
            )
            try:
                db.commit()
                return "committed", None
            except IntegrityError as error:
                db.rollback()
                return "conflict", getattr(error.orig.diag, "constraint_name", None)

    with ThreadPoolExecutor(max_workers=2) as executor:
        futures = [executor.submit(insert_outbox, index) for index in range(2)]
        results = [future.result(timeout=20) for future in futures]

    assert sorted(status for status, _constraint in results) == ["committed", "conflict"]
    assert [constraint for status, constraint in results if status == "conflict"] == [
        "uq_outbound_messages_reminder_job_id"
    ]
    with session_local() as db:
        assert db.query(OutboundMessage).filter(OutboundMessage.reminder_job_id == job_id).count() == 1
        assert db.scalar(select(ReminderJob).where(ReminderJob.id == job_id)).workspace_id == workspace_id


def test_postgresql_migration_upgrade_downgrade_reupgrade(isolated_postgresql):
    _run_alembic(isolated_postgresql.url, "upgrade", REVISION_0014)
    engine = create_engine(isolated_postgresql.url, future=True)
    try:
        with engine.begin() as connection:
            connection.execute(
                text(
                    """
                    INSERT INTO workspaces (id, name, type, created_at, updated_at)
                    VALUES (1, 'PostgreSQL test workspace', 'personal', now(), now())
                    """
                )
            )
            connection.execute(
                text(
                    """
                    INSERT INTO users (id, whatsapp_id, phone_number, name, timezone, created_at, updated_at)
                    VALUES (1, 'pg-test-user', 'pg-test-user', 'Test', 'UTC', now(), now())
                    """
                )
            )
            connection.execute(
                text(
                    """
                    INSERT INTO events (id, workspace_id, type, status, title, starts_at, created_at, updated_at)
                    VALUES (1, 1, 'appointment', 'scheduled', 'PostgreSQL test', now(), now(), now())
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
                        true, 'awaiting_response', now(), now()
                    )
                    """
                )
            )
            connection.execute(
                text(
                    """
                    INSERT INTO reminder_rules (
                        id, workspace_id, event_id, notification_recipient_id, type, status,
                        channel, max_attempts, created_at, updated_at
                    ) VALUES (1, 1, 1, 1, 'before_event', 'active', 'whatsapp', 3, now(), now())
                    """
                )
            )
            connection.execute(
                text(
                    """
                    INSERT INTO outbound_messages (
                        id, user_id, reminder_id, phone_number, channel, message_type, body, status,
                        attempt_count, max_attempts, next_attempt_at, idempotency_key, created_at, updated_at
                    ) VALUES (
                        1, 1, NULL, 'pg-test-user', 'whatsapp', 'text', 'Legacy', 'pending',
                        0, 3, now(), 'pg:migration:legacy', now(), now()
                    )
                    """
                )
            )
            connection.execute(
                text(
                    """
                    INSERT INTO reminder_jobs (
                        id, workspace_id, event_id, notification_recipient_id, reminder_rule_id,
                        status, channel, scheduled_for, attempt_count, max_attempts,
                        outbound_message_id, idempotency_key, created_at, updated_at
                    ) VALUES (
                        1, 1, 1, 1, 1, 'pending', 'whatsapp', now(), 1, 3,
                        1, 'pg:migration:job', now(), now()
                    )
                    """
                )
            )

        _run_alembic(isolated_postgresql.url, "upgrade", REVISION_0015)
        with engine.connect() as connection:
            assert connection.execute(
                text("SELECT workspace_id, reminder_job_id FROM outbound_messages WHERE id = 1")
            ).one() == (1, 1)

        _run_alembic(isolated_postgresql.url, "downgrade", REVISION_0014)
        _run_alembic(isolated_postgresql.url, "upgrade", REVISION_0015)
        with engine.connect() as connection:
            assert connection.execute(
                text("SELECT workspace_id, reminder_job_id FROM outbound_messages WHERE id = 1")
            ).one() == (1, 1)
            assert connection.execute(text("SELECT COUNT(*) FROM outbound_messages")).scalar_one() == 1
    finally:
        engine.dispose()


def test_postgresql_alembic_check_has_no_delivery_schema_drift(isolated_postgresql):
    _run_alembic(isolated_postgresql.url, "upgrade", "head")
    result = _run_alembic(isolated_postgresql.url, "check", check=False)
    combined = f"{result.stdout}\n{result.stderr}"
    drift_report = "\n".join(
        line
        for line in combined.splitlines()
        if line.startswith("FAILED: New upgrade operations detected:")
    )
    if result.returncode == 0:
        assert "No new upgrade operations detected" in combined
    else:
        assert drift_report
        for historical_index in (
            "ix_users_id",
            "ix_reminders_id",
            "ix_pending_reminders_id",
            "ix_message_logs_id",
        ):
            assert historical_index in drift_report
    assert "reminder_jobs" not in drift_report
    assert "outbound_messages" not in drift_report
